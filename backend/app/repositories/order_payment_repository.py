"""Repositories for orders (with aggregation analytics) and payments."""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.client_session import AsyncClientSession

from app.models.common import utc_now
from app.repositories.base import BaseRepository


class OrderRepository(BaseRepository):
    collection_name = "orders"

    async def list_for_user(self, user_id: ObjectId, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)

    async def list_for_seller(self, seller_id: ObjectId, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = (
            self.collection.find({"items.seller_id": seller_id})
            .sort([("created_at", DESCENDING)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def check_user_purchased_product(self, user_id: ObjectId, product_id: ObjectId) -> Optional[ObjectId]:
        doc = await self.collection.find_one(
            {
                "user_id": user_id,
                "items.product_id": product_id,
                "status": {"$ne": "cancelled"},
            },
            {"_id": 1},
        )
        return doc["_id"] if doc else None

    async def revenue_analytics(
        self, days: int = 30, seller_id: Optional[ObjectId] = None
    ) -> Dict[str, Any]:
        """Run MongoDB aggregation pipelines for revenue and sales analytics."""
        since: datetime = utc_now() - timedelta(days=days)
        base_match: Dict[str, Any] = {
            "created_at": {"$gte": since},
            "status": {"$nin": ["cancelled", "returned"]},
        }
        if seller_id:
            base_match["items.seller_id"] = seller_id

        summary_pipeline = [
            {"$match": base_match},
            {
                "$group": {
                    "_id": None,
                    "total_orders": {"$sum": 1},
                    "total_revenue": {"$sum": "$total_amount"},
                    "avg_order_value": {"$avg": "$total_amount"},
                    "total_discount": {"$sum": "$discount_amount"},
                }
            },
        ]
        summary_docs = await (await self.collection.aggregate(summary_pipeline)).to_list(length=1)
        summary = summary_docs[0] if summary_docs else {}
        summary.pop("_id", None)
        summary = {
            "total_orders": int(summary.get("total_orders", 0)),
            "total_revenue": round(float(summary.get("total_revenue", 0.0)), 2),
            "avg_order_value": round(float(summary.get("avg_order_value", 0.0)), 2),
            "total_discount": round(float(summary.get("total_discount", 0.0)), 2),
            "window_days": days,
        }

        daily_pipeline = [
            {"$match": base_match},
            {
                "$group": {
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
                    "revenue": {"$sum": "$total_amount"},
                    "orders": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
            {"$project": {"_id": 0, "date": "$_id", "revenue": {"$round": ["$revenue", 2]}, "orders": 1}},
        ]
        daily_revenue = await (await self.collection.aggregate(daily_pipeline)).to_list(length=90)

        top_products_pipeline = [
            {"$match": base_match},
            {"$unwind": "$items"},
            *([] if not seller_id else [{"$match": {"items.seller_id": seller_id}}]),
            {
                "$group": {
                    "_id": "$items.product_id",
                    "name": {"$first": "$items.name"},
                    "sku": {"$first": "$items.sku"},
                    "units_sold": {"$sum": "$items.qty"},
                    "revenue": {"$sum": "$items.subtotal"},
                }
            },
            {"$sort": {"revenue": -1}},
            {"$limit": 10},
            {
                "$project": {
                    "_id": 0,
                    "product_id": {"$toString": "$_id"},
                    "name": 1,
                    "sku": 1,
                    "units_sold": 1,
                    "revenue": {"$round": ["$revenue", 2]},
                }
            },
        ]
        top_products = await (await self.collection.aggregate(top_products_pipeline)).to_list(length=10)

        category_pipeline = [
            {"$match": base_match},
            {"$unwind": "$items"},
            {
                "$lookup": {
                    "from": "products",
                    "localField": "items.product_id",
                    "foreignField": "_id",
                    "as": "product",
                }
            },
            {"$unwind": {"path": "$product", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": "categories",
                    "localField": "product.category_id",
                    "foreignField": "_id",
                    "as": "category",
                }
            },
            {"$unwind": {"path": "$category", "preserveNullAndEmptyArrays": True}},
            {
                "$group": {
                    "_id": {"$ifNull": ["$category.name", "Uncategorized"]},
                    "revenue": {"$sum": "$items.subtotal"},
                    "units": {"$sum": "$items.qty"},
                }
            },
            {"$sort": {"revenue": -1}},
            {
                "$project": {
                    "_id": 0,
                    "category": "$_id",
                    "revenue": {"$round": ["$revenue", 2]},
                    "units": 1,
                }
            },
        ]
        revenue_by_category = await (await self.collection.aggregate(category_pipeline)).to_list(length=20)

        status_match: Dict[str, Any] = {"created_at": {"$gte": since}}
        if seller_id:
            status_match["items.seller_id"] = seller_id
        status_pipeline = [
            {"$match": status_match},
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$project": {"_id": 0, "status": "$_id", "count": 1}},
        ]
        status_breakdown = await (await self.collection.aggregate(status_pipeline)).to_list(length=20)

        return {
            "summary": summary,
            "daily_revenue": daily_revenue,
            "top_products": top_products,
            "revenue_by_category": revenue_by_category,
            "order_status_breakdown": status_breakdown,
        }


class PaymentRepository(BaseRepository):
    collection_name = "payments"

    async def find_by_order_id(
        self, order_id: ObjectId, session: Optional[AsyncClientSession] = None
    ) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"order_id": order_id}, session=session)

    async def list_for_user(self, user_id: ObjectId, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort([("created_at", DESCENDING)]).limit(limit)
        return await cursor.to_list(length=limit)
