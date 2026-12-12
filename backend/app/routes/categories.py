"""Category CRUD routes."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import require_roles
from app.models.common import validate_object_id
from app.schemas.catalog import CategoryCreate, CategoryResponse, CategoryUpdate
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=List[CategoryResponse])
async def list_categories(db: AsyncDatabase = Depends(get_database)) -> List[Dict[str, Any]]:
    return await CatalogService(db).list_categories()


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).create_category(payload)


@router.patch("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: str,
    payload: CategoryUpdate,
    _: Dict[str, Any] = Depends(require_roles("admin", "seller")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).update_category(validate_object_id(category_id), payload)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: str,
    _: Dict[str, Any] = Depends(require_roles("admin")),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await CatalogService(db).delete_category(validate_object_id(category_id))
