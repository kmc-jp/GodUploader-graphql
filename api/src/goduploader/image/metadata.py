"""画像に埋め込まれた撮影場所や機種などの情報が、公開されてしまうことへの対策"""

import re
from io import BytesIO
from typing import Iterator, Tuple
from zlib import crc32

from PIL import ExifTags, Image

# 表示に必要なものだけを残す。知らない種類の情報は取り除かれる
_PNG_CHUNKS = {
    *(b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"bKGD", b"pHYs", b"sBIT"),
    *(b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"cICP", b"mDCV", b"cLLI"),
    *(b"acTL", b"fcTL", b"fdAT"),
}
_JPEG_APP_SEGMENTS = (
    (0xE0, b"JFIF\0"),
    (0xE2, b"ICC_PROFILE\0"),
    (0xEE, b"Adobe"),
)
_GIF_APPLICATIONS = {b"NETSCAPE2.0", b"ANIMEXTS1.0", b"ICCRGBG1012"}

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# 画素のデータに現れる FF 00 と FF D0〜D7 (RST) は、セグメントの区切りではない
_JPEG_MARKER = re.compile(rb"\xff([^\x00\xd0-\xd7\xff])")


def strip_metadata(content: bytes, ext: str) -> bytes:
    """画質を変えずに、画像から表示に必要のない情報を取り除く

    画素のデータには手を加えない。画像の向きは表示に必要なので残す
    """
    if ext == "jpeg":
        return b"".join(_strip_jpeg(content, _orientation_exif(content)))
    if ext == "png":
        return b"".join(_strip_png(content, _orientation_exif(content)))
    if ext == "gif":
        return b"".join(_strip_gif(content))
    raise ValueError(f"Unknown image type: {ext}")


def _orientation_exif(content: bytes) -> Tuple[int, bytes]:
    """画像の向きと、向きだけを含むEXIFを返す"""
    try:
        with Image.open(BytesIO(content), formats=["PNG", "JPEG"]) as img:
            orientation = img.getexif().get(ExifTags.Base.Orientation)
    except Exception:
        # EXIFが壊れていても、画像は表示できることがある
        orientation = None
    if orientation not in range(1, 9):
        orientation = 1

    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = orientation
    return orientation, exif.tobytes()


def _strip_jpeg(content: bytes, orientation_exif: Tuple[int, bytes]) -> Iterator[bytes]:
    orientation, exif = orientation_exif
    yield content[:2]

    # 先頭がJFIFでもEXIFでもないと、ダウンロードした画像を再びアップロードしたときに
    # imghdrがJPEGと判定できないので、JFIFがなければ向きが標準でもEXIFを付ける
    has_jfif = content[2:4] == b"\xff\xe0" and content[6:11] == b"JFIF\0"
    exif_segment = b"\xff\xe1" + (len(exif) + 2).to_bytes(2) + exif
    if not has_jfif:
        yield exif_segment

    pos = 2
    while match := _JPEG_MARKER.search(content, pos):
        marker = match[1][0]
        start, pos = match.span()
        if marker == 0xD9:
            # 終端より後ろには、EXIFを含む別の画像などが付いていることがある
            yield content[start:pos]
            return

        pos += int.from_bytes(content[pos : pos + 2])
        if marker == 0xDA:
            # 画素のデータは、次のセグメントまで続く
            next_match = _JPEG_MARKER.search(content, pos)
            pos = next_match.start() if next_match else len(content)

        if _is_jpeg_segment_needed(marker, content[start + 4 : start + 20]):
            yield content[start:pos]
        if start == 2 and has_jfif and orientation != 1:
            yield exif_segment


def _is_jpeg_segment_needed(marker: int, data: bytes) -> bool:
    if 0xE0 <= marker <= 0xEF:
        return any(
            marker == app and data.startswith(name) for app, name in _JPEG_APP_SEGMENTS
        )
    return marker != 0xFE  # コメント


def _strip_png(content: bytes, orientation_exif: Tuple[int, bytes]) -> Iterator[bytes]:
    orientation, exif = orientation_exif
    yield _PNG_SIGNATURE

    pos = len(_PNG_SIGNATURE)
    while pos < len(content):
        start = pos
        name = content[start + 4 : start + 8]
        pos += int.from_bytes(content[start : start + 4]) + 12
        if name in _PNG_CHUNKS:
            yield content[start:pos]
        if name == b"IHDR" and orientation != 1:
            yield _png_chunk(b"eXIf", exif.removeprefix(b"Exif\0\0"))
        if name == b"IEND":
            return


def _png_chunk(name: bytes, data: bytes) -> bytes:
    return len(data).to_bytes(4) + name + data + crc32(name + data).to_bytes(4)


def _strip_gif(content: bytes) -> Iterator[bytes]:
    pos = 13 + _gif_color_table_size(content[10])
    yield content[:pos]

    while pos < len(content):
        start = pos
        block = content[start]
        if block == 0x2C:  # 画像
            if start + 10 > len(content):
                break
            pos += 11 + _gif_color_table_size(content[start + 9])
            pos = _skip_gif_sub_blocks(content, pos)
            yield content[start:pos]
        elif block == 0x21:  # 拡張
            label = content[start + 1 : start + 2]
            application = content[start + 3 : start + 14]
            pos = _skip_gif_sub_blocks(content, start + 2)
            if label != b"\xfe" and (
                label != b"\xff" or application in _GIF_APPLICATIONS
            ):
                yield content[start:pos]
        elif block == 0x3B:  # 終端
            break
        else:
            pos += 1
    yield b"\x3b"


def _gif_color_table_size(flags: int) -> int:
    return 3 * 2 ** ((flags & 0b111) + 1) if flags & 0x80 else 0


def _skip_gif_sub_blocks(content: bytes, pos: int) -> int:
    while pos < len(content) and content[pos] != 0:
        pos += content[pos] + 1
    return pos + 1
