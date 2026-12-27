from typing import TYPE_CHECKING, Annotated, Iterable, Optional

import strawberry
from goduploader.graphql.dataloader import AccountLoader, get_loader, load_relation
from goduploader.graphql.limit import SINGLE_QUERY_COST
from goduploader.graphql.mapper import mapper
from goduploader.graphql.type.account import Account
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.graphql.type.illust import Illust
from goduploader.graphql.type.tag import Tag
from goduploader.model import Account as AccountModel
from goduploader.model import Artwork as ArtworkModel
from sqlalchemy import desc, select
from strawberry import relay

if TYPE_CHECKING:
    from goduploader.graphql.type.comment import Comment
    from goduploader.graphql.type.like import Like

LazyArtwork = Annotated["Artwork", strawberry.lazy("goduploader.graphql.type.artwork")]
LazyComment = Annotated["Comment", strawberry.lazy("goduploader.graphql.type.comment")]
LazyLike = Annotated["Like", strawberry.lazy("goduploader.graphql.type.like")]


@mapper.type(ArtworkModel)
class Artwork(relay.Node):
    # relay.Node が定義するグローバルIDを使う
    __exclude__ = ["id"]

    @relay.connection(Optional[relay.ListConnection[Illust]])
    async def illusts(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Iterable[Illust]:
        return await load_relation(info, root, ArtworkModel.illusts)

    @relay.connection(Optional[relay.ListConnection[LazyComment]])
    async def comments(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Iterable[LazyComment]:
        return await load_relation(info, root, ArtworkModel.comments)

    @relay.connection(Optional[relay.ListConnection[LazyLike]])
    async def likes(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Iterable[LazyLike]:
        return await load_relation(info, root, ArtworkModel.likes)

    @relay.connection(Optional[relay.ListConnection[Tag]])
    async def tags(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Iterable[Tag]:
        return await load_relation(info, root, ArtworkModel.tags)

    @strawberry.field
    async def account(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Optional[Account]:
        return await get_loader(info, AccountLoader).load(root.account_id)

    @strawberry.field
    def nsfw(root: strawberry.Parent[ArtworkModel]) -> bool:
        return root.rating != ArtworkRatingEnum.safe

    @strawberry.field
    def rating(root: strawberry.Parent[ArtworkModel]) -> ArtworkRatingEnum:
        return root.rating

    @strawberry.field
    async def top_illust(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Optional[Illust]:
        await load_relation(info, root, ArtworkModel.illusts)
        return root.top_illust

    @strawberry.field(description="この作品より1つ新しい、同じユーザーの作品を返す")
    async def next_artwork(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Optional[LazyArtwork]:
        info.context.count_nodes(SINGLE_QUERY_COST)
        async with info.context.db() as session:
            return await session.scalar(
                select(ArtworkModel)
                .where(
                    ArtworkModel.account_id == root.account_id,
                    ArtworkModel.id > root.id,
                )
                .order_by(ArtworkModel.id)
                .limit(1)
            )

    @strawberry.field(description="この作品より1つ古い、同じユーザーの作品を返す")
    async def previous_artwork(
        root: strawberry.Parent[ArtworkModel], info: strawberry.Info
    ) -> Optional[LazyArtwork]:
        info.context.count_nodes(SINGLE_QUERY_COST)
        async with info.context.db() as session:
            return await session.scalar(
                select(ArtworkModel)
                .where(
                    ArtworkModel.account_id == root.account_id,
                    ArtworkModel.id < root.id,
                )
                .order_by(desc(ArtworkModel.id))
                .limit(1)
            )

    @strawberry.field(description="作品の情報を編集できるかどうかを返す")
    def editable(root: strawberry.Parent[ArtworkModel], info: strawberry.Info) -> bool:
        user: Optional[AccountModel] = info.context.user
        if not user:
            return False

        return root.user_can_edit(user)
