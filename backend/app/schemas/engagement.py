"""Coupons, Notifications, Recommendations, Search History, Recently Viewed, Loyalty, and Analytics schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class CouponCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    description: Optional[str] = Field(default=None, max_length=300)
    discount_type: Literal["percentage", "flat"]
    discount_value: float = Field(..., gt=0)
    min_order_amount: float = Field(default=0.0, ge=0)
    max_discount_amount: Optional[float] = Field(default=None, ge=0)
    usage_limit: int = Field(default=1000, ge=1)
    valid_from: Optional[datetime] = None
    valid_until: datetime
    is_active: bool = True


class CouponUpdate(BaseModel):
    description: Optional[str] = Field(default=None, max_length=300)
    discount_value: Optional[float] = Field(default=None, gt=0)
    min_order_amount: Optional[float] = Field(default=None, ge=0)
    max_discount_amount: Optional[float] = Field(default=None, ge=0)
    usage_limit: Optional[int] = Field(default=None, ge=1)
    valid_until: Optional[datetime] = None
    is_active: Optional[bool] = None


class CouponResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    code: str
    description: Optional[str] = None
    discount_type: str
    discount_value: float
    min_order_amount: float = 0.0
    max_discount_amount: Optional[float] = None
    usage_limit: int = 1000
    used_count: int = 0
    valid_from: Optional[datetime] = None
    valid_until: datetime
    is_active: bool = True
    created_at: Optional[datetime] = None


class NotificationResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    user_id: PyObjectId
    type: str
    title: str
    message: str
    reference_id: Optional[PyObjectId] = None
    is_read: bool = False
    created_at: datetime


class SearchHistoryResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    user_id: PyObjectId
    query: str
    filters_used: Dict[str, Any] = Field(default_factory=dict)
    results_count: int = 0
    created_at: datetime


class LoyaltyTransactionResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    user_id: PyObjectId
    order_id: Optional[PyObjectId] = None
    points_delta: int
    balance_after: int
    type: str
    description: Optional[str] = None
    created_at: datetime


class RevenueAnalyticsResponse(BaseModel):
    summary: Dict[str, Any]
    daily_revenue: List[Dict[str, Any]]
    top_products: List[Dict[str, Any]]
    revenue_by_category: List[Dict[str, Any]]
    order_status_breakdown: List[Dict[str, Any]]
