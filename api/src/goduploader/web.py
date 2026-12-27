from dotenv import find_dotenv, load_dotenv
from goduploader.config import app_config

load_dotenv(find_dotenv())

import time

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from goduploader.csrf import (
    CrossOriginRequestError,
    origin_from_url,
    require_same_origin,
)
from goduploader.graphql.schema import schema
from goduploader.graphql.view import GraphQLRouter

# リクエスト全体の大きさの上限。本番のnginxのclient_max_body_sizeと揃えること
MAX_BODY_SIZE = 40 * 1024 * 1024

app = FastAPI(
    debug=app_config.debug,
    max_body_size=MAX_BODY_SIZE,
    # REST APIのドキュメントは公開しない
    openapi_url=None,
    redirect_slashes=False,
)

RELOADED_AT = int(time.time())


@app.middleware("http")
async def add_x_revision_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Revision"] = str(RELOADED_AT)
    return response


@app.exception_handler(CrossOriginRequestError)
async def reject_cross_origin_request(request: Request, exc: CrossOriginRequestError):
    return JSONResponse({"errors": [{"message": str(exc)}]}, status_code=403)


@app.get("/api/ping")
async def ping():
    return {"ok": True}


app.include_router(
    GraphQLRouter(
        schema,
        path="/api/graphql",
        graphql_ide="graphiql" if app_config.debug else None,
        allow_queries_via_get=app_config.debug,
        # サブスクリプションは提供していないので、WebSocketなどでの接続は受け付けない
        subscription_protocols=(),
        # CSRF対策は require_same_origin で行っている
        multipart_uploads_enabled=True,
        dependencies=[
            Depends(require_same_origin(origin_from_url(app_config.base_url)))
        ],
    )
)

app.mount(
    "/public",
    # 画像の保存先がシンボリックリンクになっていても配信できるようにする
    StaticFiles(directory=app_config.public_folder, follow_symlink=True),
)
