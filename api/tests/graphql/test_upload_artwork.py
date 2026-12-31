import json
from pathlib import Path
from typing import List

import pytest
from cacheout import Cache
from slack_sdk.web.async_client import AsyncWebClient
from tests.db import session
from goduploader.config import app_config
from goduploader.external_service import slack
from goduploader.graphql.type.mutation import upload_artwork
from goduploader.model import Account, Artwork, Illust, Tag
from strawberry.relay import from_base64, to_base64
from mocket.plugins.httpretty import httpretty
from tests.httpmock import TwitterAPIMock
from tests.util import create_account, mock_context
from starlette.datastructures import UploadFile

UPLOAD_ARTWORK_QUERY = """
    mutation UploadArtworkTestMutation (
        $files: [Upload!]!
        $title: String!,
        $caption: String!,
        $tags: [String!]!
        $rating: ArtworkRatingEnum!,
        $shareOption: SlackShareOptionEnum = NONE,
        $twitterShareOption: TwitterShareOption,
        $channelIds: [String]
    ) {
        uploadArtwork(input: {
            files: $files,
            title: $title,
            caption: $caption,
            tags: $tags,
            rating: $rating,
            shareOption: $shareOption,
            channelIds: $channelIds,
            twitterShareOption: $twitterShareOption,
        }) {
            artwork {
                id
            }
            warnings
        }
    }
"""


def test_upload_artwork(client):
    account = create_account()
    assert account.artworks_count == 0

    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "data" in result
    assert "errors" not in result

    after_account = session.query(Account).filter_by(id=account.id).first()
    assert after_account.artworks_count == 1

    tag = session.query(Tag).filter_by(name="tag").first()
    assert tag.artworks_count == 1

    _, uploaded_artwork_id = from_base64(
        result["data"]["uploadArtwork"]["artwork"]["id"]
    )
    uploaded_artwork = session.query(Artwork).filter_by(id=uploaded_artwork_id).first()
    assert uploaded_artwork
    assert uploaded_artwork.top_illust

    uploaded_dst = Path(uploaded_artwork.top_illust.image_path("full"))
    assert (
        uploaded_dst.read_bytes() == upload_src.read_bytes()
    ), "file uploaded correctly"


@pytest.mark.parametrize(
    "source_file, can_upload",
    [
        ("me.png", True),
        ("me.jpg", True),
        ("me.gif", True),
        ("me_animated.gif", True),
        ("hello.txt", False),
    ],
)
def test_upload_artwork_filetype(client, source_file: str, can_upload: bool):
    account = create_account()
    assert account.artworks_count == 0

    upload_src = Path(__file__).parent.parent / "data" / source_file

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename=source_file,
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert ("errors" not in result) == can_upload


def test_upload_artwork_too_large_image_is_not_stored(client, monkeypatch):
    monkeypatch.setattr("goduploader.image.limit.MAX_PIXELS", 1)
    account = create_account()

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(Path(__file__).parent.parent / "data" / "me.png", "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "画像が大きすぎます" in result["errors"][0]["message"]
    assert session.query(Artwork).count() == 0
    assert [p for p in Path(app_config.public_folder).rglob("*") if p.is_file()] == []


def test_upload_artwork_share_option_shate_to_slack_none(client, slack_api):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "NONE",
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    assert len(httpretty.latest_requests) == 0
    assert slack_api.calls == []


def test_upload_artwork_share_option_shate_to_slack(client, slack_api):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelIds": ["C0000000001"],
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    assert [m["channel"] for m in slack_api.posted_messages] == ["C0000000001"]


def test_upload_artwork_share_option_shate_to_slack_with_image(client, slack_api):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK_WITH_IMAGE",
            "channelIds": ["C0000000001"],
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    latest_requests = httpretty.latest_requests
    assert latest_requests[0].headers['host'] == "upload.gyazo.com"
    assert latest_requests[0].path == "/api/upload"

    # Gyazoにアップロードした画像がSlackに共有される
    [message] = slack_api.posted_messages
    image_block = message["attachments"][0]["blocks"][1]
    gyazo_response = Path(__file__).parent.parent / "data/httpmock/gyazo_upload.json"
    assert image_block["image_url"] == json.loads(gyazo_response.read_text())["url"]


def test_upload_artwork_share_option_share_to_slack_multiple_channels(client, slack_api):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelIds": ["C0000000001", "C0000000002"],
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    assert len(slack_api.posted_messages) == 2


def _upload_with_channels(client, account, channel_ids):
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    return client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelIds": channel_ids,
        },
        context=mock_context(kmcid=account.kmcid),
    )


def test_upload_artwork_share_to_slack_dedup_channel_ids(client, slack_api):
    account = create_account()

    # 重複を除いた個数で上限を判定するので、11個以上指定してもエラーにならない
    result = _upload_with_channels(
        client,
        account,
        channel_ids=["C0000000001", "C0000000002"] * 10 + ["", None],
    )
    assert "errors" not in result
    assert len(slack_api.posted_messages) == 2


def test_upload_artwork_share_to_slack_max_channels(client, slack_api):
    account = create_account()

    result = _upload_with_channels(
        client, account, channel_ids=[f"C{i:010}" for i in range(10)]
    )
    assert "errors" not in result
    assert len(slack_api.posted_messages) == 10


def test_upload_artwork_share_to_slack_too_many_channels(client, slack_api):
    account = create_account()

    result = _upload_with_channels(
        client, account, channel_ids=[f"C{i:010}" for i in range(11)]
    )
    assert result["errors"][0]["message"] == "同時に共有できるSlackチャンネルは10個までです"

    assert len(slack_api.posted_messages) == 0
    assert session.query(Artwork).filter_by(account_id=account.id).count() == 0


def test_upload_artwork_twitter_share_option_false(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "twitterShareOption": {
                "share": False,
            },
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result


def test_upload_artwork_twitter_share_option_true(client):
    mock = TwitterAPIMock()
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "twitterShareOption": {
                "share": True,
            },
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result
    latest_requests = httpretty.latest_requests
    assert latest_requests[0].headers['host'] == "upload.twitter.com"
    assert latest_requests[0].path == "/1.1/media/upload.json"
    assert latest_requests[1].headers['host'] == "api.twitter.com"
    assert latest_requests[1].path.startswith("/1.1/statuses/update.json")


def test_upload_artwork_twitter_share_option_true_username(client):
    mock = TwitterAPIMock()
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "twitterShareOption": {
                "share": True,
                "username": "utgwkk",
            },
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result
    latest_requests = httpretty.latest_requests
    assert latest_requests[0].headers['host'] == 'upload.twitter.com'
    assert latest_requests[0].path == "/1.1/media/upload.json"
    assert latest_requests[1].headers['host'] == 'api.twitter.com'
    assert latest_requests[1].path.startswith("/1.1/statuses/update.json")


@pytest.mark.parametrize(
    "rating",
    [
        "r_18",
        "r_18g",
    ],
)
def test_upload_artwork_twitter_share_nsfw(client, rating):
    mock = TwitterAPIMock()
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [
                UploadFile(
                    file=open(upload_src, "rb"),
                    filename="me.png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": rating,
            "twitterShareOption": {
                "share": True,
            },
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" in result
    assert result["errors"][0]["message"] == "年齢制限のある作品をTwitterに共有することはできません"

    latest_requests = httpretty.latest_requests
    latest_request_urls = [req.url for req in latest_requests]
    assert all(
        [req.headers['host'] == 'upload.twitter.com' and req.path == '/1.1/media/upload.json' for req in latest_requests]
    ), "Twitterに画像がアップロードされていない"
    assert all(
        not url.startswith("https://api.twitter.com/1.1/statuses/update.json")
        for url in latest_request_urls
    ), "Twitterにツイートされていない"


async def _fail(*args, **kwargs):
    raise Exception("service unavailable")


def _upload_and_share(client, account, **variables):
    upload_src = Path(__file__).parent.parent / "data" / "me.png"
    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variables={
            "files": [UploadFile(file=open(upload_src, "rb"), filename="me.png")],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            **variables,
        },
        context=mock_context(kmcid=account.kmcid),
    )
    # 共有に失敗しても、投稿は成功する
    assert "errors" not in result
    assert result["data"]["uploadArtwork"]["artwork"]["id"]
    assert session.query(Artwork).filter_by(account_id=account.id).count() == 1
    return result["data"]["uploadArtwork"]["warnings"]


def test_upload_artwork_no_warnings(client):
    warnings = _upload_and_share(
        client,
        create_account(),
        shareOption="SHARE_TO_SLACK",
        channelIds=["C012AB3CD"],
    )
    assert warnings == []


def test_upload_artwork_warns_slack_failure(client, slack_api, monkeypatch):
    """失敗したチャンネルだけが警告に含まれる。名前が分からないチャンネルはIDで表す"""
    api_call = slack_api.api_call

    async def fail_except_random(self, api_method, **kwargs):
        if (
            api_method == "chat.postMessage"
            and kwargs["json"]["channel"] != "C061EG9T2"
        ):
            raise Exception("channel_not_found")
        return await api_call(api_method, **kwargs)

    monkeypatch.setattr(AsyncWebClient, "api_call", fail_except_random)

    warnings = _upload_and_share(
        client,
        create_account(),
        shareOption="SHARE_TO_SLACK",
        channelIds=["C012AB3CD", "C061EG9T2", "C0000000001"],
    )
    assert warnings == [
        "Slackの #general への共有に失敗しました",
        "Slackの #C0000000001 への共有に失敗しました",
    ]
    assert [m["channel"] for m in slack_api.posted_messages] == ["C061EG9T2"]


def test_upload_artwork_warns_slack_down(client, monkeypatch):
    """チャンネル名も取得できないときも、警告を返す"""
    monkeypatch.setattr(slack, "_cache", Cache())
    monkeypatch.setattr(AsyncWebClient, "api_call", _fail)

    warnings = _upload_and_share(
        client,
        create_account(),
        shareOption="SHARE_TO_SLACK",
        channelIds=["C012AB3CD"],
    )
    assert warnings == ["Slackの #C012AB3CD への共有に失敗しました"]


def test_upload_artwork_warns_gyazo_failure(client, slack_api, monkeypatch):
    """サムネイルを用意できなくても、サムネイル無しでSlackに共有する"""
    monkeypatch.setattr(upload_artwork, "upload_image", _fail)

    warnings = _upload_and_share(
        client,
        create_account(),
        shareOption="SHARE_TO_SLACK_WITH_IMAGE",
        channelIds=["C012AB3CD"],
    )
    assert warnings == [
        "Gyazoへの画像のアップロードに失敗したため、Slackへの共有にサムネイルを付けられませんでした"
    ]
    [message] = slack_api.posted_messages
    assert [b["type"] for b in message["attachments"][0]["blocks"]] == ["section"]


def test_upload_artwork_warns_twitter_failure(client, monkeypatch):
    monkeypatch.setattr(upload_artwork, "post_tweet", _fail)

    warnings = _upload_and_share(
        client, create_account(), twitterShareOption={"share": True}
    )
    assert warnings == ["Twitterへの共有に失敗しました"]
