from typing import Optional

import strawberry
from goduploader.graphql.dataloader import AccountLoader, ArtworkLoader, get_loader
from goduploader.graphql.mapper import mapper
from goduploader.graphql.type.account import Account
from goduploader.graphql.type.artwork import Artwork
from goduploader.model import Comment as CommentModel
from strawberry import relay


@mapper.type(CommentModel)
class Comment(relay.Node):
    # relay.Node が定義するグローバルIDを使う
    __exclude__ = ["id"]

    @strawberry.field
    async def account(
        root: strawberry.Parent[CommentModel], info: strawberry.Info
    ) -> Optional[Account]:
        return await get_loader(info, AccountLoader).load(root.account_id)

    @strawberry.field
    async def artwork(
        root: strawberry.Parent[CommentModel], info: strawberry.Info
    ) -> Optional[Artwork]:
        return await get_loader(info, ArtworkLoader).load(root.artwork_id)
