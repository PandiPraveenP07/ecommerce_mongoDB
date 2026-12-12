"""Shopping cart routes."""

from typing import Any, Dict
from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user
from app.models.common import validate_object_id
from app.schemas.cart_wishlist import CartApplyCoupon, CartItemAdd, CartItemUpdate, CartResponse
from app.services.cart_wishlist_service import CartWishlistService

router = APIRouter(prefix="/cart", tags=["Shopping Cart"])


@router.get("", response_model=CartResponse)
async def get_cart(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).get_cart(current_user["_id"])


@router.post("/items", response_model=CartResponse)
async def add_to_cart(
    payload: CartItemAdd,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).add_to_cart(
        current_user["_id"], payload.product_id, payload.qty
    )


@router.patch("/items/{product_id}", response_model=CartResponse)
async def update_cart_item(
    product_id: str,
    payload: CartItemUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).update_item_qty(
        current_user["_id"], validate_object_id(product_id), payload.qty
    )


@router.delete("/items/{product_id}", response_model=CartResponse)
async def remove_cart_item(
    product_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).remove_from_cart(
        current_user["_id"], validate_object_id(product_id)
    )


@router.post("/coupon", response_model=CartResponse)
async def apply_coupon(
    payload: CartApplyCoupon,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).apply_coupon(current_user["_id"], payload.code)


@router.delete("/clear", response_model=CartResponse)
async def clear_cart(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CartWishlistService(db).clear_cart(current_user["_id"])
