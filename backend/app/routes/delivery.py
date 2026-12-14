"""Delivery agents (geospatial) and shipment tracking routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.delivery_agent import (
    DeliveryAgentCreate,
    DeliveryAgentResponse,
    DeliveryAgentUpdate,
    LocationUpdate,
    ShipmentResponse,
    ShipmentUpdateStatus,
)
from app.services.delivery_service import DeliveryService

router = APIRouter(prefix="/delivery", tags=["Delivery & Tracking"])


@router.get("/agents", response_model=List[DeliveryAgentResponse])
async def list_agents(
    _: Dict[str, Any] = Depends(require_roles("admin", "seller", "delivery_agent")),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await DeliveryService(db).list_agents()


@router.get("/agents/me", response_model=DeliveryAgentResponse)
async def get_my_agent_profile(
    current_user: Dict[str, Any] = Depends(require_roles("delivery_agent", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    agent = await DeliveryService(db).agents.find_by_user_id(current_user["_id"])
    if not agent:
        from app.middleware.error_handler import NotFoundError
        raise NotFoundError("Delivery agent profile not found")
    return agent


@router.get("/agents/nearby", response_model=List[DeliveryAgentResponse])
async def find_nearby_agents(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    max_distance_km: float = Query(default=20.0, ge=0.5, le=200.0),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await DeliveryService(db).find_nearby_agents(lat=lat, lng=lng, max_distance_km=max_distance_km)


@router.post("/agents", response_model=DeliveryAgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    payload: DeliveryAgentCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await DeliveryService(db).create_agent(current_user["_id"], payload)


@router.patch("/agents/location", response_model=DeliveryAgentResponse)
async def update_my_location(
    payload: LocationUpdate,
    current_user: Dict[str, Any] = Depends(require_roles("delivery_agent", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await DeliveryService(db).update_agent_location(current_user, payload)


@router.patch("/agents/{agent_id}", response_model=DeliveryAgentResponse)
async def update_agent(
    agent_id: str,
    payload: DeliveryAgentUpdate,
    current_user: Dict[str, Any] = Depends(require_roles("delivery_agent", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await DeliveryService(db).update_agent(validate_object_id(agent_id), current_user, payload)


@router.get("/shipments", response_model=List[ShipmentResponse])
async def list_shipments(
    current_user: Dict[str, Any] = Depends(require_roles("admin", "delivery_agent", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    svc = DeliveryService(db)
    origin = None
    if current_user["role"] == "delivery_agent":
        agent = await svc.agents.find_by_user_id(current_user["_id"])
        origin = (agent or {}).get("current_location", {}).get("coordinates")
    return await svc.list_shipments(origin_coords=origin)


@router.get("/shipments/my-route", response_model=List[ShipmentResponse])
async def get_my_delivery_route(
    current_user: Dict[str, Any] = Depends(require_roles("delivery_agent", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await DeliveryService(db).get_agent_route(current_user)


@router.get("/shipments/order/{order_id}", response_model=ShipmentResponse)
async def get_shipment_by_order(
    order_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await DeliveryService(db).get_shipment_by_order(validate_object_id(order_id), current_user)


@router.get("/shipments/track/{tracking_number}", response_model=ShipmentResponse)
async def track_shipment(
    tracking_number: str, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await DeliveryService(db).get_shipment_by_tracking(tracking_number)


@router.patch("/shipments/{shipment_id}/status", response_model=ShipmentResponse)
async def update_shipment_status(
    shipment_id: str,
    payload: ShipmentUpdateStatus,
    _: Dict[str, Any] = Depends(require_roles("admin", "delivery_agent", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await DeliveryService(db).update_shipment_status(validate_object_id(shipment_id), payload)
