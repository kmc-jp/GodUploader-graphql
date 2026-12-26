import os
import tempfile
from pathlib import Path

# APIサーバーはリクエストを別のスレッドで処理する。SQLiteのインメモリDBはスレッドごとに
# 別のDBになってしまうので、ファイルに保存する。DBに接続する前に設定しておく必要がある
_db_dir = tempfile.TemporaryDirectory(prefix="goduploader-test-db-")
os.environ["DB_URL"] = f"sqlite:///{_db_dir.name}/test.db"

import pytest
from goduploader.config import app_config
from goduploader.graphql.schema import schema
from goduploader.model import Base
from mocket import Mocketizer
from slack_sdk.web.async_client import AsyncWebClient
from tests.db import engine, session
from tests.httpmock import SlackAPIMock, mock_requests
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


@pytest.fixture(scope="function", autouse=True)
def mock_http_request():
    with Mocketizer(strict_mode=True):
        mock_requests()
        yield


@pytest.fixture(scope="function", autouse=True)
def slack_api(monkeypatch):
    mock = SlackAPIMock()
    monkeypatch.setattr(AsyncWebClient, "api_call", mock.api_call)
    return mock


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
