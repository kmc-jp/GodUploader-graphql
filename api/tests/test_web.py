import asyncio
import json
import threading
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from goduploader.csrf import origin_from_url
from tests.db import session
from goduploader.model import Account, Comment, Like
from goduploader.web import app
from starlette.websockets import WebSocketDisconnect
from strawberry.relay import to_base64
from tests.util import create_account, create_artwork

# .env.test の BASE_URL (http://localhost:3000/test/) のオリジン
APP_ORIGIN = "http://localhost:3000"


def test_graphql_get_not_allowed_no_content_type():
    client = TestClient(app)
    query = quote(
        """
    {
        viewer {
            id
        }
    }
    """
    )
    resp = client.get(f"/api/graphql?query={query}")
    assert resp.status_code == 405, "Can't query with GET request"


def test_graphql_get_not_allowed_content_type():
    client = TestClient(app)
    query = quote(
        """
    {
        viewer {
            id
        }
    }
    """
    )
    resp = client.get(
        f"/api/graphql?query={query}", headers={"Content-Type": "application/json"}
    )
    assert (
        resp.status_code == 405
    ), "Can't query with GET request (even if Content-Type header is present)"


def test_graphql_can_post():
    client = TestClient(app)
    query = """
    {
        viewer {
            id
        }
    }
    """
    resp = client.post(
        f"/api/graphql",
        content=json.dumps({"query": query}),
        headers={"Content-Type": "application/json", "Origin": APP_ORIGIN},
    )
    assert resp.status_code == 200


def _post_like_artwork(headers):
    artwork_id = create_artwork().id
    query = """
    mutation LikeArtworkMutation($artworkId: ID!) {
        likeArtwork(input: { artworkId: $artworkId }) {
            like {
                id
            }
        }
    }
    """
    resp = TestClient(app).post(
        "/api/graphql",
        content=json.dumps(
            {
                "query": query,
                "variables": {"artworkId": to_base64("Artwork", artwork_id)},
            }
        ),
        headers={"Content-Type": "application/json", **headers},
    )
    return resp, session.query(Like).filter_by(artwork_id=artwork_id).count()


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin"},
        {"Sec-Fetch-Site": "same-origin", "Origin": APP_ORIGIN},
        {"Origin": APP_ORIGIN},
    ],
)
def test_same_origin_request_accepted(headers):
    resp, likes_count = _post_like_artwork(headers)
    assert resp.status_code == 200
    assert "errors" not in resp.json()
    assert likes_count == 1


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Referer": "http://localhost:3000/test/"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Sec-Fetch-Site": "none"},
        # Sec-Fetch-Siteがあるときは、Originが一致していても許可しない
        {"Sec-Fetch-Site": "cross-site", "Origin": APP_ORIGIN},
        {"Origin": "null"},
        {"Origin": "http://example.com"},
        {"Origin": "https://localhost:3000"},
        {"Origin": "http://localhost"},
        {"Origin": "http://localhost:30000"},
        {"Origin": "http://localhost:3000.evil.example"},
    ],
)
def test_cross_origin_request_rejected(headers):
    resp, likes_count = _post_like_artwork(headers)
    assert resp.status_code == 403
    assert resp.json()["errors"][0]["message"] == "Cross-origin request rejected"
    assert likes_count == 0


@pytest.mark.parametrize("content_type", ["application/json", "multipart/form-data"])
def test_cross_origin_query_rejected(content_type):
    query = "{ viewer { id } }"
    body = (
        {"json": {"query": query}}
        if content_type == "application/json"
        # filesを渡すと multipart/form-data で送信される
        else {"files": {"operations": (None, json.dumps({"query": query}))}}
    )
    resp = TestClient(app).post(
        "/api/graphql", headers={"Sec-Fetch-Site": "cross-site"}, **body
    )
    assert resp.request.headers["Content-Type"].startswith(content_type)
    assert resp.status_code == 403


@pytest.mark.parametrize(
    "url, origin",
    [
        ("https://god.example.org", "https://god.example.org"),
        ("https://god.example.org/", "https://god.example.org"),
        ("https://God.Example.org:443/path/", "https://god.example.org"),
        ("http://localhost:3000/test/", "http://localhost:3000"),
        ("http://[::1]:3000/", "http://[::1]:3000"),
    ],
)
def test_origin_from_url(url, origin):
    assert origin_from_url(url) == origin


@pytest.mark.parametrize("url", ["", "/", "god.example.org", "//god.example.org/"])
def test_origin_from_url_invalid(url):
    with pytest.raises(ValueError):
        origin_from_url(url)


def _post_graphql(client, kmcid, query, variables):
    resp = client.post(
        "/api/graphql",
        content=json.dumps({"query": query, "variables": variables}),
        headers={
            "Content-Type": "application/json",
            "Origin": APP_ORIGIN,
            "X-Forwarded-User": kmcid,
        },
    )
    assert resp.status_code == 200
    assert "errors" not in resp.json()
    return resp.json()["data"]


def test_updated_account_name_is_reflected_in_later_requests():
    """同じプロセス・スレッドで処理される後続のリクエストに、変更前の表示名が残らない"""
    account = create_account(kmcid="foo", name="old name")
    artwork = create_artwork(account=account)
    session.add(Comment(account=account, artwork=artwork, text="comment"))
    session.add(Like(account=account, artwork=artwork))
    session.commit()

    client = TestClient(app)
    query = """
    query ($kmcid: String!) {
        accountByKmcid(kmcid: $kmcid) {
            name
            artworks {
                edges {
                    node {
                        account { name }
                        comments { edges { node { account { name } } } }
                        likes { edges { node { account { name } } } }
                    }
                }
            }
        }
    }
    """

    def fetch_names():
        data = _post_graphql(client, "foo", query, {"kmcid": "foo"})["accountByKmcid"]
        artwork = data["artworks"]["edges"][0]["node"]
        return {
            "account": data["name"],
            "artwork": artwork["account"]["name"],
            "comment": artwork["comments"]["edges"][0]["node"]["account"]["name"],
            "like": artwork["likes"]["edges"][0]["node"]["account"]["name"],
        }

    assert set(fetch_names().values()) == {"old name"}

    _post_graphql(
        client,
        "foo",
        """
        mutation ($name: String!) {
            updateAccount(input: { name: $name }) { account { name } }
        }
        """,
        {"name": "new name"},
    )

    assert fetch_names() == {
        "account": "new name",
        "artwork": "new name",
        "comment": "new name",
        "like": "new name",
    }


def test_replaced_illust_is_reflected_in_later_requests():
    """同じプロセス・スレッドで処理される後続のリクエストに、差し替え前の画像が残らない"""
    account = create_account(kmcid="foo")
    artwork = create_artwork(account=account)
    session.add(Comment(account=account, artwork=artwork, text="comment"))
    session.add(Like(account=account, artwork=artwork))
    session.commit()
    artwork_id = to_base64("Artwork", artwork.id)
    illust_id = to_base64("Illust", artwork.illusts[0].id)
    old_filename = artwork.illusts[0].filename

    client = TestClient(app)
    query = """
    query ($id: ID!) {
        node(id: $id) {
            ... on Artwork {
                topIllust { filename }
                illusts { edges { node { filename } } }
                comments { edges { node { artwork { topIllust { filename } } } } }
                likes { edges { node { artwork { topIllust { filename } } } } }
            }
        }
    }
    """

    def fetch_filenames():
        node = _post_graphql(client, "foo", query, {"id": artwork_id})["node"]
        comment = node["comments"]["edges"][0]["node"]
        like = node["likes"]["edges"][0]["node"]
        return {
            "top_illust": node["topIllust"]["filename"],
            "illusts": node["illusts"]["edges"][0]["node"]["filename"],
            "comment": comment["artwork"]["topIllust"]["filename"],
            "like": like["artwork"]["topIllust"]["filename"],
        }

    assert set(fetch_filenames().values()) == {old_filename}

    operations = {
        "query": """
        mutation ($input: UpdateArtworkInput!) {
            updateArtwork(input: $input) {
                artwork { topIllust { filename } }
            }
        }
        """,
        "variables": {
            "input": {
                "id": artwork_id,
                "title": "title",
                "caption": "caption",
                "tags": [],
                "illustReplacements": [{"illustId": illust_id, "file": None}],
            }
        },
    }
    image = Path(__file__).parent / "data" / "me.png"
    resp = client.post(
        "/api/graphql",
        data={
            "operations": json.dumps(operations),
            "map": json.dumps({"0": ["variables.input.illustReplacements.0.file"]}),
        },
        files={"0": ("me.png", image.read_bytes())},
        headers={"Origin": APP_ORIGIN, "X-Forwarded-User": "foo"},
    )
    assert "errors" not in resp.json()
    new_filename = resp.json()["data"]["updateArtwork"]["artwork"]["topIllust"][
        "filename"
    ]
    assert new_filename != old_filename

    assert fetch_filenames() == {
        "top_illust": new_filename,
        "illusts": new_filename,
        "comment": new_filename,
        "like": new_filename,
    }


def test_ping():
    resp = TestClient(app).get("/api/ping")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
    assert resp.headers["X-Revision"].isdigit()


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_not_exposed(path):
    assert TestClient(app).get(path).status_code == 404


@pytest.mark.parametrize(
    "headers", [{"Origin": APP_ORIGIN}, {"Sec-Fetch-Site": "cross-site"}]
)
def test_graphql_over_websocket_is_rejected(headers):
    with pytest.raises((WebSocketDisconnect, RuntimeError)):
        with TestClient(app).websocket_connect(
            "/api/graphql", subprotocols=["graphql-transport-ws"], headers=headers
        ) as ws:
            ws.receive_json()


def test_user_is_created_from_forwarded_user_header():
    data = _post_graphql(TestClient(app), "new_user", "{ viewer { kmcid } }", {})
    assert data == {"viewer": {"kmcid": "new_user"}}
    assert session.query(Account).filter_by(kmcid="new_user").count() == 1


def test_requests_are_processed_concurrently_with_separate_sessions(monkeypatch):
    """時間のかかるリクエストの処理中も他のリクエストを処理でき、DBのセッションは共有されない"""
    # 両方のリクエストが同時に処理中にならなければ、タイムアウトして例外が発生する
    barrier = asyncio.Barrier(2)
    sessions = {}
    find_or_create_by_kmcid = Account.find_or_create_by_kmcid

    async def wait_for_other_request(session, kmcid):
        account = await find_or_create_by_kmcid(session, kmcid)
        sessions[kmcid] = session
        await asyncio.wait_for(barrier.wait(), timeout=10)
        return account

    for kmcid in ("foo", "bar"):
        create_account(kmcid=kmcid)
    monkeypatch.setattr(Account, "find_or_create_by_kmcid", wait_for_other_request)

    results = {}

    # 1つのイベントループで2つのリクエストを処理するよう、同じTestClientのポータルを使う
    with TestClient(app) as client:

        def request(kmcid):
            results[kmcid] = _post_graphql(client, kmcid, "{ viewer { kmcid } }", {})

        threads = [threading.Thread(target=request, args=(k,)) for k in ("foo", "bar")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    assert results == {k: {"viewer": {"kmcid": k}} for k in ("foo", "bar")}
    assert sessions["foo"] is not sessions["bar"]


@pytest.mark.parametrize("has_content_length", [True, False])
def test_too_large_request_rejected(has_content_length):
    """本文の大きさが事前に分からない場合も、上限を超えた時点で拒否する"""

    def post(total_size):
        head = (
            b"--boundary\r\nContent-Disposition: form-data; "
            b'name="0"; filename="a.png"\r\n\r\n'
        )
        tail = b"\r\n--boundary--\r\n"
        content = head + b"a" * (total_size - len(head) - len(tail)) + tail
        chunks = (content[i : i + 2**20] for i in range(0, total_size, 2**20))
        resp = TestClient(app).post(
            "/api/graphql",
            # イテレータを渡すと、Content-Lengthなしで送信される
            content=content if has_content_length else chunks,
            headers={
                "Content-Type": "multipart/form-data; boundary=boundary",
                "Origin": APP_ORIGIN,
            },
        )
        assert ("Content-Length" in resp.request.headers) == has_content_length
        return resp.status_code

    # 上限ちょうどなら本文は読み込まれ、クエリがないので400になる
    assert post(40 * 1024 * 1024) == 400
    assert post(40 * 1024 * 1024 + 1) == 413
