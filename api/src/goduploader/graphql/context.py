import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Optional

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

    _db_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @asynccontextmanager
    async def db(self) -> AsyncIterator[AsyncSession]:
        """DBのセッションを、他のリゾルバと同時に使わないように排他制御して返す

        非同期のリゾルバは並行して実行されるが、AsyncSessionは並行して使えない。
        ロックは再入できないので、db() の中で他のリゾルバやDataLoaderを待たないこと
        """
        async with self._db_lock:
            yield self._session
