"""Repositories for shopping carts and wishlists."""

from typing import Any, Dict, Optional
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository


class CartRepository(BaseRepository):
    collection_name = "carts"

    async def get_or_create(self, user_id: ObjectId) -> Dict[str, Any]:
        doc = await self.collection.find_one({"user_id": user_id})
        if doc:
            return doc
        new_doc = {
            "user_id": user_id,
            "items": [],
            "coupon_code": None,
            "updated_at": utc_now(),
        }
        return await self.insert_one(new_doc)

    async def save_cart(
        self,
        user_id: ObjectId,
        items: list[Dict[str, Any]],
        coupon_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self.collection.find_one_and_update(
            {"user_id": user_id},
            {
                "$set": {
                    "items": items,
                    "coupon_code": coupon_code,
                    "updated_at": utc_now(),
                }
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )

    async def clear_cart(
        self, user_id: ObjectId, session: Optional[AsyncClientSession] = None
    ) -> None:
        await self.collection.update_one(
            {"user_id": user_id},
            {"$set": {"items": [], "coupon_code": None, "updated_at": utc_now()}},
            session=session,
        )


class WishlistRepository(BaseRepository):
    collection_name = "wishlists"

    async def get_or_create(self, user_id: ObjectId) -> Dict[str, Any]:
        doc = await self.collection.find_one({"user_id": user_id})
        if doc:
            return doc
        return await self.insert_one({"user_id": user_id, "items": [], "updated_at": utc_now()})

    async def add_item(self, user_id: ObjectId, product_id: ObjectId) -> Dict[str, Any]:
        await self.get_or_create(user_id)
        # Avoid duplicate product_id in wishlist
        await self.collection.update_one(
            {"user_id": user_id},
            {"$pull": {"items": {"product_id": product_id}}},
        )
        return await self.collection.find_one_and_update(
            {"user_id": user_id},
            {
                "$push": {"items": {"product_id": product_id, "added_at": utc_now()}},
                "$set": {"updated_at": utc_now()},
            },
            return_document=ReturnDocument.AFTER,
        )

    async def remove_item(self, user_id: ObjectId, product_id: ObjectId) -> Dict[str, Any]:
        await self.get_or_create(user_id)
        return await self.collection.find_one_and_update(
            {"user_id": user_id},
            {
                "$pull": {"items": {"product_id": product_id}},
                "$set": {"updated_at": utc_now()},
            },
            return_document=ReturnDocument.AFTER,
        )
