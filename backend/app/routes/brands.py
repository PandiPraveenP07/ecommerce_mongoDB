"""Brand CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import require_roles
from app.models.common import validate_object_id
from app.schemas.catalog import BrandCreate, BrandResponse, BrandUpdate
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/brands", tags=["Brands"])


@router.get("", response_model=List[BrandResponse])
async def list_brands(db: AsyncDatabase = Depends(get_database)) -> List[Dict[str, Any]]:
    return await CatalogService(db).list_brands()


@router.post("", response_model=BrandResponse, status_code=status.HTTP_201_CREATED)
async def create_brand(
    payload: BrandCreate,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).create_brand(payload)


@router.patch("/{brand_id}", response_model=BrandResponse)
async def update_brand(
    brand_id: str,
    payload: BrandUpdate,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).update_brand(validate_object_id(brand_id), payload)


@router.delete("/{brand_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_brand(
    brand_id: str,
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await CatalogService(db).delete_brand(validate_object_id(brand_id))
