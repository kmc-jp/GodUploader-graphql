from typing import List, Optional, Tuple

import strawberry
from goduploader.db import session
from goduploader.graphql.node import get_node
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.graphql.type.illust import Illust
from goduploader.image.store import read_image, store_image
from goduploader.model.artwork import Artwork as ArtworkModel
from goduploader.model.illust import Illust as IllustModel
from strawberry.file_uploads import Upload


@strawberry.input
class IllustReplacementInput:
    illust_id: strawberry.ID = strawberry.field(description="差し替え対象の画像のID")
    file: Upload = strawberry.field(
        description="差し替え後の画像 (GIF/PNG/JPEG形式)"
    )


@strawberry.input
class UpdateArtworkInput:
    id: strawberry.ID = strawberry.field(description="更新対象の作品のID")
    title: str = strawberry.field(description="更新後のタイトル")
    caption: str = strawberry.field(description="更新後の説明文")
    tags: List[str] = strawberry.field(description="更新後のタグ")
    rating: Optional[ArtworkRatingEnum] = strawberry.field(
        description="更新後の年齢制限", default=None
    )
    illust_replacements: Optional[List[IllustReplacementInput]] = strawberry.field(
        description="差し替える画像。指定しなかった画像は変更されない", default=None
    )
    client_mutation_id: Optional[str] = None


@strawberry.type
class UpdateArtworkPayload:
    artwork: Optional[Artwork]
    client_mutation_id: Optional[str]


def update_artwork(
    info: strawberry.Info, input: UpdateArtworkInput
) -> Optional[UpdateArtworkPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    artwork: Optional[ArtworkModel] = get_node(info, input.id, only_type=Artwork)
    if artwork is None:
        raise Exception("Artwork not found")

    if not artwork.user_can_edit(current_user):
        raise Exception("You cannot update this artwork")

    # 一部だけ更新されないよう、作品の情報を書き換える前に画像を検証・保存しておく
    new_filenames = _store_replacements(info, artwork, input.illust_replacements or [])

    artwork.title = input.title
    artwork.caption = input.caption
    if input.rating is not None:
        artwork.rating = input.rating

    artwork.update_tag_relation(input.tags)

    for illust, filename in new_filenames:
        illust.filename = filename

    session.commit()

    return UpdateArtworkPayload(
        artwork=artwork, client_mutation_id=input.client_mutation_id
    )


def _store_replacements(
    info: strawberry.Info,
    artwork: ArtworkModel,
    replacements: List[IllustReplacementInput],
) -> List[Tuple[IllustModel, str]]:
    images = []
    for replacement in replacements:
        illust: Optional[IllustModel] = get_node(
            info, replacement.illust_id, only_type=Illust
        )
        if illust is None or illust.artwork_id != artwork.id:
            raise Exception("Illust not found")

        images.append((illust, read_image(replacement.file)))

    # 全ての画像の形式を検証し終えてから保存する
    # ブラウザ等のキャッシュが残らないよう、元のファイルは上書きせず新しいファイル名で保存する
    return [(illust, store_image(*image)) for illust, image in images]
