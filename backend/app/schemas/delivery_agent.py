"""Delivery agent and shipment tracking schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.models.common import GeoPoint, MongoBaseModel, PyObjectId


class DeliveryAgentCreate(BaseModel):
    vehicle_type: Literal["bike", "scooter", "van", "car", "cycle"] = "bike"
    vehicle_number: Optional[str] = Field(default=None, max_length=32)
    lat: float = Field(default=12.9716, ge=-90, le=90)
    lng: float = Field(default=77.5946, ge=-180, le=180)
    is_available: bool = True


class DeliveryAgentUpdate(BaseModel):
    vehicle_type: Optional[Literal["bike", "scooter", "van", "car", "cycle"]] = None
    vehicle_number: Optional[str] = Field(default=None, max_length=32)
    is_available: Optional[bool] = None


class LocationUpdate(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    note: Optional[str] = None


class DeliveryAgentResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    user_id: PyObjectId
    vehicle_type: str
    vehicle_number: Optional[str] = None
    current_location: Optional[GeoPoint] = None
    is_available: bool = True
    active_deliveries_count: int = 0
    rating_avg: float = 5.0
    distance_meters: Optional[float] = None
    created_at: datetime


class ShipmentUpdateStatus(BaseModel):
    status: Literal["pending", "packed", "in_transit", "out_for_delivery", "delivered", "failed", "returned"]
    note: Optional[str] = None
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    delivery_agent_id: Optional[PyObjectId] = None


class ShipmentResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    order_id: PyObjectId
    delivery_agent_id: Optional[PyObjectId] = None
    tracking_number: str
    carrier: str
    status: str
    current_location: Optional[GeoPoint] = None
    destination_location: Optional[GeoPoint] = None
    estimated_delivery_at: Optional[datetime] = None
    events: List[Dict[str, Any]] = Field(default_factory=list)
    order_number: Optional[str] = None
    destination_address: Optional[Dict[str, Any]] = None
    distance_km: Optional[float] = None
    eta_minutes: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
