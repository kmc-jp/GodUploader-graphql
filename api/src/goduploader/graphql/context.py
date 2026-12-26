from dataclasses import dataclass, field
from typing import Optional

from goduploader.model import Account
from strawberry.dataloader import DataLoader


@dataclass
class Context:
    """リクエストごとに1つ作られ、リゾルバから info.context で参照できる値"""

    user: Optional[Account] = None

    # DataLoaderは読み込んだ結果をキャッシュし続けるので、モジュール変数などに置いて
    # 複数のリクエストで使い回すと、更新前の古いデータを返してしまう
    dataloaders: dict[type[DataLoader], DataLoader] = field(default_factory=dict)
