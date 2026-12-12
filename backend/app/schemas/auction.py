"""Pydantic schemas for Limited-Edition Auctions & Live Bidding."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.models.common import MongoBaseModel, PyObjectId


class AuctionCreate(BaseModel):
    product_id: PyObjectId
    title: Optional[str] = Field(default=None, max_length=200)
    starting_bid: float = Field(..., gt=0)
    min_increment: float = Field(default=500.0, gt=0)
    reserve_price: Optional[float] = Field(default=None, gt=0)
    buy_now_price: Optional[float] = Field(default=None, gt=0)
    duration_hours: int = Field(default=72, ge=1, le=720)
    vault_story: Optional[str] = Field(default=None, max_length=1000)


class PlaceBidRequest(BaseModel):
    amount: float = Field(..., gt=0)


class AuctionSettleRequest(BaseModel):
    address_id: PyObjectId
    payment_method: Literal["card", "upi", "netbanking", "wallet"] = "card"


class BidResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    auction_id: PyObjectId
    product_id: PyObjectId
    user_id: PyObjectId
    bidder_name: str
    amount: float
    created_at: datetime


class AuctionResponse(MongoBaseModel):
    id: PyObjectId = Field(..., alias="_id")
    product_id: PyObjectId
    seller_id: PyObjectId
    title: str
    vault_story: Optional[str] = None
    starting_bid: float
    current_bid: float
    min_increment: float
    min_next_bid: float = 0.0
    reserve_price: Optional[float] = None
    reserve_met: bool = False
    buy_now_price: Optional[float] = None
    highest_bidder_id: Optional[PyObjectId] = None
    highest_bidder_name: Optional[str] = None
    bid_count: int = 0
    status: Literal["scheduled", "live", "ended", "settled", "cancelled"]
    starts_at: datetime
    ends_at: datetime
    order_id: Optional[PyObjectId] = None
    product: Optional[Dict[str, Any]] = None
    recent_bids: List[BidResponse] = Field(default_factory=list)
    created_at: datetime
