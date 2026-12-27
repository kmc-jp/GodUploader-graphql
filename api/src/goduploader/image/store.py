import asyncio
import imghdr
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Awaitable, Callable, List, Tuple

from goduploader.image.limit import validate_image
from goduploader.image.metadata import strip_metadata
from goduploader.image.thumbnail import generate_thumbnail
from goduploader.image.webp import generate_webp
from goduploader.model.illust import Illust
from starlette.datastructures import UploadFile

# 画像の変換には時間がかかるので、イベントループを止めないように別のスレッドで行う。
# 大きな画像の変換は1枚で1GB以上のメモリを使うことがあるので、同時に1枚ずつ処理する
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="image")


async def read_image(file: UploadFile) -> Tuple[bytes, str]:
    """アップロードされた画像から撮影場所などの情報を取り除いて、内容と形式を返す

    対応していない形式や大きすぎる場合は例外を投げる
    """
    content = await file.read()
    ext = imghdr.what(file.filename, content)
    if ext not in {"gif", "png", "jpeg"}:
        raise Exception(
            f"アップロードできるのはGIF, PNG, JPEG形式の画像のみです。{ext or '対応していない'}形式のファイルはアップロードできません"
        )
    await _run_in_executor(validate_image, content)
    return await _run_in_executor(strip_metadata, content, ext), ext


@asynccontextmanager
async def image_storage() -> AsyncIterator[Callable[[bytes, str], Awaitable[str]]]:
    """画像を保存する関数を返す。ブロックの中で例外が起きたら、保存した画像を全て削除する

    保存する関数は、画像をサムネイル・WebPとともに新しいファイル名で保存し、そのファイル名を返す
    """
    filenames: List[str] = []

    async def store_image(content: bytes, ext: str) -> str:
        filename = f"{uuid.uuid4()}.{ext}"
        # 変換の途中で失敗しても削除できるよう、保存する前に記録しておく
        filenames.append(filename)
        await _run_in_executor(_store_image, content, filename)
        return filename

    try:
        yield store_image
    except BaseException:
        await _run_in_executor(_delete_images, filenames)
        raise


async def _run_in_executor(func, *args):
    return await asyncio.get_running_loop().run_in_executor(_executor, func, *args)


def _store_image(content: bytes, filename: str) -> None:
    # パスの組み立てにだけ使う (sessionには追加しない)
    illust = Illust(filename=filename)

    illust_path = illust.image_path("full")
    with open(illust_path, "wb") as dst:
        dst.write(content)

    generate_thumbnail(illust_path, illust.image_path("thumbnail"))
    generate_webp(illust_path, illust.image_path("webp"))


def _delete_images(filenames: List[str]) -> None:
    for filename in filenames:
        illust = Illust(filename=filename)
        for size in ("full", "thumbnail", "webp"):
            Path(illust.image_path(size)).unlink(missing_ok=True)
