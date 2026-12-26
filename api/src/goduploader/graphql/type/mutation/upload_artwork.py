import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

import graphene
from goduploader.db import session
from goduploader.external_service.gyazo import upload_image
from goduploader.external_service.slack import ArtworkSlackInfo, ShareOption as ShareOptionEnum, TagSlackInfo
from goduploader.external_service.slack import share_to_slack
from goduploader.external_service.twitter import post_tweet
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.image.store import read_image, store_image
from goduploader.model import Artwork as ArtworkModel
from goduploader.model import Illust as IllustModel
from goduploader.model import Account as AccountModel
from goduploader.model.artwork import ArtworkRatingEnum as ArtworkRatingEnumType
from graphene_file_upload.scalars import Upload
from werkzeug.datastructures import FileStorage

from goduploader.model.tag import has_nsfw_tag

# 一度に共有できるSlackチャンネル数の上限
# front/src/components/ArtworkInfoForm/SlackChannelInput.tsx の値と揃えること
MAX_SLACK_CHANNELS = 10


class SlackShareOptionEnum(graphene.Enum):
    class Meta:
        enum = ShareOptionEnum
        name = "SlackShareOptionEnum"
        description = "画像をアップロードする際にSlackに共有するかどうかを表すenum"


class TwitterShareOption(graphene.InputObjectType):
    share = graphene.Boolean(
        description="作品をTwitterに共有するかどうか。falseのときは共有されず、他のフィールドも無視される。", required=True
    )
    username = graphene.String(
        description="Twitterに共有する際の投稿者の表示名。空文字やnullのときはKMCIDが使われる"
    )


class UploadArtwork(graphene.ClientIDMutation):
    class Input:
        title = graphene.String(description="作品のタイトル", required=True)
        caption = graphene.String(description="作品の説明文", required=True)
        tags = graphene.List(
            graphene.NonNull(graphene.String), description="作品に付けるタグ", required=True
        )
        rating = ArtworkRatingEnum(description="更新後の年齢制限", required=True)
        share_option = SlackShareOptionEnum(description="作品をSlackにシェアするかどうか")
        channel_id = graphene.String(description="投稿したことを共有するSlackチャンネルのID (後方互換性のために残しています。channel_ids を優先してください)")
        channel_ids = graphene.List(graphene.String, description="投稿したことを共有するSlackチャンネルのIDリスト。重複は取り除かれる。最大10個まで指定できる")
        twitter_share_option = TwitterShareOption(
            description="Twitterへの共有設定。nullのときは共有しない"
        )
        files = graphene.List(
            graphene.NonNull(Upload),
            description="アップロードする画像 (GIF/PNG/JPEG形式)",
            required=True,
        )

    artwork = graphene.Field(Artwork)

    @classmethod
    def mutate_and_get_payload(cls, root, info, files: List[FileStorage], **input):
        current_user: Optional[AccountModel] = info.context.user
        if current_user is None:
            raise Exception("Please login")

        if not files:
            raise Exception("illusts required")

        channel_ids = _unique_channel_ids(input)
        if len(channel_ids) > MAX_SLACK_CHANNELS:
            raise Exception(f"同時に共有できるSlackチャンネルは{MAX_SLACK_CHANNELS}個までです")

        artwork = ArtworkModel(
            title=input["title"],
            caption=input["caption"],
            rating=ArtworkRatingEnum.get(input["rating"]),
        )
        artwork.account = current_user
        session.add(artwork)

        share_option = SlackShareOptionEnum.get(input.get("share_option", 0))

        for buf in files:
            illust = IllustModel(filename=store_image(*read_image(buf)))
            session.add(illust)
            artwork.illusts.append(illust)

        artwork.update_tag_relation(input["tags"])

        current_user.artworks_count += 1

        top_illust: IllustModel = artwork.illusts[0]

        session.commit()

        # 外部サービスへの共有時には Artwork.id に有効な値が設定されている必要があるのでcommit後に共有します
        image_path = top_illust.image_path("full")
        image_url = None
        if share_option == ShareOptionEnum.SHARE_TO_SLACK_WITH_IMAGE:
            uploaded_image = upload_image(artwork.account.name, artwork.account.user_page_url, image_path)
            image_url = uploaded_image.url

        artwork_info = ArtworkSlackInfo(
            title=artwork.title,
            caption=artwork.caption,
            artwork_url=artwork.artwork_url,
            account_name=artwork.account.name,
            account_user_page_url=artwork.account.user_page_url,
            tags=[TagSlackInfo(name=t.name, artworks_url=t.artworks_url) for t in artwork.tags],
            image_url=image_url,
        )

        def _post_to_channel(ch_id):
            try:
                share_to_slack(artwork_info, share_option, ch_id)
            except Exception as e:
                logging.error(e)

        with ThreadPoolExecutor() as executor:
            executor.map(_post_to_channel, channel_ids)

        _share_to_twitter(input, current_user, artwork)

        return UploadArtwork(artwork=artwork)


def _unique_channel_ids(input) -> List[str]:
    """共有先のSlackチャンネルIDを、指定された順序を保ったまま重複と空の値を除いて返す"""
    channel_ids = [*(input.get("channel_ids") or []), input.get("channel_id")]
    return list(dict.fromkeys(ch_id for ch_id in channel_ids if ch_id))


def _share_to_twitter(input, current_user: AccountModel, artwork: ArtworkModel):
    if not (
        input.get("twitter_share_option") and input["twitter_share_option"]["share"]
    ):
        return

    if artwork.rating != ArtworkRatingEnumType.safe:
        raise Exception("年齢制限のある作品をTwitterに共有することはできません")

    username: str = (
        input["twitter_share_option"].get("username", "").strip() or current_user.kmcid
    )
    message = _build_twitter_share_message(
        username,
        artwork.title,
    )
    try:
        post_tweet(message, artwork.top_illust.image_path("full"))
    except Exception as e:
        logging.error(e)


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
