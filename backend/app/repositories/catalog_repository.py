"""Repositories for categories, brands, products (text/compound/cursor), and atomic inventory."""

import re
from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository
from app.utils.pagination import build_keyset_filter, decode_cursor, encode_cursor


class CategoryRepository(BaseRepository):
    collection_name = "categories"

    async def find_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"slug": slug})


class BrandRepository(BaseRepository):
    collection_name = "brands"

    async def find_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"slug": slug})


class ProductRepository(BaseRepository):
    collection_name = "products"

    async def find_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"slug": slug})

    async def search_and_paginate(
        self,
        *,
        q: Optional[str] = None,
        category_id: Optional[ObjectId] = None,
        brand_id: Optional[ObjectId] = None,
        seller_id: Optional[ObjectId] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_rating: Optional[float] = None,
        edition_type: Optional[str] = None,
        is_auction: Optional[bool] = None,
        only_active: bool = True,
        sort_by: str = "newest",
        cursor: Optional[str] = None,
        limit: int = 12,
    ) -> Tuple[List[Dict[str, Any]], Optional[str], bool, int]:
        """
        Execute compound filter + text search + indexed cursor-based pagination.
        """
        base_filter: Dict[str, Any] = {}
        if only_active:
            base_filter["is_active"] = True
        if category_id:
            base_filter["category_id"] = category_id
        if brand_id:
            base_filter["brand_id"] = brand_id
        if seller_id:
            base_filter["seller_id"] = seller_id
        if min_price is not None or max_price is not None:
            price_q: Dict[str, Any] = {}
            if min_price is not None:
                price_q["$gte"] = min_price
            if max_price is not None:
                price_q["$lte"] = max_price
            base_filter["price"] = price_q
        if min_rating is not None:
            base_filter["rating_avg"] = {"$gte": min_rating}
        if edition_type:
            base_filter["edition_type"] = edition_type
        if is_auction is not None:
            base_filter["is_auction"] = is_auction

        if q and q.strip():
            # Use MongoDB text search when query has >= 2 characters
            base_filter["$text"] = {"$search": q.strip()}

        sort_map = {
            "newest": ("created_at", DESCENDING),
            "price_asc": ("price", ASCENDING),
            "price_desc": ("price", DESCENDING),
            "rating": ("rating_avg", DESCENDING),
        }
        sort_field, sort_dir = sort_map.get(sort_by, ("created_at", DESCENDING))

        total_estimate = await self.collection.count_documents(base_filter)

        cursor_tuple = decode_cursor(cursor) if cursor else None
        keyset_filter = build_keyset_filter(sort_field, sort_dir, cursor_tuple)
        final_filter = {"$and": [base_filter, keyset_filter]} if keyset_filter else base_filter

        mongo_cursor = (
            self.collection.find(final_filter)
            .sort([(sort_field, sort_dir), ("_id", sort_dir)])
            .limit(limit + 1)
        )
        docs = await mongo_cursor.to_list(length=limit + 1)

        has_more = len(docs) > limit
        items = docs[:limit]
        next_cursor = None
        if has_more and items:
            last = items[-1]
            next_cursor = encode_cursor(last[sort_field], last["_id"])

        return items, next_cursor, has_more, total_estimate

    async def autocomplete(self, prefix: str, limit: int = 8) -> List[Dict[str, Any]]:
        """Fast prefix / tag autocomplete on active products."""
        cleaned = re.escape(prefix.strip())
        if not cleaned:
            return []
        regex = {"$regex": f"^{cleaned}", "$options": "i"}
        contains_regex = {"$regex": cleaned, "$options": "i"}
        cursor = (
            self.collection.find(
                {
                    "is_active": True,
                    "$or": [{"name": regex}, {"tags": regex}, {"name": contains_regex}],
                },
                {"_id": 1, "name": 1, "slug": 1, "price": 1, "images": 1, "rating_avg": 1},
            )
            .sort([("rating_avg", DESCENDING), ("created_at", DESCENDING)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def update_rating_stats(
        self, product_id: ObjectId, rating_avg: float, rating_count: int
    ) -> None:
        await self.collection.update_one(
            {"_id": product_id},
            {
                "$set": {
                    "rating_avg": round(rating_avg, 2),
                    "rating_count": rating_count,
                    "updated_at": utc_now(),
                }
            },
        )


class InventoryRepository(BaseRepository):
    collection_name = "inventory"

    async def find_by_product_id(
        self, product_id: ObjectId, session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"product_id": product_id}, session=session)

    async def find_by_product_ids(self, product_ids: List[ObjectId]) -> Dict[ObjectId, Dict[str, Any]]:
        cursor = self.collection.find({"product_id": {"$in": product_ids}})
        docs = await cursor.to_list(length=len(product_ids) or 1)
        return {doc["product_id"]: doc for doc in docs}

    async def atomic_deduct_stock(
        self,
        product_id: ObjectId,
        qty: int,
        session: Optional[AsyncClientSession] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Atomic conditional update preventing overselling:
        only deducts if `available_qty >= qty`.
        """
        return await self.collection.find_one_and_update(
            {"product_id": product_id, "available_qty": {"$gte": qty}},
            {
                "$inc": {"available_qty": -qty, "reserved_qty": qty},
                "$set": {"updated_at": utc_now()},
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    async def atomic_finalize_or_restore(
        self,
        product_id: ObjectId,
        qty: int,
        restore_to_available: bool,
        session: Optional[AsyncClientSession] = None,
    ) -> Optional[Dict[str, Any]]:
        inc_ops: Dict[str, int] = {"reserved_qty": -qty}
        if restore_to_available:
            inc_ops["available_qty"] = qty
        return await self.collection.find_one_and_update(
            {"product_id": product_id},
            {"$inc": inc_ops, "$set": {"updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    async def atomic_restock(
        self, product_id: ObjectId, delta: int
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one_and_update(
            {"product_id": product_id},
            {"$inc": {"available_qty": delta}, "$set": {"updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )
