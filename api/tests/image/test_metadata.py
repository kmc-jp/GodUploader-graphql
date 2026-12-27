import asyncio
import imghdr
from io import BytesIO
from pathlib import Path

import pytest
from goduploader.image.metadata import strip_metadata
from goduploader.image.store import image_storage, read_image
from goduploader.model import Illust
from PIL import Image, ImageCms, ImageOps, ImageSequence, PngImagePlugin
from starlette.datastructures import UploadFile

DATA_DIR = Path(__file__).parent.parent / "data"
SECRET = b"SECRET"


def make_exif(orientation=None):
    exif = Image.Exif()
    exif[0x010F] = "SECRET camera"
    exif.get_ifd(0x8825).update({1: "N", 2: (35.0, 1.0, 2.0)})
    if orientation is not None:
        exif[0x0112] = orientation
    return exif


def make_image(mode="RGB"):
    """向きの違いが分かるように、左上だけ色が違う画像を作る"""
    img = Image.new("RGB", (64, 32), "blue")
    img.paste("red", (0, 0, 16, 16))
    return img.convert(mode)


def save(img, format, **params):
    buf = BytesIO()
    img.save(buf, format=format, **params)
    return buf.getvalue()


def make_jpeg(orientation=None, img=None, **params):
    return save(
        img or make_image(),
        "JPEG",
        exif=make_exif(orientation),
        xmp=b"<x:xmpmeta>SECRET</x:xmpmeta>",
        comment=b"SECRET comment",
        **params,
    )


def make_png(orientation=None, **params):
    text = PngImagePlugin.PngInfo()
    text.add_text("Comment", "SECRET text")
    text.add_itxt("XML:com.adobe.xmp", "SECRET xmp")
    return save(
        make_image(), "PNG", exif=make_exif(orientation), pnginfo=text, **params
    )


def frames(content):
    with Image.open(BytesIO(content)) as img:
        return [
            (f.convert("RGBA").tobytes(), f.info.get("duration"))
            for f in ImageSequence.Iterator(img)
        ]


def exif_of(content):
    with Image.open(BytesIO(content)) as img:
        return dict(img.getexif())


@pytest.mark.parametrize(
    "content",
    [
        make_jpeg(),
        make_jpeg(progressive=True),
        make_jpeg(restart_marker_rows=1),
        make_jpeg(img=make_image("L")),
        make_jpeg(img=make_image("CMYK")),
        make_jpeg(img=Image.effect_noise((300, 200), 90)),
    ],
    ids=["baseline", "progressive", "restart", "grayscale", "cmyk", "noise"],
)
def test_strip_jpeg(content):
    assert SECRET in content
    stripped = strip_metadata(content, "jpeg")
    assert SECRET not in stripped
    # JFIFがない画像 (CMYKなど) には、標準の向きだけを含むEXIFが付く
    assert exif_of(stripped) in ({}, {0x0112: 1})
    assert imghdr.what(None, stripped) == "jpeg"
    assert frames(stripped) == frames(content)
    assert strip_metadata(stripped, "jpeg") == stripped


@pytest.mark.parametrize("orientation", range(1, 9))
@pytest.mark.parametrize("ext", ["jpeg", "png"])
def test_orientation_is_kept(ext, orientation):
    content = (make_jpeg if ext == "jpeg" else make_png)(orientation)
    stripped = strip_metadata(content, ext)
    assert SECRET not in stripped
    expected = {} if orientation == 1 else {0x0112: orientation}
    assert exif_of(stripped) == expected
    assert frames(stripped) == frames(content)


def test_strip_jpeg_without_jfif():
    """カメラの画像のように、JFIFがなくEXIFから始まる場合"""
    content = make_jpeg(6)
    assert content[2:4] == b"\xff\xe0"
    content = content[:2] + content[4 + int.from_bytes(content[4:6]) :]
    assert content[2:4] == b"\xff\xe1"

    stripped = strip_metadata(content, "jpeg")
    assert SECRET not in stripped
    assert exif_of(stripped) == {0x0112: 6}
    # ダウンロードした画像を、再びアップロードできる
    assert imghdr.what(None, stripped) == "jpeg"


def test_strip_jpeg_trailing_image():
    """スマートフォンの画像のように、終端の後ろに別の画像が付いている場合"""
    second = Image.new("RGB", (8, 8))
    second.encoderinfo = {"exif": make_exif()}
    content = save(
        make_image(), "MPO", save_all=True, append_images=[second], exif=make_exif(3)
    )
    with Image.open(BytesIO(content)) as img:
        assert img.n_frames == 2

    stripped = strip_metadata(content + SECRET, "jpeg")
    assert SECRET not in stripped
    assert exif_of(stripped) == {0x0112: 3}
    assert frames(stripped) == frames(content)[:1]


@pytest.mark.parametrize("make", [make_jpeg, make_png])
def test_icc_profile_is_kept(make):
    """色が変わらないように、カラープロファイルは残す"""
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    profile += b"\0" * 100_000  # JPEGでは複数のセグメントに分かれる
    content = make(icc_profile=profile)
    stripped = strip_metadata(content, "jpeg" if make is make_jpeg else "png")
    assert SECRET not in stripped
    with Image.open(BytesIO(stripped)) as img:
        assert img.info["icc_profile"] == profile


def test_strip_png():
    content = make_png() + SECRET
    stripped = strip_metadata(content, "png")
    assert SECRET not in stripped
    assert frames(stripped) == frames(content)


def test_strip_animated_png():
    other = ImageOps.mirror(make_image())
    content = make_png(save_all=True, append_images=[other], duration=[100, 200])
    stripped = strip_metadata(content, "png")
    assert SECRET not in stripped
    assert len(frames(stripped)) == 2
    assert frames(stripped) == frames(content)


def test_strip_gif():
    xmp = b"\x21\xff\x0bXMP DataXMP\x06SECRET\x00"
    other = ImageOps.mirror(make_image())
    content = save(
        make_image(),
        "GIF",
        save_all=True,
        append_images=[other],
        duration=[100, 200],
        loop=3,
        comment=SECRET,
    )
    content = content[:-1] + xmp + content[-1:] + SECRET
    stripped = strip_metadata(content, "gif")
    assert content.count(SECRET) == 3
    assert SECRET not in stripped
    assert len(frames(stripped)) == 2
    assert frames(stripped) == frames(content)
    with Image.open(BytesIO(stripped)) as img:
        assert img.info["loop"] == 3


@pytest.mark.parametrize(
    "name, ext",
    [("me.jpg", "jpeg"), ("me.png", "png"), ("me.gif", "gif"), ("me_animated.gif", "gif")],
)
def test_strip_real_images(name, ext):
    content = (DATA_DIR / name).read_bytes()
    stripped = strip_metadata(content, ext)
    assert frames(stripped) == frames(content)
    # 途中で切れたファイルでも、終わらなくなったり想定外の例外が起きたりしない
    for size in range(13, len(content), max(1, len(content) // 200)):
        strip_metadata(content[:size], ext)


def test_broken_exif():
    content = make_jpeg()
    broken = content.replace(b"Exif\0\0MM", b"Exif\0\0??").replace(
        b"Exif\0\0II", b"Exif\0\0??"
    )
    assert broken != content
    stripped = strip_metadata(broken, "jpeg")
    assert SECRET not in stripped
    assert frames(stripped) == frames(content)


@pytest.mark.parametrize("make, ext", [(make_jpeg, "jpeg"), (make_png, "png")])
def test_store_rotated_image(make, ext):
    """スマートフォンで縦向きに撮った写真が、サムネイルやWebPでも正しい向きになる"""

    async def store():
        file = UploadFile(file=BytesIO(make(6)), filename=f"a.{ext}")
        async with image_storage() as store_image:
            return await store_image(*await read_image(file))

    illust = Illust(filename=asyncio.run(store()))
    for size in ("full", "thumbnail", "webp"):
        path = Path(illust.image_path(size))
        assert SECRET not in path.read_bytes()
        with Image.open(path) as img:
            if size != "full":
                assert dict(img.getexif()) == {}
            img = ImageOps.exif_transpose(img).convert("RGB")
            assert img.size == (32, 64)
            # 元の画像の左上が、時計回りに90度回転して右上になる
            assert img.getpixel((28, 4))[0] > 200
            assert img.getpixel((4, 4))[2] > 200
