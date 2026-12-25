from typing import List, Optional, Tuple

import graphene
from goduploader.db import session
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.graphql.type.illust import Illust
from goduploader.image.store import read_image, store_image
from goduploader.model.artwork import Artwork as ArtworkModel
from goduploader.model.illust import Illust as IllustModel
from graphene import relay
from graphene_file_upload.scalars import Upload


class IllustReplacementInput(graphene.InputObjectType):
    illust_id = graphene.ID(description="差し替え対象の画像のID", required=True)
    file = Upload(description="差し替え後の画像 (GIF/PNG/JPEG形式)", required=True)


class UpdateArtwork(graphene.ClientIDMutation):
    class Input:
        id = graphene.ID(description="更新対象の作品のID", required=True)
        title = graphene.String(description="更新後のタイトル", required=True)
        caption = graphene.String(description="更新後の説明文", required=True)
        tags = graphene.List(
            graphene.NonNull(graphene.String), description="更新後のタグ", required=True
        )
        rating = ArtworkRatingEnum(description="更新後の年齢制限")
        illust_replacements = graphene.List(
            graphene.NonNull(IllustReplacementInput),
            description="差し替える画像。指定しなかった画像は変更されない",
        )

    artwork = graphene.Field(Artwork)

    @classmethod
    def mutate_and_get_payload(cls, root, info, **input):
        current_user = info.context.user
        if current_user is None:
            raise Exception("Please login")

        artwork_id = input["id"]
        artwork: Optional[ArtworkModel] = relay.Node.get_node_from_global_id(
            info, artwork_id, only_type=Artwork
        )
        if artwork is None:
            raise Exception("Artwork not found")

        if not artwork.user_can_edit(current_user):
            raise Exception("You cannot update this artwork")

        # 一部だけ更新されないよう、作品の情報を書き換える前に画像を検証・保存しておく
        new_filenames = _store_replacements(
            info, artwork, input.get("illust_replacements") or []
        )

        artwork.title = input["title"]
        artwork.caption = input["caption"]
        if input.get("rating") is not None:
            artwork.rating = ArtworkRatingEnum.get(input["rating"])

        artwork.update_tag_relation(input["tags"])

        for illust, filename in new_filenames:
            illust.filename = filename

        session.commit()

        return UpdateArtwork(artwork=artwork)


def _store_replacements(
    info, artwork: ArtworkModel, replacements
) -> List[Tuple[IllustModel, str]]:
    images = []
    for replacement in replacements:
        illust: Optional[IllustModel] = relay.Node.get_node_from_global_id(
            info, replacement["illust_id"], only_type=Illust
        )
        if illust is None or illust.artwork_id != artwork.id:
            raise Exception("Illust not found")

        images.append((illust, read_image(replacement["file"])))

    # 全ての画像の形式を検証し終えてから保存する
    # ブラウザ等のキャッシュが残らないよう、元のファイルは上書きせず新しいファイル名で保存する
    return [(illust, store_image(*image)) for illust, image in images]
