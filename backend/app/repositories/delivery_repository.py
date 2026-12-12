"""Repositories for delivery agents (geospatial) and shipments."""

from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository


class DeliveryAgentRepository(BaseRepository):
    collection_name = "delivery_agents"

    async def find_by_user_id(self, user_id: ObjectId) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"user_id": user_id})

    async def find_nearby_available(
        self, lng: float, lat: float, max_distance_meters: int = 15000, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Geospatial $geoNear query using the 2dsphere index on current_location."""
        pipeline = [
            {
                "$geoNear": {
                    "near": {"type": "Point", "coordinates": [lng, lat]},
                    "distanceField": "distance_meters",
                    "maxDistance": max_distance_meters,
                    "query": {"is_available": True},
                    "spherical": True,
                }
            },
            {"$sort": {"active_deliveries_count": 1, "distance_meters": 1}},
            {"$limit": limit},
        ]
        cursor = await self.collection.aggregate(pipeline)
        return await cursor.to_list(length=limit)

    async def increment_active_deliveries(
        self,
        agent_id: ObjectId,
        delta: int,
        session: Optional[AsyncClientSession] = None,
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one_and_update(
            {"_id": agent_id},
            {"$inc": {"active_deliveries_count": delta}, "$set": {"updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )


class ShipmentRepository(BaseRepository):
    collection_name = "shipments"

    async def find_by_order_id(self, order_id: ObjectId) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"order_id": order_id})

    async def find_by_tracking(self, tracking_number: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"tracking_number": tracking_number})

    async def append_tracking_event(
        self,
        shipment_id: ObjectId,
        new_status: str,
        event: Dict[str, Any],
        location: Optional[Dict[str, Any]] = None,
        delivery_agent_id: Optional[ObjectId] = None,
    ) -> Optional[Dict[str, Any]]:
        set_fields: Dict[str, Any] = {"status": new_status, "updated_at": utc_now()}
        if location is not None:
            set_fields["current_location"] = location
        if delivery_agent_id is not None:
            set_fields["delivery_agent_id"] = delivery_agent_id
        return await self.collection.find_one_and_update(
            {"_id": shipment_id},
            {"$set": set_fields, "$push": {"events": event}},
            return_document=ReturnDocument.AFTER,
        )
