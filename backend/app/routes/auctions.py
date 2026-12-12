"""Limited-edition auctions and real-time bidding routes."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.auction import (
    AuctionCreate,
    AuctionResponse,
    AuctionSettleRequest,
    BidResponse,
    PlaceBidRequest,
)
from app.schemas.order_payment import OrderResponse
from app.services.auction_service import AuctionService

router = APIRouter(prefix="/auctions", tags=["Bidding Vault & Auctions"])


@router.get("", response_model=List[AuctionResponse])
async def list_auctions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await AuctionService(db).list_auctions(status=status_filter)


@router.get("/my-bids", response_model=List[BidResponse])
async def my_bids(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    return await AuctionService(db).my_bids(current_user["_id"])


@router.get("/{auction_id}", response_model=AuctionResponse)
async def get_auction(
    auction_id: str, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await AuctionService(db).get_auction(validate_object_id(auction_id))


@router.post("", response_model=AuctionResponse, status_code=status.HTTP_201_CREATED)
async def create_auction(
    payload: AuctionCreate,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AuctionService(db).create_auction(current_user, payload)


@router.post("/{auction_id}/bids", response_model=AuctionResponse)
async def place_bid(
    auction_id: str,
    payload: PlaceBidRequest,
    current_user: Dict[str, Any] = Depends(require_roles("customer")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AuctionService(db).place_bid(
        validate_object_id(auction_id), current_user, payload.amount
    )


@router.post("/{auction_id}/end", response_model=AuctionResponse)
async def end_auction(
    auction_id: str,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AuctionService(db).end_or_cancel_auction(
        validate_object_id(auction_id), current_user, action="end"
    )


@router.post("/{auction_id}/cancel", response_model=AuctionResponse)
async def cancel_auction(
    auction_id: str,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AuctionService(db).end_or_cancel_auction(
        validate_object_id(auction_id), current_user, action="cancel"
    )


@router.post("/{auction_id}/settle", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def settle_winning_auction(
    auction_id: str,
    payload: AuctionSettleRequest,
    current_user: Dict[str, Any] = Depends(require_roles("customer")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AuctionService(db).settle_or_buy_now(
        validate_object_id(auction_id), current_user, payload, buy_now=False
    )


@router.post("/{auction_id}/buy-now", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def buy_now_auction(
    auction_id: str,
    payload: AuctionSettleRequest,
    current_user: Dict[str, Any] = Depends(require_roles("customer")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await AuctionService(db).settle_or_buy_now(
        validate_object_id(auction_id), current_user, payload, buy_now=True
    )
