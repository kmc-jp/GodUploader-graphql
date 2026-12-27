from typing import Optional

import strawberry
from goduploader.db import commit
from goduploader.graphql.node import get_node
from goduploader.graphql.type.artwork import Artwork
from goduploader.model.artwork import Artwork as ArtworkModel


@strawberry.input
class DeleteArtworkInput:
    id: strawberry.ID = strawberry.field(description="削除対象の作品のID")
    client_mutation_id: Optional[str] = None


@strawberry.type
class DeleteArtworkPayload:
    deleted_artwork_id: Optional[strawberry.ID]
    client_mutation_id: Optional[str]


async def delete_artwork(
    info: strawberry.Info, input: DeleteArtworkInput
) -> Optional[DeleteArtworkPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    async with info.context.transaction() as session:
        artwork: Optional[ArtworkModel] = await get_node(
            info, session, input.id, only_type=Artwork
        )
        if artwork is None:
            raise Exception("Artwork not found")

        if not artwork.user_can_edit(current_user):
            raise Exception("You cannot delete this artwork")

        for tag in await artwork.awaitable_attrs.tags:
            tag.artworks_count -= 1

        current_user.artworks_count -= 1

        await session.delete(artwork)

        await commit(session)

    return DeleteArtworkPayload(
        deleted_artwork_id=input.id, client_mutation_id=input.client_mutation_id
    )
