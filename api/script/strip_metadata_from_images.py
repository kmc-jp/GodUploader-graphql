"""
投稿済みの画像から、撮影場所などの表示に必要のない情報を取り除くスクリプト

画像の向きが反映されていない (横倒しなどになっている) サムネイルとWebPも作り直す。
何度実行してもよい。ファイルを書き換えるので、--execute の前に public フォルダをバックアップしておくこと

    poetry run python script/strip_metadata_from_images.py --dry-run
    poetry run python script/strip_metadata_from_images.py --execute
"""
import argparse
import hashlib
import imghdr
import os
import shutil
import sys
import tempfile
import warnings
from collections import Counter
from io import BytesIO
from pathlib import Path
from typing import List, Optional

from dotenv import find_dotenv, load_dotenv
from goduploader.config import app_config
from goduploader.image.metadata import strip_metadata
from goduploader.image.thumbnail import generate_thumbnail
from goduploader.image.webp import generate_webp
from PIL import ExifTags, Image, ImageSequence

EXTENSIONS = {"gif", "png", "jpeg"}


def strip_metadata_from_images(dry_run: bool) -> Counter:
    """処理した件数を返す。dry_run なら、書き換える対象を調べて表示するだけで何も書き換えない"""
    public = Path(app_config.public_folder)
    counts: Counter = Counter()

    # 向きは元の画像を見て判断するので、サムネイルとWebPを先に作り直す
    illusts = _list_files(public / "illusts")
    stems = Counter(path.stem for path in illusts)
    regenerated: List[Path] = []
    for path in illusts:
        with _report_error(path, counts):
            regenerated += _regenerate_rotated(
                path, public, stems[path.stem] > 1, dry_run, counts
            )

    # 古いサムネイルには、元の画像のコメントが残っていることがある
    # (作り直したものには残らないので除く。dry-runの結果を実際の結果と揃えるためでもある)
    thumbnails = [p for p in _list_files(public / "thumbnail") if p not in regenerated]
    for path in illusts + thumbnails:
        with _report_error(path, counts):
            _strip(path, dry_run, counts)

    return counts


def _list_files(directory: Path) -> List[Path]:
    return sorted(p for p in directory.iterdir() if p.is_file() and not p.is_symlink())


class _report_error:
    """1つのファイルの処理に失敗しても、表示して次のファイルに進む"""

    def __init__(self, path: Path, counts: Counter):
        self.path = path
        self.counts = counts

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc is None or not isinstance(exc, Exception):
            return False
        self.counts["失敗"] += 1
        print(f"失敗: {_display_name(self.path)}: {exc!r}", file=sys.stderr)
        return True


def _strip(path: Path, dry_run: bool, counts: Counter) -> None:
    content = path.read_bytes()
    ext = imghdr.what(None, content)
    if ext not in EXTENSIONS:
        counts["対象外の形式"] += 1
        return

    counts["確認した画像"] += 1
    stripped = strip_metadata(content, ext)
    if stripped == content:
        return

    if not _is_same_image(content, stripped):
        raise Exception("情報を取り除くと画像が変わってしまうため、書き換えません")

    has_location = _has_location(content)
    if not dry_run:
        _replace(path, stripped)

    counts["情報を取り除く画像"] += 1
    if has_location:
        counts["うち位置情報を含む画像"] += 1
    print(f"情報を取り除く: {_display_name(path)}" + (" (位置情報あり)" if has_location else ""))


def _regenerate_rotated(
    path: Path, public: Path, is_webp_shared: bool, dry_run: bool, counts: Counter
) -> List[Path]:
    """向きが反映されていないサムネイルとWebPを作り直し、作り直したファイルを返す"""
    content = path.read_bytes()
    ext = imghdr.what(None, content)
    if ext not in {"png", "jpeg"}:
        return []
    with Image.open(BytesIO(content)) as img:
        if img.getexif().get(ExifTags.Base.Orientation, 1) not in range(2, 9):
            return []

    with tempfile.TemporaryDirectory() as tmpdir:
        # アップロード時と同じく、情報を取り除いた画像から作る
        source = Path(tmpdir) / path.name
        source.write_bytes(strip_metadata(content, ext))

        thumbnail = Path(tmpdir) / f"thumbnail{path.suffix}"
        generate_thumbnail(str(source), str(thumbnail))
        targets = [(thumbnail, public / "thumbnail" / path.name)]

        if is_webp_shared:
            # 拡張子だけが違う画像は同じWebPを共有しているので、別の画像で上書きしてしまわないようにする
            counts["WebPを作り直せない画像"] += 1
            print(f"WebPを別の画像と共有しているため作り直さない: {_display_name(path)}")
        else:
            webp = Path(tmpdir) / "image.webp"
            generate_webp(str(source), str(webp))
            targets.append((webp, public / "webp" / f"{path.stem}.webp"))

        regenerated = []
        for generated, target in targets:
            new_content = generated.read_bytes()
            if target.exists() and target.read_bytes() == new_content:
                continue
            if not dry_run:
                _replace(target, new_content, mode_from=path)
            counts["作り直すサムネイル・WebP"] += 1
            print(f"作り直す: {_display_name(target)}")
            regenerated.append(target)
        return regenerated


def _is_same_image(before: bytes, after: bytes) -> bool:
    frames_before = _frame_hashes(before)
    # スマートフォンの画像の後ろに付いている、表示されない別の画像は取り除かれる
    with Image.open(BytesIO(before)) as img:
        if img.format == "MPO":
            frames_before = frames_before[:1]
    return frames_before == _frame_hashes(after)


def _frame_hashes(content: bytes) -> List[tuple]:
    with Image.open(BytesIO(content)) as img:
        return [
            (
                frame.size,
                frame.mode,
                hashlib.sha256(frame.tobytes()).digest(),
                frame.info.get("duration"),
                frame.info.get("icc_profile"),
            )
            for frame in ImageSequence.Iterator(img)
        ]


def _has_location(content: bytes) -> bool:
    with Image.open(BytesIO(content)) as img:
        try:
            return bool(img.getexif().get_ifd(ExifTags.IFD.GPSInfo))
        except Exception:
            return False


def _replace(path: Path, content: bytes, mode_from: Optional[Path] = None) -> None:
    """途中で止まっても壊れたファイルが残らないように、別のファイルに書いてから置き換える"""
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, prefix=".strip-metadata-")
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(content)
        shutil.copymode(path if path.exists() else mode_from or path, tmp_path)
        os.replace(tmp_path, path)
    except BaseException:
        os.unlink(tmp_path)
        raise


def _display_name(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="投稿済みの画像から、撮影場所などの表示に必要のない情報を取り除く"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--dry-run", action="store_true", help="対象を表示するだけで、何も書き換えない"
    )
    mode.add_argument("--execute", action="store_true", help="実際に書き換える")
    args = parser.parse_args()

    load_dotenv(find_dotenv())
    print(f"対象のフォルダ: {Path(app_config.public_folder).resolve()}\n")

    # 大きな画像を開いたときの警告は、結果が読みにくくなるので表示しない
    warnings.simplefilter("ignore", Image.DecompressionBombWarning)

    counts = strip_metadata_from_images(dry_run=args.dry_run)

    print("\n=== " + ("dry-run (何も書き換えていません)" if args.dry_run else "完了") + " ===")
    for name, count in counts.items():
        print(f"{name}: {count}")
    if counts["失敗"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
