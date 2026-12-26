from typing import TYPE_CHECKING, Annotated, Optional

import strawberry
from goduploader.graphql.mapper import mapper
from goduploader.model import Illust as IllustModel
from strawberry import relay

if TYPE_CHECKING:
    from goduploader.graphql.type.artwork import Artwork

LazyArtwork = Annotated["Artwork", strawberry.lazy("goduploader.graphql.type.artwork")]


@mapper.type(IllustModel)
class Illust(relay.Node):
    # relay.Node が定義するグローバルIDを使う
    __exclude__ = ["id"]

    @strawberry.field
    def artwork(root: strawberry.Parent[IllustModel]) -> Optional[LazyArtwork]:
        return root.artwork

    @strawberry.field
    def image_url(root: strawberry.Parent[IllustModel]) -> str:
        return root.image_url

    @strawberry.field
    def thumbnail_url(root: strawberry.Parent[IllustModel]) -> str:
        return root.thumbnail_url

    @strawberry.field
    def webp_url(root: strawberry.Parent[IllustModel]) -> str:
        return root.webp_url
