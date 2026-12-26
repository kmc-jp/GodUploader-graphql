import asyncio

from flask import Request, Response
from flask.typing import ResponseReturnValue
from goduploader.graphql.context import Context
from strawberry.flask.views import AsyncGraphQLView


class GraphQLView(AsyncGraphQLView):
    """非同期のリゾルバ (DataLoader) を使えるFlaskのビュー

    Flaskの非同期ビューは別のスレッドで実行されるため、スレッドごとに作られるDBの
    セッション (goduploader.db.session) が、リクエストを受け付けたスレッドのものとは
    別になってしまう。同じセッションを使えるよう、リクエストを受け付けたスレッドで
    イベントループを動かす
    """

    def dispatch_request(self) -> ResponseReturnValue:
        return asyncio.run(super().dispatch_request())

    async def get_context(self, request: Request, response: Response) -> Context:
        return Context(user=request.user)
