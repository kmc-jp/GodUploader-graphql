import struct
from io import BytesIO
from pathlib import Path

import pytest
from goduploader.config import app_config
from goduploader.image import limit
from goduploader.image.limit import ImageLimitError, validate_image
from goduploader.image.thumbnail import generate_thumbnail
from goduploader.image.webp import generate_webp
from PIL import Image, ImageSequence

DATA_DIR = Path(__file__).parent.parent / "data"


def build_gif(canvas, frames):
    """1x1の画像を (x, y) に描くだけのフレームからなるGIFを作る"""
    data = b"GIF89a" + struct.pack("<HH", *canvas) + b"\x80\x00\x00"
    data += b"\x00\x00\x00\xff\xff\xff"
    for x, y in frames:
        data += b"\x21\xf9\x04\x04\x0a\x00\x00\x00"
        data += b"\x2c" + struct.pack("<HHHH", x, y, 1, 1) + b"\x00"
        data += b"\x02\x02\x44\x01\x00"
    return data + b"\x3b"


def build_image(size, format, **kwargs):
    buf = BytesIO()
    Image.new("RGB", size).save(buf, format=format, **kwargs)
    return buf.getvalue()


@pytest.mark.parametrize("name", ["me.png", "me.jpg", "me.gif", "me_animated.gif"])
def test_validate_image_accepts_normal_images(name):
    validate_image((DATA_DIR / name).read_bytes())


@pytest.mark.parametrize("format", ["PNG", "JPEG", "GIF"])
def test_validate_image_pixels(monkeypatch, format):
    monkeypatch.setattr(limit, "MAX_PIXELS", 100)
    validate_image(build_image((10, 10), format))
    with pytest.raises(ImageLimitError, match="画像が大きすぎます"):
        validate_image(build_image((10, 11), format))


def test_validate_image_decompression_bomb():
    """Pillow自身の上限を超える画像も、同じエラーになる"""
    with pytest.raises(ImageLimitError, match="画像が大きすぎます"):
        validate_image(build_gif((20000, 20000), [(0, 0)]))


def test_validate_image_frame_count(monkeypatch):
    monkeypatch.setattr(limit, "MAX_FRAMES", 3)
    validate_image(build_gif((4, 4), [(0, 0)] * 3))
    with pytest.raises(ImageLimitError, match="アニメーションが大きすぎます"):
        validate_image(build_gif((4, 4), [(0, 0)] * 4))


def test_validate_image_total_pixels():
    # 5KBに満たないが、全て展開すると2GBを超える
    content = build_gif((1920, 1080), [(i, 0) for i in range(250)])
    assert len(content) < 10_000
    with pytest.raises(ImageLimitError, match="アニメーションが大きすぎます"):
        validate_image(content)


def test_validate_image_animated_png(monkeypatch):
    monkeypatch.setattr(limit, "MAX_TOTAL_PIXELS", 250)
    frames = [Image.new("RGB", (10, 10), (i, 0, 0)) for i in range(3)]

    def apng(frames):
        buf = BytesIO()
        frames[0].save(buf, format="PNG", save_all=True, append_images=frames[1:])
        return buf.getvalue()

    validate_image(apng(frames[:2]))
    with pytest.raises(ImageLimitError, match="アニメーションが大きすぎます"):
        validate_image(apng(frames))


def test_validate_image_canvas_grows_in_later_frame():
    """最初のフレームは小さく、途中のフレームで画像が広がるGIFも拒否する"""
    with pytest.raises(ImageLimitError, match="画像が大きすぎます"):
        validate_image(build_gif((4, 4), [(0, 0), (9999, 9999)]))


def test_validate_image_broken():
    with pytest.raises(Exception, match="画像を読み込めませんでした"):
        validate_image(b"\x89PNG\r\n\x1a\nbroken")


def test_animated_webp_keeps_frames():
    src = DATA_DIR / "me_animated.gif"
    dst = Path(app_config.public_folder) / "webp" / "me.webp"
    generate_webp(str(src), str(dst))

    with Image.open(src) as gif, Image.open(dst) as webp:
        assert webp.n_frames == gif.n_frames > 1
        assert webp.info["loop"] == gif.info.get("loop", 0)
        for g, w in zip(ImageSequence.Iterator(gif), ImageSequence.Iterator(webp)):
            assert w.convert("RGB").tobytes() == g.convert("RGB").tobytes()


def test_animated_thumbnail_width_is_limited():
    src = Path(app_config.public_folder) / "wide.gif"
    dst = Path(app_config.public_folder) / "thumbnail" / "wide.gif"
    src.write_bytes(build_gif((5000, 100), [(0, 0), (1, 0)]))
    generate_thumbnail(str(src), str(dst))

    with Image.open(dst) as img:
        assert img.width == 186 * 4
