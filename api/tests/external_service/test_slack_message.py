import asyncio

from goduploader.external_service.slack import (
    ArtworkSlackInfo,
    ShareOption,
    TagSlackInfo,
    share_to_slack,
)


def _post(slack_api, **kwargs):
    info = {
        "title": "title",
        "caption": "caption",
        "artwork_url": "https://example.com/artwork/1",
        "account_name": "name",
        "account_user_page_url": "https://example.com/users/1",
        "tags": [],
        **kwargs,
    }
    asyncio.run(
        share_to_slack(
            ArtworkSlackInfo(**info), ShareOption.SHARE_TO_SLACK, "C0000000001"
        )
    )
    [message] = slack_api.posted_messages
    return message


def _section_text(message):
    return message["attachments"][0]["blocks"][0]["text"]["text"]


def test_escape_control_characters(slack_api):
    message = _post(
        slack_api,
        title="A & B <C>",
        caption="<!channel>\n1 < 2 && 3 > 2",
        account_name="<!here>",
        tags=[
            TagSlackInfo(
                name="a>b&c", artworks_url="https://example.com/tagged_artworks/a%3Eb%26c"
            )
        ],
        image_url="https://example.com/image.png",
    )

    assert message["text"] == "&lt;!here&gt;が新たな絵をアップロードなさいました！"
    assert _section_text(message) == (
        "<https://example.com/artwork/1|*A &amp; B &lt;C&gt;*>\n"
        "&lt;!channel&gt;\n1 &lt; 2 &amp;&amp; 3 &gt; 2\n"
        "<https://example.com/tagged_artworks/a%3Eb%26c|#a&gt;b&amp;c>"
    )
    # プレーンテキストの項目はエスケープしない
    assert message["attachments"][0]["blocks"][1]["alt_text"] == "A & B <C>"


def test_do_not_escape_other_characters(slack_api):
    message = _post(
        slack_api, title="\"it's\"", caption="https://example.com/?a=1 日本語"
    )

    assert _section_text(message) == (
        "<https://example.com/artwork/1|*\"it's\"*>\n"
        "https://example.com/?a=1 日本語"
    )
