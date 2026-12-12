"""Inventory routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import require_roles
from app.models.common import validate_object_id
from app.repositories.seller_repository import SellerRepository
from app.schemas.catalog import InventoryResponse, InventoryUpdate
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=List[InventoryResponse])
async def list_inventory(
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    seller_id = None
    if current_user["role"] == "seller":
        seller = await SellerRepository(db).find_by_user_id(current_user["_id"])
        seller_id = seller["_id"] if seller else None
    return await CatalogService(db).list_inventory(seller_id=seller_id)


@router.patch("/{product_id}", response_model=InventoryResponse)
async def update_inventory(
    product_id: str,
    payload: InventoryUpdate,
    _: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).update_inventory(validate_object_id(product_id), payload)
