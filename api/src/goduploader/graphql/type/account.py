from typing import TYPE_CHECKING, Annotated, Iterable, Optional

import strawberry
from goduploader.graphql.mapper import mapper
from goduploader.model import Account as AccountModel
from strawberry import relay

if TYPE_CHECKING:
    from goduploader.graphql.type.artwork import Artwork
    from goduploader.graphql.type.comment import Comment
    from goduploader.graphql.type.like import Like

LazyArtwork = Annotated["Artwork", strawberry.lazy("goduploader.graphql.type.artwork")]
LazyComment = Annotated["Comment", strawberry.lazy("goduploader.graphql.type.comment")]
LazyLike = Annotated["Like", strawberry.lazy("goduploader.graphql.type.like")]


@mapper.type(AccountModel)
class Account(relay.Node):
    # relay.Node が定義するグローバルIDを使う
    __exclude__ = ["id"]

    @relay.connection(Optional[relay.ListConnection[LazyArtwork]])
    def artworks(root: strawberry.Parent[AccountModel]) -> Iterable[LazyArtwork]:
        return root.artworks

    @relay.connection(Optional[relay.ListConnection[LazyComment]])
    def comments(root: strawberry.Parent[AccountModel]) -> Iterable[LazyComment]:
        return root.comments

    @relay.connection(Optional[relay.ListConnection[LazyLike]])
    def likes(root: strawberry.Parent[AccountModel]) -> Iterable[LazyLike]:
        return root.likes

    @strawberry.field(description="ログインユーザーかどうか")
    def is_you(root: strawberry.Parent[AccountModel], info: strawberry.Info) -> bool:
        viewer: Optional[AccountModel] = info.context.user
        if viewer is None:
            return False

        return root.id == viewer.id
