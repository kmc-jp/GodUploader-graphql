from typing import Optional

import strawberry
from goduploader.db import commit
from goduploader.graphql.node import get_node
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.comment import Comment
from goduploader.model import Comment as CommentModel
from goduploader.text_limit import MAX_TEXT_LENGTH, validate_length


@strawberry.input
class CreateCommentInput:
    artwork_id: strawberry.ID = strawberry.field(
        description="コメントをする対象の作品ID"
    )
    text: str = strawberry.field(description="コメントの本文")
    client_mutation_id: Optional[str] = None


@strawberry.type
class CreateCommentPayload:
    comment: Optional[Comment]
    client_mutation_id: Optional[str]


async def create_comment(
    info: strawberry.Info, input: CreateCommentInput
) -> Optional[CreateCommentPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    async with info.context.transaction() as session:
        artwork = await get_node(info, session, input.artwork_id, only_type=Artwork)
        if artwork is None:
            raise Exception("Artwork not found")

        text = input.text.strip()
        if not text:
            raise Exception("Comment text is required")
        validate_length("コメント", text, MAX_TEXT_LENGTH)

        comment = CommentModel(
            account_id=current_user.id,
            artwork_id=artwork.id,
            text=text,
        )
        session.add(comment)
        await commit(session)

    return CreateCommentPayload(
        comment=comment, client_mutation_id=input.client_mutation_id
    )
