"""Catalog service: Categories, Brands, Products (search/cursor pagination), Inventory."""

from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ConflictError, ForbiddenError, NotFoundError
from app.models.common import utc_now
from app.repositories.catalog_repository import (
    BrandRepository,
    CategoryRepository,
    InventoryRepository,
    ProductRepository,
)
from app.repositories.engagement_repository import RecentlyViewedRepository, SearchHistoryRepository
from app.repositories.seller_repository import SellerRepository
from app.schemas.catalog import (
    BrandCreate,
    BrandUpdate,
    CategoryCreate,
    CategoryUpdate,
    InventoryUpdate,
    ProductCreate,
    ProductUpdate,
)
from app.utils.security import slugify


class CatalogService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.categories = CategoryRepository(db)
        self.brands = BrandRepository(db)
        self.products = ProductRepository(db)
        self.inventory = InventoryRepository(db)
        self.sellers = SellerRepository(db)
        self.search_history = SearchHistoryRepository(db)
        self.recently_viewed = RecentlyViewedRepository(db)

    # --- Categories ---
    async def list_categories(self) -> List[Dict[str, Any]]:
        return await self.categories.find_many({}, sort=[("name", 1)], limit=100)

    async def create_category(self, payload: CategoryCreate) -> Dict[str, Any]:
        slug = payload.slug or slugify(payload.name)
        if await self.categories.find_by_slug(slug):
            raise ConflictError(f"Category slug '{slug}' already exists")
        doc = {**payload.model_dump(), "slug": slug, "created_at": utc_now()}
        return await self.categories.insert_one(doc)

    async def update_category(self, category_id: ObjectId, payload: CategoryUpdate) -> Dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        updated = await self.categories.update_by_id(category_id, {"$set": updates})
        if not updated:
            raise NotFoundError("Category not found")
        return updated

    async def delete_category(self, category_id: ObjectId) -> bool:
        if not await self.categories.delete_by_id(category_id):
            raise NotFoundError("Category not found")
        return True

    # --- Brands ---
    async def list_brands(self) -> List[Dict[str, Any]]:
        return await self.brands.find_many({}, sort=[("name", 1)], limit=100)

    async def create_brand(self, payload: BrandCreate) -> Dict[str, Any]:
        slug = payload.slug or slugify(payload.name)
        if await self.brands.find_by_slug(slug):
            raise ConflictError(f"Brand slug '{slug}' already exists")
        doc = {**payload.model_dump(), "slug": slug, "created_at": utc_now()}
        return await self.brands.insert_one(doc)

    async def update_brand(self, brand_id: ObjectId, payload: BrandUpdate) -> Dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        updated = await self.brands.update_by_id(brand_id, {"$set": updates})
        if not updated:
            raise NotFoundError("Brand not found")
        return updated

    async def delete_brand(self, brand_id: ObjectId) -> bool:
        if not await self.brands.delete_by_id(brand_id):
            raise NotFoundError("Brand not found")
        return True

    # --- Products ---
    async def list_products(
        self,
        *,
        q: Optional[str] = None,
        category_id: Optional[str] = None,
        brand_id: Optional[str] = None,
        seller_id: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_rating: Optional[float] = None,
        edition_type: Optional[str] = None,
        is_auction: Optional[bool] = None,
        only_active: bool = True,
        sort_by: str = "newest",
        cursor: Optional[str] = None,
        limit: int = 12,
        user_id: Optional[ObjectId] = None,
    ) -> Dict[str, Any]:
        cat_oid = ObjectId(category_id) if category_id and ObjectId.is_valid(category_id) else None
        brand_oid = ObjectId(brand_id) if brand_id and ObjectId.is_valid(brand_id) else None
        seller_oid = ObjectId(seller_id) if seller_id and ObjectId.is_valid(seller_id) else None

        items, next_cursor, has_more, total_estimate = await self.products.search_and_paginate(
            q=q,
            category_id=cat_oid,
            brand_id=brand_oid,
            seller_id=seller_oid,
            min_price=min_price,
            max_price=max_price,
            min_rating=min_rating,
            edition_type=edition_type,
            is_auction=is_auction,
            only_active=only_active,
            sort_by=sort_by,
            cursor=cursor,
            limit=limit,
        )

        # Attach live available stock from `inventory` collection
        if items:
            inv_map = await self.inventory.find_by_product_ids([p["_id"] for p in items])
            for p in items:
                inv = inv_map.get(p["_id"])
                p["available_qty"] = inv["available_qty"] if inv else 0

        if user_id and q and q.strip() and not cursor:
            await self.search_history.insert_one(
                {
                    "user_id": user_id,
                    "query": q.strip(),
                    "filters_used": {
                        "category_id": category_id,
                        "brand_id": brand_id,
                        "min_price": min_price,
                        "max_price": max_price,
                    },
                    "results_count": total_estimate,
                    "created_at": utc_now(),
                }
            )

        return {
            "items": items,
            "next_cursor": next_cursor,
            "has_more": has_more,
            "total_estimate": total_estimate,
        }

    async def autocomplete_products(self, q: str) -> List[Dict[str, Any]]:
        return await self.products.autocomplete(q)

    async def get_product(
        self, product_id: ObjectId, user_id: Optional[ObjectId] = None
    ) -> Dict[str, Any]:
        product = await self.products.find_by_id(product_id)
        if not product:
            raise NotFoundError("Product not found")
        inv = await self.inventory.find_by_product_id(product_id)
        product["available_qty"] = inv["available_qty"] if inv else 0
        if user_id:
            await self.recently_viewed.record_view(user_id, product_id)
        return product

    async def create_product(self, actor: Dict[str, Any], payload: ProductCreate) -> Dict[str, Any]:
        seller_id = payload.seller_id
        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if not seller:
                raise NotFoundError("Seller profile not found")
            seller_id = seller["_id"]
        elif not seller_id:
            # Admin fallback: pick first seller or require seller_id
            sellers = await self.sellers.find_many({}, limit=1)
            if not sellers:
                raise NotFoundError("No seller available to own product")
            seller_id = sellers[0]["_id"]

        if not await self.categories.find_by_id(payload.category_id):
            raise NotFoundError("Category not found")
        if not await self.brands.find_by_id(payload.brand_id):
            raise NotFoundError("Brand not found")

        now = utc_now()
        slug = payload.slug or slugify(f"{payload.name}-{payload.sku}")
        product_doc = {
            **payload.model_dump(exclude={"initial_stock", "warehouse_location", "seller_id", "slug"}),
            "seller_id": seller_id,
            "slug": slug,
            "rating_avg": 0.0,
            "rating_count": 0,
            "created_at": now,
            "updated_at": now,
        }
        created = await self.products.insert_one(product_doc)

        # Create corresponding inventory record
        await self.inventory.insert_one(
            {
                "product_id": created["_id"],
                "seller_id": seller_id,
                "sku": payload.sku,
                "available_qty": payload.initial_stock,
                "reserved_qty": 0,
                "reorder_level": 10,
                "warehouse_location": payload.warehouse_location,
                "updated_at": now,
            }
        )
        created["available_qty"] = payload.initial_stock
        return created

    async def update_product(
        self, product_id: ObjectId, actor: Dict[str, Any], payload: ProductUpdate
    ) -> Dict[str, Any]:
        existing = await self.products.find_by_id(product_id)
        if not existing:
            raise NotFoundError("Product not found")
        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if not seller or existing["seller_id"] != seller["_id"]:
                raise ForbiddenError("You can only edit your own store products")

        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        updated = await self.products.update_by_id(product_id, {"$set": updates})
        if not updated:
            raise NotFoundError("Product not found")
        inv = await self.inventory.find_by_product_id(product_id)
        updated["available_qty"] = inv["available_qty"] if inv else 0
        return updated

    async def delete_product(self, product_id: ObjectId, actor: Dict[str, Any]) -> bool:
        existing = await self.products.find_by_id(product_id)
        if not existing:
            raise NotFoundError("Product not found")
        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if not seller or existing["seller_id"] != seller["_id"]:
                raise ForbiddenError("You can only delete your own store products")
        await self.products.delete_by_id(product_id)
        inv = await self.inventory.find_by_product_id(product_id)
        if inv:
            await self.inventory.delete_by_id(inv["_id"])
        return True

    # --- Inventory ---
    async def list_inventory(self, seller_id: Optional[ObjectId] = None) -> List[Dict[str, Any]]:
        query: Dict[str, Any] = {"seller_id": seller_id} if seller_id else {}
        return await self.inventory.find_many(query, sort=[("available_qty", 1)], limit=200)

    async def update_inventory(
        self, product_id: ObjectId, payload: InventoryUpdate
    ) -> Dict[str, Any]:
        inv = await self.inventory.find_by_product_id(product_id)
        if not inv:
            raise NotFoundError("Inventory record not found for product")
        if payload.restock_delta:
            updated = await self.inventory.atomic_restock(product_id, payload.restock_delta)
            return updated or inv
        updates = payload.model_dump(exclude_unset=True, exclude={"restock_delta"})
        updates["updated_at"] = utc_now()
        return await self.inventory.update_by_id(inv["_id"], {"$set": updates}) or inv
