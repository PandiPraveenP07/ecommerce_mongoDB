"""Repositories for users and addresses."""

from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    collection_name = "users"

    async def find_by_email(
        self, email: str, session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"email": email.lower()}, session=session)

    async def adjust_loyalty_points(
        self,
        user_id: ObjectId,
        delta: int,
        session: Optional[AsyncClientSession] = None,
    ) -> Optional[Dict[str, Any]]:
        """Atomically add or deduct loyalty points without dropping below 0."""
        query: Dict[str, Any] = {"_id": user_id}
        if delta < 0:
            query["loyalty_points"] = {"$gte": abs(delta)}
        return await self.collection.find_one_and_update(
            query,
            {"$inc": {"loyalty_points": delta}, "$set": {"updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )


class AddressRepository(BaseRepository):
    collection_name = "addresses"

    async def list_for_user(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort(
            [("is_default", DESCENDING), ("created_at", DESCENDING)]
        )
        return await cursor.to_list(length=50)

    async def clear_default_for_user(self, user_id: ObjectId) -> None:
        await self.collection.update_many(
            {"user_id": user_id, "is_default": True},
            {"$set": {"is_default": False, "updated_at": utc_now()}},
        )
