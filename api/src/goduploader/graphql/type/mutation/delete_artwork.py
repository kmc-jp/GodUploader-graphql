from typing import Optional

import strawberry
from goduploader.db import session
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


def delete_artwork(
    info: strawberry.Info, input: DeleteArtworkInput
) -> Optional[DeleteArtworkPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    artwork: Optional[ArtworkModel] = get_node(info, input.id, only_type=Artwork)
    if artwork is None:
        raise Exception("Artwork not found")

    if not artwork.user_can_edit(current_user):
        raise Exception("You cannot delete this artwork")

    for tag in artwork.tags:
        tag.artworks_count -= 1

    current_user.artworks_count -= 1

    session.delete(artwork)

    session.commit()

    return DeleteArtworkPayload(
        deleted_artwork_id=input.id, client_mutation_id=input.client_mutation_id
    )
