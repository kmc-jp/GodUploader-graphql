import asyncio
import logging
from dataclasses import dataclass
from enum import Enum
from html import escape
from typing import List, Optional

from cacheout import Cache
from goduploader.config import app_config
from slack_sdk.web.async_client import AsyncWebClient


class ShareOption(Enum):
    """Slackに共有しない"""
    NONE = 0
    """Slackにサムネイル無しで共有する"""
    SHARE_TO_SLACK = 1
    """Slackにサムネイル付きで共有する"""
    SHARE_TO_SLACK_WITH_IMAGE = 2


@dataclass
class TagSlackInfo:
    name: str
    artworks_url: str


@dataclass
class ArtworkSlackInfo:
    title: str
    caption: str
    artwork_url: str
    account_name: str
    account_user_page_url: str
    tags: List[TagSlackInfo]
    image_url: Optional[str] = None


def _build_web_client():
    return AsyncWebClient(
        token=app_config.slack_token, base_url=app_config.slack_api_base_url
    )


def _escape(text: str) -> str:
    """
    利用者が入力した文字列が、Slackのリンクやメンションの記法として解釈されないようにする

    エスケープするのは `&` `<` `>` の3文字だけでよい
    https://docs.slack.dev/messaging/formatting-message-text/
    """
    return escape(text, quote=False)


async def share_to_slack(
    artwork_info: ArtworkSlackInfo, share_option=ShareOption.NONE, channel_id=None
):
    if share_option == ShareOption.NONE:
        return

    image_url = artwork_info.image_url

    text = f"<{artwork_info.artwork_url}|*{_escape(artwork_info.title)}*>"
    if artwork_info.caption:
        text += f"\n{_escape(artwork_info.caption)}"
    if len(artwork_info.tags) > 0:
        tag_links = " ".join(
            [f"<{t.artworks_url}|#{_escape(t.name)}>" for t in artwork_info.tags]
        )
        text += f"\n{tag_links}"

    blocks = [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": text,
            },
        },
    ]
    if image_url:
        blocks.append(
            {
                "type": "image",
                "image_url": image_url,
                # alt_textはプレーンテキストとして扱われるので、エスケープしない
                "alt_text": artwork_info.title,
            },
        )

    data = {
        "username": "GodIllustUploader",
        "icon_emoji": ":godicon:",
        "text": f"{_escape(artwork_info.account_name)}が新たな絵をアップロードなさいました！",
        "attachments": [
            {
                "blocks": blocks,
                "fallback": artwork_info.artwork_url,
            },
        ],
    }

    api = _build_web_client()
    await api.chat_postMessage(channel=channel_id, **data)


_cache = Cache(ttl=3600)

CACHE_KEY = "get_all_public_channels"


async def get_all_public_channels():
    if _cache.has(CACHE_KEY):
        return _cache.get(CACHE_KEY)

    next_cursor = None
    all_channels = []

    api = _build_web_client()

    for i in range(10):
        resp = await api.conversations_list(
            cursor=next_cursor,
            exclude_archived=True,
            limit=1000,
            types="public_channel",
        )
        if not resp.data["ok"]:
            break

        channels = resp.data["channels"]
        if not channels:
            break

        all_channels += channels
        next_cursor = resp.data["response_metadata"]["next_cursor"]
        if not next_cursor:
            break

    _cache.set(CACHE_KEY, all_channels)

    return all_channels


async def get_channel_name(channel_id: str) -> str:
    """チャンネルの名前を返す。取得できなかったときはIDをそのまま返す"""
    try:
        # Slackに障害が起きているときに長く待たされないよう、短めの時間で打ち切る
        channels = await asyncio.wait_for(get_all_public_channels(), timeout=5)
    except Exception as e:
        logging.error(e)
        return channel_id

    return next((c["name"] for c in channels if c["id"] == channel_id), channel_id)
