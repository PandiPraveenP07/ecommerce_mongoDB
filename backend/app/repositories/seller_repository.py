"""Repository for sellers."""

from typing import Any, Dict, Optional
from bson import ObjectId

from app.repositories.base import BaseRepository


class SellerRepository(BaseRepository):
    collection_name = "sellers"

    async def find_by_user_id(self, user_id: ObjectId) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"user_id": user_id})

    async def find_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"slug": slug})
