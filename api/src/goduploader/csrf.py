"""他のサイトのページからAPIにリクエストを送信される攻撃 (CSRF) への対策"""

from urllib.parse import urlsplit

from starlette.requests import HTTPConnection

DEFAULT_PORTS = {"http": 80, "https": 443}
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class CrossOriginRequestError(Exception):
    def __init__(self):
        super().__init__("Cross-origin request rejected")


def origin_from_url(url: str) -> str:
    """URLのオリジンを、ブラウザがOriginヘッダで送る形式 (scheme://host[:port]) で返す"""
    parts = urlsplit(url)
    if parts.scheme not in DEFAULT_PORTS or not parts.hostname:
        raise ValueError(f"BASE_URL must be an absolute http(s) URL: {url!r}")

    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    if parts.port is None or parts.port == DEFAULT_PORTS[parts.scheme]:
        return f"{parts.scheme}://{host}"
    return f"{parts.scheme}://{host}:{parts.port}"


def is_same_origin_request(req: HTTPConnection, app_origin: str) -> bool:
    # ブラウザが付与するヘッダで、ページのJavaScriptからは変更できない
    # same-site (別のサブドメイン) からのリクエストも許可しない
    site = req.headers.get("Sec-Fetch-Site")
    if site is not None:
        return site == "same-origin"

    # Sec-Fetch-Siteに対応していないブラウザや、ブラウザ以外のクライアント
    return req.headers.get("Origin") == app_origin


def require_same_origin(app_origin: str):
    """同一オリジンからのリクエストでなければ CrossOriginRequestError を投げる依存性を返す"""

    # HTTPConnectionで受け取ることで、WebSocketの接続要求も検証の対象にする
    async def dependency(connection: HTTPConnection) -> None:
        if connection.scope.get(
            "method"
        ) not in SAFE_METHODS and not is_same_origin_request(connection, app_origin):
            raise CrossOriginRequestError()

    return dependency
