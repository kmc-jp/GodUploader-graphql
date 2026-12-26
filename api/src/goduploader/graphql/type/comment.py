import graphene
from goduploader.graphql.dataloader import AccountLoader, ArtworkLoader, get_loader
from goduploader.graphql.type.account import Account
from goduploader.graphql.type.artwork import Artwork
from goduploader.model import Comment as CommentModel
from graphene import relay
from graphene_sqlalchemy import SQLAlchemyObjectType


class Comment(SQLAlchemyObjectType):
    class Meta:
        model = CommentModel
        interfaces = (relay.Node,)

    account = graphene.Field(Account)

    def resolve_account(root: CommentModel, info):
        return get_loader(info, AccountLoader).load(root.account_id)

    artwork = graphene.Field(Artwork)

    def resolve_artwork(root: CommentModel, info):
        return get_loader(info, ArtworkLoader).load(root.artwork_id)
