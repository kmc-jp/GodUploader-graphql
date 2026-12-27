from typing import Optional

import sqlalchemy
import strawberry
from goduploader.db import commit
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


async def update_tag(
    info: strawberry.Info, input: UpdateTagInput
) -> Optional[UpdateTagPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    async with info.context.db() as session:
        tag: Optional[TagModel] = await get_node(info, session, input.id, only_type=Tag)
        if not tag:
            raise Exception("タグがありません")

        if tag.edit_freezed:
            raise Exception(f"タグ {tag.name} は編集できません")

        new_name = input.name
        TagModel.validate_name(new_name)

        tag.name = new_name
        tag.canonical_name = TagModel.canonicalize(new_name)

        try:
            await commit(session)
        except sqlalchemy.exc.IntegrityError:
            # UNIQUE constraint failed
            await session.rollback()
            # rollbackで破棄された属性を、後続のリゾルバから参照できるようにする
            await session.refresh(current_user)
            raise Exception(f"タグ {new_name} が既にあります")

    return UpdateTagPayload(tag=tag, client_mutation_id=input.client_mutation_id)
