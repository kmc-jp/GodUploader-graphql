import asyncio

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from goduploader.db import session
from goduploader.graphql.context import Context
from goduploader.model import Account
from strawberry.fastapi import GraphQLRouter as BaseGraphQLRouter
from strawberry.types import ExecutionResult


class GraphQLRouter(BaseGraphQLRouter):
    """GraphQLのクエリを、リクエストごとに別のスレッドで実行するルーター

    リゾルバはDBや外部サービスへのアクセス、画像の変換を同期的に行うので、サーバーの
    イベントループで実行すると、終わるまで他のリクエストを処理できなくなる。
    また、DBのセッション (goduploader.db.session) はスレッドごとに作られるため、
    同時に処理しているリクエストの間で共有されてしまう。
    """

    def is_request_allowed(self, request) -> bool:
        return request.method == "POST" or (
            request.method == "GET" and self.allow_queries_via_get
        )

    async def execute_single(self, request: Request, **kwargs) -> ExecutionResult:
        return await run_in_threadpool(self._execute_in_thread, request, **kwargs)

    def _execute_in_thread(self, request: Request, **kwargs) -> ExecutionResult:
        # DBのセッションを使う処理は、ユーザーの取得から後始末まで全て同じスレッドで行う
        try:
            kmcid = request.headers.get("X-Forwarded-User")
            kwargs["context"] = Context(user=Account.find_or_create_by_kmcid(kmcid))
            # 非同期のリゾルバ (DataLoader) は、このスレッドのイベントループで動かす
            return asyncio.run(super().execute_single(request=request, **kwargs))
        finally:
            session.remove()
