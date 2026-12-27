from PIL import Image, ImageOps, ImageSequence


def generate_webp(illust_path, thumbnail_path):
    if _is_gif(illust_path):
        _generate_animated_webp(illust_path, thumbnail_path)
    else:
        _generate_normal_webp(illust_path, thumbnail_path)


def _is_gif(illust_path: str):
    return illust_path.lower().endswith(".gif")


def _generate_normal_webp(illust_path, webp_path):
    with Image.open(illust_path) as img:
        # EXIFは保存されないので、向きを画素に反映しておく
        ImageOps.exif_transpose(img, in_place=True)
        img.save(webp_path, format="webp", lossless=True)


def _generate_animated_webp(illust_path, webp_path):
    # アニメーションGIFをアニメーションWebPとして保存する。
    # 全フレームを展開して持つと大量のメモリを使うので、先にdurationだけを収集しておき、
    # save_all=Trueで元の画像を渡して、Pillowに1フレームずつ読み込ませる。
    with Image.open(illust_path) as img:
        durations = [
            frame.info.get("duration", 100) for frame in ImageSequence.Iterator(img)
        ]
        img.seek(0)

        img.save(
            webp_path,
            format="webp",
            save_all=True,
            lossless=True,
            duration=durations,
            loop=img.info.get("loop", 0),
        )
