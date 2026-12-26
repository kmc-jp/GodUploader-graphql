"""本番環境と同じように、WSGIのアプリケーションとして呼び出したときのテスト"""

import json
import threading
from io import BytesIO
from pathlib import Path
from wsgiref.util import setup_testing_defaults

from script.passenger_wsgi import application
from tests.util import create_account

DATA_DIR = Path(__file__).parent.parent / "data"


def request(method, path, body=b"", content_type="application/json", kmcid=None):
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "CONTENT_TYPE": content_type,
        "CONTENT_LENGTH": str(len(body)),
        "HTTP_SEC_FETCH_SITE": "same-origin",
        "wsgi.input": BytesIO(body),
    }
    if kmcid is not None:
        environ["HTTP_X_FORWARDED_USER"] = kmcid
    setup_testing_defaults(environ)

    responses = []

    def start_response(status, headers, exc_info=None):
        responses.append(status)

    content = b"".join(application(environ, start_response))
    assert responses == ["200 OK"], content
    return content


def post_graphql(query, kmcid):
    body = json.dumps({"query": query}).encode()
    result = json.loads(request("POST", "/api/graphql", body, kmcid=kmcid))
    assert "errors" not in result
    return result["data"]


def test_sequential_requests():
    assert json.loads(request("GET", "/api/ping")) == {"ok": True}

    create_account(kmcid="foo", name="old name")
    query = "{ viewer { name } }"
    assert post_graphql(query, "foo") == {"viewer": {"name": "old name"}}
    post_graphql(
        'mutation { updateAccount(input: { name: "new name" }) { account { id } } }',
        "foo",
    )
    assert post_graphql(query, "foo") == {"viewer": {"name": "new name"}}


def test_requests_from_multiple_threads():
    """Passengerがマルチスレッドで動いていても、ユーザーを取り違えずに処理できる"""
    kmcids = [f"user{i}" for i in range(8)]
    for kmcid in kmcids:
        create_account(kmcid=kmcid)
    results = {}

    def run(kmcid):
        results[kmcid] = [
            post_graphql("{ viewer { kmcid } }", kmcid)["viewer"]["kmcid"]
            for _ in range(5)
        ]

    threads = [threading.Thread(target=run, args=(kmcid,)) for kmcid in kmcids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results == {kmcid: [kmcid] * 5 for kmcid in kmcids}


def test_upload_and_static_files():
    operations = {
        "query": """
        mutation ($files: [Upload!]!) {
            uploadArtwork(input: {
                files: $files, title: "title", caption: "", tags: ["tag"], rating: safe
            }) {
                artwork { topIllust { filename } }
            }
        }
        """,
        "variables": {"files": [None]},
    }
    image = (DATA_DIR / "me.png").read_bytes()
    parts = [
        (b'name="operations"', json.dumps(operations).encode()),
        (b'name="map"', json.dumps({"0": ["variables.files.0"]}).encode()),
        (b'name="0"; filename="me.png"', image),
    ]
    body = b"".join(
        b"--boundary\r\nContent-Disposition: form-data; %s\r\n\r\n%s\r\n" % part
        for part in parts
    )
    result = json.loads(
        request(
            "POST",
            "/api/graphql",
            body + b"--boundary--\r\n",
            content_type="multipart/form-data; boundary=boundary",
            kmcid="foo",
        )
    )
    assert "errors" not in result
    filename = result["data"]["uploadArtwork"]["artwork"]["topIllust"]["filename"]
    assert filename.endswith(".png")
