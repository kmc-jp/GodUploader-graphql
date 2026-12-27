import sys
from io import BytesIO
from pathlib import Path

import pytest
from goduploader.config import app_config
from PIL import Image
from script import strip_metadata_from_images as script

SECRET = b"SECRET"


def make_image(orientation=None, format="JPEG", secret=True, color="red"):
    """左上だけ色が違う横長の画像を作る"""
    img = Image.new("RGB", (64, 32), "blue")
    img.paste(color, (0, 0, 16, 16))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    if secret:
        exif[0x010F] = "SECRET camera"
        exif.get_ifd(0x8825).update({1: "N", 2: (35.0, 1.0, 2.0)})
    buf = BytesIO()
    img.save(buf, format=format, exif=exif)
    return buf.getvalue()


def put(path, content):
    path = Path(app_config.public_folder) / path
    path.write_bytes(content)
    path.chmod(0o640)
    return path


def put_illust(name, content, webp=True):
    """向きが反映されていない、古いサムネイルとWebPとともに保存する"""
    path = put(f"illusts/{name}", content)
    with Image.open(path) as img:
        img = Image.frombytes(img.mode, img.size, img.tobytes())
        img.save(Path(app_config.public_folder) / "thumbnail" / name)
        if webp:
            img.save(Path(app_config.public_folder) / "webp" / f"{path.stem}.webp")
    return path


def snapshot():
    return {
        p: (p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_mode)
        for p in Path(app_config.public_folder).rglob("*")
        if p.is_file()
    }


def size(path):
    with Image.open(Path(app_config.public_folder) / path) as img:
        return img.size


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["script", *args])
    script.main()


@pytest.fixture
def images():
    put_illust("rotated.jpeg", make_image(6))
    put_illust("normal.png", make_image(format="PNG"))
    put_illust("clean.png", make_image(format="PNG", secret=False))
    # 古いサムネイルには、元の画像の情報が残っていることがある
    put("thumbnail/rotated.jpeg", make_image(6))
    put("thumbnail/normal.png", make_image(format="PNG"))
    put("illusts/document.pdf", b"%PDF-1.4 SECRET")


def test_dry_run_changes_nothing(images, monkeypatch, capsys):
    before = snapshot()
    run(monkeypatch, "--dry-run")
    assert snapshot() == before

    out = capsys.readouterr().out
    assert "情報を取り除く: illusts/rotated.jpeg (位置情報あり)" in out
    assert "作り直す: thumbnail/rotated.jpeg" in out
    assert "作り直す: webp/rotated.webp" in out
    assert "clean.png" not in out
    assert "何も書き換えていません" in out


def test_execute(images, monkeypatch, capsys):
    before = snapshot()
    run(monkeypatch, "--dry-run")
    dry_run_out = capsys.readouterr().out
    run(monkeypatch, "--execute")
    out = capsys.readouterr().out
    # dry-runで表示した内容の通りに書き換える
    assert out.split("===")[0] == dry_run_out.split("===")[0]
    assert out.split("===")[2] == dry_run_out.split("===")[2]

    after = snapshot()
    assert after.keys() == before.keys(), "一時ファイルが残らない"
    changed = {p.name for p in after if after[p] != before[p]}
    assert changed == {"rotated.jpeg", "rotated.webp", "normal.png"}
    for path, (content, _, mode) in after.items():
        assert path.suffix == ".pdf" or SECRET not in content
        assert mode == before[path][2]
    assert size("illusts/rotated.jpeg") == (64, 32)
    assert size("thumbnail/rotated.jpeg") == (32, 64)
    assert size("webp/rotated.webp") == (32, 64)

    # もう一度実行しても、何も変わらない
    run(monkeypatch, "--execute")
    assert snapshot() == after
    assert "取り除く" not in capsys.readouterr().out


def test_shared_webp_is_not_overwritten(monkeypatch):
    put_illust("1.jpg", make_image(6), webp=False)
    put_illust("1.png", make_image(format="PNG", color="green"))
    webp = Path(app_config.public_folder) / "webp" / "1.webp"
    before = webp.read_bytes()

    run(monkeypatch, "--execute")
    assert webp.read_bytes() == before
    assert size("thumbnail/1.jpg") == (32, 64)


def test_continue_after_failure(images, monkeypatch, capsys):
    broken = put("illusts/a_broken.jpeg", make_image()[:-300])
    before = broken.read_bytes()
    with pytest.raises(SystemExit) as e:
        run(monkeypatch, "--execute")
    assert e.value.code == 1
    assert "失敗: illusts/a_broken.jpeg" in capsys.readouterr().err
    assert broken.read_bytes() == before
    assert size("webp/rotated.webp") == (32, 64)


def test_image_is_kept_if_pixels_would_change(images, monkeypatch):
    before = snapshot()
    monkeypatch.setattr(
        script, "strip_metadata", lambda content, ext: make_image(color="green")
    )
    monkeypatch.setattr(script, "_regenerate_rotated", lambda *args: None)
    with pytest.raises(SystemExit):
        run(monkeypatch, "--execute")
    assert snapshot() == before


@pytest.mark.parametrize("args", [[], ["--dry-run", "--execute"]])
def test_mode_is_required(images, monkeypatch, args):
    before = snapshot()
    with pytest.raises(SystemExit) as e:
        run(monkeypatch, *args)
    assert e.value.code == 2
    assert snapshot() == before
