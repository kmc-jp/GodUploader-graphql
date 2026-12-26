from dotenv import find_dotenv, load_dotenv
from flask.wrappers import Response
from goduploader.config import app_config
from goduploader.model.account import Account

load_dotenv(find_dotenv())

import time

from flask import Flask, request
from goduploader.csrf import origin_from_url, require_same_origin
from goduploader.db import session
from goduploader.graphql.schema import schema
from graphene_file_upload.flask import FileUploadGraphQLView

app = Flask(
    __name__,
    static_folder=app_config.public_folder,
)
app.debug = app_config.debug

RELOADED_AT = int(time.time())


@app.before_request
def load_user():
    kmcid = request.headers.get("X-Forwarded-User")
    request.user = Account.find_or_create_by_kmcid(kmcid)


@app.route("/api/ping")
def ping():
    return {"ok": True}


@app.after_request
def add_x_revision_header(response: Response):
    response.headers.add("X-Revision", RELOADED_AT)
    return response


app.add_url_rule(
    "/api/graphql",
    view_func=require_same_origin(origin_from_url(app_config.base_url))(
        FileUploadGraphQLView.as_view(
            "graphql",
            schema=schema,
            graphiql=app.debug,
        )
    ),
    methods=["GET", "POST"] if app.debug else ["POST"],
)


@app.teardown_appcontext
def shutdown_sessions(exception=None):
    session.remove()
