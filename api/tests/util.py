import asyncio

from faker import Faker
from goduploader.db import session
from goduploader.graphql.context import Context
from goduploader.model import Account, Artwork, Illust, Tag

fake = Faker()


class GraphQLClient:
    """HTTPを介さずにGraphQLのクエリを実行し、レスポンスのJSONと同じ形式の結果を返す"""

    def __init__(self, schema):
        self.schema = schema

    def execute(self, query, variables=None, context=None):
        result = asyncio.run(
            self.schema.execute(
                query,
                variable_values=variables,
                context_value=context or Context(),
            )
        )
        response = {"data": result.data}
        if result.errors:
            response["errors"] = [error.formatted for error in result.errors]
        return response


def mock_context(kmcid=None):
    return Context(user=Account.find_or_create_by_kmcid(kmcid))


def create_account(**args):
    if "kmcid" not in args:
        args["kmcid"] = fake.user_name()

    if "name" not in args:
        args["name"] = fake.name()

    account = Account(**args)
    session.add(account)
    session.commit()

    return account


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
    artwork.update_tag_relation(tags)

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
