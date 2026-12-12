"""Reviews and Returns services."""

from typing import Any, Dict, List
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.models.common import utc_now
from app.repositories.catalog_repository import ProductRepository
from app.repositories.engagement_repository import NotificationRepository
from app.repositories.order_payment_repository import OrderRepository
from app.repositories.review_return_repository import ReturnRepository, ReviewRepository
from app.repositories.user_repository import UserRepository
from app.schemas.review_return import ReturnCreate, ReturnUpdateStatus, ReviewCreate, ReviewUpdate


class ReviewReturnService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.reviews = ReviewRepository(db)
        self.returns = ReturnRepository(db)
        self.products = ProductRepository(db)
        self.orders = OrderRepository(db)
        self.users = UserRepository(db)
        self.notifications = NotificationRepository(db)

    # --- Reviews ---
    async def list_product_reviews(self, product_id: ObjectId) -> List[Dict[str, Any]]:
        reviews = await self.reviews.list_for_product(product_id)
        for r in reviews:
            user = await self.users.find_by_id(r["user_id"])
            r["user_name"] = user["full_name"] if user else "STYLEHUB Shopper"
        return reviews

    async def create_review(self, user: Dict[str, Any], payload: ReviewCreate) -> Dict[str, Any]:
        product = await self.products.find_by_id(payload.product_id)
        if not product:
            raise NotFoundError("Product not found")
        existing = await self.reviews.find_one(
            {"product_id": payload.product_id, "user_id": user["_id"]}
        )
        if existing:
            raise ConflictError("You have already reviewed this product")

        order_id = await self.orders.check_user_purchased_product(user["_id"], payload.product_id)
        now = utc_now()
        doc = {
            "product_id": payload.product_id,
            "user_id": user["_id"],
            "order_id": order_id,
            "rating": payload.rating,
            "title": payload.title,
            "comment": payload.comment,
            "is_verified_purchase": order_id is not None,
            "helpful_count": 0,
            "created_at": now,
            "updated_at": now,
        }
        created = await self.reviews.insert_one(doc)
        avg, count = await self.reviews.compute_product_rating(payload.product_id)
        await self.products.update_rating_stats(payload.product_id, avg, count)
        created["user_name"] = user["full_name"]
        return created

    async def update_review(
        self, review_id: ObjectId, user: Dict[str, Any], payload: ReviewUpdate
    ) -> Dict[str, Any]:
        existing = await self.reviews.find_by_id(review_id)
        if not existing:
            raise NotFoundError("Review not found")
        if existing["user_id"] != user["_id"] and user["role"] != "admin":
            raise ForbiddenError("Not authorized to update this review")
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        updated = await self.reviews.update_by_id(review_id, {"$set": updates})
        avg, count = await self.reviews.compute_product_rating(existing["product_id"])
        await self.products.update_rating_stats(existing["product_id"], avg, count)
        if updated:
            updated["user_name"] = user["full_name"]
        return updated or existing

    async def delete_review(self, review_id: ObjectId, user: Dict[str, Any]) -> bool:
        existing = await self.reviews.find_by_id(review_id)
        if not existing:
            raise NotFoundError("Review not found")
        if existing["user_id"] != user["_id"] and user["role"] != "admin":
            raise ForbiddenError("Not authorized to delete this review")
        await self.reviews.delete_by_id(review_id)
        avg, count = await self.reviews.compute_product_rating(existing["product_id"])
        await self.products.update_rating_stats(existing["product_id"], avg, count)
        return True

    # --- Returns ---
    async def list_returns(self, actor: Dict[str, Any]) -> List[Dict[str, Any]]:
        if actor["role"] in ("admin", "seller"):
            return await self.returns.find_many({}, sort=[("created_at", -1)], limit=100)
        return await self.returns.list_for_user(actor["_id"])

    async def create_return(self, user_id: ObjectId, payload: ReturnCreate) -> Dict[str, Any]:
        order = await self.orders.find_by_id(payload.order_id)
        if not order or order["user_id"] != user_id:
            raise NotFoundError("Order not found")
        matching_item = next(
            (it for it in order["items"] if it["product_id"] == payload.product_id), None
        )
        if not matching_item:
            raise DomainError("Product is not part of the specified order")

        now = utc_now()
        doc = {
            "order_id": payload.order_id,
            "user_id": user_id,
            "product_id": payload.product_id,
            "reason": payload.reason,
            "status": "requested",
            "refund_amount": float(matching_item["subtotal"]),
            "admin_note": None,
            "created_at": now,
            "updated_at": now,
        }
        return await self.returns.insert_one(doc)

    async def update_return_status(
        self, return_id: ObjectId, payload: ReturnUpdateStatus
    ) -> Dict[str, Any]:
        ret = await self.returns.find_by_id(return_id)
        if not ret:
            raise NotFoundError("Return request not found")
        now = utc_now()
        updated = await self.returns.update_by_id(
            return_id,
            {"$set": {"status": payload.status, "admin_note": payload.admin_note, "updated_at": now}},
        )
        await self.notifications.insert_one(
            {
                "user_id": ret["user_id"],
                "type": "return_update",
                "title": f"Return request {payload.status}",
                "message": payload.admin_note or f"Your return status is now {payload.status}.",
                "reference_id": return_id,
                "is_read": False,
                "created_at": now,
            }
        )
        return updated or ret
