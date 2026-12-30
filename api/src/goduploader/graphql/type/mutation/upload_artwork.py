import asyncio
import logging
from typing import List, Optional

import strawberry
from goduploader.db import commit
from goduploader.external_service.gyazo import upload_image
from goduploader.external_service.slack import ArtworkSlackInfo, ShareOption, TagSlackInfo
from goduploader.external_service.slack import get_channel_name, share_to_slack
from goduploader.external_service.twitter import post_tweet
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.graphql.type.mutation.artwork_validation import (
    validate_artwork_texts,
    validate_file_count,
)
from goduploader.image.store import image_storage, read_image
from goduploader.model import Artwork as ArtworkModel
from goduploader.model import Illust as IllustModel
from goduploader.model import Account as AccountModel
from strawberry.file_uploads import Upload

# 一度に共有できるSlackチャンネル数の上限
# front/src/components/ArtworkInfoForm/SlackChannelInput.tsx の値と揃えること
MAX_SLACK_CHANNELS = 10


SlackShareOptionEnum = strawberry.enum(
    ShareOption,
    name="SlackShareOptionEnum",
    description="画像をアップロードする際にSlackに共有するかどうかを表すenum",
)


@strawberry.input
class TwitterShareOption:
    share: bool = strawberry.field(
        description="作品をTwitterに共有するかどうか。falseのときは共有されず、他のフィールドも無視される。"
    )
    username: Optional[str] = strawberry.field(
        description="Twitterに共有する際の投稿者の表示名。空文字やnullのときはKMCIDが使われる",
        default=None,
    )


@strawberry.input
class UploadArtworkInput:
    title: str = strawberry.field(description="作品のタイトル")
    caption: str = strawberry.field(description="作品の説明文")
    tags: List[str] = strawberry.field(description="作品に付けるタグ")
    rating: ArtworkRatingEnum = strawberry.field(description="更新後の年齢制限")
    share_option: Optional[SlackShareOptionEnum] = strawberry.field(
        description="作品をSlackにシェアするかどうか", default=None
    )
    channel_ids: Optional[List[Optional[str]]] = strawberry.field(
        description="投稿したことを共有するSlackチャンネルのIDリスト。重複は取り除かれる。最大10個まで指定できる",
        default=None,
    )
    twitter_share_option: Optional[TwitterShareOption] = strawberry.field(
        description="Twitterへの共有設定。nullのときは共有しない", default=None
    )
    files: List[Upload] = strawberry.field(
        description="アップロードする画像 (GIF/PNG/JPEG形式)"
    )
    client_mutation_id: Optional[str] = None


@strawberry.type
class UploadArtworkPayload:
    artwork: Optional[Artwork]
    warnings: List[str] = strawberry.field(
        description="作品の投稿には成功したが、その後の処理 (外部サービスへの共有など) に失敗したときに、利用者に知らせるメッセージ"
    )
    client_mutation_id: Optional[str]


async def upload_artwork(
    info: strawberry.Info, input: UploadArtworkInput
) -> Optional[UploadArtworkPayload]:
    current_user: Optional[AccountModel] = info.context.user
    if current_user is None:
        raise Exception("Please login")

    if not input.files:
        raise Exception("illusts required")

    validate_file_count(len(input.files))
    validate_artwork_texts(input.title, input.caption, input.tags)

    channel_ids = _unique_channel_ids(input.channel_ids or [])
    if len(channel_ids) > MAX_SLACK_CHANNELS:
        raise Exception(f"同時に共有できるSlackチャンネルは{MAX_SLACK_CHANNELS}個までです")

    # 全ての画像を検証し終えてから保存する
    images = [await read_image(file) for file in input.files]

    async with info.context.transaction() as session, image_storage() as store_image:
        artwork = ArtworkModel(
            title=input.title,
            caption=input.caption,
            rating=input.rating,
        )
        artwork.account = current_user
        session.add(artwork)

        share_option = input.share_option or ShareOption.NONE

        for image in images:
            illust = IllustModel(filename=await store_image(*image))
            session.add(illust)
            artwork.illusts.append(illust)

        await artwork.update_tag_relation(session, input.tags)

        current_user.artworks_count += 1

        # commitするとリレーションが破棄されるので、共有に使う値を先に取り出しておく
        image_path = artwork.top_illust.image_path("full")
        tag_infos = [
            TagSlackInfo(name=t.name, artworks_url=t.artworks_url) for t in artwork.tags
        ]

        await commit(session)

    # 外部サービスへの共有時には Artwork.id に有効な値が設定されている必要があるのでcommit後に共有します
    # この時点で投稿は完了しているので、共有に失敗してもエラーにせず、警告として利用者に知らせます
    warnings: List[str] = []

    image_url = None
    if share_option == ShareOption.SHARE_TO_SLACK_WITH_IMAGE:
        try:
            uploaded_image = await upload_image(
                current_user.name, current_user.user_page_url, image_path
            )
            image_url = uploaded_image.url
        except Exception as e:
            logging.error(e)
            if channel_ids:
                warnings.append(
                    "Gyazoへの画像のアップロードに失敗したため、Slackへの共有にサムネイルを付けられませんでした"
                )

    artwork_info = ArtworkSlackInfo(
        title=artwork.title,
        caption=artwork.caption,
        artwork_url=artwork.artwork_url,
        account_name=current_user.name,
        account_user_page_url=current_user.user_page_url,
        tags=tag_infos,
        image_url=image_url,
    )

    async def _post_to_channel(ch_id) -> Optional[str]:
        try:
            await share_to_slack(artwork_info, share_option, ch_id)
        except Exception as e:
            logging.error(e)
            return f"Slackの #{await get_channel_name(ch_id)} への共有に失敗しました"
        return None

    slack_warnings = await asyncio.gather(
        *(_post_to_channel(ch_id) for ch_id in channel_ids)
    )
    warnings += [w for w in slack_warnings if w is not None]

    twitter_warning = await _share_to_twitter(
        input.twitter_share_option, current_user, artwork, image_path
    )
    if twitter_warning is not None:
        warnings.append(twitter_warning)

    return UploadArtworkPayload(
        artwork=artwork,
        warnings=warnings,
        client_mutation_id=input.client_mutation_id,
    )


def _unique_channel_ids(channel_ids: List[Optional[str]]) -> List[str]:
    """共有先のSlackチャンネルIDを、指定された順序を保ったまま重複と空の値を除いて返す"""
    return list(dict.fromkeys(ch_id for ch_id in channel_ids if ch_id))


async def _share_to_twitter(
    option: Optional[TwitterShareOption],
    current_user: AccountModel,
    artwork: ArtworkModel,
    image_path: str,
) -> Optional[str]:
    """作品をTwitterに共有する。失敗したときは、利用者に知らせる警告のメッセージを返す"""
    if option is None or not option.share:
        return None

    if artwork.rating != ArtworkRatingEnum.safe:
        raise Exception("年齢制限のある作品をTwitterに共有することはできません")

    username = (option.username or "").strip() or current_user.kmcid
    message = _build_twitter_share_message(
        username,
        artwork.title,
    )
    try:
        await post_tweet(message, image_path)
    except Exception as e:
        logging.error(e)
        return "Twitterへの共有に失敗しました"
    return None


def _build_twitter_share_message(username: str, title: str) -> str:
    build_message_impl = (
        lambda username, title: f"{username}さんがイラストをアップロードしました！\nタイトル: {title}\n#KMC_Graphics"
    )
    base_message = build_message_impl(username, "")

    # すごく雑な近似で残り文字数を計算しています
    # https://developer.twitter.com/en/docs/counting-characters
    rest_length = 160 - len(base_message) - 23

    # オーバーしてたら省略
    if rest_length <= len(title):
        over_length = len(title) - rest_length
        title = title[:-over_length] + "…"

    return build_message_impl(username, title)
