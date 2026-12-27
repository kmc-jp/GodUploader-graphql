from pathlib import Path

import pytest
from goduploader.config import app_config
from goduploader.model import Account, Artwork, Comment, Tag
from starlette.datastructures import UploadFile
from strawberry.relay import to_base64
from tests.db import session
from tests.graphql.test_create_comment import CREATE_COMMENT_QUERY
from tests.graphql.test_update_artwork import UPDATE_ARTWORK_QUERY
from tests.graphql.test_update_tag import UPDATE_TAG_QUERY
from tests.graphql.test_upload_artwork import UPLOAD_ARTWORK_QUERY
from tests.util import create_account, create_artwork, create_tag, mock_context

UPDATE_ACCOUNT_QUERY = """
mutation UpdateAccountNameTestMutation($name: String!) {
    updateAccount(input: {name: $name}) { account { name } }
}
"""

INVALID_ARTWORKS = [
    ({"title": "あ" * 256}, "タイトルは255文字以内で入力してください"),
    ({"caption": "あ" * 10001}, "キャプションは10000文字以内で入力してください"),
    ({"tags": ["あ" * 256]}, "タグ名は255文字以内で入力してください"),
    ({"tags": [f"tag{i}" for i in range(101)]}, "タグは100個まで付けられます"),
]
LONGEST_ARTWORK = {
    "title": "あ" * 255,
    "caption": "あ" * 10000,
    "tags": ["あ" * 255] + [f"tag{i}" for i in range(99)],
}


def upload(client, account, **variables):
    me_png = Path(__file__).parent.parent / "data" / "me.png"
    return client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [UploadFile(file=open(me_png, "rb"), filename="me.png")],
            "title": "title",
            "caption": "caption",
            "tags": [],
            "rating": "safe",
            **variables,
        },
        context=mock_context(kmcid=account.kmcid),
    )


def update(client, artwork, **variables):
    return client.execute(
        UPDATE_ARTWORK_QUERY,
        variables={
            "id": to_base64("Artwork", artwork.id),
            "title": "new title",
            "caption": "new caption",
            "tags": [],
            **variables,
        },
        context=mock_context(kmcid=artwork.account.kmcid),
    )


@pytest.mark.parametrize("variables, message", INVALID_ARTWORKS)
def test_upload_artwork_too_long(client, variables, message):
    result = upload(client, create_account(), **variables)

    assert result["errors"][0]["message"] == message
    assert session.query(Artwork).count() == 0
    # 画像を保存する前に検証している
    assert [p for p in Path(app_config.public_folder).rglob("*") if p.is_file()] == []


def test_upload_artwork_longest(client):
    assert "errors" not in upload(client, create_account(), **LONGEST_ARTWORK)


@pytest.mark.parametrize("variables, message", INVALID_ARTWORKS)
def test_update_artwork_too_long(client, variables, message):
    artwork = create_artwork(title="old title")
    result = update(client, artwork, **variables)

    assert result["errors"][0]["message"] == message
    assert session.get(Artwork, artwork.id).title == "old title"


def test_update_artwork_longest(client):
    assert "errors" not in update(client, create_artwork(), **LONGEST_ARTWORK)


def test_update_account_name_length(client):
    account = create_account(name="old name")

    def update_name(name):
        return client.execute(
            UPDATE_ACCOUNT_QUERY,
            variables={"name": name},
            context=mock_context(kmcid=account.kmcid),
        )

    result = update_name("あ" * 256)
    assert result["errors"][0]["message"] == "表示名は255文字以内で入力してください"
    assert session.get(Account, account.id).name == "old name"

    assert "errors" not in update_name("あ" * 255)
    assert session.get(Account, account.id).name == "あ" * 255


def test_create_comment_length(client):
    artwork = create_artwork()

    def create_comment(text):
        return client.execute(
            CREATE_COMMENT_QUERY,
            variables={"artworkId": to_base64("Artwork", artwork.id), "text": text},
            context=mock_context(),
        )

    result = create_comment("あ" * 10001)
    assert result["errors"][0]["message"] == "コメントは10000文字以内で入力してください"
    assert session.query(Comment).count() == 0

    assert "errors" not in create_comment("あ" * 10000)
    assert session.query(Comment).count() == 1


@pytest.mark.parametrize(
    "name, message",
    [
        ("あ" * 256, "タグ名は255文字以内で入力してください"),
        # 正規化すると「株式会社」になり、255文字を超える
        ("㍿" * 64, "タグ名は255文字以内で入力してください"),
        ("a#b", "タグに利用できない文字 `#` が含まれています (a#b)"),
        ("", "タグ名を入力してください"),
        ("　 ", "タグ名を入力してください"),
    ],
)
def test_update_tag_invalid_name(client, name, message):
    tag = create_tag(name="old")
    result = client.execute(
        UPDATE_TAG_QUERY,
        variables={"id": to_base64("Tag", tag.id), "name": name},
        context=mock_context(),
    )
    assert result["errors"][0]["message"] == message
    assert session.get(Tag, tag.id).name == "old"
