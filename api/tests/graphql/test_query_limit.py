import logging

import pytest
from goduploader.graphql import context, limit
from graphql import get_introspection_query
from strawberry.relay import to_base64
from tests.util import create_account, create_artwork, mock_context


@pytest.fixture
def max_result_nodes(monkeypatch):
    def set_limit(value):
        monkeypatch.setattr(context, "MAX_RESULT_NODES", value)

    return set_limit


def assert_too_large(result):
    # エラーは1件にまとめられる
    assert result["data"] is None
    assert len(result["errors"]) == 1
    assert "取得する件数が多すぎます" in result["errors"][0]["message"]


def nested_query(depth):
    """深さが depth のクエリを作る"""
    return "{ viewer " + "{ artworks { edges { node { account " * ((depth - 1) // 4) + (
        "{ id }" + " } } } }" * ((depth - 1) // 4) + " }"
    )


def test_depth(client):
    assert "errors" not in client.execute(nested_query(9), context=mock_context())

    result = client.execute(nested_query(13), context=mock_context())
    assert "exceeds maximum operation depth of 10" in result["errors"][0]["message"]


def test_depth_in_fragments(client):
    result = client.execute(
        """
        { viewer { ...A } }
        fragment A on Account { artworks { edges { node { account { ...B } } } } }
        fragment B on Account { artworks { edges { node { account { ...C } } } } }
        fragment C on Account { artworks { edges { node { account { id } } } } }
        """,
        context=mock_context(),
    )
    assert "exceeds maximum operation depth of 10" in result["errors"][0]["message"]


def test_aliases(client):
    def query(count):
        return "{" + " ".join(f"a{i}: viewer {{ id }}" for i in range(count)) + "}"

    assert "errors" not in client.execute(query(limit.MAX_ALIASES))
    result = client.execute(query(limit.MAX_ALIASES + 1))
    assert result["errors"][0]["message"] == "21 aliases found. Allowed: 20"


def test_tokens(client):
    result = client.execute("{ viewer {" + " id" * limit.MAX_TOKENS + "} }")
    assert "more than 1000 tokens" in result["errors"][0]["message"]


def test_introspection_is_allowed(client):
    """フロントエンドの codegen が、スキーマを取得するために使う"""
    assert "errors" not in client.execute(get_introspection_query())


def test_result_nodes_of_root_connection(client, max_result_nodes):
    for _ in range(3):
        create_artwork()
    query = "query ($first: Int) { artworks(first: $first) { edges { node { id } } } }"

    max_result_nodes(3)
    assert "errors" not in client.execute(query)

    max_result_nodes(2)
    assert_too_large(client.execute(query))
    # Relayのページングでは、次のページの有無を調べるために1件多く取得する
    assert "errors" not in client.execute(query, variables={"first": 1})


def test_result_nodes_of_nested_connections(client, max_result_nodes, caplog):
    """入れ子にした一覧の件数は、同じ作品が何度現れても全て数える"""
    account = create_account()
    for _ in range(3):
        create_artwork(account=account)
    query = """
        { artworks { edges { node { account {
            artworks { edges { node { id } } }
        } } } } }
    """

    # 3件の作品 + それぞれの投稿者の作品3件ずつ
    max_result_nodes(12)
    assert "errors" not in client.execute(query)

    max_result_nodes(3)
    with caplog.at_level(logging.ERROR):
        assert_too_large(client.execute(query))
    assert len(caplog.records) == 1


@pytest.mark.parametrize("field", ["nextArtwork", "previousArtwork"])
def test_result_nodes_of_adjacent_artworks(client, max_result_nodes, field):
    account = create_account()
    for _ in range(3):
        create_artwork(account=account)
    query = "{ artworks { edges { node { %s { id } } } } }" % field

    max_result_nodes(3 + 3 * limit.SINGLE_QUERY_COST)
    assert "errors" not in client.execute(query)
    max_result_nodes(3 + 3 * limit.SINGLE_QUERY_COST - 1)
    assert_too_large(client.execute(query))


def test_result_nodes_of_nodes(client, max_result_nodes):
    ids = [to_base64("Artwork", create_artwork().id) for _ in range(3)]
    query = "query ($ids: [ID!]!) { nodes(ids: $ids) { id } }"

    max_result_nodes(3 * limit.SINGLE_QUERY_COST)
    assert "errors" not in client.execute(query, variables={"ids": ids})
    max_result_nodes(3 * limit.SINGLE_QUERY_COST - 1)
    assert_too_large(client.execute(query, variables={"ids": ids}))
