"""リゾルバが並行して実行されることや、DBアクセスが非同期になったことに関するテスト"""

import pytest
from goduploader.db import engine
from goduploader.model import Comment, Like
from goduploader.model.relation import artwork_tag_relation
from sqlalchemy import event
from strawberry.relay import to_base64
from tests.db import session
from tests.util import create_account, create_artwork, create_tag, mock_context


@pytest.fixture
def statements():
    """アプリケーションが実行したSQLのリスト"""
    executed = []

    def record(conn, cursor, statement, parameters, context, executemany):
        executed.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    yield executed
    event.remove(engine.sync_engine, "before_cursor_execute", record)


def create_artworks(count):
    account = create_account()
    for i in range(count):
        artwork = create_artwork(account=account, tags=["foo", f"tag{i}"])
        session.add(Comment(account=account, artwork=artwork, text="comment"))
        session.add(Like(account=account, artwork=artwork))
    session.commit()


NESTED_QUERY = """
{
    artworks {
        edges {
            node {
                title
                account { name artworks { edges { node { title } } } }
                topIllust { filename artwork { title } }
                illusts { edges { node { filename } } }
                tags { edges { node { name artworks { edges { node { title } } } } } }
                comments { edges { node { account { name } artwork { title } } } }
                likes { edges { node { account { name } artwork { title } } } }
                nextArtwork { title }
                previousArtwork { title }
            }
        }
    }
    accounts { edges { node { name likes { edges { node { id } } } } } }
    allTags { edges { node { name } } }
    viewer { name }
}
"""


def test_sibling_fields_share_session(client):
    """並行して実行されるリゾルバが、1つのDBセッションを同時に使ってエラーにならない"""
    create_artworks(5)

    result = client.execute(NESTED_QUERY, context=mock_context())
    assert "errors" not in result

    nodes = [edge["node"] for edge in result["data"]["artworks"]["edges"]]
    for i, node in enumerate(nodes):
        tags = [edge["node"] for edge in node["tags"]["edges"]]
        assert [tag["name"] for tag in tags] == ["foo", f"tag{i}"]
        assert len(tags[0]["artworks"]["edges"]) == 5
        assert node["topIllust"]["artwork"]["title"] == node["title"]
        assert len(node["account"]["artworks"]["edges"]) == 5


def test_relations_are_loaded_in_batch(client, statements):
    """親の数が増えても、実行されるSQLの数は変わらない"""
    query = """
    {
        artworks {
            edges {
                node {
                    topIllust { filename }
                    tags { edges { node { name } } }
                    likes { edges { node { account { name } } } }
                }
            }
        }
    }
    """

    def count_statements():
        statements.clear()
        assert "errors" not in client.execute(query)
        return len(statements)

    create_artworks(2)
    count = count_statements()
    create_artworks(10)
    assert count_statements() == count


def test_duplicated_relation_is_returned_once(client):
    """中間テーブルに同じ組み合わせの行が複数あっても、タグは1つだけ返る"""
    artwork = create_artwork(tags=["foo"])
    session.execute(
        artwork_tag_relation.insert().values(
            artwork_id=artwork.id, tag_id=artwork.tags[0].id
        )
    )
    session.commit()

    result = client.execute(
        "{ artworks { edges { node { tags { edges { node { name } } } } } } }"
    )
    [edge] = result["data"]["artworks"]["edges"]
    assert edge["node"]["tags"]["edges"] == [{"node": {"name": "foo"}}]


def test_connection_fetches_only_requested_rows(client, statements):
    create_artworks(3)
    statements.clear()

    result = client.execute("{ artworks(first: 1) { edges { node { title } } } }")
    assert len(result["data"]["artworks"]["edges"]) == 1
    assert len(statements) == 1
    assert "LIMIT" in statements[0]


def test_relation_is_reloaded_after_each_mutation(client):
    """1つのリクエストで複数のmutationを実行しても、更新前のリレーションを返さない"""
    account = create_account()
    artwork_id = to_base64("Artwork", create_artwork(tags=["old"]).id)

    result = client.execute(
        """
        mutation ($id: ID!) {
            a: likeArtwork(input: { artworkId: $id }) {
                like { artwork { likes { edges { node { id } } } } }
            }
            b: likeArtwork(input: { artworkId: $id }) {
                like { artwork { likes { edges { node { id } } } } }
            }
        }
        """,
        variables={"id": artwork_id},
        context=mock_context(account.kmcid),
    )
    assert "errors" not in result
    counts = [
        len(result["data"][key]["like"]["artwork"]["likes"]["edges"])
        for key in ("a", "b")
    ]
    assert counts == [1, 2]


def test_mutation_after_rollback(client):
    """rollbackが起きたmutationの後でも、同じリクエストの他のmutationを実行できる"""
    account = create_account()
    tag = create_tag(name="foo")
    create_tag(name="bar")
    artwork = create_artwork()

    result = client.execute(
        """
        mutation ($tagId: ID!, $artworkId: ID!) {
            updateTag(input: { id: $tagId, name: "bar" }) { tag { name } }
            createComment(input: { artworkId: $artworkId, text: "text" }) {
                comment { text account { kmcid } }
            }
        }
        """,
        variables={
            "tagId": to_base64("Tag", tag.id),
            "artworkId": to_base64("Artwork", artwork.id),
        },
        context=mock_context(account.kmcid),
    )
    assert [error["path"] for error in result["errors"]] == [["updateTag"]]
    assert result["data"]["createComment"] == {
        "comment": {"text": "text", "account": {"kmcid": account.kmcid}}
    }
