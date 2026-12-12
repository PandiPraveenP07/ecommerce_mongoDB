"""Repositories for limited-edition auctions and bids."""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository


class AuctionRepository(BaseRepository):
    collection_name = "auctions"

    async def list_auctions(
        self, status: Optional[str] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        query: Dict[str, Any] = {}
        if status:
            query["status"] = status
        cursor = (
            self.collection.find(query)
            .sort([("status", 1), ("ends_at", 1), ("_id", -1)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def find_live_by_product(self, product_id: ObjectId) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one(
            {"product_id": product_id, "status": {"$in": ["scheduled", "live"]}}
        )

    async def atomic_place_first_bid(
        self,
        auction_id: ObjectId,
        user_id: ObjectId,
        bidder_name: str,
        amount: float,
        now: datetime,
    ) -> Optional[Dict[str, Any]]:
        """Atomically place the opening bid if bid_count == 0 and auction is still live."""
        return await self.collection.find_one_and_update(
            {
                "_id": auction_id,
                "status": "live",
                "ends_at": {"$gt": now},
                "bid_count": 0,
                "starting_bid": {"$lte": amount},
            },
            {
                "$set": {
                    "current_bid": amount,
                    "highest_bidder_id": user_id,
                    "highest_bidder_name": bidder_name,
                    "updated_at": now,
                },
                "$inc": {"bid_count": 1},
            },
            return_document=ReturnDocument.BEFORE,
        )

    async def atomic_place_higher_bid(
        self,
        auction_id: ObjectId,
        user_id: ObjectId,
        bidder_name: str,
        amount: float,
        min_increment: float,
        now: datetime,
    ) -> Optional[Dict[str, Any]]:
        """
        Atomically outbid the current highest bidder without race conditions.
        Returns the document BEFORE update so the caller knows who was outbid.
        """
        return await self.collection.find_one_and_update(
            {
                "_id": auction_id,
                "status": "live",
                "ends_at": {"$gt": now},
                "bid_count": {"$gt": 0},
                "highest_bidder_id": {"$ne": user_id},
                "current_bid": {"$lte": amount - min_increment},
            },
            {
                "$set": {
                    "current_bid": amount,
                    "highest_bidder_id": user_id,
                    "highest_bidder_name": bidder_name,
                    "updated_at": now,
                },
                "$inc": {"bid_count": 1},
            },
            return_document=ReturnDocument.BEFORE,
        )

    async def extend_for_anti_sniping(self, auction_id: ObjectId, new_ends_at: datetime) -> None:
        await self.collection.update_one(
            {"_id": auction_id, "ends_at": {"$lt": new_ends_at}},
            {"$set": {"ends_at": new_ends_at, "updated_at": utc_now()}},
        )

    async def atomic_claim_for_settlement(
        self,
        auction_id: ObjectId,
        allowed_statuses: List[str],
        session: Optional[AsyncClientSession] = None,
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one_and_update(
            {"_id": auction_id, "status": {"$in": allowed_statuses}},
            {"$set": {"status": "settled", "updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )


class BidRepository(BaseRepository):
    collection_name = "bids"

    async def list_for_auction(self, auction_id: ObjectId, limit: int = 30) -> List[Dict[str, Any]]:
        cursor = (
            self.collection.find({"auction_id": auction_id})
            .sort([("amount", DESCENDING), ("created_at", DESCENDING)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def list_for_user(self, user_id: ObjectId, limit: int = 30) -> List[Dict[str, Any]]:
        cursor = (
            self.collection.find({"user_id": user_id})
            .sort([("created_at", DESCENDING)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)
