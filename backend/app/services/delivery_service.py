"""Delivery agent geospatial tracking and shipment lifecycle service."""

import math
from typing import Any, Dict, List, Optional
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
from app.utils.change_streams import broadcaster


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _attach_route_metrics(
    shipment: Dict[str, Any], origin_coords: Optional[List[float]] = None
) -> Dict[str, Any]:
    src = origin_coords or (shipment.get("current_location") or {}).get("coordinates")
    dst = (shipment.get("destination_location") or {}).get("coordinates")
    if src and dst and len(src) == 2 and len(dst) == 2:
        dist_km = _haversine_km(src[0], src[1], dst[0], dst[1])
        shipment["distance_km"] = dist_km
        # Estimate ~28 km/h urban courier speed + 3 min buffer
        shipment["eta_minutes"] = max(int(round((dist_km / 28.0) * 60)) + 3, 2)
    return shipment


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
        now = utc_now()
        point = GeoPoint.from_lat_lng(payload.lat, payload.lng).model_dump()
        updated_agent = await self.agents.update_by_id(
            agent["_id"], {"$set": {"current_location": point, "updated_at": now}}
        ) or agent

        # Propagate live GPS location to active shipments & notify customers over WebSocket
        active_ships = await self.shipments.find_many(
            {
                "delivery_agent_id": agent["_id"],
                "status": {"$in": ["packed", "in_transit", "out_for_delivery"]},
            },
            limit=25,
        )
        for s in active_ships:
            await self.shipments.update_by_id(
                s["_id"], {"$set": {"current_location": point, "updated_at": now}}
            )
            order = await self.orders.find_by_id(s["order_id"])
            if order:
                await broadcaster.push_to_user(
                    str(order["user_id"]),
                    {
                        "event": "shipment_location",
                        "order_id": str(order["_id"]),
                        "order_number": order["order_number"],
                        "status": s["status"],
                        "lat": payload.lat,
                        "lng": payload.lng,
                    },
                )
        return updated_agent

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
        shipment["order_number"] = order.get("order_number")
        shipment["destination_address"] = order.get("shipping_address_snapshot")
        return _attach_route_metrics(shipment)

    async def get_shipment_by_tracking(self, tracking_number: str) -> Dict[str, Any]:
        shipment = await self.shipments.find_by_tracking(tracking_number)
        if not shipment:
            raise NotFoundError("Tracking number not found")
        order = await self.orders.find_by_id(shipment["order_id"])
        if order:
            shipment["order_number"] = order.get("order_number")
            shipment["destination_address"] = order.get("shipping_address_snapshot")
        return _attach_route_metrics(shipment)

    async def list_shipments(
        self, limit: int = 50, origin_coords: Optional[List[float]] = None
    ) -> List[Dict[str, Any]]:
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
            _attach_route_metrics(s, origin_coords=origin_coords)
        return ships

    async def get_agent_route(self, actor: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Return active deliveries sorted by nearest distance from agent's 2dsphere GPS location."""
        agent = await self.agents.find_by_user_id(actor["_id"])
        origin = (agent or {}).get("current_location", {}).get("coordinates")
        ships = await self.list_shipments(limit=50, origin_coords=origin)
        active = [s for s in ships if s.get("status") not in ("delivered", "returned")]
        active.sort(key=lambda s: s.get("distance_km") if s.get("distance_km") is not None else 99999.0)
        return active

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
