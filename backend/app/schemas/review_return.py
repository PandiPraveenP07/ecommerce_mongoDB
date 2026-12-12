"""Reviews and Returns schemas."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class ReviewCreate(BaseModel):
    product_id: PyObjectId
    rating: int = Field(..., ge=1, le=5)
    title: Optional[str] = Field(default=None, max_length=120)
    comment: Optional[str] = Field(default=None, max_length=2000)


class ReviewUpdate(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    title: Optional[str] = Field(default=None, max_length=120)
    comment: Optional[str] = Field(default=None, max_length=2000)


class ReviewResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    product_id: PyObjectId
    user_id: PyObjectId
    user_name: Optional[str] = None
    order_id: Optional[PyObjectId] = None
    rating: int
    title: Optional[str] = None
    comment: Optional[str] = None
    is_verified_purchase: bool = False
    helpful_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime] = None


class ReturnCreate(BaseModel):
    order_id: PyObjectId
    product_id: PyObjectId
    reason: str = Field(..., min_length=5, max_length=500)


class ReturnUpdateStatus(BaseModel):
    status: Literal["requested", "approved", "rejected", "picked_up", "refunded"]
    admin_note: Optional[str] = Field(default=None, max_length=500)


class ReturnResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    order_id: PyObjectId
    user_id: PyObjectId
    product_id: PyObjectId
    reason: str
    status: str
    refund_amount: float = 0.0
    admin_note: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
