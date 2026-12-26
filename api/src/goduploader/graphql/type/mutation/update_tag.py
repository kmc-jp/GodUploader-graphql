from typing import Optional

import sqlalchemy
import strawberry
from goduploader.db import session
from goduploader.graphql.node import get_node
from goduploader.graphql.type.tag import Tag
from goduploader.model import Tag as TagModel


@strawberry.input
class UpdateTagInput:
    id: strawberry.ID = strawberry.field(description="更新対象のタグのID")
    name: str = strawberry.field(description="更新後のタグの表記")
    client_mutation_id: Optional[str] = None


@strawberry.type
class UpdateTagPayload:
    tag: Optional[Tag]
    client_mutation_id: Optional[str]


def update_tag(
    info: strawberry.Info, input: UpdateTagInput
) -> Optional[UpdateTagPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    tag: Optional[TagModel] = get_node(info, input.id, only_type=Tag)
    if not tag:
        raise Exception("タグがありません")

    if tag.edit_freezed:
        raise Exception(f"タグ {tag.name} は編集できません")

    new_name = input.name

    tag.name = new_name
    tag.canonical_name = TagModel.canonicalize(new_name)

    try:
        session.commit()
    except sqlalchemy.exc.IntegrityError:
        # UNIQUE constraint failed
        session.rollback()
        raise Exception(f"タグ {new_name} が既にあります")

    return UpdateTagPayload(tag=tag, client_mutation_id=input.client_mutation_id)
