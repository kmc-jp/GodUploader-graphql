from datetime import datetime
from typing import Optional
from urllib.parse import urljoin

from goduploader.config import app_config
from goduploader.model.base import Base
from sqlalchemy import Column, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import relationship
from sqlalchemy.sql.schema import Index
from sqlalchemy.sql.sqltypes import DateTime, Integer, String


class Account(Base):
    __tablename__ = "account"

    id = Column(Integer, primary_key=True, autoincrement=True)
    kmcid = Column(String(255), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    artworks_count = Column(Integer, nullable=False, default=0)
    last_logged_in = Column(DateTime, nullable=False, default=datetime.now)

    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    @property
    def user_page_url(self):
        return urljoin(app_config.base_url, f"users/{self.kmcid}")

    index_artworks_count = Index("account_artworks_count", artworks_count)

    artworks = relationship("Artwork", backref="account", cascade_backrefs=False)
    comments = relationship("Comment", backref="account")
    likes = relationship("Like", backref="account")

    @classmethod
    async def unknown_user(cls, session: AsyncSession):
        return await session.scalar(select(cls).filter_by(kmcid="unknown_user"))

    @classmethod
    async def find_or_create_by_kmcid(cls, session: AsyncSession, kmcid: Optional[str]):
        if not kmcid:
            return await Account.unknown_user(session)

        account = await session.scalar(select(Account).filter_by(kmcid=kmcid))
        if account:
            return account

        account = Account(kmcid=kmcid, name=kmcid)
        session.add(account)
        await session.commit()

        return account
