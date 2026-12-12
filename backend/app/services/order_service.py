"""Order checkout service using atomic inventory updates & multi-document transactions."""

import secrets
from datetime import timedelta
from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import DatabaseManager, db_manager
from app.middleware.error_handler import DomainError, ForbiddenError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.cart_wishlist_repository import CartRepository
from app.repositories.catalog_repository import InventoryRepository, ProductRepository
from app.repositories.delivery_repository import DeliveryAgentRepository, ShipmentRepository
from app.repositories.engagement_repository import (
    CouponRepository,
    LoyaltyTransactionRepository,
    NotificationRepository,
)
from app.repositories.order_payment_repository import OrderRepository, PaymentRepository
from app.repositories.seller_repository import SellerRepository
from app.repositories.user_repository import AddressRepository, UserRepository
from app.schemas.order_payment import CheckoutRequest, OrderStatusUpdate
from app.services.cart_wishlist_service import compute_coupon_discount
from app.utils.transactions import run_in_transaction


class OrderService:
    def __init__(self, db: AsyncDatabase, mgr: Optional[DatabaseManager] = None) -> None:
        self.db = db
        self.mgr = mgr or db_manager
        self.orders = OrderRepository(db)
        self.payments = PaymentRepository(db)
        self.carts = CartRepository(db)
        self.products = ProductRepository(db)
        self.inventory = InventoryRepository(db)
        self.addresses = AddressRepository(db)
        self.coupons = CouponRepository(db)
        self.users = UserRepository(db)
        self.loyalty = LoyaltyTransactionRepository(db)
        self.shipments = ShipmentRepository(db)
        self.agents = DeliveryAgentRepository(db)
        self.notifications = NotificationRepository(db)
        self.sellers = SellerRepository(db)

    async def checkout(self, user_id: ObjectId, payload: CheckoutRequest) -> Dict[str, Any]:
        cart = await self.carts.get_or_create(user_id)
        if not cart.get("items"):
            raise DomainError("Your shopping cart is empty")

        address = await self.addresses.find_by_id(payload.address_id)
        if not address or address["user_id"] != user_id:
            raise NotFoundError("Shipping address not found")

        coupon_code = payload.coupon_code or cart.get("coupon_code")

        async def _tx_work(session: Optional[AsyncClientSession]) -> Dict[str, Any]:
            now = utc_now()
            order_items: List[Dict[str, Any]] = []
            subtotal = 0.0
            deducted_items: List[tuple[ObjectId, int]] = []

            try:
                for cart_item in cart["items"]:
                    prod_id = cart_item["product_id"]
                    qty = int(cart_item["qty"])
                    product = await self.products.find_by_id(prod_id, session=session)
                    if not product or not product.get("is_active", True):
                        raise DomainError(f"Product {cart_item.get('name', prod_id)} is unavailable")

                    # Atomic conditional stock deduction to prevent overselling
                    inv_after = await self.inventory.atomic_deduct_stock(
                        prod_id, qty, session=session
                    )
                    if not inv_after:
                        raise DomainError(
                            f"Insufficient stock for '{product['name']}'", status_code=409
                        )
                    deducted_items.append((prod_id, qty))

                    unit_price = float(product["price"])
                    line_sub = round(unit_price * qty, 2)
                    subtotal += line_sub
                    order_items.append(
                        {
                            "product_id": prod_id,
                            "seller_id": product["seller_id"],
                            "sku": product["sku"],
                            "name": product["name"],
                            "qty": qty,
                            "unit_price": unit_price,
                            "subtotal": line_sub,
                            "image_url": (product.get("images") or [None])[0],
                        }
                    )

                subtotal = round(subtotal, 2)
                discount_amount = 0.0
                applied_coupon: Optional[str] = None
                if coupon_code:
                    coupon = await self.coupons.increment_usage_if_valid(coupon_code, session=session)
                    if not coupon:
                        raise DomainError(f"Coupon '{coupon_code}' is invalid, expired, or exhausted")
                    discount_amount = compute_coupon_discount(coupon, subtotal)
                    applied_coupon = coupon["code"]

                loyalty_discount = 0.0
                if payload.redeem_loyalty_points > 0:
                    # 10 points = 1 currency unit discount, capped at 50% of subtotal
                    requested_discount = round(payload.redeem_loyalty_points / 10.0, 2)
                    max_loyalty_disc = round((subtotal - discount_amount) * 0.5, 2)
                    loyalty_discount = min(requested_discount, max_loyalty_disc)
                    points_to_deduct = int(round(loyalty_discount * 10))
                    if points_to_deduct > 0:
                        updated_user = await self.users.adjust_loyalty_points(
                            user_id, -points_to_deduct, session=session
                        )
                        if not updated_user:
                            raise DomainError("Insufficient loyalty points balance")
                        await self.loyalty.insert_one(
                            {
                                "user_id": user_id,
                                "order_id": None,
                                "points_delta": -points_to_deduct,
                                "balance_after": updated_user["loyalty_points"],
                                "type": "redeemed",
                                "description": "Redeemed at checkout",
                                "created_at": now,
                            },
                            session=session,
                        )

                taxable = max(subtotal - discount_amount - loyalty_discount, 0.0)
                tax_amount = round(taxable * 0.08, 2)
                shipping_fee = 0.0 if taxable >= 999 else 49.0
                total_amount = round(taxable + tax_amount + shipping_fee, 2)

                order_number = f"SH-{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
                address_snapshot = {
                    "label": address.get("label"),
                    "recipient_name": address["recipient_name"],
                    "phone": address["phone"],
                    "line1": address["line1"],
                    "line2": address.get("line2"),
                    "city": address["city"],
                    "state": address["state"],
                    "postal_code": address["postal_code"],
                    "country": address["country"],
                    "location": address.get("location"),
                }
                payment_status = "pending" if payload.payment_method == "cod" else "paid"
                order_status = "pending" if payload.payment_method == "cod" else "confirmed"

                order_doc = {
                    "order_number": order_number,
                    "user_id": user_id,
                    "address_id": address["_id"],
                    "shipping_address_snapshot": address_snapshot,
                    "items": order_items,
                    "subtotal": subtotal,
                    "discount_amount": discount_amount,
                    "loyalty_discount": loyalty_discount,
                    "tax_amount": tax_amount,
                    "shipping_fee": shipping_fee,
                    "total_amount": total_amount,
                    "coupon_code": applied_coupon,
                    "notes": payload.notes,
                    "status": order_status,
                    "payment_status": payment_status,
                    "created_at": now,
                    "updated_at": now,
                }
                created_order = await self.orders.insert_one(order_doc, session=session)

                # Create Payment document
                await self.payments.insert_one(
                    {
                        "order_id": created_order["_id"],
                        "user_id": user_id,
                        "amount": total_amount,
                        "currency": "INR",
                        "method": payload.payment_method,
                        "provider_ref": f"PAY-{secrets.token_hex(5).upper()}",
                        "status": "pending" if payload.payment_method == "cod" else "captured",
                        "refunded_amount": 0.0,
                        "paid_at": None if payload.payment_method == "cod" else now,
                        "created_at": now,
                    },
                    session=session,
                )

                # Assign nearest available delivery agent using geospatial 2dsphere index
                dest_loc = address.get("location") or GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump()
                assigned_agent_id: Optional[ObjectId] = None
                if session is None:
                    # Only run $geoNear outside transaction if needed or safely look up
                    coords = dest_loc.get("coordinates", [77.5946, 12.9716])
                    nearby = await self.agents.find_nearby_available(coords[0], coords[1], limit=1)
                    if nearby:
                        assigned_agent_id = nearby[0]["_id"]
                        await self.agents.increment_active_deliveries(assigned_agent_id, 1)

                # Create Shipment document
                tracking_number = f"TRK-{secrets.token_hex(4).upper()}"
                await self.shipments.insert_one(
                    {
                        "order_id": created_order["_id"],
                        "delivery_agent_id": assigned_agent_id,
                        "tracking_number": tracking_number,
                        "carrier": "STYLEHUB Express",
                        "status": "pending",
                        "current_location": GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump(),
                        "destination_location": dest_loc,
                        "estimated_delivery_at": now + timedelta(days=3),
                        "events": [
                            {
                                "status": "pending",
                                "note": "Order confirmed and queued for packing",
                                "location": None,
                                "timestamp": now,
                            }
                        ],
                        "created_at": now,
                        "updated_at": now,
                    },
                    session=session,
                )

                # Award loyalty points (1 point per 50 spent)
                earned_points = max(int(total_amount // 50), 1)
                user_after_earn = await self.users.adjust_loyalty_points(
                    user_id, earned_points, session=session
                )
                if user_after_earn:
                    await self.loyalty.insert_one(
                        {
                            "user_id": user_id,
                            "order_id": created_order["_id"],
                            "points_delta": earned_points,
                            "balance_after": user_after_earn["loyalty_points"],
                            "type": "earned",
                            "description": f"Earned from order {order_number}",
                            "created_at": now,
                        },
                        session=session,
                    )

                # Clear cart & create customer notification
                await self.carts.clear_cart(user_id, session=session)
                await self.notifications.insert_one(
                    {
                        "user_id": user_id,
                        "type": "order_created",
                        "title": f"Order {order_number} placed",
                        "message": f"Your STYLEHUB order totaling {total_amount} has been {order_status}.",
                        "reference_id": created_order["_id"],
                        "is_read": False,
                        "created_at": now,
                    },
                    session=session,
                )
                return created_order
            except Exception:
                # Compensating rollback if running without replica-set transaction
                if session is None and deducted_items:
                    for prod_id, qty in deducted_items:
                        await self.inventory.atomic_finalize_or_restore(
                            prod_id, qty, restore_to_available=True, session=None
                        )
                raise

        created_order, used_tx = await run_in_transaction(self.mgr, _tx_work)
        created_order["used_transaction"] = used_tx
        return created_order

    async def list_orders(self, actor: Dict[str, Any], limit: int = 50) -> List[Dict[str, Any]]:
        if actor["role"] == "admin" or actor["role"] == "delivery_agent":
            return await self.orders.find_many({}, sort=[("created_at", -1)], limit=limit)
        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if not seller:
                return []
            return await self.orders.list_for_seller(seller["_id"], limit=limit)
        return await self.orders.list_for_user(actor["_id"], limit=limit)

    async def get_order(self, order_id: ObjectId, actor: Dict[str, Any]) -> Dict[str, Any]:
        order = await self.orders.find_by_id(order_id)
        if not order:
            raise NotFoundError("Order not found")
        if actor["role"] == "customer" and order["user_id"] != actor["_id"]:
            raise ForbiddenError("Not authorized to view this order")
        return order

    async def update_order_status(
        self, order_id: ObjectId, actor: Dict[str, Any], payload: OrderStatusUpdate
    ) -> Dict[str, Any]:
        order = await self.orders.find_by_id(order_id)
        if not order:
            raise NotFoundError("Order not found")
        if actor["role"] == "customer":
            if order["user_id"] != actor["_id"] or payload.status != "cancelled":
                raise ForbiddenError("Customers can only cancel their own pending/confirmed orders")
            if order["status"] not in ("pending", "confirmed", "processing"):
                raise DomainError("Order can no longer be cancelled")

        now = utc_now()
        old_status = order["status"]
        updates: Dict[str, Any] = {"status": payload.status, "updated_at": now}

        if payload.status == "cancelled" and old_status != "cancelled":
            for item in order["items"]:
                await self.inventory.atomic_finalize_or_restore(
                    item["product_id"], item["qty"], restore_to_available=True
                )
            if order["payment_status"] == "paid":
                updates["payment_status"] = "refunded"
                await self.payments.collection.update_one(
                    {"order_id": order_id},
                    {"$set": {"status": "refunded", "refunded_amount": order["total_amount"]}},
                )
        elif payload.status == "delivered" and old_status != "delivered":
            for item in order["items"]:
                await self.inventory.atomic_finalize_or_restore(
                    item["product_id"], item["qty"], restore_to_available=False
                )
            if order["payment_status"] == "pending":
                updates["payment_status"] = "paid"
                await self.payments.collection.update_one(
                    {"order_id": order_id},
                    {"$set": {"status": "captured", "paid_at": now}},
                )

        updated = await self.orders.update_by_id(order_id, {"$set": updates})
        await self.notifications.insert_one(
            {
                "user_id": order["user_id"],
                "type": "order_status",
                "title": f"Order {order['order_number']} {payload.status}",
                "message": payload.note or f"Order status updated to {payload.status}.",
                "reference_id": order_id,
                "is_read": False,
                "created_at": now,
            }
        )
        return updated or order
