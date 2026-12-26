import asyncio
from os import PathLike
from goduploader.config import app_config
import tweepy


def _build_client():
    auth = tweepy.OAuth1UserHandler(
        app_config.twitter_consumer_key,
        app_config.twitter_consumer_secret,
        app_config.twitter_access_token,
        app_config.twitter_access_token_secret,
    )
    api = tweepy.API(
        auth,
        host=app_config.twitter_api_host,
        upload_host=app_config.twitter_upload_host,
    )
    return api


async def post_tweet(text: str, filepath: PathLike):
    # tweepyの非同期クライアントは、画像のアップロードに対応していない
    await asyncio.to_thread(_post_tweet, text, filepath)


def _post_tweet(text: str, filepath: PathLike):
    api = _build_client()

    media = api.media_upload(filepath)

    api.update_status(status=text, media_ids=[media.media_id])
