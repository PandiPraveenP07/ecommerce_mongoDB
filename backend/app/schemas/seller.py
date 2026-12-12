"""Seller schemas."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class SellerCreate(BaseModel):
    store_name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)
    gst_number: Optional[str] = Field(default=None, max_length=32)
    commission_rate: float = Field(default=10.0, ge=0, le=100)


class SellerUpdate(BaseModel):
    store_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)
    gst_number: Optional[str] = Field(default=None, max_length=32)
    commission_rate: Optional[float] = Field(default=None, ge=0, le=100)
    is_verified: Optional[bool] = None


class SellerResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    user_id: PyObjectId
    store_name: str
    slug: str
    description: Optional[str] = None
    gst_number: Optional[str] = None
    commission_rate: float = 10.0
    rating_avg: float = 0.0
    is_verified: bool = False
    created_at: datetime
