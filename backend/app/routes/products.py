"""Product CRUD, compound filter, text search, autocomplete, and cursor pagination routes."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import get_database
from app.middleware.auth import get_optional_user, require_roles
from app.models.common import validate_object_id
from app.schemas.catalog import CursorProductPage, ProductCreate, ProductResponse, ProductUpdate
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=CursorProductPage)
async def list_products(
    q: Optional[str] = Query(default=None),
    category_id: Optional[str] = Query(default=None),
    brand_id: Optional[str] = Query(default=None),
    seller_id: Optional[str] = Query(default=None),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    edition_type: Optional[str] = Query(default=None),
    is_auction: Optional[bool] = Query(default=None),
    include_inactive: bool = Query(default=False),
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|rating)$"),
    cursor: Optional[str] = Query(default=None),
    limit: int = Query(default=12, ge=1, le=50),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).list_products(
        q=q,
        category_id=category_id,
        brand_id=brand_id,
        seller_id=seller_id,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        edition_type=edition_type,
        is_auction=is_auction,
        only_active=not (include_inactive and current_user and current_user.get("role") in ("seller", "admin")),
        sort_by=sort_by,
        cursor=cursor,
        limit=limit,
        user_id=current_user["_id"] if current_user else None,
    )


@router.get("/autocomplete")
async def autocomplete_products(
    q: str = Query(..., min_length=1, max_length=100),
    db: AsyncDatabase = Depends(get_database),
) -> List[Dict[str, Any]]:
    docs = await CatalogService(db).autocomplete_products(q)
    return [
        {
            "id": str(d["_id"]),
            "name": d.get("name", ""),
            "slug": d.get("slug", ""),
            "price": d.get("price", 0.0),
            "images": d.get("images", []),
            "rating_avg": d.get("rating_avg", 0.0),
        }
        for d in docs
    ]


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).get_product(
        validate_object_id(product_id),
        user_id=current_user["_id"] if current_user else None,
    )


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).create_product(current_user, payload)


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    payload: ProductUpdate,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> Dict[str, Any]:
    return await CatalogService(db).update_product(
        validate_object_id(product_id), current_user, payload
    )


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: str,
    current_user: Dict[str, Any] = Depends(require_roles("seller", "admin")),
    db: AsyncDatabase = Depends(get_database),
) -> None:
    await CatalogService(db).delete_product(validate_object_id(product_id), current_user)
