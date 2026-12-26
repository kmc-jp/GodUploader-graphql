import asyncio

from goduploader.config import app_config
from gyazo import Api


def _build_client():
    return Api(
        access_token=app_config.gyazo_access_token,
        api_url=app_config.gyazo_api_url,
        upload_url=app_config.gyazo_upload_url,
    )


async def upload_image(account_name: str, user_page_url: str, filepath: str):
    # python-gyazoは同期的なAPIしか提供していない
    return await asyncio.to_thread(
        _upload_image, account_name, user_page_url, filepath
    )


def _upload_image(account_name: str, user_page_url: str, filepath: str):
    client = _build_client()
    with open(filepath, "rb") as f:
        image = client.upload_image(
            f,
            referer_url=user_page_url,
            title=f"GodIllustUploader {account_name}",
        )

    return image
