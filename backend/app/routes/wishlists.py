"""Wishlist routes."""

from typing import Any, Dict
from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user
from app.models.common import validate_object_id
from app.schemas.cart_wishlist import CartResponse, WishlistAddRequest, WishlistResponse
from app.services.cart_wishlist_service import CartWishlistService

router = APIRouter(prefix="/wishlist", tags=["Wishlist"])


@router.get("", response_model=WishlistResponse)
async def get_wishlist(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).get_wishlist(current_user["_id"])


@router.post("/items", response_model=WishlistResponse)
async def add_to_wishlist(
    payload: WishlistAddRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).add_to_wishlist(current_user["_id"], payload.product_id)


@router.delete("/items/{product_id}", response_model=WishlistResponse)
async def remove_from_wishlist(
    product_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).remove_from_wishlist(
        current_user["_id"], validate_object_id(product_id)
    )


@router.post("/items/{product_id}/move-to-cart", response_model=CartResponse)
async def move_to_cart(
    product_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).move_wishlist_to_cart(
        current_user["_id"], validate_object_id(product_id)
    )
