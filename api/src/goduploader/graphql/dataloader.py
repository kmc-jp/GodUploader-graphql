from typing import List, Optional, Type, TypeVar

import strawberry
from goduploader.db import session
from goduploader.model import Account, Artwork, Illust
from strawberry.dataloader import DataLoader

LoaderT = TypeVar("LoaderT", bound=DataLoader)


def _load_by_ids(model, ids: List[int]) -> list:
    rows = {row.id: row for row in session.query(model).filter(model.id.in_(ids))}
    return [rows.get(id) for id in ids]


class AccountLoader(DataLoader[int, Optional[Account]]):
    def __init__(self):
        super().__init__(load_fn=self._load)

    @staticmethod
    async def _load(keys: List[int]) -> List[Optional[Account]]:
        return _load_by_ids(Account, keys)


class ArtworkLoader(DataLoader[int, Optional[Artwork]]):
    def __init__(self):
        super().__init__(load_fn=self._load)

    @staticmethod
    async def _load(keys: List[int]) -> List[Optional[Artwork]]:
        return _load_by_ids(Artwork, keys)


class IllustLoader(DataLoader[int, Optional[Illust]]):
    def __init__(self):
        super().__init__(load_fn=self._load)

    @staticmethod
    async def _load(keys: List[int]) -> List[Optional[Illust]]:
        return _load_by_ids(Illust, keys)


def get_loader(info: strawberry.Info, loader_class: Type[LoaderT]) -> LoaderT:
    """リクエストごとに1つだけ作られるDataLoaderを返す"""
    loaders = info.context.dataloaders
    if loader_class not in loaders:
        loaders[loader_class] = loader_class()
    return loaders[loader_class]
