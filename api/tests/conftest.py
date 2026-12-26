import os
import tempfile
from pathlib import Path

# APIサーバーはリクエストを別のスレッドで処理する。SQLiteのインメモリDBはスレッドごとに
# 別のDBになってしまうので、ファイルに保存する。DBに接続する前に設定しておく必要がある
_db_dir = tempfile.TemporaryDirectory(prefix="goduploader-test-db-")
os.environ["DB_URL"] = f"sqlite:///{_db_dir.name}/test.db"

import pytest
from goduploader.config import app_config
from goduploader.db import engine, session
from goduploader.graphql.schema import schema
from goduploader.graphql.type.mutation import upload_artwork as upload_artwork_module
from goduploader.model import Base
from mocket import Mocketizer
from tests.httpmock import mock_requests
from tests.util import GraphQLClient, create_account

app_config.testing = True


@pytest.fixture(scope="function", autouse=True)
def prepare_temporary_public_dir():
    with tempfile.TemporaryDirectory(prefix="goduploader-test-") as tmpdir:
        public = Path(tmpdir)
        illusts_dir = public / "illusts"
        illusts_dir.mkdir()
        thumbnail_dir = public / "thumbnail"
        thumbnail_dir.mkdir()
        wep_dir = public / "webp"
        wep_dir.mkdir()
        app_config.public_folder = str(public)

        yield


class _SerialExecutor:
    """ThreadPoolExecutor の代わりに逐次実行するテスト用 Executor"""

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, fn, *iterables):
        return list(map(fn, *iterables))


@pytest.fixture(scope="function", autouse=True)
def serialize_thread_pool(monkeypatch):
    # mocket はスレッドセーフではなく、複数スレッドから同時にモックへリクエストすると
    # レスポンスが混線して slack_sdk のリトライが発生し、テストが不安定になるため
    # テスト中は外部サービスへの共有を逐次実行にする
    monkeypatch.setattr(upload_artwork_module, "ThreadPoolExecutor", _SerialExecutor)


@pytest.fixture(scope="function", autouse=True)
def mock_http_request():
    with Mocketizer(strict_mode=True):
        mock_requests()
        yield


@pytest.fixture(scope="function")
def client():
    yield GraphQLClient(schema)


@pytest.fixture(scope="function", autouse=True)
def init_db():
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)

        # prepare unknown_user
        create_account(kmcid="unknown_user", name="unknown_user")

        yield
    finally:
        session.rollback()
        session.remove()
