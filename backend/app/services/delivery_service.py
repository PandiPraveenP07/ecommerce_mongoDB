"""Delivery agent geospatial tracking and shipment lifecycle service."""

from typing import Any, Dict, List
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ConflictError, ForbiddenError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.delivery_repository import DeliveryAgentRepository, ShipmentRepository
from app.repositories.engagement_repository import NotificationRepository
from app.repositories.order_payment_repository import OrderRepository
from app.schemas.delivery_agent import (
    DeliveryAgentCreate,
    DeliveryAgentUpdate,
    LocationUpdate,
    ShipmentUpdateStatus,
)


class DeliveryService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.agents = DeliveryAgentRepository(db)
        self.shipments = ShipmentRepository(db)
        self.orders = OrderRepository(db)
        self.notifications = NotificationRepository(db)

    async def list_agents(self, limit: int = 50) -> List[Dict[str, Any]]:
        return await self.agents.find_many({}, limit=limit)

    async def create_agent(self, user_id: ObjectId, payload: DeliveryAgentCreate) -> Dict[str, Any]:
        if await self.agents.find_by_user_id(user_id):
            raise ConflictError("Delivery agent profile already exists for this user")
        doc = {
            "user_id": user_id,
            "vehicle_type": payload.vehicle_type,
            "vehicle_number": payload.vehicle_number,
            "current_location": GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump(),
            "is_available": payload.is_available,
            "active_deliveries_count": 0,
            "rating_avg": 5.0,
            "created_at": utc_now(),
        }
        return await self.agents.insert_one(doc)

    async def update_agent(
        self, agent_id: ObjectId, actor: Dict[str, Any], payload: DeliveryAgentUpdate
    ) -> Dict[str, Any]:
        agent = await self.agents.find_by_id(agent_id)
        if not agent:
            raise NotFoundError("Delivery agent not found")
        if actor["role"] != "admin" and agent["user_id"] != actor["_id"]:
            raise ForbiddenError("Not authorized to update this delivery agent")
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        return await self.agents.update_by_id(agent_id, {"$set": updates}) or agent

    async def update_agent_location(
        self, actor: Dict[str, Any], payload: LocationUpdate
    ) -> Dict[str, Any]:
        agent = await self.agents.find_by_user_id(actor["_id"])
        if not agent:
            raise NotFoundError("Delivery agent profile not found")
        point = GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump()
        return await self.agents.update_by_id(
            agent["_id"], {"$set": {"current_location": point, "updated_at": utc_now()}}
        ) or agent

    async def find_nearby_agents(
        self, lat: float, lng: float, max_distance_km: float = 20.0
    ) -> List[Dict[str, Any]]:
        return await self.agents.find_nearby_available(
            lng=lng, lat=lat, max_distance_meters=int(max_distance_km * 1000)
        )

    async def get_shipment_by_order(
        self, order_id: ObjectId, actor: Dict[str, Any]
    ) -> Dict[str, Any]:
        order = await self.orders.find_by_id(order_id)
        if not order:
            raise NotFoundError("Order not found")
        if actor["role"] == "customer" and order["user_id"] != actor["_id"]:
            raise ForbiddenError("Not authorized to view this shipment")
        shipment = await self.shipments.find_by_order_id(order_id)
        if not shipment:
            raise NotFoundError("Shipment not found for order")
        return shipment

    async def get_shipment_by_tracking(self, tracking_number: str) -> Dict[str, Any]:
        shipment = await self.shipments.find_by_tracking(tracking_number)
        if not shipment:
            raise NotFoundError("Tracking number not found")
        return shipment

    async def list_shipments(self, limit: int = 50) -> List[Dict[str, Any]]:
        ships = await self.shipments.find_many({}, sort=[("created_at", -1)], limit=limit)
        if not ships:
            return []
        order_ids = list({s["order_id"] for s in ships})
        orders = await self.orders.find_many({"_id": {"$in": order_ids}}, limit=limit)
        order_map = {o["_id"]: o for o in orders}
        for s in ships:
            ord_doc = order_map.get(s["order_id"])
            if ord_doc:
                s["order_number"] = ord_doc.get("order_number")
                s["destination_address"] = ord_doc.get("shipping_address_snapshot")
        return ships

    async def update_shipment_status(
        self, shipment_id: ObjectId, payload: ShipmentUpdateStatus
    ) -> Dict[str, Any]:
        shipment = await self.shipments.find_by_id(shipment_id)
        if not shipment:
            raise NotFoundError("Shipment not found")

        now = utc_now()
        location_doc = (
            GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump()
            if payload.lat is not None and payload.lng is not None
            else None
        )
        event = {
            "status": payload.status,
            "note": payload.note or f"Shipment marked {payload.status}",
            "location": location_doc,
            "timestamp": now,
        }
        updated = await self.shipments.append_tracking_event(
            shipment_id,
            new_status=payload.status,
            event=event,
            location=location_doc,
            delivery_agent_id=payload.delivery_agent_id,
        )

        # Sync order status when shipment progresses
        order_status_map = {
            "packed": "processing",
            "in_transit": "shipped",
            "out_for_delivery": "out_for_delivery",
            "delivered": "delivered",
        }
        if payload.status in order_status_map:
            order = await self.orders.update_by_id(
                shipment["order_id"],
                {"$set": {"status": order_status_map[payload.status], "updated_at": now}},
            )
            if order:
                await self.notifications.insert_one(
                    {
                        "user_id": order["user_id"],
                        "type": "shipment_update",
                        "title": f"Order {order['order_number']} is {payload.status.replace('_', ' ')}",
                        "message": event["note"],
                        "reference_id": order["_id"],
                        "is_read": False,
                        "created_at": now,
                    }
                )
        return updated or shipment
