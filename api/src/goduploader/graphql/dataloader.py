from typing import Type, TypeVar

from goduploader.db import session
from goduploader.model import Account, Artwork, Illust
from promise import Promise
from promise.dataloader import DataLoader

LoaderT = TypeVar("LoaderT", bound=DataLoader)


class AccountLoader(DataLoader):
    def batch_load_fn(self, keys):
        accounts = {
            account.id: account
            for account in session.query(Account).filter(
                Account.id.in_([k for k in keys])
            )
        }
        return Promise.resolve([accounts.get(account_id) for account_id in keys])


class ArtworkLoader(DataLoader):
    def batch_load_fn(self, keys):
        artworks = {
            artwork.id: artwork
            for artwork in session.query(Artwork).filter(
                Artwork.id.in_([k for k in keys])
            )
        }
        return Promise.resolve([artworks.get(artwork_id) for artwork_id in keys])


class IllustLoader(DataLoader):
    def batch_load_fn(self, keys):
        illust_by_id = {
            illust.id: illust
            for illust in session.query(Illust).filter(Illust.id.in_([k for k in keys]))
        }
        return Promise.resolve([illust_by_id.get(illust_id) for illust_id in keys])


def get_loader(info, loader_class: Type[LoaderT]) -> LoaderT:
    """リクエストごとに1つだけ作られるDataLoaderを返す

    DataLoaderは読み込んだ結果をキャッシュし続けるので、モジュール変数などに置いて
    複数のリクエストで使い回すと、更新前の古いデータを返してしまう
    """
    context = info.context
    if context is None:
        # Webアプリケーションではリクエストが必ず入っているのでここは通らないはず
        return loader_class()

    loaders = getattr(context, "dataloaders", None)
    if loaders is None:
        loaders = context.dataloaders = {}
    if loader_class not in loaders:
        loaders[loader_class] = loader_class()
    return loaders[loader_class]
