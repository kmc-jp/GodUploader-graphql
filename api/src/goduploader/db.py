from goduploader.config import app_config
from sqlalchemy import inspect, make_url
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool


def async_db_url(url: str) -> URL:
    """DB_URLに非同期ドライバの指定がなくても動くように、SQLiteのURLを読み替える"""
    parsed = make_url(url)
    if parsed.drivername in ("sqlite", "sqlite+pysqlite"):
        return parsed.set(drivername="sqlite+aiosqlite")
    return parsed


engine = create_async_engine(
    async_db_url(app_config.db_url),
    # 接続をプールに残すと、別のイベントループやforkした先のプロセスで使い回されうる。
    # また、Passenger (WSGI) ではlifespanイベントが発生せず、終了時にプールを閉じる機会がない。
    # SQLiteは接続のコストが小さいので、プールせずにセッションごとに接続する
    poolclass=NullPool,
)
engine.echo = app_config.db_echo

# commit後に属性を参照したときに、暗黙のDBアクセスが発生しないようにする
# (非同期のセッションでは、awaitを伴わないDBアクセスはエラーになる)
Session = async_sessionmaker(bind=engine, expire_on_commit=False)


async def commit(session: AsyncSession) -> None:
    """commitして、読み込み済みのリレーションを破棄する

    expire_on_commit=False だけだと、1つのリクエストで複数のmutationを実行したときに、
    更新前に読み込んだリレーションの内容を返してしまう
    """
    await session.commit()
    for model in session.identity_map.values():
        session.expire(model, inspect(model).mapper.relationships.keys())
