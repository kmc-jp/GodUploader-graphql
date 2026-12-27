"""小さなファイルから巨大な画像が展開され、メモリを使い切ってしまうことへの対策"""

from io import BytesIO

from PIL import Image, ImageSequence, UnidentifiedImageError

# 1枚 (アニメーションでは1フレーム) の画素数の上限。B4・600dpi (約5200万画素) の原稿が収まる
MAX_PIXELS = 60_000_000

# アニメーションのフレーム数の上限
MAX_FRAMES = 1000

# アニメーションの全フレームの画素数の合計の上限。1920x1080なら約240フレーム
MAX_TOTAL_PIXELS = 500_000_000


class ImageLimitError(Exception):
    pass


def validate_image(content: bytes) -> None:
    """画像の大きさが上限を超えていれば例外を投げる"""
    try:
        with Image.open(BytesIO(content), formats=["GIF", "PNG", "JPEG"]) as img:
            _validate_frames(img)
    except UnidentifiedImageError:
        raise Exception("画像を読み込めませんでした。ファイルが壊れている可能性があります")
    except Image.DecompressionBombError:
        raise _too_many_pixels()


def _validate_frames(img: Image.Image) -> None:
    # GIFなどでは途中のフレームで画像の大きさが変わることがあるので、全てのフレームを確認する。
    # フレームの内容は次のフレームに進むときに展開されるので、その前に大きさを確認できる
    total_pixels = 0
    for count, frame in enumerate(ImageSequence.Iterator(img), start=1):
        pixels = frame.width * frame.height
        if pixels > MAX_PIXELS:
            raise _too_many_pixels()

        total_pixels += pixels
        if count > MAX_FRAMES or (count > 1 and total_pixels > MAX_TOTAL_PIXELS):
            raise ImageLimitError(
                "アニメーションが大きすぎます。"
                f"フレーム数は{MAX_FRAMES}まで、"
                f"縦×横×フレーム数は{MAX_TOTAL_PIXELS // 100_000_000}億画素までにしてください"
            )


def _too_many_pixels() -> ImageLimitError:
    return ImageLimitError(
        f"画像が大きすぎます。縦×横が{MAX_PIXELS // 10000}万画素以下の画像をアップロードしてください"
    )
