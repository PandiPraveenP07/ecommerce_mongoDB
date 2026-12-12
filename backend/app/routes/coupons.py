"""Coupons CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import require_roles
from app.models.common import validate_object_id
from app.schemas.engagement import CouponCreate, CouponResponse, CouponUpdate
from app.services.engagement_service import EngagementService

router = APIRouter(prefix="/coupons", tags=["Coupons"])


@router.get("", response_model=List[CouponResponse])
async def list_coupons(db: AsyncDatabase = Depends(get_database)) -> List[Dict[str, Any]]:
    return await EngagementService(db).list_coupons()


@router.post("", response_model=CouponResponse, status_code=status.HTTP_201_CREATED)
async def create_coupon(
    payload: CouponCreate,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await EngagementService(db).create_coupon(payload)


@router.patch("/{coupon_id}", response_model=CouponResponse)
async def update_coupon(
    coupon_id: str,
    payload: CouponUpdate,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await EngagementService(db).update_coupon(validate_object_id(coupon_id), payload)


@router.delete("/{coupon_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_coupon(
    coupon_id: str,
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await EngagementService(db).delete_coupon(validate_object_id(coupon_id))
