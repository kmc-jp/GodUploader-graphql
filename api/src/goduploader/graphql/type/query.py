from typing import Annotated, AsyncIterable, List, Optional

import strawberry
from goduploader.external_service.slack import get_all_public_channels
from goduploader.graphql.limit import SINGLE_QUERY_COST
from goduploader.graphql.node import get_node
from goduploader.graphql.pagination import SelectNodes
from goduploader.graphql.sort import apply_sort, create_sort_enum
from goduploader.graphql.type.account import Account
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.graphql.type.tag import Tag
from goduploader.model import Account as AccountModel
from goduploader.model import Artwork as ArtworkModel
from goduploader.model import Tag as TagModel
from sqlalchemy import select
from strawberry import relay

AccountSortEnum = create_sort_enum(AccountModel)
ArtworkSortEnum = create_sort_enum(ArtworkModel, exclude=["rating"])
TagSortEnum = create_sort_enum(TagModel)


@strawberry.type
class SlackChannel:
    id: str
    name: str


@strawberry.type
class Query:
    @strawberry.field
    async def node(
        self,
        info: strawberry.Info,
        id: Annotated[
            strawberry.ID, strawberry.argument(description="The ID of the object")
        ],
    ) -> Optional[relay.Node]:
        async with info.context.db() as session:
            return await get_node(info, session, id)

    @strawberry.field
    async def nodes(
        self,
        info: strawberry.Info,
        ids: Annotated[
            List[strawberry.ID],
            strawberry.argument(description="The IDs of the object"),
        ],
    ) -> List[Optional[relay.Node]]:
        info.context.count_nodes(len(ids) * SINGLE_QUERY_COST)
        # TODO: N+1クエリ
        async with info.context.db() as session:
            return [await get_node(info, session, id) for id in ids]

    @relay.connection(Optional[relay.ListConnection[Account]])
    def accounts(
        self,
        info: strawberry.Info,
        sort: Optional[List[Optional[AccountSortEnum]]] = [AccountSortEnum.ID_ASC],
    ) -> AsyncIterable[Account]:
        query = apply_sort(select(AccountModel), AccountModel, sort)
        return SelectNodes(info.context, query)

    @relay.connection(Optional[relay.ListConnection[Artwork]])
    def artworks(
        self,
        info: strawberry.Info,
        rating: Annotated[
            Optional[List[ArtworkRatingEnum]],
            strawberry.argument(
                description="取得する作品の年齢制限。複数指定できる。空リストは指定できない"
            ),
        ] = None,
        sort: Optional[List[Optional[ArtworkSortEnum]]] = [ArtworkSortEnum.ID_ASC],
    ) -> AsyncIterable[Artwork]:
        query = apply_sort(select(ArtworkModel), ArtworkModel, sort)
        if rating:
            query = query.filter(ArtworkModel.rating.in_(rating))

        return SelectNodes(info.context, query)

    @strawberry.field(description="for compatibility")
    async def artwork_by_folder_id(
        self, info: strawberry.Info, folder_id: int
    ) -> Optional[Artwork]:
        async with info.context.db() as session:
            return await session.get(ArtworkModel, folder_id)

    @strawberry.field
    def viewer(self, info: strawberry.Info) -> Optional[Account]:
        return info.context.user

    @strawberry.field
    async def account_by_kmcid(
        self, info: strawberry.Info, kmcid: str
    ) -> Optional[Account]:
        async with info.context.db() as session:
            return await session.scalar(select(AccountModel).filter_by(kmcid=kmcid))

    @relay.connection(Optional[relay.ListConnection[Account]])
    def active_accounts(
        self,
        info: strawberry.Info,
        sort: Optional[List[Optional[AccountSortEnum]]] = [AccountSortEnum.ID_ASC],
    ) -> AsyncIterable[Account]:
        query = apply_sort(select(AccountModel), AccountModel, sort)
        return SelectNodes(info.context, query.filter(AccountModel.artworks_count > 0))

    @strawberry.field
    async def tag_by_name(self, info: strawberry.Info, name: str) -> Optional[Tag]:
        async with info.context.db() as session:
            return await session.scalar(
                select(TagModel).filter_by(canonical_name=TagModel.canonicalize(name))
            )

    @relay.connection(Optional[relay.ListConnection[Artwork]])
    def tagged_artworks(
        self,
        info: strawberry.Info,
        tag: str,
        sort: Optional[List[Optional[ArtworkSortEnum]]] = [ArtworkSortEnum.ID_ASC],
    ) -> AsyncIterable[Artwork]:
        query = apply_sort(select(ArtworkModel), ArtworkModel, sort)
        return SelectNodes(
            info.context, query.join(ArtworkModel.tags).filter(TagModel.name == tag)
        )

    @relay.connection(Optional[relay.ListConnection[Tag]])
    def all_tags(
        self,
        info: strawberry.Info,
        sort: Optional[List[Optional[TagSortEnum]]] = [TagSortEnum.ID_ASC],
    ) -> AsyncIterable[Tag]:
        query = apply_sort(select(TagModel), TagModel, sort)
        return SelectNodes(info.context, query.filter(TagModel.artworks_count > 0))

    @strawberry.field
    async def all_slack_channels(self) -> List[Optional[SlackChannel]]:
        return [
            SlackChannel(id=channel["id"], name=channel["name"])
            for channel in await get_all_public_channels()
        ]
