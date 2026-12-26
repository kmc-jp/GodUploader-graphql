import pytest
from goduploader.db import async_db_url


@pytest.mark.parametrize(
    "url, expected",
    [
        ("sqlite:///db/god.db", "sqlite+aiosqlite:///db/god.db"),
        ("sqlite:////var/god.db", "sqlite+aiosqlite:////var/god.db"),
        ("sqlite+pysqlite:///db/god.db", "sqlite+aiosqlite:///db/god.db"),
        ("sqlite+aiosqlite:///db/god.db", "sqlite+aiosqlite:///db/god.db"),
    ],
)
def test_async_db_url(url, expected):
    assert str(async_db_url(url)) == expected
