import json
from urllib.parse import quote

import pytest
from goduploader.csrf import origin_from_url
from goduploader.db import session
from goduploader.model import Like
from goduploader.web import app
from graphene.relay.node import Node
from tests.util import create_artwork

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
