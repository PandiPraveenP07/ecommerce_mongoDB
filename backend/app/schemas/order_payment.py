"""Order checkout and payment schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class CheckoutRequest(BaseModel):
    address_id: PyObjectId
    payment_method: Literal["card", "upi", "netbanking", "wallet", "cod"] = "card"
    coupon_code: Optional[str] = Field(default=None, max_length=40)
    redeem_loyalty_points: int = Field(default=0, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)


class OrderStatusUpdate(BaseModel):
    status: Literal[
        "awaiting_payment",
        "pending",
        "confirmed",
        "processing",
        "shipped",
        "out_for_delivery",
        "delivered",
        "cancelled",
        "returned",
    ]
    note: Optional[str] = None


class OrderItemResponse(MongoBaseModel):
    product_id: PyObjectId
    seller_id: PyObjectId
    sku: str
    name: str
    qty: int
    unit_price: float
    subtotal: float
    image_url: Optional[str] = None


class OrderResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    order_number: str
    user_id: PyObjectId
    address_id: Optional[PyObjectId] = None
    shipping_address_snapshot: Dict[str, Any] = Field(default_factory=dict)
    items: List[OrderItemResponse]
    subtotal: float
    discount_amount: float = 0.0
    loyalty_discount: float = 0.0
    tax_amount: float = 0.0
    shipping_fee: float = 0.0
    total_amount: float
    coupon_code: Optional[str] = None
    status: str
    payment_status: str
    used_transaction: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None


class PaymentUpdateStatus(BaseModel):
    status: Literal["pending", "authorized", "captured", "failed", "refunded"]
    provider_ref: Optional[str] = None
    refunded_amount: Optional[float] = Field(default=None, ge=0)


class PaymentResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    order_id: PyObjectId
    user_id: PyObjectId
    amount: float
    currency: str = "INR"
    method: str
    gateway: Optional[str] = "sandbox"
    gateway_order_id: Optional[str] = None
    provider_ref: Optional[str] = None
    status: str
    refunded_amount: float = 0.0
    paid_at: Optional[datetime] = None
    created_at: datetime


class PaymentInitiateRequest(BaseModel):
    address_id: PyObjectId
    payment_method: Literal["card", "upi", "netbanking", "wallet"] = "upi"
    coupon_code: Optional[str] = Field(default=None, max_length=40)
    redeem_loyalty_points: int = Field(default=0, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)
    auction_id: Optional[PyObjectId] = None
    buy_now: bool = False


class PaymentInitiateResponse(BaseModel):
    gateway: str
    is_live_gateway: bool = False
    checkout_url: Optional[str] = None
    order_id: PyObjectId
    order_number: str
    payment_id: PyObjectId
    gateway_order_id: str
    amount: float
    amount_paise: int
    currency: str = "INR"
    key_id: str
    customer_name: str
    customer_email: str
    customer_phone: Optional[str] = None


class PaymentVerifyRequest(BaseModel):
    order_id: PyObjectId
    gateway_order_id: str
    gateway_payment_id: Optional[str] = None
    gateway_signature: Optional[str] = None
    stripe_session_id: Optional[str] = None


class PaymentFailRequest(BaseModel):
    order_id: PyObjectId
    reason: Optional[str] = "Cancelled by customer"


class PaymentRefundRequest(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    reason: Optional[str] = "Customer refund"
