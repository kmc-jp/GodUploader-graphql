from typing import Annotated, Iterable, List, Optional

import strawberry
from goduploader.db import session
from goduploader.external_service.slack import get_all_public_channels
from goduploader.graphql.node import get_node
from goduploader.graphql.sort import apply_sort, create_sort_enum
from goduploader.graphql.type.account import Account
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.artwork_rating_enum import ArtworkRatingEnum
from goduploader.graphql.type.tag import Tag
from goduploader.model import Account as AccountModel
from goduploader.model import Artwork as ArtworkModel
from goduploader.model import Tag as TagModel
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
    def node(
        self,
        info: strawberry.Info,
        id: Annotated[
            strawberry.ID, strawberry.argument(description="The ID of the object")
        ],
    ) -> Optional[relay.Node]:
        return get_node(info, id)

    @strawberry.field
    def nodes(
        self,
        info: strawberry.Info,
        ids: Annotated[
            List[strawberry.ID],
            strawberry.argument(description="The IDs of the object"),
        ],
    ) -> List[Optional[relay.Node]]:
        # TODO: N+1クエリ
        return [get_node(info, id) for id in ids]

    @relay.connection(Optional[relay.ListConnection[Account]])
    def accounts(
        self, sort: Optional[List[Optional[AccountSortEnum]]] = [AccountSortEnum.ID_ASC]
    ) -> Iterable[Account]:
        return apply_sort(session.query(AccountModel), AccountModel, sort)

    @relay.connection(Optional[relay.ListConnection[Artwork]])
    def artworks(
        self,
        rating: Annotated[
            Optional[List[ArtworkRatingEnum]],
            strawberry.argument(
                description="取得する作品の年齢制限。複数指定できる。空リストは指定できない"
            ),
        ] = None,
        sort: Optional[List[Optional[ArtworkSortEnum]]] = [ArtworkSortEnum.ID_ASC],
    ) -> Iterable[Artwork]:
        query = apply_sort(session.query(ArtworkModel), ArtworkModel, sort)
        if rating:
            query = query.filter(ArtworkModel.rating.in_(rating))

        return query

    @strawberry.field(description="for compatibility")
    def artwork_by_folder_id(self, folder_id: int) -> Optional[Artwork]:
        return session.query(ArtworkModel).filter_by(id=folder_id).first()

    @strawberry.field
    def viewer(self, info: strawberry.Info) -> Optional[Account]:
        return info.context.user

    @strawberry.field
    def account_by_kmcid(self, kmcid: str) -> Optional[Account]:
        return session.query(AccountModel).filter_by(kmcid=kmcid).first()

    @relay.connection(Optional[relay.ListConnection[Account]])
    def active_accounts(
        self, sort: Optional[List[Optional[AccountSortEnum]]] = [AccountSortEnum.ID_ASC]
    ) -> Iterable[Account]:
        query = apply_sort(session.query(AccountModel), AccountModel, sort)
        return query.filter(AccountModel.artworks_count > 0)

    @strawberry.field
    def tag_by_name(self, name: str) -> Optional[Tag]:
        return (
            session.query(TagModel)
            .filter_by(canonical_name=TagModel.canonicalize(name))
            .first()
        )

    @relay.connection(Optional[relay.ListConnection[Artwork]])
    def tagged_artworks(
        self,
        tag: str,
        sort: Optional[List[Optional[ArtworkSortEnum]]] = [ArtworkSortEnum.ID_ASC],
    ) -> Iterable[Artwork]:
        query = apply_sort(session.query(ArtworkModel), ArtworkModel, sort)
        return query.join(ArtworkModel.tags).filter(TagModel.name == tag)

    @relay.connection(Optional[relay.ListConnection[Tag]])
    def all_tags(
        self, sort: Optional[List[Optional[TagSortEnum]]] = [TagSortEnum.ID_ASC]
    ) -> Iterable[Tag]:
        query = apply_sort(session.query(TagModel), TagModel, sort)
        return query.filter(TagModel.artworks_count > 0)

    @strawberry.field
    def all_slack_channels(self) -> List[Optional[SlackChannel]]:
        return [
            SlackChannel(id=channel["id"], name=channel["name"])
            for channel in get_all_public_channels()
        ]
