"""Seller CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_current_user, require_roles
from app.models.common import validate_object_id
from app.schemas.seller import SellerCreate, SellerResponse, SellerUpdate
from app.services.seller_service import SellerService

router = APIRouter(prefix="/sellers", tags=["Sellers"])


@router.get("", response_model=List[SellerResponse])
async def list_sellers(db: AsyncDatabase = Depends(get_database)) -> List[Dict[str, Any]]:
    return await SellerService(db).list_sellers()


@router.get("/me", response_model=SellerResponse)
async def get_my_seller_profile(
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await SellerService(db).get_by_user(current_user["_id"])


@router.get("/{seller_id}", response_model=SellerResponse)
async def get_seller(
    seller_id: str, db: AsyncDatabase = Depends(get_database)
) -> Dict[str, Any]:
    return await SellerService(db).get_seller(validate_object_id(seller_id))


@router.post("", response_model=SellerResponse, status_code=status.HTTP_201_CREATED)
async def create_seller(
    payload: SellerCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await SellerService(db).create_seller(current_user["_id"], payload)


@router.patch("/{seller_id}", response_model=SellerResponse)
async def update_seller(
    seller_id: str,
    payload: SellerUpdate,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await SellerService(db).update_seller(
        validate_object_id(seller_id), current_user, payload
    )


@router.delete("/{seller_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_seller(
    seller_id: str,
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await SellerService(db).delete_seller(validate_object_id(seller_id))
