import imghdr
import uuid
from typing import Tuple

from goduploader.image.thumbnail import generate_thumbnail
from goduploader.image.webp import generate_webp
from goduploader.model.illust import Illust
from werkzeug.datastructures import FileStorage


def read_image(file: FileStorage) -> Tuple[bytes, str]:
    """アップロードされた画像の内容と形式を返す。対応していない形式の場合は例外を投げる"""
    content = file.stream.read()
    ext = imghdr.what(file.filename, content)
    if ext not in {"gif", "png", "jpeg"}:
        raise Exception(
            f"アップロードできるのはGIF, PNG, JPEG形式の画像のみです。{ext or '対応していない'}形式のファイルはアップロードできません"
        )
    return content, ext


def store_image(content: bytes, ext: str) -> str:
    """画像をサムネイル・WebPとともに新しいファイル名で保存し、そのファイル名を返す"""
    filename = f"{uuid.uuid4()}.{ext}"
    # パスの組み立てにだけ使う (sessionには追加しない)
    illust = Illust(filename=filename)

    illust_path = illust.image_path("full")
    with open(illust_path, "wb") as dst:
        dst.write(content)

    generate_thumbnail(illust_path, illust.image_path("thumbnail"))
    generate_webp(illust_path, illust.image_path("webp"))

    return filename
