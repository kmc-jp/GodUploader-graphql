from datetime import datetime


import pytest
from tests.db import session
from goduploader.model import Account
from goduploader.model.artwork import ArtworkRatingEnum
from strawberry.relay import to_base64
from tests.util import create_account, create_artwork, create_tag


def test_artworks_rating_safe(client):
    safe_artwork = create_artwork(rating=ArtworkRatingEnum.safe)
    create_artwork(rating=ArtworkRatingEnum.r_18)
    create_artwork(rating=ArtworkRatingEnum.r_18g)
    query = """
    {
        safeArtworks: artworks(first: 8, rating: [safe]) {
            edges {
                node {
                    title
                    nsfw
                }
            }
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "safeArtworks": {
                "edges": [{"node": {"title": safe_artwork.title, "nsfw": False}}],
            },
        },
    }, "only fetch safe artworks"


def test_artworks_rating_unsafe(client):
    create_artwork(rating=ArtworkRatingEnum.safe)
    r_18_artwork = create_artwork(rating=ArtworkRatingEnum.r_18)
    r_18g_artwork = create_artwork(rating=ArtworkRatingEnum.r_18g)
    query = """
    {
        unsafeArtworks: artworks(first: 8, rating: [r_18, r_18g], sort: [ID_ASC]) {
            edges {
                node {
                    title
                    nsfw
                }
            }
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "unsafeArtworks": {
                "edges": [
                    {"node": {"title": r_18_artwork.title, "nsfw": True}},
                    {"node": {"title": r_18g_artwork.title, "nsfw": True}},
                ],
            },
        },
    }, "only fetch unsafe artworks"


def test_artworks_rating_all(client):
    safe_artwork = create_artwork(rating=ArtworkRatingEnum.safe)
    r_18_artwork = create_artwork(rating=ArtworkRatingEnum.r_18)
    r_18g_artwork = create_artwork(rating=ArtworkRatingEnum.r_18g)
    query = """
    {
        artworks(first: 8, sort: [ID_ASC]) {
            edges {
                node {
                    title
                    nsfw
                }
            }
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "artworks": {
                "edges": [
                    {"node": {"title": safe_artwork.title, "nsfw": False}},
                    {"node": {"title": r_18_artwork.title, "nsfw": True}},
                    {"node": {"title": r_18g_artwork.title, "nsfw": True}},
                ],
            },
        },
    }, "fetch all artworks"


def test_tagged_artworks(client):
    artworks = [
        create_artwork(),
        create_artwork(tags=["foo"]),
        create_artwork(tags=["bar", "foo"]),
        create_artwork(tags=["bar"]),
    ]
    query = """
    {
        taggedArtworks(tag: "foo", sort: ID_ASC) {
            edges {
                node {
                    title
                }
            }
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "taggedArtworks": {
                "edges": [
                    {"node": {"title": artworks[1].title}},
                    {"node": {"title": artworks[2].title}},
                ],
            },
        },
    }


def test_all_slack_channels(client):
    query = """
    {
        allSlackChannels {
            id
            name
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "allSlackChannels": [
                {
                    "id": "C012AB3CD",
                    "name": "general",
                },
                {"id": "C061EG9T2", "name": "random"},
            ]
        }
    }


def test_nodes(client):
    account = create_account()
    artwork = create_artwork()

    query = """
    query NodesQuery($ids: [ID!]!){
        nodes(ids: $ids) {
            id
        }
    }
    """
    result = client.execute(
        query,
        variables={
            "ids": [
                to_base64("Account", account.id),
                to_base64("Artwork", artwork.id),
            ]
        },
    )
    assert result == {
        "data": {
            "nodes": [
                {"id": to_base64("Account", account.id)},
                {"id": to_base64("Artwork", artwork.id)},
            ]
        }
    }


def test_all_tags(client):
    no_artwork_tag = create_tag()
    tag = create_tag()

    create_artwork(tags=[tag.name])

    query = """
    query AllTagsQuery {
        allTags {
            edges {
                node {
                    id
                }
            }
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "allTags": {
                "edges": [
                    {
                        "node": {
                            "id": to_base64("Tag", tag.id)
                        }
                    }
                ]
            }
        }
    }


def test_tag_by_name(client):
    tag = create_tag()
    query = """
    query TagByNameQuery($name: String!) {
        tagByName(name: $name) {
            id
        }
    }
    """
    result = client.execute(
        query,
        variables={
            "name": tag.name,
        }
    )
    assert result == {
        "data": {
            "tagByName": {
                "id": to_base64("Tag", tag.id)
            }
        }
    }


def test_account_by_kmcid(client):
    account = create_account()
    query = """
    query ($kmcid: String!) {
        accountByKmcid(kmcid: $kmcid) {
            id
        }
    }
    """
    result = client.execute(
        query,
        variables={
            "kmcid": account.kmcid,
        }
    )
    assert result == {
        "data": {
            "accountByKmcid": {
                "id": to_base64("Account", account.id)
            }
        }
    }


def test_active_accounts(client):
    # 何も投稿していないので inactive
    inactive_account = create_account()
    # 1件以上投稿しているので active
    account = create_account()
    create_artwork(account=account)

    query = """
    query ActiveAccountsQuery {
        activeAccounts {
            edges {
                node {
                    id
                }
            }
        }
    }
    """
    result = client.execute(query)
    assert result == {
        "data": {
            "activeAccounts": {
                "edges": [
                    {
                        "node": {
                            "id": to_base64("Account", account.id)
                        }
                    }
                ]
            }
        }
    }


def test_artwork_by_folder_id(client):
    artwork = create_artwork()

    query = """
    query ($folderId: Int!) {
        artworkByFolderId(folderId: $folderId) {
            id
        }
    }
    """
    result = client.execute(
        query,
        variables={
            "folderId": artwork.id,
        }
    )
    assert result == {
        "data": {
            "artworkByFolderId": {
                "id": to_base64("Artwork", artwork.id),
            }
        }
    }


@pytest.mark.parametrize(
    "id",
    [
        to_base64("Artwork", 999),
        to_base64("Artwork", "foo"),
        to_base64("SlackChannel", 1),
        to_base64("NoSuchType", 1),
        "invalid",
        "",
    ],
)
def test_node_not_found(client, id):
    """フロントエンドはnullが返ることを期待して「見つかりません」と表示している"""
    result = client.execute(
        "query ($id: ID!) { node(id: $id) { id } }", variables={"id": id}
    )
    assert result == {"data": {"node": None}}


def test_connection_is_not_truncated(client):
    """件数を指定しなかったときや、大きな件数を指定したときに、全件取得できる"""
    session.add_all(Account(kmcid=f"user{i}", name=f"user{i}") for i in range(150))
    session.commit()

    result = client.execute(
        """
        {
            all: accounts { edges { node { id } } }
            first: accounts(first: 10000000) { edges { node { id } } }
        }
        """
    )
    assert "errors" not in result
    # init_dbで作られるunknown_userを含む
    assert len(result["data"]["all"]["edges"]) == 151
    assert len(result["data"]["first"]["edges"]) == 151


def test_relationship_pagination(client):
    """リレーションのページングが、親ごとに独立して行われる"""
    accounts = [create_account(kmcid=kmcid) for kmcid in ("foo", "bar")]
    for i in range(5):
        for account in accounts:
            create_artwork(account=account, title=f"{account.kmcid}{i}")

    query = """
    query ($cursor: String) {
        activeAccounts {
            edges {
                node {
                    kmcid
                    artworks(last: 2, before: $cursor) {
                        edges { node { title } }
                        pageInfo { hasPreviousPage startCursor }
                    }
                }
            }
        }
    }
    """

    def fetch(cursor):
        result = client.execute(query, variables={"cursor": cursor})
        assert "errors" not in result
        connections = {
            edge["node"]["kmcid"]: edge["node"]["artworks"]
            for edge in result["data"]["activeAccounts"]["edges"]
        }
        titles = {
            kmcid: [edge["node"]["title"] for edge in connection["edges"]]
            for kmcid, connection in connections.items()
        }
        return titles, connections["foo"]["pageInfo"]

    titles, page_info = fetch(None)
    assert titles == {"foo": ["foo3", "foo4"], "bar": ["bar3", "bar4"]}
    assert page_info["hasPreviousPage"]

    titles, page_info = fetch(page_info["startCursor"])
    assert titles == {"foo": ["foo1", "foo2"], "bar": ["bar1", "bar2"]}
    assert page_info["hasPreviousPage"]

    titles, page_info = fetch(page_info["startCursor"])
    assert titles == {"foo": ["foo0"], "bar": ["bar0"]}
    assert not page_info["hasPreviousPage"]


def test_tagged_artworks_pagination(client):
    """作成日時が同じ作品があっても、重複や抜けなくページングできる"""
    created_at = datetime(2021, 1, 1)
    artworks = [create_artwork(tags=["foo"], created_at=created_at) for _ in range(5)]
    query = """
    query ($after: String) {
        taggedArtworks(
            tag: "foo", first: 2, after: $after, sort: [CREATED_AT_DESC, ID_DESC]
        ) {
            edges { node { id } }
            pageInfo { endCursor hasNextPage }
        }
    }
    """

    ids = []
    after = None
    for has_next_page in (True, True, False):
        result = client.execute(query, variables={"after": after})
        assert "errors" not in result
        connection = result["data"]["taggedArtworks"]
        ids += [edge["node"]["id"] for edge in connection["edges"]]
        after = connection["pageInfo"]["endCursor"]
        assert connection["pageInfo"]["hasNextPage"] == has_next_page

    assert ids == [to_base64("Artwork", a.id) for a in reversed(artworks)]
