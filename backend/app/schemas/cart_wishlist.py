"""Shopping Cart and Wishlist schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class CartItemAdd(BaseModel):
    product_id: PyObjectId
    qty: int = Field(default=1, ge=1, le=50)


class CartItemUpdate(BaseModel):
    qty: int = Field(..., ge=0, le=50)


class CartApplyCoupon(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)


class CartItemResponse(MongoBaseModel):
    product_id: PyObjectId
    sku: str
    name: str
    unit_price: float
    qty: int
    subtotal: float
    image_url: Optional[str] = None


class CartResponse(MongoBaseModel):
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    user_id: PyObjectId
    items: List[CartItemResponse] = Field(default_factory=list)
    coupon_code: Optional[str] = None
    subtotal: float = 0.0
    discount_amount: float = 0.0
    estimated_total: float = 0.0
    updated_at: Optional[datetime] = None


class WishlistAddRequest(BaseModel):
    product_id: PyObjectId


class WishlistItemResponse(MongoBaseModel):
    product_id: PyObjectId
    added_at: datetime
    name: Optional[str] = None
    price: Optional[float] = None
    image_url: Optional[str] = None


class WishlistResponse(MongoBaseModel):
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    user_id: PyObjectId
    items: List[WishlistItemResponse] = Field(default_factory=list)
    updated_at: Optional[datetime] = None
