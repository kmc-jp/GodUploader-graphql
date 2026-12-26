from io import BytesIO
from pathlib import Path

from goduploader.config import app_config
from tests.db import session
from goduploader.model import Artwork, Illust, Tag
from strawberry.relay import to_base64
from goduploader.model.artwork import ArtworkRatingEnum
from tests.util import create_account, create_artwork, mock_context
from starlette.datastructures import UploadFile

UPDATE_ARTWORK_QUERY = """
mutation UpdateArtworkTestMutation (
    $id: ID!,
    $title: String!,
    $caption: String!,
    $tags: [String!]!,
    $rating: ArtworkRatingEnum,
) {
    updateArtwork(input: {
        id: $id,
        title: $title,
        caption: $caption,
        tags: $tags,
        rating: $rating,
    }) {
        artwork {
            id
        }
    }
}
"""


def test_update_artwork_can_owner_only(client):
    account_1 = create_account()
    account_2 = create_account()

    artwork = create_artwork(account=account_1)

    result = client.execute(
        UPDATE_ARTWORK_QUERY,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "title": "new title",
            "caption": "new caption",
            "tags": ["tag"],
        },
        context=mock_context(kmcid=account_2.kmcid),
    )
    assert result["errors"][0]["message"] == "You cannot update this artwork"

    after_artwork = session.query(Artwork).filter_by(id=artwork.id).first()
    assert after_artwork.title == artwork.title
    assert after_artwork.caption == artwork.caption


def test_update_artwork_rating(client):
    account = create_account()

    artwork = create_artwork(account=account)

    client.execute(
        UPDATE_ARTWORK_QUERY,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "title": "new title",
            "caption": "new caption",
            "tags": [],
            "rating": "r_18",
        },
        context=mock_context(kmcid=account.kmcid),
    )

    after_artwork = session.query(Artwork).filter_by(id=artwork.id).first()
    assert after_artwork.rating == ArtworkRatingEnum.r_18


def test_update_artwork_tag(client):
    account = create_account()

    artwork = create_artwork(account=account, tags=["tag_1"])

    tag_1 = session.query(Tag).filter_by(name="tag_1").first()
    assert tag_1.artworks_count == 1

    client.execute(
        UPDATE_ARTWORK_QUERY,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "title": "new title",
            "caption": "new caption",
            "tags": ["tag_2"],
        },
        context=mock_context(kmcid=account.kmcid),
    )

    tag_1 = session.query(Tag).filter_by(name="tag_1").first()
    assert tag_1.artworks_count == 0

    tag_2 = session.query(Tag).filter_by(name="tag_2").first()
    assert tag_2.artworks_count == 1


def test_update_artwork_replace_multiple_tags(client):
    account = create_account()
    artwork = create_artwork(account=account, tags=["tag_1", "tag_2", "tag_3"])

    client.execute(
        UPDATE_ARTWORK_QUERY,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "title": "new title",
            "caption": "new caption",
            "tags": ["tag_2", "tag_4"],
        },
        context=mock_context(kmcid=account.kmcid),
    )

    assert sorted(tag.name for tag in artwork.tags) == ["tag_2", "tag_4"]
    counts = {tag.name: tag.artworks_count for tag in session.query(Tag)}
    assert counts == {"tag_1": 0, "tag_2": 1, "tag_3": 0, "tag_4": 1}


REPLACE_ILLUST_QUERY = """
mutation ReplaceIllustTestMutation (
    $id: ID!,
    $illustReplacements: [IllustReplacementInput!],
) {
    updateArtwork(input: {
        id: $id,
        title: "new title",
        caption: "new caption",
        tags: [],
        illustReplacements: $illustReplacements,
    }) {
        artwork {
            illusts {
                edges {
                    node {
                        id
                        filename
                    }
                }
            }
        }
    }
}
"""

DATA_DIR = Path(__file__).parent.parent / "data"


def create_artwork_with_illusts(account, filenames):
    return create_artwork(
        account=account, illusts=[Illust(filename=f) for f in filenames]
    )


def replace_illusts(client, account, artwork, replacements):
    return client.execute(
        REPLACE_ILLUST_QUERY,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "illustReplacements": [
                {
                    "illustId": to_base64("Illust", illust.id),
                    "file": UploadFile(
                        file=BytesIO((DATA_DIR / source_file).read_bytes()),
                        filename=source_file,
                    ),
                }
                for illust, source_file in replacements
            ],
        },
        context=mock_context(kmcid=account.kmcid),
    )


def test_update_artwork_replace_illust(client):
    account = create_account()
    artwork = create_artwork_with_illusts(account, ["1.png", "2.png", "3.png"])
    illust_ids = [illust.id for illust in artwork.illusts]

    result = replace_illusts(client, account, artwork, [(artwork.illusts[1], "me.jpg")])
    assert "errors" not in result

    nodes = [
        edge["node"]
        for edge in result["data"]["updateArtwork"]["artwork"]["illusts"]["edges"]
    ]
    assert [node["id"] for node in nodes] == [
        to_base64("Illust", id) for id in illust_ids
    ], "画像のIDと順番は変わらない"
    assert nodes[0]["filename"] == "1.png"
    assert nodes[2]["filename"] == "3.png"

    session.expire_all()
    replaced = session.query(Illust).filter_by(id=illust_ids[1]).first()
    assert replaced.filename == nodes[1]["filename"]
    assert replaced.filename != "2.png"
    assert (
        Path(replaced.image_path("full")).read_bytes()
        == (DATA_DIR / "me.jpg").read_bytes()
    )
    assert Path(replaced.image_path("thumbnail")).exists()
    assert Path(replaced.image_path("webp")).exists()


def assert_not_updated(artwork_id, title, filenames):
    session.rollback()
    session.expire_all()
    artwork = session.query(Artwork).filter_by(id=artwork_id).first()
    assert artwork.title == title
    assert [illust.filename for illust in artwork.illusts] == filenames
    assert list((Path(app_config.public_folder) / "illusts").iterdir()) == []


def test_update_artwork_replace_illust_invalid_filetype(client):
    account = create_account()
    artwork = create_artwork_with_illusts(account, ["1.png", "2.png"])
    title = artwork.title

    result = replace_illusts(
        client,
        account,
        artwork,
        [(artwork.illusts[0], "me.png"), (artwork.illusts[1], "hello.txt")],
    )
    assert "GIF, PNG, JPEG形式の画像のみ" in result["errors"][0]["message"]
    assert_not_updated(artwork.id, title, ["1.png", "2.png"])


def test_update_artwork_cannot_replace_illust_of_other_artwork(client):
    account = create_account()
    artwork = create_artwork_with_illusts(account, ["1.png"])
    title = artwork.title
    other_artwork = create_artwork_with_illusts(create_account(), ["other.png"])

    result = replace_illusts(
        client, account, artwork, [(other_artwork.illusts[0], "me.png")]
    )
    assert result["errors"][0]["message"] == "Illust not found"
    assert_not_updated(artwork.id, title, ["1.png"])
    assert other_artwork.illusts[0].filename == "other.png"


def test_update_artwork_replace_illust_can_owner_only(client):
    artwork = create_artwork_with_illusts(create_account(), ["1.png"])
    title = artwork.title

    result = replace_illusts(
        client, create_account(), artwork, [(artwork.illusts[0], "me.png")]
    )
    assert result["errors"][0]["message"] == "You cannot update this artwork"
    assert_not_updated(artwork.id, title, ["1.png"])
