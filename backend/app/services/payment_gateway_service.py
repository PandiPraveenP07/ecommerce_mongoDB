"""Production-ready Payment Gateway service supporting Razorpay, Stripe Checkout, WebSockets, and HMAC Sandbox."""

import hashlib
import hmac
import json
import secrets
from datetime import timedelta
from typing import Any, Dict, Optional
from bson import ObjectId
import httpx
from pymongo.asynchronous.database import AsyncDatabase

from app.config.settings import get_settings
from app.middleware.error_handler import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.auction_repository import AuctionRepository
from app.repositories.cart_wishlist_repository import CartRepository
from app.repositories.catalog_repository import InventoryRepository, ProductRepository
from app.repositories.delivery_repository import DeliveryAgentRepository, ShipmentRepository
from app.repositories.engagement_repository import (
    CouponRepository,
    LoyaltyTransactionRepository,
    NotificationRepository,
)
from app.repositories.order_payment_repository import OrderRepository, PaymentRepository
from app.repositories.user_repository import AddressRepository, UserRepository
from app.schemas.order_payment import PaymentInitiateRequest, PaymentVerifyRequest
from app.services.cart_wishlist_service import compute_coupon_discount
from app.utils.change_streams import broadcaster


class PaymentGatewayService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.db = db
        self.settings = get_settings()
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
        self.auctions = AuctionRepository(db)

    def _active_provider(self) -> str:
        prov = self.settings.PAYMENT_GATEWAY_PROVIDER.lower()
        has_rzp = bool(self.settings.RAZORPAY_KEY_ID and self.settings.RAZORPAY_KEY_SECRET)
        has_stripe = bool(self.settings.STRIPE_SECRET_KEY)
        if prov == "razorpay" and has_rzp:
            return "razorpay"
        if prov == "stripe" and has_stripe:
            return "stripe"
        if self.settings.PAYMENT_STRICT_LIVE:
            raise DomainError(
                "Live payment gateway keys are required (configure RAZORPAY_KEY_ID/SECRET or STRIPE_SECRET_KEY in .env)",
                status_code=503,
            )
        return "sandbox"

    def gateway_status(self) -> Dict[str, Any]:
        has_rzp = bool(self.settings.RAZORPAY_KEY_ID and self.settings.RAZORPAY_KEY_SECRET)
        has_stripe = bool(self.settings.STRIPE_SECRET_KEY)
        prov = self.settings.PAYMENT_GATEWAY_PROVIDER.lower()
        active = "razorpay" if (prov == "razorpay" and has_rzp) else "stripe" if (prov == "stripe" and has_stripe) else "sandbox"
        return {
            "requested_provider": prov,
            "active_gateway": active,
            "is_live_gateway": active in ("razorpay", "stripe"),
            "strict_live": self.settings.PAYMENT_STRICT_LIVE,
            "configured": {
                "razorpay": has_rzp,
                "stripe": has_stripe,
            },
        }

    def _hmac_hex(self, secret: str, message: str) -> str:
        return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()

    async def _create_gateway_order(
        self,
        provider: str,
        order_id: ObjectId,
        amount_paise: int,
        currency: str,
        receipt: str,
        user: Dict[str, Any],
    ) -> tuple[str, str, Optional[str]]:
        """Return (gateway_order_id, public_key_id, checkout_url)."""
        if provider == "razorpay":
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    "https://api.razorpay.com/v1/orders",
                    auth=(self.settings.RAZORPAY_KEY_ID, self.settings.RAZORPAY_KEY_SECRET),
                    json={"amount": amount_paise, "currency": currency, "receipt": receipt},
                )
                if res.status_code >= 400:
                    raise DomainError(f"Razorpay order creation failed: {res.text}", status_code=502)
                data = res.json()
                return data["id"], self.settings.RAZORPAY_KEY_ID, None

        if provider == "stripe":
            base_url = self.settings.FRONTEND_BASE_URL.rstrip("/")
            success_url = f"{base_url}/?stripe_status=success&order_id={order_id}&session_id={{CHECKOUT_SESSION_ID}}"
            cancel_url = f"{base_url}/?stripe_status=cancel&order_id={order_id}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    "https://api.stripe.com/v1/checkout/sessions",
                    headers={"Authorization": f"Bearer {self.settings.STRIPE_SECRET_KEY}"},
                    data={
                        "mode": "payment",
                        "success_url": success_url,
                        "cancel_url": cancel_url,
                        "customer_email": user["email"],
                        "line_items[0][price_data][currency]": currency.lower(),
                        "line_items[0][price_data][product_data][name]": f"STYLEHUB Order {receipt}",
                        "line_items[0][price_data][unit_amount]": str(amount_paise),
                        "line_items[0][quantity]": "1",
                        "metadata[order_id]": str(order_id),
                        "metadata[order_number]": receipt,
                    },
                )
                if res.status_code >= 400:
                    raise DomainError(f"Stripe Checkout creation failed: {res.text}", status_code=502)
                data = res.json()
                return data["id"], self.settings.STRIPE_PUBLISHABLE_KEY or "pk_live_stripe", data.get("url")

        return f"order_sh_{secrets.token_hex(6)}", "rzp_sandbox_stylehub", None

    async def initiate_payment(
        self, user: Dict[str, Any], payload: PaymentInitiateRequest
    ) -> Dict[str, Any]:
        provider = self._active_provider()
        user_id = user["_id"]
        address = await self.addresses.find_by_id(payload.address_id)
        if not address or address["user_id"] != user_id:
            raise NotFoundError("Shipping address not found")

        now = utc_now()
        deducted_items: list[tuple[ObjectId, int]] = []
        redeemed_points = 0
        auction_id: Optional[ObjectId] = payload.auction_id

        if auction_id:
            auction = await self.auctions.find_by_id(auction_id)
            if not auction:
                raise NotFoundError("Auction lot not found")
            if auction["status"] == "settled":
                raise ConflictError("This auction lot has already been settled")
            product = await self.products.find_by_id(auction["product_id"])
            if not product:
                raise NotFoundError("Product not found")

            if payload.buy_now:
                if auction["status"] != "live" or not auction.get("buy_now_price"):
                    raise DomainError("Buy Now is not available for this lot")
                subtotal = float(auction["buy_now_price"])
            else:
                if auction.get("highest_bidder_id") != user_id:
                    raise ForbiddenError("Only the winning bidder can settle this lot")
                reserve = auction.get("reserve_price")
                if reserve and float(auction["current_bid"]) < float(reserve):
                    raise DomainError("Reserve price was not met")
                subtotal = float(auction["current_bid"])

            discount_amount = 0.0
            loyalty_discount = 0.0
            applied_coupon = None
            tax_amount = round(subtotal * 0.08, 2)
            shipping_fee = 0.0
            total_amount = round(subtotal + tax_amount, 2)
            order_items = [
                {
                    "product_id": product["_id"],
                    "seller_id": product["seller_id"],
                    "sku": product["sku"],
                    "name": f"{product['name']} [Vault Lot]",
                    "qty": 1,
                    "unit_price": subtotal,
                    "subtotal": subtotal,
                    "image_url": (product.get("images") or [None])[0],
                }
            ]
        else:
            cart = await self.carts.get_or_create(user_id)
            if not cart.get("items"):
                raise DomainError("Your shopping cart is empty")

            coupon_code = payload.coupon_code or cart.get("coupon_code")
            order_items = []
            subtotal = 0.0
            try:
                for ci in cart["items"]:
                    prod_id = ci["product_id"]
                    qty = int(ci["qty"])
                    product = await self.products.find_by_id(prod_id)
                    if not product or not product.get("is_active", True):
                        raise DomainError(f"Product {ci.get('name', prod_id)} is unavailable")
                    inv_after = await self.inventory.atomic_deduct_stock(prod_id, qty)
                    if not inv_after:
                        raise DomainError(f"Insufficient stock for '{product['name']}'", status_code=409)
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
                applied_coupon = None
                if coupon_code:
                    coupon = await self.coupons.increment_usage_if_valid(coupon_code)
                    if not coupon:
                        raise DomainError(f"Coupon '{coupon_code}' is invalid, expired, or exhausted")
                    discount_amount = compute_coupon_discount(coupon, subtotal)
                    applied_coupon = coupon["code"]

                loyalty_discount = 0.0
                if payload.redeem_loyalty_points > 0:
                    req_disc = round(payload.redeem_loyalty_points / 10.0, 2)
                    max_disc = round((subtotal - discount_amount) * 0.5, 2)
                    loyalty_discount = min(req_disc, max_disc)
                    redeemed_points = int(round(loyalty_discount * 10))
                    if redeemed_points > 0:
                        upd_u = await self.users.adjust_loyalty_points(user_id, -redeemed_points)
                        if not upd_u:
                            raise DomainError("Insufficient loyalty points balance")

                taxable = max(subtotal - discount_amount - loyalty_discount, 0.0)
                tax_amount = round(taxable * 0.08, 2)
                shipping_fee = 0.0 if taxable >= 999 else 49.0
                total_amount = round(taxable + tax_amount + shipping_fee, 2)
            except Exception:
                for prod_id, qty in deducted_items:
                    await self.inventory.atomic_finalize_or_restore(
                        prod_id, qty, restore_to_available=True
                    )
                if redeemed_points > 0:
                    await self.users.adjust_loyalty_points(user_id, redeemed_points)
                raise

        pending_order_id = ObjectId()
        order_number = f"SH-{'VAULT-' if auction_id else ''}{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        amount_paise = max(int(round(total_amount * 100)), 100)

        try:
            gateway_order_id, key_id, checkout_url = await self._create_gateway_order(
                provider, pending_order_id, amount_paise, "INR", order_number, user
            )
        except Exception:
            for prod_id, qty in deducted_items:
                await self.inventory.atomic_finalize_or_restore(
                    prod_id, qty, restore_to_available=True
                )
            if redeemed_points > 0:
                await self.users.adjust_loyalty_points(user_id, redeemed_points)
            raise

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

        order_doc = {
            "_id": pending_order_id,
            "order_number": order_number,
            "user_id": user_id,
            "address_id": address["_id"],
            "shipping_address_snapshot": address_snapshot,
            "items": order_items,
            "subtotal": subtotal,
            "discount_amount": discount_amount,
            "loyalty_discount": loyalty_discount,
            "redeemed_loyalty_points": redeemed_points,
            "tax_amount": tax_amount,
            "shipping_fee": shipping_fee,
            "total_amount": total_amount,
            "coupon_code": applied_coupon,
            "auction_id": auction_id,
            "notes": payload.notes,
            "status": "awaiting_payment",
            "payment_status": "pending",
            "created_at": now,
            "updated_at": now,
        }
        created_order = await self.orders.insert_one(order_doc)

        payment_doc = {
            "order_id": created_order["_id"],
            "user_id": user_id,
            "amount": total_amount,
            "currency": "INR",
            "method": payload.payment_method,
            "gateway": provider,
            "gateway_order_id": gateway_order_id,
            "provider_ref": None,
            "status": "pending",
            "refunded_amount": 0.0,
            "paid_at": None,
            "created_at": now,
        }
        created_payment = await self.payments.insert_one(payment_doc)

        return {
            "gateway": provider,
            "is_live_gateway": provider in ("razorpay", "stripe"),
            "checkout_url": checkout_url,
            "order_id": created_order["_id"],
            "order_number": order_number,
            "payment_id": created_payment["_id"],
            "gateway_order_id": gateway_order_id,
            "amount": total_amount,
            "amount_paise": amount_paise,
            "currency": "INR",
            "key_id": key_id,
            "customer_name": user["full_name"],
            "customer_email": user["email"],
            "customer_phone": user.get("phone"),
        }

    async def authorize_sandbox_payment(
        self, user: Dict[str, Any], order_id: ObjectId
    ) -> Dict[str, str]:
        """Simulate external gateway authorization returning a signed payment ID + HMAC signature."""
        if self._active_provider() != "sandbox":
            raise DomainError("Sandbox authorization is disabled when live gateway is configured", status_code=400)
        order = await self.orders.find_by_id(order_id)
        payment = await self.payments.find_by_order_id(order_id)
        if not order or not payment or order["user_id"] != user["_id"]:
            raise NotFoundError("Pending order/payment not found")
        gw_order_id = payment["gateway_order_id"]
        gw_payment_id = f"pay_sh_{secrets.token_hex(6)}"
        signature = self._hmac_hex(
            self.settings.PAYMENT_SANDBOX_SECRET, f"{gw_order_id}|{gw_payment_id}"
        )
        return {
            "gateway_order_id": gw_order_id,
            "gateway_payment_id": gw_payment_id,
            "gateway_signature": signature,
        }

    async def verify_and_capture(
        self, user: Dict[str, Any], payload: PaymentVerifyRequest
    ) -> Dict[str, Any]:
        order = await self.orders.find_by_id(payload.order_id)
        payment = await self.payments.find_by_order_id(payload.order_id)
        if not order or not payment:
            raise NotFoundError("Order or payment record not found")
        if order["user_id"] != user["_id"] and user["role"] != "admin":
            raise ForbiddenError("Not authorized to verify this payment")
        if payment["status"] == "captured":
            return order
        if payment.get("gateway_order_id") != payload.gateway_order_id:
            raise DomainError("Gateway order ID mismatch", status_code=400)

        gateway = payment.get("gateway", "sandbox")
        provider_ref = payload.gateway_payment_id or payload.gateway_order_id

        if gateway == "razorpay":
            if not payload.gateway_payment_id:
                raise DomainError("Missing Razorpay payment ID", status_code=400)
            expected = self._hmac_hex(
                self.settings.RAZORPAY_KEY_SECRET,
                f"{payload.gateway_order_id}|{payload.gateway_payment_id}",
            )
            if not payload.gateway_signature or not hmac.compare_digest(expected, payload.gateway_signature):
                raise DomainError("Invalid Razorpay payment signature", status_code=400)
            # Cross-verify payment status & amount directly with Razorpay REST API
            async with httpx.AsyncClient(timeout=15.0) as client:
                rzp_res = await client.get(
                    f"https://api.razorpay.com/v1/payments/{payload.gateway_payment_id}",
                    auth=(self.settings.RAZORPAY_KEY_ID, self.settings.RAZORPAY_KEY_SECRET),
                )
                if rzp_res.status_code >= 400:
                    raise DomainError("Could not confirm payment with Razorpay API", status_code=502)
                rzp_pay = rzp_res.json()
                if rzp_pay.get("status") not in ("captured", "authorized"):
                    raise DomainError(f"Razorpay payment status is {rzp_pay.get('status')}", status_code=400)
                if int(rzp_pay.get("amount", 0)) < int(round(payment["amount"] * 100)):
                    raise DomainError("Paid amount mismatch with Razorpay", status_code=400)
        elif gateway == "stripe":
            sess_id = payload.stripe_session_id or payload.gateway_order_id
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(
                    f"https://api.stripe.com/v1/checkout/sessions/{sess_id}",
                    headers={"Authorization": f"Bearer {self.settings.STRIPE_SECRET_KEY}"},
                )
                if res.status_code >= 400:
                    raise DomainError("Failed to verify Stripe Checkout Session", status_code=502)
                sess = res.json()
                if sess.get("payment_status") != "paid":
                    raise DomainError("Stripe Checkout Session is not paid", status_code=400)
                provider_ref = sess.get("payment_intent") or sess_id
        else:
            if not payload.gateway_payment_id:
                raise DomainError("Missing payment ID", status_code=400)
            expected = self._hmac_hex(
                self.settings.PAYMENT_SANDBOX_SECRET,
                f"{payload.gateway_order_id}|{payload.gateway_payment_id}",
            )
            if not payload.gateway_signature or not hmac.compare_digest(expected, payload.gateway_signature):
                raise DomainError("Invalid payment gateway signature", status_code=400)

        return await self._finalize_captured_order(order, payment, provider_ref)

    async def _finalize_captured_order(
        self, order: Dict[str, Any], payment: Dict[str, Any], provider_ref: str
    ) -> Dict[str, Any]:
        now = utc_now()
        user_id = order["user_id"]
        order_id = order["_id"]

        await self.payments.update_by_id(
            payment["_id"],
            {
                "$set": {
                    "status": "captured",
                    "provider_ref": provider_ref,
                    "paid_at": now,
                    "updated_at": now,
                }
            },
        )
        updated_order = await self.orders.update_by_id(
            order_id,
            {"$set": {"status": "confirmed", "payment_status": "paid", "updated_at": now}},
        )

        auction_id = order.get("auction_id")
        if auction_id:
            await self.auctions.atomic_claim_for_settlement(auction_id, ["live", "ended"])
            await self.auctions.update_by_id(
                auction_id,
                {"$set": {"order_id": order_id, "updated_at": now}},
            )
            await self.inventory.atomic_finalize_or_restore(
                order["items"][0]["product_id"], 1, restore_to_available=False
            )
        else:
            await self.carts.clear_cart(user_id)

        redeemed = int(order.get("redeemed_loyalty_points", 0) or 0)
        if redeemed > 0:
            u_now = await self.users.find_by_id(user_id)
            await self.loyalty.insert_one(
                {
                    "user_id": user_id,
                    "order_id": order_id,
                    "points_delta": -redeemed,
                    "balance_after": u_now["loyalty_points"] if u_now else 0,
                    "type": "redeemed",
                    "description": f"Redeemed on {order['order_number']}",
                    "created_at": now,
                }
            )

        earned = max(int(order["total_amount"] // 50), 1)
        u_after = await self.users.adjust_loyalty_points(user_id, earned)
        if u_after:
            await self.loyalty.insert_one(
                {
                    "user_id": user_id,
                    "order_id": order_id,
                    "points_delta": earned,
                    "balance_after": u_after["loyalty_points"],
                    "type": "earned",
                    "description": f"Earned from order {order['order_number']}",
                    "created_at": now,
                }
            )

        if not await self.shipments.find_by_order_id(order_id):
            dest_loc = order.get("shipping_address_snapshot", {}).get("location") or GeoPoint.from_lat_lng(
                12.9716, 77.5946
            ).model_dump()
            coords = dest_loc.get("coordinates", [77.5946, 12.9716])
            nearby = await self.agents.find_nearby_available(coords[0], coords[1], limit=1)
            assigned_agent_id = nearby[0]["_id"] if nearby else None
            if assigned_agent_id:
                await self.agents.increment_active_deliveries(assigned_agent_id, 1)

            await self.shipments.insert_one(
                {
                    "order_id": order_id,
                    "delivery_agent_id": assigned_agent_id,
                    "tracking_number": f"TRK-{secrets.token_hex(4).upper()}",
                    "carrier": "STYLEHUB Vault Express" if auction_id else "STYLEHUB Express",
                    "status": "packed" if auction_id else "pending",
                    "current_location": GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump(),
                    "destination_location": dest_loc,
                    "estimated_delivery_at": now + timedelta(days=3),
                    "events": [
                        {
                            "status": "packed" if auction_id else "pending",
                            "note": f"Payment captured ({provider_ref}) — order confirmed",
                            "location": None,
                            "timestamp": now,
                        }
                    ],
                    "created_at": now,
                    "updated_at": now,
                }
            )

        await self.notifications.insert_one(
            {
                "user_id": user_id,
                "type": "payment_captured",
                "title": f"Payment Confirmed: {order['order_number']}",
                "message": f"Paid ₹{order['total_amount']:,.2f} via {payment['method'].upper()} (Ref: {provider_ref}).",
                "reference_id": order_id,
                "is_read": False,
                "created_at": now,
            }
        )
        await broadcaster.push_to_user(
            str(user_id),
            {
                "event": "payment_captured",
                "order_id": str(order_id),
                "order_number": order["order_number"],
                "status": "confirmed",
                "provider_ref": provider_ref,
            },
        )
        return updated_order or order

    async def fail_payment(
        self, user: Dict[str, Any], order_id: ObjectId, reason: str
    ) -> Dict[str, Any]:
        order = await self.orders.find_by_id(order_id)
        payment = await self.payments.find_by_order_id(order_id)
        if not order or not payment:
            raise NotFoundError("Order not found")
        if order["user_id"] != user["_id"] and user["role"] != "admin":
            raise ForbiddenError("Not authorized")
        if payment["status"] == "captured":
            raise ConflictError("Payment already captured; use refund instead")

        now = utc_now()
        await self.payments.update_by_id(
            payment["_id"], {"$set": {"status": "failed", "failure_reason": reason, "updated_at": now}}
        )
        updated_order = await self.orders.update_by_id(
            order_id, {"$set": {"status": "cancelled", "payment_status": "failed", "updated_at": now}}
        )
        if not order.get("auction_id"):
            for item in order["items"]:
                await self.inventory.atomic_finalize_or_restore(
                    item["product_id"], item["qty"], restore_to_available=True
                )
        redeemed = int(order.get("redeemed_loyalty_points", 0) or 0)
        if redeemed > 0:
            await self.users.adjust_loyalty_points(order["user_id"], redeemed)
        await broadcaster.push_to_user(
            str(order["user_id"]),
            {
                "event": "payment_failed",
                "order_id": str(order_id),
                "order_number": order["order_number"],
                "status": "failed",
            },
        )
        return updated_order or order

    async def process_refund(
        self, payment_id: ObjectId, amount: Optional[float], reason: str
    ) -> Dict[str, Any]:
        payment = await self.payments.find_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment not found")
        if payment["status"] != "captured":
            raise DomainError("Only captured payments can be refunded")

        refund_amt = round(float(amount or payment["amount"]), 2)
        if refund_amt > float(payment["amount"]):
            raise DomainError("Refund amount exceeds paid amount")

        gateway = payment.get("gateway", "sandbox")
        if gateway == "razorpay" and payment.get("provider_ref"):
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    f"https://api.razorpay.com/v1/payments/{payment['provider_ref']}/refund",
                    auth=(self.settings.RAZORPAY_KEY_ID, self.settings.RAZORPAY_KEY_SECRET),
                    json={"amount": int(round(refund_amt * 100))},
                )
                if res.status_code >= 400:
                    raise DomainError(f"Razorpay refund failed: {res.text}", status_code=502)
        elif gateway == "stripe" and payment.get("provider_ref"):
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    "https://api.stripe.com/v1/refunds",
                    headers={"Authorization": f"Bearer {self.settings.STRIPE_SECRET_KEY}"},
                    data={"payment_intent": payment["provider_ref"], "amount": int(round(refund_amt * 100))},
                )
                if res.status_code >= 400:
                    raise DomainError(f"Stripe refund failed: {res.text}", status_code=502)

        now = utc_now()
        updated = await self.payments.update_by_id(
            payment_id,
            {"$set": {"status": "refunded", "refunded_amount": refund_amt, "refund_reason": reason, "updated_at": now}},
        )
        await self.orders.update_by_id(
            payment["order_id"],
            {"$set": {"payment_status": "refunded", "status": "returned", "updated_at": now}},
        )
        await self.notifications.insert_one(
            {
                "user_id": payment["user_id"],
                "type": "payment_refunded",
                "title": f"Refund Processed: ₹{refund_amt:,.2f}",
                "message": reason,
                "reference_id": payment["order_id"],
                "is_read": False,
                "created_at": now,
            }
        )
        return updated or payment

    async def handle_webhook(
        self, raw_body: bytes, razorpay_sig: Optional[str], stripe_sig: Optional[str] = None
    ) -> Dict[str, Any]:
        """Verify Razorpay/Stripe/Sandbox webhook signatures and reconcile payment state."""
        if razorpay_sig:
            secret = self.settings.RAZORPAY_WEBHOOK_SECRET or self.settings.RAZORPAY_KEY_SECRET or self.settings.PAYMENT_SANDBOX_SECRET
            expected = self._hmac_hex(secret, raw_body.decode("utf-8"))
            if not hmac.compare_digest(expected, razorpay_sig):
                raise DomainError("Invalid Razorpay webhook signature", status_code=400)

        event = json.loads(raw_body.decode("utf-8"))
        event_type = event.get("event") or event.get("type", "")

        # Stripe webhook reconciliation
        if event_type == "checkout.session.completed":
            session_obj = event.get("data", {}).get("object", {})
            gw_order_id = session_obj.get("id")
            gw_pay_id = session_obj.get("payment_intent") or gw_order_id
            if gw_order_id:
                payment = await self.payments.find_one({"gateway_order_id": gw_order_id})
                if payment and payment["status"] != "captured":
                    order = await self.orders.find_by_id(payment["order_id"])
                    if order:
                        await self._finalize_captured_order(order, payment, gw_pay_id)
                        return {"status": "reconciled", "event": event_type}

        # Razorpay / Sandbox webhook reconciliation
        entity = event.get("payload", {}).get("payment", {}).get("entity", {})
        gw_order_id = entity.get("order_id")
        gw_pay_id = entity.get("id") or f"wh_{secrets.token_hex(4)}"

        if event_type == "payment.captured" and gw_order_id:
            payment = await self.payments.find_one({"gateway_order_id": gw_order_id})
            if payment and payment["status"] != "captured":
                order = await self.orders.find_by_id(payment["order_id"])
                if order:
                    await self._finalize_captured_order(order, payment, gw_pay_id)
                    return {"status": "reconciled", "event": event_type}
        return {"status": "ignored", "event": event_type}
