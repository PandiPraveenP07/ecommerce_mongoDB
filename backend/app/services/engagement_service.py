"""Coupons, Notifications, Recommendations, Search History, Recently Viewed, and Loyalty services."""

from datetime import timedelta
from typing import Any, Dict, List
from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ConflictError, NotFoundError
from app.models.common import utc_now
from app.repositories.catalog_repository import ProductRepository
from app.repositories.engagement_repository import (
    CouponRepository,
    LoyaltyTransactionRepository,
    NotificationRepository,
    RecentlyViewedRepository,
    RecommendationRepository,
    SearchHistoryRepository,
)
from app.schemas.engagement import CouponCreate, CouponUpdate


class EngagementService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.coupons = CouponRepository(db)
        self.notifications = NotificationRepository(db)
        self.recommendations = RecommendationRepository(db)
        self.search_history = SearchHistoryRepository(db)
        self.recently_viewed = RecentlyViewedRepository(db)
        self.loyalty = LoyaltyTransactionRepository(db)
        self.products = ProductRepository(db)

    # --- Coupons ---
    async def list_coupons(self) -> List[Dict[str, Any]]:
        return await self.coupons.find_many({}, sort=[("created_at", -1)], limit=100)

    async def create_coupon(self, payload: CouponCreate) -> Dict[str, Any]:
        code = payload.code.strip().upper()
        if await self.coupons.find_by_code(code):
            raise ConflictError(f"Coupon '{code}' already exists")
        now = utc_now()
        doc = {
            **payload.model_dump(),
            "code": code,
            "valid_from": payload.valid_from or now,
            "used_count": 0,
            "created_at": now,
        }
        return await self.coupons.insert_one(doc)

    async def update_coupon(self, coupon_id: ObjectId, payload: CouponUpdate) -> Dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        updated = await self.coupons.update_by_id(coupon_id, {"$set": updates})
        if not updated:
            raise NotFoundError("Coupon not found")
        return updated

    async def delete_coupon(self, coupon_id: ObjectId) -> bool:
        if not await self.coupons.delete_by_id(coupon_id):
            raise NotFoundError("Coupon not found")
        return True

    # --- Notifications ---
    async def list_notifications(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        return await self.notifications.list_for_user(user_id)

    async def mark_notification_read(
        self, notification_id: ObjectId, user_id: ObjectId
    ) -> Dict[str, Any]:
        doc = await self.notifications.mark_read(notification_id, user_id)
        if not doc:
            raise NotFoundError("Notification not found")
        return doc

    async def mark_all_notifications_read(self, user_id: ObjectId) -> int:
        return await self.notifications.mark_all_read(user_id)

    # --- Search History, Recently Viewed, Recommendations, Loyalty ---
    async def list_search_history(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        return await self.search_history.list_for_user(user_id)

    async def list_recently_viewed(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        entries = await self.recently_viewed.list_for_user(user_id)
        if not entries:
            return []
        ids = [e["product_id"] for e in entries]
        products = await self.products.find_many({"_id": {"$in": ids}, "is_active": True}, limit=12)
        prod_map = {p["_id"]: p for p in products}
        return [prod_map[pid] for pid in ids if pid in prod_map]

    async def get_recommendations(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        cached = await self.recommendations.get_latest_for_user(user_id)
        if cached and cached.get("product_ids"):
            docs = await self.products.find_many(
                {"_id": {"$in": cached["product_ids"]}, "is_active": True}, limit=8
            )
            if docs:
                return docs

        # Compute fresh recommendations from recently viewed categories or top rated products
        recent = await self.recently_viewed.list_for_user(user_id, limit=5)
        cat_ids: List[ObjectId] = []
        if recent:
            recent_prods = await self.products.find_many(
                {"_id": {"$in": [r["product_id"] for r in recent]}}, limit=5
            )
            cat_ids = list({p["category_id"] for p in recent_prods})

        query: Dict[str, Any] = {"is_active": True}
        if cat_ids:
            query["category_id"] = {"$in": cat_ids}
        recs = await self.products.find_many(query, sort=[("rating_avg", DESCENDING)], limit=8)
        if not recs:
            recs = await self.products.find_many(
                {"is_active": True}, sort=[("rating_avg", DESCENDING)], limit=8
            )

        if recs:
            now = utc_now()
            await self.recommendations.insert_one(
                {
                    "user_id": user_id,
                    "product_ids": [r["_id"] for r in recs],
                    "reason": "personalized_category_affinity" if cat_ids else "top_rated",
                    "score": 0.9,
                    "generated_at": now,
                    "expires_at": now + timedelta(hours=6),
                }
            )
        return recs

    async def list_loyalty_transactions(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        return await self.loyalty.list_for_user(user_id)
