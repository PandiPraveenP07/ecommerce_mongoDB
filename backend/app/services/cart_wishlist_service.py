"""Shopping cart and wishlist services."""

from typing import Any, Dict, List, Optional
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.middleware.error_handler import DomainError, NotFoundError
from app.models.common import utc_now
from app.repositories.cart_wishlist_repository import CartRepository, WishlistRepository
from app.repositories.catalog_repository import InventoryRepository, ProductRepository
from app.repositories.engagement_repository import CouponRepository


def compute_coupon_discount(coupon: Dict[str, Any], subtotal: float) -> float:
    if subtotal < coupon.get("min_order_amount", 0):
        raise DomainError(
            f"Minimum order amount of {coupon['min_order_amount']} required for coupon {coupon['code']}"
        )
    if coupon["discount_type"] == "percentage":
        discount = subtotal * (coupon["discount_value"] / 100.0)
    else:
        discount = float(coupon["discount_value"])
    max_disc = coupon.get("max_discount_amount")
    if max_disc is not None:
        discount = min(discount, float(max_disc))
    return round(min(discount, subtotal), 2)


class CartWishlistService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.carts = CartRepository(db)
        self.wishlists = WishlistRepository(db)
        self.products = ProductRepository(db)
        self.inventory = InventoryRepository(db)
        self.coupons = CouponRepository(db)

    async def _enrich_cart(self, cart: Dict[str, Any]) -> Dict[str, Any]:
        items: List[Dict[str, Any]] = []
        subtotal = 0.0
        for it in cart.get("items", []):
            line_sub = round(float(it["unit_price"]) * int(it["qty"]), 2)
            subtotal += line_sub
            items.append({**it, "subtotal": line_sub})

        subtotal = round(subtotal, 2)
        discount = 0.0
        coupon_code = cart.get("coupon_code")
        if coupon_code and items:
            coupon = await self.coupons.find_by_code(coupon_code)
            now = utc_now()
            valid_until = coupon.get("valid_until") if coupon else None
            if (
                coupon
                and coupon.get("is_active")
                and valid_until
                and valid_until >= now
                and coupon.get("used_count", 0) < coupon.get("usage_limit", 0)
                and subtotal >= coupon.get("min_order_amount", 0)
            ):
                discount = compute_coupon_discount(coupon, subtotal)
            else:
                coupon_code = None

        return {
            "_id": cart.get("_id"),
            "user_id": cart["user_id"],
            "items": items,
            "coupon_code": coupon_code,
            "subtotal": subtotal,
            "discount_amount": discount,
            "estimated_total": round(max(subtotal - discount, 0.0), 2),
            "updated_at": cart.get("updated_at"),
        }

    async def get_cart(self, user_id: ObjectId) -> Dict[str, Any]:
        cart = await self.carts.get_or_create(user_id)
        return await self._enrich_cart(cart)

    async def add_to_cart(self, user_id: ObjectId, product_id: ObjectId, qty: int) -> Dict[str, Any]:
        product = await self.products.find_by_id(product_id)
        if not product or not product.get("is_active", True):
            raise NotFoundError("Product not found or unavailable")
        if product.get("is_auction"):
            raise DomainError("This limited-edition piece is exclusively available in The Bidding Vault")
        inv = await self.inventory.find_by_product_id(product_id)
        available = inv["available_qty"] if inv else 0

        cart = await self.carts.get_or_create(user_id)
        items = list(cart.get("items", []))
        found = False
        for item in items:
            if item["product_id"] == product_id:
                new_qty = item["qty"] + qty
                if new_qty > available:
                    raise DomainError(f"Only {available} units available in stock")
                item["qty"] = new_qty
                item["unit_price"] = float(product["price"])
                found = True
                break
        if not found:
            if qty > available:
                raise DomainError(f"Only {available} units available in stock")
            items.append(
                {
                    "product_id": product_id,
                    "sku": product["sku"],
                    "name": product["name"],
                    "unit_price": float(product["price"]),
                    "qty": qty,
                    "image_url": (product.get("images") or [None])[0],
                }
            )
        saved = await self.carts.save_cart(user_id, items, cart.get("coupon_code"))
        return await self._enrich_cart(saved)

    async def update_item_qty(self, user_id: ObjectId, product_id: ObjectId, qty: int) -> Dict[str, Any]:
        cart = await self.carts.get_or_create(user_id)
        items = list(cart.get("items", []))
        if qty == 0:
            items = [it for it in items if it["product_id"] != product_id]
        else:
            inv = await self.inventory.find_by_product_id(product_id)
            available = inv["available_qty"] if inv else 0
            if qty > available:
                raise DomainError(f"Only {available} units available in stock")
            updated = False
            for it in items:
                if it["product_id"] == product_id:
                    it["qty"] = qty
                    updated = True
                    break
            if not updated:
                raise NotFoundError("Item not in cart")
        saved = await self.carts.save_cart(user_id, items, cart.get("coupon_code"))
        return await self._enrich_cart(saved)

    async def remove_from_cart(self, user_id: ObjectId, product_id: ObjectId) -> Dict[str, Any]:
        return await self.update_item_qty(user_id, product_id, 0)

    async def apply_coupon(self, user_id: ObjectId, code: str) -> Dict[str, Any]:
        cart = await self.carts.get_or_create(user_id)
        if not cart.get("items"):
            raise DomainError("Cannot apply coupon to an empty cart")
        coupon = await self.coupons.find_by_code(code)
        now = utc_now()
        if not coupon or not coupon.get("is_active") or coupon["valid_until"] < now:
            raise DomainError("Coupon is invalid or expired")
        if coupon.get("used_count", 0) >= coupon.get("usage_limit", 0):
            raise DomainError("Coupon usage limit reached")
        subtotal = sum(float(it["unit_price"]) * int(it["qty"]) for it in cart["items"])
        compute_coupon_discount(coupon, subtotal)
        saved = await self.carts.save_cart(user_id, cart["items"], coupon["code"])
        return await self._enrich_cart(saved)

    async def clear_cart(self, user_id: ObjectId) -> Dict[str, Any]:
        await self.carts.clear_cart(user_id)
        return await self.get_cart(user_id)

    # --- Wishlist ---
    async def get_wishlist(self, user_id: ObjectId) -> Dict[str, Any]:
        wishlist = await self.wishlists.get_or_create(user_id)
        enriched_items: List[Dict[str, Any]] = []
        for entry in wishlist.get("items", []):
            product = await self.products.find_by_id(entry["product_id"])
            enriched_items.append(
                {
                    "product_id": entry["product_id"],
                    "added_at": entry["added_at"],
                    "name": product["name"] if product else "Unavailable",
                    "price": float(product["price"]) if product else None,
                    "image_url": (product.get("images") or [None])[0] if product else None,
                }
            )
        return {
            "_id": wishlist.get("_id"),
            "user_id": wishlist["user_id"],
            "items": enriched_items,
            "updated_at": wishlist.get("updated_at"),
        }

    async def add_to_wishlist(self, user_id: ObjectId, product_id: ObjectId) -> Dict[str, Any]:
        product = await self.products.find_by_id(product_id)
        if not product:
            raise NotFoundError("Product not found")
        await self.wishlists.add_item(user_id, product_id)
        return await self.get_wishlist(user_id)

    async def remove_from_wishlist(self, user_id: ObjectId, product_id: ObjectId) -> Dict[str, Any]:
        await self.wishlists.remove_item(user_id, product_id)
        return await self.get_wishlist(user_id)

    async def move_wishlist_to_cart(self, user_id: ObjectId, product_id: ObjectId) -> Dict[str, Any]:
        await self.add_to_cart(user_id, product_id, 1)
        await self.wishlists.remove_item(user_id, product_id)
        return await self.get_cart(user_id)
