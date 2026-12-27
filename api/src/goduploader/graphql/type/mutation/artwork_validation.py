from typing import List

from goduploader.model import Tag
from goduploader.text_limit import MAX_NAME_LENGTH, MAX_TEXT_LENGTH, validate_length

# 1つの作品に付けられるタグの数の上限
MAX_TAGS = 100

# 一度にアップロードできる画像の枚数の上限
MAX_FILES = 100


def validate_file_count(count: int) -> None:
    if count > MAX_FILES:
        raise Exception(f"一度にアップロードできる画像は{MAX_FILES}枚までです")


def validate_artwork_texts(title: str, caption: str, tags: List[str]) -> None:
    """作品のタイトル・説明文・タグを検証する。画像を保存する前に呼び出すこと"""
    validate_length("タイトル", title, MAX_NAME_LENGTH)
    validate_length("キャプション", caption, MAX_TEXT_LENGTH)

    if len(tags) > MAX_TAGS:
        raise Exception(f"タグは{MAX_TAGS}個まで付けられます")
    for tag in tags:
        Tag.validate_name(tag)
