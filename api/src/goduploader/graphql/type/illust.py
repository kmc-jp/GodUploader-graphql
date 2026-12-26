from typing import TYPE_CHECKING, Annotated, Optional

import strawberry
from goduploader.graphql.dataloader import ArtworkLoader, get_loader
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
    async def artwork(
        root: strawberry.Parent[IllustModel], info: strawberry.Info
    ) -> Optional[LazyArtwork]:
        return await get_loader(info, ArtworkLoader).load(root.artwork_id)

    @strawberry.field
    def image_url(root: strawberry.Parent[IllustModel]) -> str:
        return root.image_url

    @strawberry.field
    def thumbnail_url(root: strawberry.Parent[IllustModel]) -> str:
        return root.thumbnail_url

    @strawberry.field
    def webp_url(root: strawberry.Parent[IllustModel]) -> str:
        return root.webp_url
