from fastapi import Request
from goduploader.db import Session
from goduploader.graphql.context import Context
from goduploader.model import Account
from strawberry.fastapi import GraphQLRouter as BaseGraphQLRouter
from strawberry.types import ExecutionResult


class GraphQLRouter(BaseGraphQLRouter):
    """GraphQLのクエリを、リクエストごとに別のDBセッションで実行するルーター

    クエリはサーバーのイベントループで実行されるので、画像の変換や同期的なライブラリの
    呼び出しのように時間のかかる処理は、asyncio.to_thread などで別のスレッドに逃がすこと。
    """

    def is_request_allowed(self, request) -> bool:
        return request.method == "POST" or (
            request.method == "GET" and self.allow_queries_via_get
        )

    async def execute_single(self, request: Request, **kwargs) -> ExecutionResult:
        kmcid = request.headers.get("X-Forwarded-User")
        async with Session() as session:
            user = await Account.find_or_create_by_kmcid(session, kmcid)
            kwargs["context"] = Context(session, user=user)
            return await super().execute_single(request=request, **kwargs)
