from pathlib import Path
from typing import List

import pytest
from goduploader.db import session
from goduploader.model import Account, Artwork, Illust, Tag
from graphene.relay.node import Node
from mocket.plugins.httpretty import httpretty
from tests.httpmock import TwitterAPIMock
from tests.util import create_account, mock_context
from werkzeug.datastructures import FileStorage

UPLOAD_ARTWORK_QUERY = """
    mutation UploadArtworkTestMutation (
        $files: [Upload!]!
        $title: String!,
        $caption: String!,
        $tags: [String!]!
        $rating: ArtworkRatingEnum!,
        $shareOption: SlackShareOptionEnum = NONE,
        $twitterShareOption: TwitterShareOption,
        $channelId: String,
        $channelIds: [String]
    ) {
        uploadArtwork(input: {
            files: $files,
            title: $title,
            caption: $caption,
            tags: $tags,
            rating: $rating,
            shareOption: $shareOption,
            channelId: $channelId,
            channelIds: $channelIds,
            twitterShareOption: $twitterShareOption,
        }) {
            artwork {
                id
            }
        }
    }
"""


def test_upload_artwork(client):
    account = create_account()
    assert account.artworks_count == 0

    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "data" in result
    assert "errors" not in result

    after_account = session.query(Account).filter_by(id=account.id).first()
    assert after_account.artworks_count == 1

    tag = session.query(Tag).filter_by(name="tag").first()
    assert tag.artworks_count == 1

    _, uploaded_artwork_id = Node.from_global_id(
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
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename=source_file,
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert ("errors" not in result) == can_upload


def test_upload_artwork_share_option_shate_to_slack_none(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "NONE",
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    assert len(httpretty.latest_requests) == 0


def test_upload_artwork_share_option_shate_to_slack(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelIds": ["C0000000001"],
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    last_request = httpretty.last_request
    assert last_request.headers['host'] == "www.slack.com"
    assert last_request.path == "/api/chat.postMessage"


def test_upload_artwork_share_option_shate_to_slack_with_image(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK_WITH_IMAGE",
            "channelIds": ["C0000000001"],
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    latest_requests = httpretty.latest_requests
    assert latest_requests[0].headers['host'] == "upload.gyazo.com"
    assert latest_requests[0].path == "/api/upload"
    assert latest_requests[1].headers['host'] == "www.slack.com"
    assert latest_requests[1].path == "/api/chat.postMessage"


def test_upload_artwork_share_option_share_to_slack_multiple_channels(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelIds": ["C0000000001", "C0000000002"],
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    post_message_requests = [
        req for req in httpretty.latest_requests
        if req.headers['host'] == "www.slack.com" and req.path == "/api/chat.postMessage"
    ]
    assert len(post_message_requests) == 2


def test_upload_artwork_share_option_share_to_slack_channel_id_backward_compat(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelId": "C0000000001",
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    last_request = httpretty.last_request
    assert last_request.headers['host'] == "www.slack.com"
    assert last_request.path == "/api/chat.postMessage"


def test_upload_artwork_share_option_share_to_slack_channel_id_dedup(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            "channelId": "C0000000001",
            "channelIds": ["C0000000001", "C0000000002"],
        },
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    post_message_requests = [
        req for req in httpretty.latest_requests
        if req.headers['host'] == "www.slack.com" and req.path == "/api/chat.postMessage"
    ]
    assert len(post_message_requests) == 2


def _upload_with_channels(client, account, **channels):
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    return client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
                )
            ],
            "title": "title",
            "caption": "caption",
            "tags": ["tag"],
            "rating": "safe",
            "shareOption": "SHARE_TO_SLACK",
            **channels,
        },
        context_value=mock_context(kmcid=account.kmcid),
    )


def _count_post_message_requests():
    return len([
        req for req in httpretty.latest_requests
        if req.headers['host'] == "www.slack.com" and req.path == "/api/chat.postMessage"
    ])


def test_upload_artwork_share_to_slack_dedup_channel_ids(client):
    account = create_account()

    # 重複を除いた個数で上限を判定するので、11個以上指定してもエラーにならない
    result = _upload_with_channels(
        client,
        account,
        channelIds=["C0000000001", "C0000000002"] * 10 + ["", None],
    )
    assert "errors" not in result
    assert _count_post_message_requests() == 2


def test_upload_artwork_share_to_slack_max_channels(client):
    account = create_account()

    result = _upload_with_channels(
        client, account, channelIds=[f"C{i:010}" for i in range(10)]
    )
    assert "errors" not in result
    assert _count_post_message_requests() == 10


@pytest.mark.parametrize(
    "channels",
    [
        {"channelIds": [f"C{i:010}" for i in range(11)]},
        {"channelIds": [f"C{i:010}" for i in range(10)], "channelId": "C9999999999"},
    ],
)
def test_upload_artwork_share_to_slack_too_many_channels(client, channels):
    account = create_account()

    result = _upload_with_channels(client, account, **channels)
    assert result["errors"][0]["message"] == "同時に共有できるSlackチャンネルは10個までです"

    assert _count_post_message_requests() == 0
    assert session.query(Artwork).filter_by(account_id=account.id).count() == 0


def test_upload_artwork_twitter_share_option_false(client):
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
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
        context_value=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result


def test_upload_artwork_twitter_share_option_true(client):
    mock = TwitterAPIMock()
    account = create_account()
    upload_src = Path(__file__).parent.parent / "data" / "me.png"

    result = client.execute(
        UPLOAD_ARTWORK_QUERY,
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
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
        context_value=mock_context(kmcid=account.kmcid),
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
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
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
        context_value=mock_context(kmcid=account.kmcid),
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
        variable_values={
            "files": [
                FileStorage(
                    stream=open(upload_src, "rb"),
                    filename="me.png",
                    content_type="image/png",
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
        context_value=mock_context(kmcid=account.kmcid),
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
