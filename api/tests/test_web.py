import json
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import pytest
from goduploader.csrf import origin_from_url
from goduploader.db import session
from goduploader.model import Comment, Like
from goduploader.web import app
from graphene.relay.node import Node
from tests.util import create_account, create_artwork

# .env.test の BASE_URL (http://localhost:3000/test/) のオリジン
APP_ORIGIN = "http://localhost:3000"


def test_graphql_get_not_allowed_no_content_type():
    client = app.test_client()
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
    assert resp.json is None


def test_graphql_get_not_allowed_content_type():
    client = app.test_client()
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
    assert resp.json is None


def test_graphql_can_post():
    client = app.test_client()
    query = """
    {
        viewer {
            id
        }
    }
    """
    resp = client.post(
        f"/api/graphql",
        data=json.dumps({"query": query}),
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
    resp = app.test_client().post(
        "/api/graphql",
        data=json.dumps(
            {
                "query": query,
                "variables": {"artworkId": Node.to_global_id("Artwork", artwork_id)},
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
    assert "errors" not in resp.json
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
    assert resp.json["errors"][0]["message"] == "Cross-origin request rejected"
    assert likes_count == 0


@pytest.mark.parametrize("content_type", ["application/json", "multipart/form-data"])
def test_cross_origin_query_rejected(content_type):
    query = "{ viewer { id } }"
    data = (
        json.dumps({"query": query})
        if content_type == "application/json"
        else {"query": query}
    )
    resp = app.test_client().post(
        "/api/graphql",
        data=data,
        content_type=content_type,
        headers={"Sec-Fetch-Site": "cross-site"},
    )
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
        data=json.dumps({"query": query, "variables": variables}),
        headers={
            "Content-Type": "application/json",
            "Origin": APP_ORIGIN,
            "X-Forwarded-User": kmcid,
        },
    )
    assert resp.status_code == 200
    assert "errors" not in resp.json
    return resp.json["data"]


def test_updated_account_name_is_reflected_in_later_requests():
    """同じプロセス・スレッドで処理される後続のリクエストに、変更前の表示名が残らない"""
    account = create_account(kmcid="foo", name="old name")
    artwork = create_artwork(account=account)
    session.add(Comment(account=account, artwork=artwork, text="comment"))
    session.add(Like(account=account, artwork=artwork))
    session.commit()

    client = app.test_client()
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
    artwork_id = Node.to_global_id("Artwork", artwork.id)
    illust_id = Node.to_global_id("Illust", artwork.illusts[0].id)
    old_filename = artwork.illusts[0].filename

    client = app.test_client()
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
            "0": (BytesIO(image.read_bytes()), "me.png"),
        },
        content_type="multipart/form-data",
        headers={"Origin": APP_ORIGIN, "X-Forwarded-User": "foo"},
    )
    assert "errors" not in resp.json
    new_filename = resp.json["data"]["updateArtwork"]["artwork"]["topIllust"][
        "filename"
    ]
    assert new_filename != old_filename

    assert fetch_filenames() == {
        "top_illust": new_filename,
        "illusts": new_filename,
        "comment": new_filename,
        "like": new_filename,
    }
