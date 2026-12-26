import asyncio

from goduploader.db import Session
from goduploader.graphql.context import Context
from goduploader.graphql.dataloader import AccountLoader, ArtworkLoader, IllustLoader
from tests.util import create_account, create_artwork, create_illust


def load(loader_class, id):
    async def _load():
        async with Session() as session:
            return await loader_class(Context(session)).load(id)

    return asyncio.run(_load())


def test_account_loader():
    account = create_account()

    assert load(AccountLoader, account.id).id == account.id


def test_artwork_loader():
    artwork = create_artwork()

    assert load(ArtworkLoader, artwork.id).id == artwork.id


def test_illust_loader():
    illust = create_illust(create_artwork())

    assert load(IllustLoader, illust.id).id == illust.id
