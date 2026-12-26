import strawberry
from goduploader.graphql.type.mutation import (
    create_comment,
    delete_artwork,
    like_artwork,
    update_account,
    update_artwork,
    update_tag,
    upload_artwork,
)


@strawberry.type
class Mutation:
    create_comment = strawberry.mutation(
        resolver=create_comment.create_comment, description="作品にコメントする"
    )
    like_artwork = strawberry.mutation(
        resolver=like_artwork.like_artwork, description="作品に「いいね」をする"
    )
    upload_artwork = strawberry.mutation(
        resolver=upload_artwork.upload_artwork, description="作品をアップロードする"
    )
    update_artwork = strawberry.mutation(
        resolver=update_artwork.update_artwork, description="作品の情報を更新する"
    )
    delete_artwork = strawberry.mutation(
        resolver=delete_artwork.delete_artwork, description="作品を削除する"
    )
    update_account = strawberry.mutation(
        resolver=update_account.update_account, description="ユーザー情報を更新する"
    )
    update_tag = strawberry.mutation(
        resolver=update_tag.update_tag, description="タグの情報を更新する"
    )
