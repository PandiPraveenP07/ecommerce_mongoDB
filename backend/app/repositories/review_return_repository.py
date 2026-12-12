"""Repositories for reviews and returns."""

from typing import Any, Dict, List, Tuple
from bson import ObjectId
from pymongo import DESCENDING

from app.repositories.base import BaseRepository


class ReviewRepository(BaseRepository):
    collection_name = "reviews"

    async def list_for_product(self, product_id: ObjectId, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"product_id": product_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)

    async def compute_product_rating(self, product_id: ObjectId) -> Tuple[float, int]:
        pipeline = [
            {"$match": {"product_id": product_id}},
            {
                "$group": {
                    "_id": "$product_id",
                    "avg_rating": {"$avg": "$rating"},
                    "count": {"$sum": 1},
                }
            },
        ]
        docs = await (await self.collection.aggregate(pipeline)).to_list(length=1)
        if not docs:
            return 0.0, 0
        return float(docs[0]["avg_rating"]), int(docs[0]["count"])


class ReturnRepository(BaseRepository):
    collection_name = "returns"

    async def list_for_user(self, user_id: ObjectId, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)
