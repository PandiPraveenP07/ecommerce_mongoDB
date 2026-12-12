"""Service layer for Limited-Edition Vault Auctions & Real-Time Atomic Bidding."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.models.common import GeoPoint, utc_now
from app.repositories.auction_repository import AuctionRepository, BidRepository
from app.repositories.catalog_repository import InventoryRepository, ProductRepository
from app.repositories.delivery_repository import ShipmentRepository
from app.repositories.engagement_repository import LoyaltyTransactionRepository, NotificationRepository
from app.repositories.order_payment_repository import OrderRepository, PaymentRepository
from app.repositories.seller_repository import SellerRepository
from app.repositories.user_repository import AddressRepository, UserRepository
from app.schemas.auction import AuctionCreate, AuctionSettleRequest
from app.utils.change_streams import broadcaster


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class AuctionService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.db = db
        self.auctions = AuctionRepository(db)
        self.bids = BidRepository(db)
        self.products = ProductRepository(db)
        self.inventory = InventoryRepository(db)
        self.sellers = SellerRepository(db)
        self.addresses = AddressRepository(db)
        self.orders = OrderRepository(db)
        self.payments = PaymentRepository(db)
        self.shipments = ShipmentRepository(db)
        self.users = UserRepository(db)
        self.loyalty = LoyaltyTransactionRepository(db)
        self.notifications = NotificationRepository(db)

    def _enrich_auction(
        self,
        auction: Dict[str, Any],
        product: Optional[Dict[str, Any]] = None,
        recent_bids: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        now = utc_now()
        ends_at = _as_utc(auction["ends_at"])
        status = auction["status"]
        if status == "live" and ends_at <= now:
            status = "ended"

        bid_count = int(auction.get("bid_count", 0))
        current_bid = float(auction.get("current_bid", 0.0))
        starting_bid = float(auction["starting_bid"])
        min_inc = float(auction["min_increment"])
        reserve_price = auction.get("reserve_price")

        min_next_bid = starting_bid if bid_count == 0 else round(current_bid + min_inc, 2)
        reserve_met = True if not reserve_price else (bid_count > 0 and current_bid >= float(reserve_price))

        prod_view = None
        if product:
            prod_view = {
                "_id": str(product["_id"]),
                "name": product["name"],
                "sku": product["sku"],
                "price": float(product["price"]),
                "images": product.get("images", []),
                "description": product.get("description", ""),
                "rating_avg": float(product.get("rating_avg", 0.0)),
                "edition_type": product.get("edition_type", "limited_edition"),
                "edition_number": product.get("edition_number"),
                "authenticity_certificate": product.get("authenticity_certificate"),
            }

        return {
            **auction,
            "status": status,
            "min_next_bid": min_next_bid,
            "reserve_met": reserve_met,
            "product": prod_view,
            "recent_bids": recent_bids or [],
        }

    async def list_auctions(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        now = utc_now()
        # Automatically mark expired live auctions as ended
        await self.auctions.collection.update_many(
            {"status": "live", "ends_at": {"$lte": now}},
            {"$set": {"status": "ended", "updated_at": now}},
        )
        docs = await self.auctions.list_auctions(status=status)
        if not docs:
            return []
        prod_ids = list({d["product_id"] for d in docs})
        prods = await self.products.find_many({"_id": {"$in": prod_ids}}, limit=100)
        prod_map = {p["_id"]: p for p in prods}

        enriched: List[Dict[str, Any]] = []
        for a in docs:
            bids = await self.bids.list_for_auction(a["_id"], limit=5)
            enriched.append(self._enrich_auction(a, prod_map.get(a["product_id"]), bids))
        return enriched

    async def get_auction(self, auction_id: ObjectId) -> Dict[str, Any]:
        auction = await self.auctions.find_by_id(auction_id)
        if not auction:
            raise NotFoundError("Auction lot not found")
        now = utc_now()
        if auction["status"] == "live" and _as_utc(auction["ends_at"]) <= now:
            auction = (
                await self.auctions.update_by_id(
                    auction_id, {"$set": {"status": "ended", "updated_at": now}}
                )
                or auction
            )
        product = await self.products.find_by_id(auction["product_id"])
        bids = await self.bids.list_for_auction(auction_id, limit=30)
        return self._enrich_auction(auction, product, bids)

    async def create_auction(self, actor: Dict[str, Any], payload: AuctionCreate) -> Dict[str, Any]:
        product = await self.products.find_by_id(payload.product_id)
        if not product:
            raise NotFoundError("Product not found")

        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if not seller or product["seller_id"] != seller["_id"]:
                raise ForbiddenError("You can only auction products from your own store")

        if await self.auctions.find_live_by_product(payload.product_id):
            raise ConflictError("An active auction already exists for this product")

        if payload.buy_now_price and payload.buy_now_price <= payload.starting_bid:
            raise DomainError("Buy Now price must exceed starting bid")

        # Atomically reserve 1 unit from inventory for this auction lot
        inv = await self.inventory.atomic_deduct_stock(payload.product_id, 1)
        if not inv:
            raise DomainError("Insufficient inventory stock to list product in Bidding Vault", status_code=409)

        now = utc_now()
        await self.products.update_by_id(
            payload.product_id,
            {
                "$set": {
                    "is_auction": True,
                    "edition_type": product.get("edition_type") or "limited_edition",
                    "updated_at": now,
                }
            },
        )

        doc = {
            "product_id": payload.product_id,
            "seller_id": product["seller_id"],
            "title": payload.title or product["name"],
            "vault_story": payload.vault_story or product.get("description", ""),
            "starting_bid": float(payload.starting_bid),
            "current_bid": 0.0,
            "min_increment": float(payload.min_increment),
            "reserve_price": float(payload.reserve_price) if payload.reserve_price else None,
            "buy_now_price": float(payload.buy_now_price) if payload.buy_now_price else None,
            "highest_bidder_id": None,
            "highest_bidder_name": None,
            "bid_count": 0,
            "status": "live",
            "starts_at": now,
            "ends_at": now + timedelta(hours=payload.duration_hours),
            "order_id": None,
            "created_at": now,
            "updated_at": now,
        }
        created = await self.auctions.insert_one(doc)
        return self._enrich_auction(created, product, [])

    async def place_bid(
        self, auction_id: ObjectId, user: Dict[str, Any], amount: float
    ) -> Dict[str, Any]:
        auction = await self.auctions.find_by_id(auction_id)
        if not auction:
            raise NotFoundError("Auction lot not found")

        now = utc_now()
        if auction["status"] != "live" or _as_utc(auction["ends_at"]) <= now:
            raise DomainError("This auction is no longer accepting bids", status_code=400)

        seller = await self.sellers.find_by_id(auction["seller_id"])
        if seller and seller["user_id"] == user["_id"]:
            raise ForbiddenError("Sellers cannot bid on their own auction lot")

        bidder_name = user["full_name"]
        if auction.get("bid_count", 0) == 0:
            if amount < float(auction["starting_bid"]):
                raise DomainError(f"Opening bid must be at least ₹{auction['starting_bid']}")
            prev_doc = await self.auctions.atomic_place_first_bid(
                auction_id, user["_id"], bidder_name, float(amount), now
            )
        else:
            if auction.get("highest_bidder_id") == user["_id"]:
                raise DomainError("You are already the highest bidder on this lot")
            min_required = float(auction["current_bid"]) + float(auction["min_increment"])
            if amount < min_required:
                raise DomainError(f"Minimum next bid is ₹{min_required}")
            prev_doc = await self.auctions.atomic_place_higher_bid(
                auction_id,
                user["_id"],
                bidder_name,
                float(amount),
                float(auction["min_increment"]),
                now,
            )

        if not prev_doc:
            raise ConflictError("Your bid was superseded by another concurrent bidder. Please retry.")

        # Anti-sniping protection: extend by 2 minutes if bid placed in final 2 minutes
        ends_at = _as_utc(prev_doc["ends_at"])
        if (ends_at - now).total_seconds() < 120:
            await self.auctions.extend_for_anti_sniping(auction_id, now + timedelta(minutes=2))

        # Record immutable bid in `bids` collection
        await self.bids.insert_one(
            {
                "auction_id": auction_id,
                "product_id": auction["product_id"],
                "user_id": user["_id"],
                "bidder_name": bidder_name,
                "amount": float(amount),
                "is_auto_bid": False,
                "created_at": now,
            }
        )

        # Notify outbid previous leader in DB + via WebSocket
        prev_bidder_id = prev_doc.get("highest_bidder_id")
        if prev_bidder_id and prev_bidder_id != user["_id"]:
            await self.notifications.insert_one(
                {
                    "user_id": prev_bidder_id,
                    "type": "auction_outbid",
                    "title": f"Outbid on {auction['title']}",
                    "message": f"A higher bid of ₹{amount:,.0f} was placed. Bid again to stay in the lead.",
                    "reference_id": auction_id,
                    "is_read": False,
                    "created_at": now,
                }
            )
            await broadcaster.push_to_user(
                str(prev_bidder_id),
                {
                    "event": "auction_outbid",
                    "order_number": auction["title"],
                    "status": f"Outbid at ₹{amount:,.0f}",
                },
            )

        return await self.get_auction(auction_id)

    async def end_or_cancel_auction(
        self, auction_id: ObjectId, actor: Dict[str, Any], action: str
    ) -> Dict[str, Any]:
        auction = await self.auctions.find_by_id(auction_id)
        if not auction:
            raise NotFoundError("Auction lot not found")
        if actor["role"] == "seller":
            seller = await self.sellers.find_by_user_id(actor["_id"])
            if not seller or auction["seller_id"] != seller["_id"]:
                raise ForbiddenError("Not authorized to manage this auction")

        now = utc_now()
        if action == "cancel":
            if auction["status"] == "settled":
                raise DomainError("Settled auction cannot be cancelled")
            await self.inventory.atomic_finalize_or_restore(
                auction["product_id"], 1, restore_to_available=True
            )
            await self.auctions.update_by_id(
                auction_id, {"$set": {"status": "cancelled", "updated_at": now}}
            )
        else:
            await self.auctions.update_by_id(
                auction_id, {"$set": {"status": "ended", "ends_at": now, "updated_at": now}}
            )
            if auction.get("highest_bidder_id"):
                await self.notifications.insert_one(
                    {
                        "user_id": auction["highest_bidder_id"],
                        "type": "auction_won",
                        "title": f"You won {auction['title']}!",
                        "message": f"Complete checkout in The Vault for ₹{auction['current_bid']:,.0f}.",
                        "reference_id": auction_id,
                        "is_read": False,
                        "created_at": now,
                    }
                )
        return await self.get_auction(auction_id)

    async def settle_or_buy_now(
        self,
        auction_id: ObjectId,
        user: Dict[str, Any],
        payload: AuctionSettleRequest,
        buy_now: bool = False,
    ) -> Dict[str, Any]:
        auction = await self.auctions.find_by_id(auction_id)
        if not auction:
            raise NotFoundError("Auction lot not found")
        product = await self.products.find_by_id(auction["product_id"])
        if not product:
            raise NotFoundError("Product not found")

        address = await self.addresses.find_by_id(payload.address_id)
        if not address or address["user_id"] != user["_id"]:
            raise NotFoundError("Shipping address not found")

        now = utc_now()
        if buy_now:
            if auction["status"] != "live" or _as_utc(auction["ends_at"]) <= now:
                raise DomainError("Buy Now is only available while auction is live")
            if not auction.get("buy_now_price"):
                raise DomainError("Buy Now is not enabled for this lot")
            final_price = float(auction["buy_now_price"])
            claimed = await self.auctions.atomic_claim_for_settlement(auction_id, ["live"])
        else:
            is_ended = auction["status"] == "ended" or (
                auction["status"] == "live" and _as_utc(auction["ends_at"]) <= now
            )
            if not is_ended:
                raise DomainError("Auction has not ended yet")
            if auction.get("highest_bidder_id") != user["_id"]:
                raise ForbiddenError("Only the winning bidder can claim this lot")
            reserve = auction.get("reserve_price")
            if reserve and float(auction["current_bid"]) < float(reserve):
                raise DomainError("Reserve price was not met for this auction")
            final_price = float(auction["current_bid"])
            claimed = await self.auctions.atomic_claim_for_settlement(auction_id, ["live", "ended"])

        if not claimed:
            raise ConflictError("This auction lot has already been settled")

        # Finalize the reserved stock item and create Order + Payment + Shipment
        await self.inventory.atomic_finalize_or_restore(
            product["_id"], 1, restore_to_available=False
        )

        tax_amount = round(final_price * 0.08, 2)
        total_amount = round(final_price + tax_amount, 2)
        order_number = f"SH-VAULT-{secrets.token_hex(3).upper()}"

        order_doc = {
            "order_number": order_number,
            "user_id": user["_id"],
            "address_id": address["_id"],
            "shipping_address_snapshot": {
                "label": address.get("label"),
                "recipient_name": address["recipient_name"],
                "phone": address["phone"],
                "line1": address["line1"],
                "city": address["city"],
                "state": address["state"],
                "postal_code": address["postal_code"],
                "country": address["country"],
            },
            "items": [
                {
                    "product_id": product["_id"],
                    "seller_id": product["seller_id"],
                    "sku": product["sku"],
                    "name": f"{product['name']} [Vault Lot]",
                    "qty": 1,
                    "unit_price": final_price,
                    "subtotal": final_price,
                    "image_url": (product.get("images") or [None])[0],
                }
            ],
            "subtotal": final_price,
            "discount_amount": 0.0,
            "loyalty_discount": 0.0,
            "tax_amount": tax_amount,
            "shipping_fee": 0.0,
            "total_amount": total_amount,
            "coupon_code": None,
            "notes": f"Vault {'Buy Now' if buy_now else 'Winning Bid'} Settlement",
            "status": "confirmed",
            "payment_status": "paid",
            "created_at": now,
            "updated_at": now,
        }
        created_order = await self.orders.insert_one(order_doc)
        await self.auctions.update_by_id(
            auction_id,
            {
                "$set": {
                    "order_id": created_order["_id"],
                    "highest_bidder_id": user["_id"],
                    "highest_bidder_name": user["full_name"],
                    "current_bid": final_price,
                    "updated_at": now,
                }
            },
        )
        await self.payments.insert_one(
            {
                "order_id": created_order["_id"],
                "user_id": user["_id"],
                "amount": total_amount,
                "currency": "INR",
                "method": payload.payment_method,
                "provider_ref": f"VAULT-{secrets.token_hex(4).upper()}",
                "status": "captured",
                "refunded_amount": 0.0,
                "paid_at": now,
                "created_at": now,
            }
        )
        await self.shipments.insert_one(
            {
                "order_id": created_order["_id"],
                "delivery_agent_id": None,
                "tracking_number": f"TRK-V{secrets.token_hex(4).upper()}",
                "carrier": "STYLEHUB Vault Armored Express",
                "status": "packed",
                "current_location": GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump(),
                "destination_location": address.get("location")
                or GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump(),
                "estimated_delivery_at": now + timedelta(days=2),
                "events": [
                    {
                        "status": "packed",
                        "note": "Authenticated & sealed in Vault Certificate packaging",
                        "location": None,
                        "timestamp": now,
                    }
                ],
                "created_at": now,
                "updated_at": now,
            }
        )
        earned_points = max(int(total_amount // 25), 50)
        user_after = await self.users.adjust_loyalty_points(user["_id"], earned_points)
        if user_after:
            await self.loyalty.insert_one(
                {
                    "user_id": user["_id"],
                    "order_id": created_order["_id"],
                    "points_delta": earned_points,
                    "balance_after": user_after["loyalty_points"],
                    "type": "earned",
                    "description": f"Vault Collector Bonus ({order_number})",
                    "created_at": now,
                }
            )
        await self.notifications.insert_one(
            {
                "user_id": user["_id"],
                "type": "vault_order",
                "title": f"Vault Lot Secured: {order_number}",
                "message": f"Your limited-edition piece '{product['name']}' is confirmed with certificate.",
                "reference_id": created_order["_id"],
                "is_read": False,
                "created_at": now,
            }
        )
        return created_order

    async def my_bids(self, user_id: ObjectId) -> List[Dict[str, Any]]:
        return await self.bids.list_for_user(user_id)
