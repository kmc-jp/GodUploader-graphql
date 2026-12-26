from typing import Any, Optional

import strawberry
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry import relay
from strawberry_sqlalchemy_mapper.mapper import StrawberrySQLAlchemyType


async def get_node(
    info: strawberry.Info,
    session: AsyncSession,
    global_id: str,
    only_type: Optional[type] = None,
) -> Optional[Any]:
    """グローバルIDに対応するモデルを返す。IDが不正だったり、対応する行がなければNoneを返す

    relay.node() はIDが不正なときにエラーを返すが、フロントエンドはnullが返ることを
    期待して「見つかりません」と表示しているので、独自に実装している
    """
    try:
        gid = relay.GlobalID.from_id(global_id)
        node_type = gid.resolve_type(info)
        row_id = int(gid.node_id)
    except (relay.GlobalIDValueError, ValueError):
        return None

    if only_type is not None and node_type is not only_type:
        raise Exception(f"Must receive a {only_type.__name__} id.")

    model = StrawberrySQLAlchemyType.from_type(node_type, strict=True).model
    return await session.get(model, row_id)
