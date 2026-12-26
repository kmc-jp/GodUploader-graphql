from typing import Optional

import strawberry
from goduploader.db import session
from goduploader.graphql.node import get_node
from goduploader.graphql.type.artwork import Artwork
from goduploader.graphql.type.comment import Comment
from goduploader.model import Comment as CommentModel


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


def create_comment(
    info: strawberry.Info, input: CreateCommentInput
) -> Optional[CreateCommentPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    artwork = get_node(info, input.artwork_id, only_type=Artwork)
    if artwork is None:
        raise Exception("Artwork not found")

    text = input.text.strip()
    if not text:
        raise Exception("Comment text is required")

    comment = CommentModel(
        account_id=current_user.id,
        artwork_id=artwork.id,
        text=text,
    )
    session.add(comment)
    session.commit()

    return CreateCommentPayload(
        comment=comment, client_mutation_id=input.client_mutation_id
    )
