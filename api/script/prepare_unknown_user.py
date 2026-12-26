import asyncio

from goduploader.db import engine, Session
from goduploader.model.account import Account
from sqlalchemy import select

engine.echo = True


async def main():
    async with Session.begin() as session:
        unknown_user = await session.scalar(
            select(Account).filter_by(kmcid="unknown_user")
        )
        if unknown_user is not None:
            return
        new_account = Account(
            id=68,
            kmcid="unknown_user",
            name="unknown_user",
            artworks_count=12,
        )
        session.add(new_account)


if __name__ == "__main__":
    asyncio.run(main())
