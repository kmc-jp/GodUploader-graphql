from typing import Any, AsyncIterator

from goduploader.graphql.context import Context
from sqlalchemy import Select


class SelectNodes:
    """SELECT文の結果を、relay.connection のリゾルバから返せるようにする

    ListConnectionは、取得する範囲をスライスで指定してから値を取り出す。スライスを
    LIMITとOFFSETに変換することで、必要な行だけをDBから読み込む。
    """

    def __init__(self, context: Context, statement: Select[Any]):
        self.context = context
        self.statement = statement

    def __getitem__(self, window: slice) -> "SelectNodes":
        start = window.start or 0
        statement = self.statement.offset(start)
        if window.stop is not None:
            statement = statement.limit(max(window.stop - start, 0))
        return SelectNodes(self.context, statement)

    async def __aiter__(self) -> AsyncIterator[Any]:
        # 取り出している間ロックを持ち続けないよう、先に全て読み込む
        async with self.context.db() as session:
            self.context.count_nodes(0)
            rows = (await session.scalars(self.statement)).unique().all()
        self.context.count_nodes(len(rows))
        for row in rows:
            yield row
