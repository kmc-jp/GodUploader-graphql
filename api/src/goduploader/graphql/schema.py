import strawberry
from goduploader.graphql.mapper import mapper
from goduploader.graphql.type.mutation import Mutation
from goduploader.graphql.type.query import Query
from strawberry.schema.config import StrawberryConfig

mapper.finalize()

schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
    config=StrawberryConfig(
        # デフォルトでは一度に100件までしか取得できず、件数を指定しなかったときも100件で打ち切られる。
        # 全件取得しているクエリがあるので、GraphQLのIntの最大値を指定して実質的に無制限にする
        relay_max_results=2**31 - 1,
    ),
)
