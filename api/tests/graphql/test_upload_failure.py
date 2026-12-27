"""アップロードなどの途中で失敗したときに、画像やDBの変更が残らないことのテスト"""

from pathlib import Path

import pytest
from goduploader.config import app_config
from goduploader.image import store
from goduploader.model import Account, Artwork, Illust
from starlette.datastructures import UploadFile
from strawberry.relay import to_base64
from tests.db import session
from tests.util import create_account, create_artwork, create_tag, mock_context

DATA_DIR = Path(__file__).parent.parent / "data"


def png():
    return UploadFile(file=open(DATA_DIR / "me.png", "rb"), filename="me.png")


def text():
    return UploadFile(file=open(DATA_DIR / "hello.txt", "rb"), filename="hello.txt")


def stored_files():
    return [p for p in Path(app_config.public_folder).rglob("*") if p.is_file()]


@pytest.fixture
def fail_on_second_image(monkeypatch):
    generate_webp = store.generate_webp
    calls = []

    def generate(illust_path, webp_path):
        calls.append(illust_path)
        generate_webp(illust_path, webp_path)
        if len(calls) == 2:
            raise Exception("conversion failed")

    monkeypatch.setattr(store, "generate_webp", generate)


UPLOAD = """
    mutation ($files: [Upload!]!, $tags: [String!]! = []) {
        uploadArtwork(input: {
            files: $files, title: "title", caption: "", tags: $tags, rating: safe
        }) { artwork { id } }
        updateAccount(input: { name: "new name" }) { account { name } }
    }
"""


def assert_nothing_uploaded(result, account_id, message):
    assert [e["path"] for e in result["errors"]] == [["uploadArtwork"]]
    assert message in result["errors"][0]["message"]
    # 失敗した投稿は、同じリクエストの次のmutationでも保存されない
    assert result["data"]["updateAccount"]["account"]["name"] == "new name"
    account = session.get(Account, account_id)
    assert account.name == "new name"
    assert account.artworks_count == 0
    assert session.query(Artwork).count() == 0
    assert session.query(Illust).count() == 0
    assert stored_files() == []


def test_upload_fails_while_converting(client, fail_on_second_image):
    account = create_account()
    result = client.execute(
        UPLOAD,
        variables={"files": [png(), png(), png()], "tags": ["tag"]},
        context=mock_context(kmcid=account.kmcid),
    )
    assert_nothing_uploaded(result, account.id, "conversion failed")


def test_upload_fails_on_commit(client):
    account = create_account()
    # 正規化すると同じになる新しいタグを2つ付けると、UNIQUE制約に違反する
    result = client.execute(
        UPLOAD,
        variables={"files": [png()], "tags": ["new", "NEW"]},
        context=mock_context(kmcid=account.kmcid),
    )
    assert_nothing_uploaded(result, account.id, "UNIQUE constraint failed")


def test_upload_with_invalid_second_file(client):
    account = create_account()
    result = client.execute(
        UPLOAD,
        variables={"files": [png(), text()]},
        context=mock_context(kmcid=account.kmcid),
    )
    assert_nothing_uploaded(result, account.id, "GIF, PNG, JPEG形式の画像のみ")


def test_upload_too_many_files(client):
    account = create_account()
    result = client.execute(
        UPLOAD,
        variables={"files": [png() for _ in range(101)]},
        context=mock_context(kmcid=account.kmcid),
    )
    assert_nothing_uploaded(result, account.id, "画像は100枚までです")


UPDATE = """
    mutation ($id: ID!, $replacements: [IllustReplacementInput!]!) {
        updateArtwork(input: {
            id: $id, title: "new title", caption: "new", tags: [],
            illustReplacements: $replacements
        }) { artwork { id } }
        likeArtwork(input: { artworkId: $id }) {
            like { artwork { title account { name } } }
        }
    }
"""


def test_update_fails_while_converting(client, fail_on_second_image):
    artwork = create_artwork(title="old title")
    session.add(Illust(artwork_id=artwork.id, filename="second.png"))
    session.commit()
    old_filenames = [illust.filename for illust in artwork.illusts]
    assert len(old_filenames) == 2

    result = client.execute(
        UPDATE,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "replacements": [
                {"illustId": to_base64("Illust", illust.id), "file": png()}
                for illust in artwork.illusts
            ],
        },
        context=mock_context(kmcid=artwork.account.kmcid),
    )
    assert [e["path"] for e in result["errors"]] == [["updateArtwork"]]
    assert result["data"]["likeArtwork"]["like"]["artwork"] == {
        "title": "old title",
        "account": {"name": artwork.account.name},
    }

    updated = session.get(Artwork, artwork.id)
    assert updated.title == "old title"
    assert [illust.filename for illust in updated.illusts] == old_filenames
    assert stored_files() == []


def test_update_same_illust_twice(client):
    artwork = create_artwork(title="old title")
    replacement = to_base64("Illust", artwork.illusts[0].id)
    result = client.execute(
        UPDATE,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "replacements": [{"illustId": replacement, "file": png()} for _ in "ab"],
        },
        context=mock_context(kmcid=artwork.account.kmcid),
    )
    assert "同じ画像を複数回" in result["errors"][0]["message"]
    assert stored_files() == []


def test_loaded_models_are_available_after_failed_mutation(client):
    """失敗したmutationの前に読み込んだモデルを、その後のmutationからも参照できる"""
    artwork = create_artwork()
    create_tag(name="existing")
    tag = create_tag(name="tag")
    result = client.execute(
        """
        mutation ($artworkId: ID!, $tagId: ID!) {
            a: likeArtwork(input: { artworkId: $artworkId }) { ...Like }
            b: updateTag(input: { id: $tagId, name: "existing" }) { tag { id } }
            c: likeArtwork(input: { artworkId: $artworkId }) { ...Like }
        }
        fragment Like on LikeArtworkPayload {
            like { account { name } artwork { title account { name } } }
        }
        """,
        variables={
            "artworkId": to_base64("Artwork", artwork.id),
            "tagId": to_base64("Tag", tag.id),
        },
        context=mock_context(kmcid=create_account().kmcid),
    )
    assert [e["path"] for e in result["errors"]] == [["b"]]
    assert result["data"]["c"] == result["data"]["a"]
    assert result["data"]["a"]["like"]["artwork"]["title"] == artwork.title
