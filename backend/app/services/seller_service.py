"""Seller storefront management service."""

from typing import Any, Dict, List
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ConflictError, ForbiddenError, NotFoundError
from app.models.common import utc_now
from app.repositories.seller_repository import SellerRepository
from app.schemas.seller import SellerCreate, SellerUpdate
from app.utils.security import slugify


class SellerService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.sellers = SellerRepository(db)

    async def list_sellers(self, limit: int = 50) -> List[Dict[str, Any]]:
        return await self.sellers.find_many({}, limit=limit)

    async def get_seller(self, seller_id: ObjectId) -> Dict[str, Any]:
        seller = await self.sellers.find_by_id(seller_id)
        if not seller:
            raise NotFoundError("Seller not found")
        return seller

    async def get_by_user(self, user_id: ObjectId) -> Dict[str, Any]:
        seller = await self.sellers.find_by_user_id(user_id)
        if not seller:
            raise NotFoundError("Seller profile not found for this user")
        return seller

    async def create_seller(self, user_id: ObjectId, payload: SellerCreate) -> Dict[str, Any]:
        if await self.sellers.find_by_user_id(user_id):
            raise ConflictError("Seller profile already exists for this user")
        now = utc_now()
        doc = {
            **payload.model_dump(),
            "user_id": user_id,
            "slug": slugify(f"{payload.store_name}-{str(user_id)[-4:]}"),
            "rating_avg": 5.0,
            "is_verified": True,
            "created_at": now,
        }
        return await self.sellers.insert_one(doc)

    async def update_seller(
        self, seller_id: ObjectId, actor: Dict[str, Any], payload: SellerUpdate
    ) -> Dict[str, Any]:
        existing = await self.sellers.find_by_id(seller_id)
        if not existing:
            raise NotFoundError("Seller not found")
        if actor["role"] != "admin" and existing["user_id"] != actor["_id"]:
            raise ForbiddenError("Only the seller owner or admin can update this store")
        updates = payload.model_dump(exclude_unset=True)
        if "is_verified" in updates and actor["role"] != "admin":
            updates.pop("is_verified")
        updates["updated_at"] = utc_now()
        updated = await self.sellers.update_by_id(seller_id, {"$set": updates})
        if not updated:
            raise NotFoundError("Seller not found")
        return updated

    async def delete_seller(self, seller_id: ObjectId) -> bool:
        deleted = await self.sellers.delete_by_id(seller_id)
        if not deleted:
            raise NotFoundError("Seller not found")
        return True
