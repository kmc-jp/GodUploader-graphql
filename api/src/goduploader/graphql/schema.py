from typing import List, Optional

import strawberry
from goduploader.graphql.limit import (
    MAX_ALIASES,
    MAX_DEPTH,
    MAX_TOKENS,
    QueryTooLargeError,
)
from goduploader.graphql.mapper import mapper
from goduploader.graphql.type.mutation import Mutation
from goduploader.graphql.type.query import Query
from graphql import GraphQLError
from strawberry.extensions import (
    MaxAliasesLimiter,
    MaxTokensLimiter,
    QueryDepthLimiter,
)
from strawberry.schema.config import StrawberryConfig
from strawberry.types import ExecutionResult

mapper.finalize()


def _find_too_large_error(
    errors: Optional[List[GraphQLError]],
) -> Optional[GraphQLError]:
    for error in errors or []:
        if isinstance(error.original_error, QueryTooLargeError):
            return error
    return None


class Schema(strawberry.Schema):
    """件数の上限を超えたときに、結果とログに含めるエラーを1件だけにするスキーマ

    上限を超えると、残りの全てのリゾルバが同じエラーになり、数千件に達することがある
    """

    def process_errors(self, errors, execution_context=None) -> None:
        error = _find_too_large_error(errors)
        super().process_errors([error] if error else errors, execution_context)

    async def execute(self, *args, **kwargs) -> ExecutionResult:
        result = await super().execute(*args, **kwargs)
        if error := _find_too_large_error(result.errors):
            result.data = None
            result.errors = [error]
        return result


schema = Schema(
    query=Query,
    mutation=Mutation,
    extensions=[
        lambda: MaxTokensLimiter(max_token_count=MAX_TOKENS),
        lambda: MaxAliasesLimiter(max_alias_count=MAX_ALIASES),
        lambda: QueryDepthLimiter(max_depth=MAX_DEPTH),
    ],
    config=StrawberryConfig(
        # デフォルトでは一度に100件までしか取得できず、件数を指定しなかったときも100件で打ち切られる。
        # 全件取得しているクエリがあるので、GraphQLのIntの最大値を指定して実質的に無制限にする。
        # 1リクエストで返す件数の合計は Context.count_nodes で制限している
        relay_max_results=2**31 - 1,
    ),
)
