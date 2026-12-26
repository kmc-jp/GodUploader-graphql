from typing import TYPE_CHECKING, Annotated, Iterable, Optional

import strawberry
from goduploader.graphql.dataloader import load_relation
from goduploader.graphql.mapper import mapper
from goduploader.model import Tag as TagModel
from strawberry import relay

if TYPE_CHECKING:
    from goduploader.graphql.type.artwork import Artwork

LazyArtwork = Annotated["Artwork", strawberry.lazy("goduploader.graphql.type.artwork")]


@mapper.type(TagModel)
class Tag(relay.Node):
    # relay.Node が定義するグローバルIDを使う
    __exclude__ = ["id"]

    @relay.connection(Optional[relay.ListConnection[LazyArtwork]])
    async def artworks(
        root: strawberry.Parent[TagModel], info: strawberry.Info
    ) -> Iterable[LazyArtwork]:
        return await load_relation(info, root, TagModel.artworks)
