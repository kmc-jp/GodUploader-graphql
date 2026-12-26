"""
作品からNSFW判定用のタグ (R-18, R-18G) を外すスクリプト
"""
import asyncio

from goduploader.db import Session
from goduploader.model.artwork import Artwork
from goduploader.model.tag import Tag
from sqlalchemy import select
from sqlalchemy.orm import selectinload

async def remove_nsfw_tag_from_artwork():
    async with Session.begin() as session:
        # 全ての作品からR-18, R-18Gタグを消す
        all_artworks = (
            await session.scalars(select(Artwork).options(selectinload(Artwork.tags)))
        ).all()

        for artwork in all_artworks:
            artwork: Artwork

            filtered_tags = [t for t in artwork.tags if t.name not in ['R-18', 'R-18G']]

            artwork.tags = filtered_tags

        # 作品数をリセットする
        tags = await Tag.find_or_create(session, ['R-18', 'R-18G'])
        for tag in tags:
            tag.artworks_count = 0

if __name__ == "__main__":
    asyncio.run(remove_nsfw_tag_from_artwork())
