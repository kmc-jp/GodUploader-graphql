import asyncio
import imghdr
import uuid
from typing import Tuple

from goduploader.image.thumbnail import generate_thumbnail
from goduploader.image.webp import generate_webp
from goduploader.model.illust import Illust
from starlette.datastructures import UploadFile


async def read_image(file: UploadFile) -> Tuple[bytes, str]:
    """アップロードされた画像の内容と形式を返す。対応していない形式の場合は例外を投げる"""
    content = await file.read()
    ext = imghdr.what(file.filename, content)
    if ext not in {"gif", "png", "jpeg"}:
        raise Exception(
            f"アップロードできるのはGIF, PNG, JPEG形式の画像のみです。{ext or '対応していない'}形式のファイルはアップロードできません"
        )
    return content, ext


async def store_image(content: bytes, ext: str) -> str:
    """画像をサムネイル・WebPとともに新しいファイル名で保存し、そのファイル名を返す"""
    # 画像の変換には時間がかかるので、イベントループを止めないように別のスレッドで行う
    return await asyncio.to_thread(_store_image, content, ext)


def _store_image(content: bytes, ext: str) -> str:
    filename = f"{uuid.uuid4()}.{ext}"
    # パスの組み立てにだけ使う (sessionには追加しない)
    illust = Illust(filename=filename)

    illust_path = illust.image_path("full")
    with open(illust_path, "wb") as dst:
        dst.write(content)

    generate_thumbnail(illust_path, illust.image_path("thumbnail"))
    generate_webp(illust_path, illust.image_path("webp"))

    return filename
