import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Optional

from goduploader.graphql.limit import MAX_RESULT_NODES, QueryTooLargeError
from goduploader.model import Account
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.dataloader import DataLoader


@dataclass
class Context:
    """リクエストごとに1つ作られ、リゾルバから info.context で参照できる値"""

    # リゾルバからは直接使わず、db() を通して使うこと
    _session: AsyncSession

    user: Optional[Account] = None

    # DataLoaderは読み込んだ結果をキャッシュし続けるので、モジュール変数などに置いて
    # 複数のリクエストで使い回すと、更新前の古いデータを返してしまう
    dataloaders: dict[Any, DataLoader] = field(default_factory=dict)

    # このリクエストでこれまでに返した、一覧の要素数の合計
    result_nodes: int = 0

    _db_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def count_nodes(self, count: int) -> None:
        """返す要素数を数え、1リクエストの合計が上限を超えていれば例外を投げる

        一覧を返すリゾルバや、入れ子にすると結果が際限なく増えるリゾルバで呼び出すこと
        """
        self.result_nodes += count
        if self.result_nodes > MAX_RESULT_NODES:
            raise QueryTooLargeError()

    @asynccontextmanager
    async def db(self) -> AsyncIterator[AsyncSession]:
        """DBのセッションを、他のリゾルバと同時に使わないように排他制御して返す

        非同期のリゾルバは並行して実行されるが、AsyncSessionは並行して使えない。
        ロックは再入できないので、db() の中で他のリゾルバやDataLoaderを待たないこと
        """
        async with self._db_lock:
            yield self._session

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """DBを更新するためのセッションを返す。途中で例外が起きたら変更を取り消す

        1つのリクエストで複数のmutationを実行すると同じセッションが使われるので、
        取り消さないと、失敗したmutationの変更が次のmutationで保存されてしまう
        """
        async with self.db() as session:
            try:
                yield session
            except BaseException:
                await session.rollback()
                # 読み込み済みのモデルの属性は破棄されるので、後続のリゾルバから参照できるようにする
                self.dataloaders.clear()
                if self.user is not None:
                    await session.refresh(self.user)
                raise
