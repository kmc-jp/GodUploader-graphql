from typing import Any, List, Optional, Type, TypeVar

import strawberry
from goduploader.graphql.context import Context
from goduploader.model import Account, Artwork, Illust
from sqlalchemy import inspect, select
from sqlalchemy.orm import InstrumentedAttribute, selectinload
from strawberry.dataloader import DataLoader

LoaderT = TypeVar("LoaderT", bound=DataLoader)


async def _load_by_ids(context: Context, model, ids: List[int]) -> list:
    async with context.db() as session:
        rows = await session.scalars(select(model).where(model.id.in_(ids)))
        row_by_id = {row.id: row for row in rows}
    return [row_by_id.get(id) for id in ids]


class AccountLoader(DataLoader[int, Optional[Account]]):
    def __init__(self, context: Context):
        super().__init__(load_fn=self._load)
        self.context = context

    async def _load(self, keys: List[int]) -> List[Optional[Account]]:
        return await _load_by_ids(self.context, Account, keys)


class ArtworkLoader(DataLoader[int, Optional[Artwork]]):
    def __init__(self, context: Context):
        super().__init__(load_fn=self._load)
        self.context = context

    async def _load(self, keys: List[int]) -> List[Optional[Artwork]]:
        return await _load_by_ids(self.context, Artwork, keys)


class IllustLoader(DataLoader[int, Optional[Illust]]):
    def __init__(self, context: Context):
        super().__init__(load_fn=self._load)
        self.context = context

    async def _load(self, keys: List[int]) -> List[Optional[Illust]]:
        return await _load_by_ids(self.context, Illust, keys)


def get_loader(info: strawberry.Info, loader_class: Type[LoaderT]) -> LoaderT:
    """リクエストごとに1つだけ作られるDataLoaderを返す"""
    loaders = info.context.dataloaders
    if loader_class not in loaders:
        loaders[loader_class] = loader_class(info.context)
    return loaders[loader_class]


class RelationLoader(DataLoader[Any, None]):
    """複数の親が持つ同じリレーションを、まとめて読み込んで親の属性に設定するDataLoader"""

    def __init__(self, context: Context, relation: InstrumentedAttribute):
        # commitで破棄されたリレーションを読み込み直せるよう、キャッシュしない
        super().__init__(load_fn=self._load, cache=False)
        self.context = context
        self.relation = relation

    async def _load(self, parents: List[Any]) -> List[None]:
        model = self.relation.class_
        async with self.context.db() as session:
            # セッションには既に親のモデルがあるので、未取得のリレーションだけが読み込まれる
            await session.scalars(
                select(model)
                .where(model.id.in_([parent.id for parent in parents]))
                .options(selectinload(self.relation))
            )
        return [None] * len(parents)


async def load_relation(
    info: strawberry.Info, parent: Any, relation: InstrumentedAttribute
) -> list:
    """parent のリレーション (Artwork.illusts など) を返す。未取得ならDBから読み込む"""
    # 上限を超えた後は、残りの親のリレーションを読み込まずに終わらせる
    info.context.count_nodes(0)

    if relation.key in inspect(parent).unloaded:
        loaders = info.context.dataloaders
        if relation not in loaders:
            loaders[relation] = RelationLoader(info.context, relation)
        await loaders[relation].load(parent)

    # 中間テーブルに同じ組み合わせの行が複数あっても、1つだけ返す
    nodes = list(dict.fromkeys(getattr(parent, relation.key)))
    info.context.count_nodes(len(nodes))
    return nodes
