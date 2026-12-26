from datetime import datetime
from enum import Enum as PyEnum, auto
from urllib.parse import urljoin

from goduploader.config import app_config
from goduploader.model.account import Account
from goduploader.model.base import Base
from goduploader.model.relation import artwork_tag_relation
from sqlalchemy import Column
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import relationship
from sqlalchemy.sql.schema import ForeignKey, Index
from sqlalchemy.sql.sqltypes import Boolean, DateTime, Enum, Integer, String, Text
from strawberry.relay import to_base64


class ArtworkRatingEnum(str, PyEnum):
    safe = auto()
    r_18 = auto()
    r_18g = auto()


class Artwork(Base):
    __tablename__ = "artwork"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("account.id"), nullable=False)
    title = Column(String(255), nullable=False)
    caption = Column(Text, nullable=False)

    @property
    def artwork_url(self):
        return urljoin(
            app_config.base_url, f"artwork/{to_base64('Artwork', self.id)}"
        )

    rating = Column("rating", Enum(ArtworkRatingEnum), nullable=False, server_default=ArtworkRatingEnum.safe.name)

    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    index_rating_created_at = Index("rating_created_at", rating, created_at)

    @property
    def top_illust(self):
        return self.illusts[0]

    illusts = relationship("Illust", backref="artwork", cascade="all, delete")
    comments = relationship("Comment", backref="artwork", cascade="all, delete")
    likes = relationship("Like", backref="artwork", cascade="all, delete")
    tags = relationship(
        "Tag",
        secondary=artwork_tag_relation,
        back_populates="artworks",
    )

    def user_can_edit(self, user: Account):
        return self.account_id == user.id

    async def update_tag_relation(self, session: AsyncSession, new_tag_names):
        # avoid circular import
        from goduploader.model.tag import Tag

        # タグの検索時にflushされると未取得の属性が残るので、その後でリレーションを読み込む
        new_tags = await Tag.find_or_create(session, new_tag_names)
        old_tags = await self.awaitable_attrs.tags

        # self.tags から取り除きながら走査すると要素が飛ばされるので、コピーを走査する
        for old_tag in list(old_tags):
            self.tags.remove(old_tag)
            old_tag.artworks_count -= 1

        for new_tag in new_tags:
            self.tags.append(new_tag)
            new_tag.artworks_count += 1
