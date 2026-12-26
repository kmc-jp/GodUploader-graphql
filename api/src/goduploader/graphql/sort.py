"""モデルのカラムからソート順を表すenumを作る"""

from enum import Enum
from typing import Any, Iterable, List, Optional, Type

import strawberry
from sqlalchemy import inspect
from sqlalchemy.orm import Query


def create_sort_enum(model: Any, exclude: Iterable[str] = ()) -> Type[Enum]:
    """ID_ASC, ID_DESC のように、カラムごとに昇順・降順の値を持つenumを作る"""
    name = f"{model.__name__}SortEnum"
    members = {
        f"{key}_{direction}".upper(): (key, direction)
        for key in inspect(model).columns.keys()
        if key not in exclude
        for direction in ("asc", "desc")
    }
    return strawberry.enum(Enum(name, members), name=name)


def apply_sort(query: Query, model: Any, sort: Optional[List[Optional[Enum]]]) -> Query:
    for item in sort or []:
        if item is None:
            continue
        key, direction = item.value
        query = query.order_by(getattr(getattr(model, key), direction)())
    return query
