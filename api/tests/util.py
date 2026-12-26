import asyncio

from faker import Faker
from goduploader.db import Session
from goduploader.graphql.context import Context
from goduploader.model import Account, Artwork, Illust, Tag
from tests.db import session

fake = Faker()


class GraphQLClient:
    """HTTPを介さずにGraphQLのクエリを実行し、レスポンスのJSONと同じ形式の結果を返す"""

    def __init__(self, schema):
        self.schema = schema

    def execute(self, query, variables=None, context=None):
        result = asyncio.run(self._execute(query, variables, context))
        # アプリケーションが別のセッションで更新した内容を、テストから参照できるようにする
        session.expire_all()
        response = {"data": result.data}
        if result.errors:
            response["errors"] = [error.formatted for error in result.errors]
        return response

    async def _execute(self, query, variables, context):
        async with Session() as async_session:
            user = None
            if context is not None:
                user = await Account.find_or_create_by_kmcid(
                    async_session, context["kmcid"]
                )
            return await self.schema.execute(
                query,
                variable_values=variables,
                context_value=Context(async_session, user=user),
            )


def mock_context(kmcid=None):
    """GraphQLClient.execute に渡す、リクエストしたユーザーの情報を返す"""
    return {"kmcid": kmcid}


def create_account(**args):
    if "kmcid" not in args:
        args["kmcid"] = fake.user_name()

    if "name" not in args:
        args["name"] = fake.name()

    account = Account(**args)
    session.add(account)
    session.commit()

    return account


def _find_or_create_tags(names):
    return [
        session.query(Tag).filter_by(canonical_name=Tag.canonicalize(name)).first()
        or create_tag(name)
        for name in names
    ]


def create_artwork(**args):
    if "title" not in args:
        args["title"] = fake.text(max_nb_chars=32)

    if "caption" not in args:
        args["caption"] = fake.text(max_nb_chars=200)

    if "account" not in args:
        args["account"] = create_account()

    tags = args.pop("tags", [])
    for idx, tag in enumerate(tags):
        if isinstance(tag, Tag):
            tags[idx] = tag.name

    artwork = Artwork(**args)

    illusts = args.pop("illusts", None)
    if not illusts:
        illusts = [create_illust(artwork=artwork)]

    for illust in illusts:
        artwork.illusts.append(illust)
    for tag in _find_or_create_tags(tags):
        artwork.tags.append(tag)
        tag.artworks_count += 1

    session.add(artwork)
    session.commit()

    args["account"].artworks_count += 1
    session.commit()

    return artwork


def create_illust(artwork, filename=None):
    if not filename:
        filename = fake.file_name(category="image")

    illust = Illust(
        artwork=artwork,
        filename=filename,
    )
    session.add(illust)
    session.commit()

    return illust


def create_tag(name=None):
    if not name:
        name = fake.name()

    canonical_name = Tag.canonicalize(name)
    tag = Tag(canonical_name=canonical_name, name=name)

    session.add(tag)
    session.commit()

    return tag
