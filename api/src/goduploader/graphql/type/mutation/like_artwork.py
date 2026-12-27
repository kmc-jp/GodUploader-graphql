from typing import Optional

import strawberry
from goduploader.db import commit
from goduploader.graphql.node import get_node
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.like import Like
from goduploader.model import Like as LikeModel


@strawberry.input
class LikeArtworkInput:
    artwork_id: strawberry.ID = strawberry.field(
        description="「いいね」をする対象の作品ID"
    )
    client_mutation_id: Optional[str] = None


@strawberry.type
class LikeArtworkPayload:
    like: Optional[Like]
    client_mutation_id: Optional[str]


async def like_artwork(
    info: strawberry.Info, input: LikeArtworkInput
) -> Optional[LikeArtworkPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    async with info.context.transaction() as session:
        artwork = await get_node(info, session, input.artwork_id, only_type=Artwork)
        if artwork is None:
            raise Exception("Artwork not found")

        like = LikeModel(
            account_id=current_user.id,
            artwork_id=artwork.id,
        )
        session.add(like)

        await commit(session)

    return LikeArtworkPayload(like=like, client_mutation_id=input.client_mutation_id)
