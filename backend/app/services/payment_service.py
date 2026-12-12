"""Payments management service."""

from typing import Any, Dict, List
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ForbiddenError, NotFoundError
from app.models.common import utc_now
from app.repositories.order_payment_repository import OrderRepository, PaymentRepository
from app.schemas.order_payment import PaymentUpdateStatus


class PaymentService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.payments = PaymentRepository(db)
        self.orders = OrderRepository(db)

    async def list_payments(self, actor: Dict[str, Any], limit: int = 50) -> List[Dict[str, Any]]:
        if actor["role"] == "admin":
            return await self.payments.find_many({}, sort=[("created_at", -1)], limit=limit)
        return await self.payments.list_for_user(actor["_id"], limit=limit)

    async def get_by_order(self, order_id: ObjectId, actor: Dict[str, Any]) -> Dict[str, Any]:
        payment = await self.payments.find_by_order_id(order_id)
        if not payment:
            raise NotFoundError("Payment record not found")
        if actor["role"] != "admin" and payment["user_id"] != actor["_id"]:
            raise ForbiddenError("Not authorized to view this payment")
        return payment

    async def update_payment_status(
        self, payment_id: ObjectId, payload: PaymentUpdateStatus
    ) -> Dict[str, Any]:
        payment = await self.payments.find_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment not found")
        now = utc_now()
        updates: Dict[str, Any] = {"status": payload.status, "updated_at": now}
        if payload.provider_ref:
            updates["provider_ref"] = payload.provider_ref
        if payload.status == "captured":
            updates["paid_at"] = now
        if payload.refunded_amount is not None:
            updates["refunded_amount"] = payload.refunded_amount

        updated = await self.payments.update_by_id(payment_id, {"$set": updates})
        order_pay_map = {
            "captured": "paid",
            "failed": "failed",
            "refunded": "refunded",
            "pending": "pending",
        }
        if payload.status in order_pay_map:
            await self.orders.update_by_id(
                payment["order_id"],
                {"$set": {"payment_status": order_pay_map[payload.status], "updated_at": now}},
            )
        return updated or payment
