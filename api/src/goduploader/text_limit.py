"""極端に長い文字列が保存され、それを表示するページが使えなくなることへの対策"""

# DBの定義 (VARCHAR(255)) と揃えた上限。SQLiteは長さを検証しないので、アプリケーションで検証する
MAX_NAME_LENGTH = 255

# 作品の説明文とコメントの上限
MAX_TEXT_LENGTH = 10_000


class TextTooLongError(Exception):
    pass


def validate_length(label: str, value: str, max_length: int) -> None:
    # エラーメッセージが長くならないよう、入力された値は含めない
    if len(value) > max_length:
        raise TextTooLongError(f"{label}は{max_length}文字以内で入力してください")
