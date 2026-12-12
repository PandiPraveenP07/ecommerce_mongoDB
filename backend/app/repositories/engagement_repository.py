"""Repositories for coupons, notifications, recommendations, search history, recently viewed, loyalty, and OTPs."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository


class CouponRepository(BaseRepository):
    collection_name = "coupons"

    async def find_by_code(
        self, code: str, session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"code": code.strip().upper()}, session=session)

    async def increment_usage_if_valid(
        self, code: str, session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        now = utc_now()
        return await self.collection.find_one_and_update(
            {
                "code": code.strip().upper(),
                "is_active": True,
                "valid_until": {"$gte": now},
                "$expr": {"$lt": ["$used_count", "$usage_limit"]},
            },
            {"$inc": {"used_count": 1}, "$set": {"updated_at": now}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )


class NotificationRepository(BaseRepository):
    collection_name = "notifications"

    async def list_for_user(self, user_id: ObjectId, limit: int = 30) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)

    async def mark_read(self, notification_id: ObjectId, user_id: ObjectId) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one_and_update(
            {"_id": notification_id, "user_id": user_id},
            {"$set": {"is_read": True}},
            return_document=ReturnDocument.AFTER,
        )

    async def mark_all_read(self, user_id: ObjectId) -> int:
        res = await self.collection.update_many(
            {"user_id": user_id, "is_read": False},
            {"$set": {"is_read": True}},
        )
        return res.modified_count


class RecommendationRepository(BaseRepository):
    collection_name = "recommendations"

    async def get_latest_for_user(self, user_id: ObjectId) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one(
            {"user_id": user_id, "expires_at": {"$gt": utc_now()}},
            sort=[("generated_at", DESCENDING)],
        )


class SearchHistoryRepository(BaseRepository):
    collection_name = "search_history"

    async def list_for_user(self, user_id: ObjectId, limit: int = 15) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)


class RecentlyViewedRepository(BaseRepository):
    collection_name = "recently_viewed"

    async def record_view(self, user_id: ObjectId, product_id: ObjectId) -> None:
        await self.collection.update_one(
            {"user_id": user_id, "product_id": product_id},
            {"$set": {"viewed_at": utc_now()}},
            upsert=True,
        )

    async def list_for_user(self, user_id: ObjectId, limit: int = 12) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("viewed_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)


class LoyaltyTransactionRepository(BaseRepository):
    collection_name = "loyalty_transactions"

    async def list_for_user(self, user_id: ObjectId, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)


class OTPRecordRepository(BaseRepository):
    collection_name = "otp_records"

    async def upsert_otp(
        self, email: str, purpose: str, code_hash: str, expires_at: datetime
    ) -> Dict[str, Any]:
        return await self.collection.find_one_and_update(
            {"email": email.lower(), "purpose": purpose},
            {
                "$set": {
                    "code_hash": code_hash,
                    "attempts": 0,
                    "expires_at": expires_at,
                    "created_at": utc_now(),
                }
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )

    async def find_valid(self, email: str, purpose: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one(
            {"email": email.lower(), "purpose": purpose, "expires_at": {"$gt": utc_now()}}
        )
