import asyncio

from goduploader.db import Session, engine
from goduploader.model.tag import Tag

engine.echo = True


async def main():
    async with Session.begin() as session:
        tags = await Tag.find_or_create(session, ["tegaki_du"])
        for tag in tags:
            tag.edit_freezed = True


if __name__ == "__main__":
    asyncio.run(main())
