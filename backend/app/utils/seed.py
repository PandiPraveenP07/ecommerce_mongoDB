"""Idempotent seed data generator for STYLEHUB MongoDB database (Catalog + Limited-Edition Bidding Vault)."""

import asyncio
from datetime import timedelta
from typing import Any, Dict
from pymongo.asynchronous.database import AsyncDatabase

from app.config.database import db_manager
from app.models.common import GeoPoint, utc_now
from app.utils.security import hash_password


async def seed_database(db: AsyncDatabase) -> Dict[str, Any]:
    """Populate initial STYLEHUB catalog, users, stores, coupons, sample order, and vault auctions."""
    existing_products = await db["products"].count_documents({})
    if existing_products > 0:
        extra = await seed_extra_catalog_and_auctions(db)
        return {"seeded": False, "message": "Base catalog present", "extra": extra}

    now = utc_now()

    # 1. Users (admin, seller, delivery_agent, customer)
    users_data = [
        {
            "email": "admin@stylehub.com",
            "password_hash": hash_password("Admin@123"),
            "full_name": "STYLEHUB Admin",
            "phone": "+91-9800000001",
            "role": "admin",
            "loyalty_points": 500,
            "is_active": True,
            "is_verified": True,
            "created_at": now,
        },
        {
            "email": "seller@stylehub.com",
            "password_hash": hash_password("Seller@123"),
            "full_name": "Aria Couture Studio",
            "phone": "+91-9800000002",
            "role": "seller",
            "loyalty_points": 200,
            "is_active": True,
            "is_verified": True,
            "created_at": now,
        },
        {
            "email": "agent@stylehub.com",
            "password_hash": hash_password("Agent@123"),
            "full_name": "Rohan Express",
            "phone": "+91-9800000003",
            "role": "delivery_agent",
            "loyalty_points": 100,
            "is_active": True,
            "is_verified": True,
            "created_at": now,
        },
        {
            "email": "shopper@stylehub.com",
            "password_hash": hash_password("Shopper@123"),
            "full_name": "Maya Sharma",
            "phone": "+91-9800000004",
            "role": "customer",
            "loyalty_points": 350,
            "is_active": True,
            "is_verified": True,
            "created_at": now,
        },
    ]
    user_ids = {}
    for u in users_data:
        existing = await db["users"].find_one({"email": u["email"]})
        if existing:
            user_ids[u["role"]] = existing["_id"]
        else:
            res = await db["users"].insert_one(u)
            user_ids[u["role"]] = res.inserted_id

    # 2. Seller storefront
    seller_doc = await db["sellers"].find_one({"user_id": user_ids["seller"]})
    if not seller_doc:
        res = await db["sellers"].insert_one(
            {
                "user_id": user_ids["seller"],
                "store_name": "Atelier Vogue Collective",
                "slug": "atelier-vogue-collective",
                "description": "Curated contemporary apparel, footwear, and luxury collector pieces.",
                "gst_number": "29AABCA1234F1Z5",
                "commission_rate": 10.0,
                "rating_avg": 4.8,
                "is_verified": True,
                "created_at": now,
            }
        )
        seller_id = res.inserted_id
    else:
        seller_id = seller_doc["_id"]

    # 3. Delivery Agent (Geospatial 2dsphere)
    agent_doc = await db["delivery_agents"].find_one({"user_id": user_ids["delivery_agent"]})
    if not agent_doc:
        res = await db["delivery_agents"].insert_one(
            {
                "user_id": user_ids["delivery_agent"],
                "vehicle_type": "scooter",
                "vehicle_number": "KA-01-SH-4021",
                "current_location": GeoPoint.from_lat_lng(12.9716, 77.5946).model_dump(),
                "is_available": True,
                "active_deliveries_count": 1,
                "rating_avg": 4.9,
                "created_at": now,
            }
        )
        agent_id = res.inserted_id
    else:
        agent_id = agent_doc["_id"]

    # 4. Categories
    cat_specs = [
        ("Outerwear & Jackets", "outerwear-jackets", "Tailored blazers, trench coats, and denim layers"),
        ("Dresses & Kurtas", "dresses-kurtas", "Evening silhouettes and contemporary ethnic wear"),
        ("Footwear", "footwear", "Sneakers, leather loafers, and artisanal boots"),
        ("Accessories & Bags", "accessories-bags", "Structured totes, sunglasses, and minimalist watches"),
        ("Active & Athleisure", "active-athleisure", "Breathable performance sets and studio wear"),
    ]
    cat_ids = {}
    for name, slug, desc in cat_specs:
        existing = await db["categories"].find_one({"slug": slug})
        if existing:
            cat_ids[slug] = existing["_id"]
        else:
            res = await db["categories"].insert_one(
                {
                    "name": name,
                    "slug": slug,
                    "description": desc,
                    "parent_id": None,
                    "image_url": None,
                    "is_active": True,
                    "created_at": now,
                }
            )
            cat_ids[slug] = res.inserted_id

    # 5. Brands
    brand_specs = [
        ("AURELIA STUDIO", "aurelia-studio", "Milan / Bengaluru"),
        ("NOIR & CO.", "noir-co", "Paris"),
        ("VERVE ATHLETICS", "verve-athletics", "Tokyo"),
        ("KINETIC CRAFT", "kinetic-craft", "London"),
    ]
    brand_ids = {}
    for name, slug, country in brand_specs:
        existing = await db["brands"].find_one({"slug": slug})
        if existing:
            brand_ids[slug] = existing["_id"]
        else:
            res = await db["brands"].insert_one(
                {
                    "name": name,
                    "slug": slug,
                    "description": f"{name} signature collection",
                    "logo_url": None,
                    "country": country,
                    "is_active": True,
                    "created_at": now,
                }
            )
            brand_ids[slug] = res.inserted_id

    # 6. Base Products + Inventory
    product_catalog = [
        ("SH-OUT-101", "Oversized Wool Trench Coat", "outerwear-jackets", "aurelia-studio", 4499.0, 5999.0, ["coat", "winter", "minimal", "tailored"], "https://images.unsplash.com/photo-1539533018447-63fcce2678e3?auto=format&fit=crop&w=700&q=80", 4.9, 42, 30),
        ("SH-OUT-102", "Selvedge Indigo Denim Jacket", "outerwear-jackets", "noir-co", 3299.0, 3999.0, ["denim", "jacket", "streetwear"], "https://images.unsplash.com/photo-1576995853123-5a10305d93c0?auto=format&fit=crop&w=700&q=80", 4.7, 29, 25),
        ("SH-DRS-201", "Silk Pleated Midi Dress", "dresses-kurtas", "aurelia-studio", 3899.0, 4799.0, ["silk", "dress", "evening", "midi"], "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=700&q=80", 4.8, 36, 20),
        ("SH-DRS-202", "Linen Mandarin Collar Kurta", "dresses-kurtas", "kinetic-craft", 2199.0, 2699.0, ["linen", "kurta", "breathable", "summer"], "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?auto=format&fit=crop&w=700&q=80", 4.6, 18, 40),
        ("SH-FTW-301", "Monolith Leather Low Sneakers", "footwear", "noir-co", 3499.0, 4299.0, ["sneakers", "leather", "white", "minimal"], "https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=700&q=80", 4.8, 54, 35),
        ("SH-FTW-302", "Suede Chelsea Ankle Boots", "footwear", "kinetic-craft", 4899.0, 5699.0, ["boots", "suede", "chelsea", "winter"], "https://images.unsplash.com/photo-1638247025967-b4e38f787b76?auto=format&fit=crop&w=700&q=80", 4.7, 21, 18),
        ("SH-ACC-401", "Structured Vegan Leather Tote", "accessories-bags", "aurelia-studio", 2799.0, 3499.0, ["bag", "tote", "workwear", "minimal"], "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=700&q=80", 4.9, 61, 45),
        ("SH-ACC-402", "Chronograph Matte Steel Watch", "accessories-bags", "kinetic-craft", 5499.0, 6999.0, ["watch", "steel", "chronograph", "gift"], "https://images.unsplash.com/photo-1524592094714-0f0654e20314?auto=format&fit=crop&w=700&q=80", 4.8, 33, 22),
        ("SH-ACT-501", "Sculpt Seamless Studio Set", "active-athleisure", "verve-athletics", 2499.0, 2999.0, ["athleisure", "yoga", "studio", "active"], "https://images.unsplash.com/photo-1518611012118-696072aa579a?auto=format&fit=crop&w=700&q=80", 4.7, 47, 50),
        ("SH-ACT-502", "AeroDry Technical Windbreaker", "active-athleisure", "verve-athletics", 2999.0, 3799.0, ["windbreaker", "running", "jacket", "waterproof"], "https://images.unsplash.com/photo-1556906781-9a412961c28c?auto=format&fit=crop&w=700&q=80", 4.6, 26, 28),
    ]

    inserted_products = []
    for idx, (sku, name, cat_slug, brand_slug, price, compare_price, tags, img, rating, rcount, stock) in enumerate(product_catalog):
        slug = sku.lower() + "-" + name.lower().replace(" ", "-").replace("&", "")
        prod_doc = {
            "seller_id": seller_id,
            "category_id": cat_ids[cat_slug],
            "brand_id": brand_ids[brand_slug],
            "sku": sku,
            "name": name,
            "slug": slug,
            "description": f"Crafted for modern wardrobes, the {name} delivers tailored comfort, durable natural textiles, and effortless versatility.",
            "price": price,
            "compare_at_price": compare_price,
            "tags": tags,
            "attributes": {"fit": "Tailored", "care": "Dry clean or gentle cold wash", "season": "All-Season"},
            "images": [img],
            "rating_avg": rating,
            "rating_count": rcount,
            "edition_type": "standard",
            "edition_number": None,
            "authenticity_certificate": None,
            "is_auction": False,
            "is_active": True,
            "created_at": now - timedelta(hours=idx + 20),
            "updated_at": now,
        }
        res = await db["products"].insert_one(prod_doc)
        prod_doc["_id"] = res.inserted_id
        inserted_products.append(prod_doc)

        await db["inventory"].insert_one(
            {
                "product_id": res.inserted_id,
                "seller_id": seller_id,
                "sku": sku,
                "available_qty": stock,
                "reserved_qty": 0,
                "reorder_level": 8,
                "warehouse_location": "BLR-CENTRAL-01",
                "updated_at": now,
            }
        )

    # 7. Coupons
    await db["coupons"].insert_many(
        [
            {
                "code": "STYLE20",
                "description": "20% off orders above 1999 (up to 1200)",
                "discount_type": "percentage",
                "discount_value": 20.0,
                "min_order_amount": 1999.0,
                "max_discount_amount": 1200.0,
                "usage_limit": 500,
                "used_count": 12,
                "valid_from": now - timedelta(days=5),
                "valid_until": now + timedelta(days=90),
                "is_active": True,
                "created_at": now,
            },
            {
                "code": "WELCOME500",
                "description": "Flat 500 off on orders above 2499",
                "discount_type": "flat",
                "discount_value": 500.0,
                "min_order_amount": 2499.0,
                "max_discount_amount": 500.0,
                "usage_limit": 1000,
                "used_count": 34,
                "valid_from": now - timedelta(days=5),
                "valid_until": now + timedelta(days=90),
                "is_active": True,
                "created_at": now,
            },
        ]
    )

    # 8. Default address & sample historical order
    addr_res = await db["addresses"].insert_one(
        {
            "user_id": user_ids["customer"],
            "label": "Home",
            "recipient_name": "Maya Sharma",
            "phone": "+91-9800000004",
            "line1": "42 Indiranagar 100 Feet Road",
            "line2": "Near Metro Station",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560038",
            "country": "India",
            "location": GeoPoint.from_lat_lng(12.9784, 77.6408).model_dump(),
            "is_default": True,
            "created_at": now,
        }
    )

    sample_p1 = inserted_products[0]
    sample_p2 = inserted_products[4]
    order_res = await db["orders"].insert_one(
        {
            "order_number": "SH-SEED-1001",
            "user_id": user_ids["customer"],
            "address_id": addr_res.inserted_id,
            "shipping_address_snapshot": {
                "label": "Home",
                "recipient_name": "Maya Sharma",
                "phone": "+91-9800000004",
                "line1": "42 Indiranagar 100 Feet Road",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560038",
                "country": "India",
            },
            "items": [
                {
                    "product_id": sample_p1["_id"],
                    "seller_id": seller_id,
                    "sku": sample_p1["sku"],
                    "name": sample_p1["name"],
                    "qty": 1,
                    "unit_price": sample_p1["price"],
                    "subtotal": sample_p1["price"],
                    "image_url": sample_p1["images"][0],
                },
                {
                    "product_id": sample_p2["_id"],
                    "seller_id": seller_id,
                    "sku": sample_p2["sku"],
                    "name": sample_p2["name"],
                    "qty": 1,
                    "unit_price": sample_p2["price"],
                    "subtotal": sample_p2["price"],
                    "image_url": sample_p2["images"][0],
                },
            ],
            "subtotal": 7998.0,
            "discount_amount": 1200.0,
            "loyalty_discount": 0.0,
            "tax_amount": 543.84,
            "shipping_fee": 0.0,
            "total_amount": 7341.84,
            "coupon_code": "STYLE20",
            "status": "shipped",
            "payment_status": "paid",
            "created_at": now - timedelta(days=2),
            "updated_at": now,
        }
    )

    await db["payments"].insert_one(
        {
            "order_id": order_res.inserted_id,
            "user_id": user_ids["customer"],
            "amount": 7341.84,
            "currency": "INR",
            "method": "card",
            "provider_ref": "PAY-SEED-1001",
            "status": "captured",
            "refunded_amount": 0.0,
            "paid_at": now - timedelta(days=2),
            "created_at": now - timedelta(days=2),
        }
    )

    await db["shipments"].insert_one(
        {
            "order_id": order_res.inserted_id,
            "delivery_agent_id": agent_id,
            "tracking_number": "TRK-SH1001",
            "carrier": "STYLEHUB Express",
            "status": "in_transit",
            "current_location": GeoPoint.from_lat_lng(12.9745, 77.6180).model_dump(),
            "destination_location": GeoPoint.from_lat_lng(12.9784, 77.6408).model_dump(),
            "estimated_delivery_at": now + timedelta(days=1),
            "events": [
                {"status": "pending", "note": "Order placed", "location": None, "timestamp": now - timedelta(days=2)},
                {"status": "in_transit", "note": "Dispatched from BLR-CENTRAL-01 Hub", "location": None, "timestamp": now - timedelta(days=1)},
            ],
            "created_at": now - timedelta(days=2),
            "updated_at": now,
        }
    )

    await db["reviews"].insert_one(
        {
            "product_id": sample_p1["_id"],
            "user_id": user_ids["customer"],
            "order_id": order_res.inserted_id,
            "rating": 5,
            "title": "Impeccable drape and warmth",
            "comment": "Fabric feels substantial and pairs effortlessly with both tailored trousers and denim.",
            "is_verified_purchase": True,
            "helpful_count": 4,
            "created_at": now - timedelta(days=1),
            "updated_at": now - timedelta(days=1),
        }
    )

    await db["notifications"].insert_one(
        {
            "user_id": user_ids["customer"],
            "type": "shipment_update",
            "title": "Order SH-SEED-1001 is in transit",
            "message": "Track your package using TRK-SH1001.",
            "reference_id": order_res.inserted_id,
            "is_read": False,
            "created_at": now,
        }
    )

    extra = await seed_extra_catalog_and_auctions(db)
    return {"seeded": True, "products_created": len(inserted_products), "extra": extra}


async def seed_extra_catalog_and_auctions(db: AsyncDatabase) -> Dict[str, Any]:
    """Idempotently add expanded luxury catalog products and Limited-Edition Vault Auctions."""
    now = utc_now()
    seller = await db["sellers"].find_one({})
    if not seller:
        return {"added_products": 0, "added_auctions": 0}
    seller_id = seller["_id"]

    # Ensure luxury category & artisan brand exist
    cat_horology = await db["categories"].find_one({"slug": "fine-horology-archive"})
    if not cat_horology:
        res = await db["categories"].insert_one(
            {
                "name": "Fine Horology & Archive",
                "slug": "fine-horology-archive",
                "description": "Collector watches, runway archives, and numbered editions",
                "parent_id": None,
                "image_url": None,
                "is_active": True,
                "created_at": now,
            }
        )
        cat_horology_id = res.inserted_id
    else:
        cat_horology_id = cat_horology["_id"]

    brand_lumiere = await db["brands"].find_one({"slug": "atelier-lumiere"})
    if not brand_lumiere:
        res = await db["brands"].insert_one(
            {
                "name": "ATELIER LUMIÈRE",
                "slug": "atelier-lumiere",
                "description": "Numbered haute couture & collector horology house",
                "logo_url": None,
                "country": "Geneva / Mumbai",
                "is_active": True,
                "created_at": now,
            }
        )
        brand_lumiere_id = res.inserted_id
    else:
        brand_lumiere_id = brand_lumiere["_id"]

    # Resolve category & brand slug maps
    cat_docs = await db["categories"].find({}).to_list(length=200)
    brand_docs = await db["brands"].find({}).to_list(length=200)
    cat_map = {c["slug"]: c["_id"] for c in cat_docs}
    brand_map = {b["slug"]: b["_id"] for b in brand_docs}
    cat_map.setdefault("fine-horology-archive", cat_horology_id)
    brand_map.setdefault("atelier-lumiere", brand_lumiere_id)

    # Extra retail & limited-edition pieces
    extra_retail = [
        ("SH-LUX-601", "Double-Faced Cashmere Wrap Coat", "outerwear-jackets", "atelier-lumiere", 8999.0, 11499.0, ["cashmere", "coat", "minimal", "luxury"], "https://images.unsplash.com/photo-1548624313-0396c75e4b1a?auto=format&fit=crop&w=700&q=80", 4.9, 19, 14, "limited_edition", "Batch of 50"),
        ("SH-LUX-602", "Italian Merino Tailored Two-Piece Suit", "outerwear-jackets", "aurelia-studio", 11999.0, 14999.0, ["suit", "merino", "tailored", "formal"], "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=700&q=80", 4.8, 24, 16, "standard", None),
        ("SH-LUX-603", "Hand-Painted Silk Kimono Duster", "dresses-kurtas", "atelier-lumiere", 6499.0, 7999.0, ["silk", "kimono", "artisan", "evening"], "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=700&q=80", 4.9, 31, 12, "limited_edition", "Batch of 30"),
        ("SH-LUX-604", "Vegetable-Tanned Leather Weekender", "accessories-bags", "kinetic-craft", 7499.0, 9299.0, ["leather", "travel", "bag", "weekender"], "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=700&q=80", 4.8, 27, 19, "standard", None),
        ("SH-LUX-605", "Titanium Polarized Aviator Frames", "fine-horology-archive", "noir-co", 4299.0, 5499.0, ["eyewear", "titanium", "sunglasses", "minimal"], "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=700&q=80", 4.7, 38, 28, "standard", None),
        ("SH-LUX-606", "Sculpted Architectural Heel Boots", "footwear", "aurelia-studio", 6299.0, 7899.0, ["boots", "leather", "runway", "heels"], "https://images.unsplash.com/photo-1543163521-1bf539c55dd2?auto=format&fit=crop&w=700&q=80", 4.8, 17, 15, "limited_edition", "Batch of 40"),
    ]

    added_products = 0
    for idx, (sku, name, cslug, bslug, price, comp, tags, img, rating, rcount, stock, ed_type, ed_num) in enumerate(extra_retail):
        if await db["products"].find_one({"sku": sku}):
            continue
        res = await db["products"].insert_one(
            {
                "seller_id": seller_id,
                "category_id": cat_map.get(cslug, cat_horology_id),
                "brand_id": brand_map.get(bslug, brand_lumiere_id),
                "sku": sku,
                "name": name,
                "slug": sku.lower() + "-" + name.lower().replace(" ", "-"),
                "description": f"STYLEHUB Atelier Collection: {name} crafted in small runs with traceable luxury textiles.",
                "price": price,
                "compare_at_price": comp,
                "tags": tags,
                "attributes": {"origin": "Small-Batch Atelier", "edition": ed_num or "Signature"},
                "images": [img],
                "rating_avg": rating,
                "rating_count": rcount,
                "edition_type": ed_type,
                "edition_number": ed_num,
                "authenticity_certificate": "SH-CERT-VERIFIED" if ed_type == "limited_edition" else None,
                "is_auction": False,
                "is_active": True,
                "created_at": now - timedelta(hours=idx + 6),
                "updated_at": now,
            }
        )
        await db["inventory"].insert_one(
            {
                "product_id": res.inserted_id,
                "seller_id": seller_id,
                "sku": sku,
                "available_qty": stock,
                "reserved_qty": 0,
                "reorder_level": 5,
                "warehouse_location": "BLR-VAULT-01",
                "updated_at": now,
            }
        )
        added_products += 1

    # High-Valued Limited-Edition Vault Auction Lots
    vault_lots = [
        (
            "SH-VLT-901",
            "18K Rose Gold & Ceramic Tourbillon Watch",
            "fine-horology-archive",
            "atelier-lumiere",
            85000.0,
            "Edition 01 of 05 Worldwide",
            "CERT-GENEVA-2026-001",
            ["watch", "tourbillon", "gold", "collector", "vault"],
            "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?auto=format&fit=crop&w=800&q=80",
            45000.0,
            65000.0,
            95000.0,
            2500.0,
            48,
            "Skeletonized automatic movement with sapphire exhibition caseback and hand-stitched alligator strap.",
        ),
        (
            "SH-VLT-902",
            "Hand-Embroidered Zardozi Couture Cape",
            "dresses-kurtas",
            "atelier-lumiere",
            58000.0,
            "Edition 01 of 03 Atelier Piece",
            "CERT-COUTURE-2026-014",
            ["couture", "zardozi", "silk", "runway", "vault"],
            "https://images.unsplash.com/photo-1539109136881-3be0616acf4b?auto=format&fit=crop&w=800&q=80",
            28000.0,
            40000.0,
            62000.0,
            1500.0,
            36,
            "340 hours of pure metallic thread embroidery on raw Banarasi silk organza, signed by the master artisan.",
        ),
        (
            "SH-VLT-903",
            "Crocodile-Embossed Collector Trunk Weekender",
            "accessories-bags",
            "noir-co",
            46000.0,
            "Edition 02 of 10 Vault Drop",
            "CERT-PARIS-2026-088",
            ["trunk", "bag", "leather", "collector", "vault"],
            "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=800&q=80",
            22000.0,
            32000.0,
            48000.0,
            1000.0,
            72,
            "Solid brushed brass hardware with suede-lined interior compartments and serialized plaque.",
        ),
        (
            "SH-VLT-904",
            "Runway Archive Full-Grain Calfskin Biker Jacket",
            "outerwear-jackets",
            "aurelia-studio",
            36000.0,
            "Edition 04 of 12 Runway Archive",
            "CERT-MILAN-2026-042",
            ["leather", "jacket", "archive", "runway", "vault"],
            "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=800&q=80",
            18500.0,
            26000.0,
            38000.0,
            1000.0,
            24,
            "Hand-burnished Tuscan calfskin with RiRi palladium zippers and silk jacquard lining.",
        ),
        (
            "SH-VLT-905",
            "Hand-Loomed Kani Pashmina & Mulberry Shawl",
            "accessories-bags",
            "atelier-lumiere",
            30000.0,
            "Edition 01 of 08 Heritage Series",
            "CERT-HERITAGE-2026-009",
            ["pashmina", "heritage", "silk", "artisan", "vault"],
            "https://images.unsplash.com/photo-1601924994987-69e26d50dc26?auto=format&fit=crop&w=800&q=80",
            15000.0,
            22000.0,
            32000.0,
            1000.0,
            60,
            "Woven over 6 months using traditional wooden kani spools with botanical dyes.",
        ),
        (
            "SH-VLT-906",
            "Carbon-Plate Numbered Collab High-Tops",
            "footwear",
            "verve-athletics",
            26500.0,
            "Edition 07 of 25 Numbered Drop",
            "CERT-TOKYO-2026-077",
            ["sneakers", "carbon", "limited", "collab", "vault"],
            "https://images.unsplash.com/photo-1552346154-21d32810aba3?auto=format&fit=crop&w=800&q=80",
            14000.0,
            19500.0,
            28000.0,
            750.0,
            18,
            "Ultra-lightweight woven Dyneema upper with serialized carbon-fiber sole unit and acrylic display case.",
        ),
    ]

    shopper = await db["users"].find_one({"email": "shopper@stylehub.com"})
    admin = await db["users"].find_one({"email": "admin@stylehub.com"})
    added_auctions = 0

    for idx, (sku, name, cslug, bslug, val_price, ed_num, cert, tags, img, start_bid, reserve, buy_now, inc, hrs, story) in enumerate(vault_lots):
        prod = await db["products"].find_one({"sku": sku})
        if not prod:
            res = await db["products"].insert_one(
                {
                    "seller_id": seller_id,
                    "category_id": cat_map.get(cslug, cat_horology_id),
                    "brand_id": brand_map.get(bslug, brand_lumiere_id),
                    "sku": sku,
                    "name": name,
                    "slug": sku.lower() + "-" + name.lower().replace(" ", "-"),
                    "description": story,
                    "price": val_price,
                    "compare_at_price": buy_now,
                    "tags": tags,
                    "attributes": {"edition": ed_num, "certificate": cert, "vault_tier": "Collector"},
                    "images": [img],
                    "rating_avg": 5.0,
                    "rating_count": 8 + idx,
                    "edition_type": "vault_archive",
                    "edition_number": ed_num,
                    "authenticity_certificate": cert,
                    "is_auction": True,
                    "is_active": True,
                    "created_at": now - timedelta(minutes=idx + 1),
                    "updated_at": now,
                }
            )
            prod_id = res.inserted_id
            await db["inventory"].insert_one(
                {
                    "product_id": prod_id,
                    "seller_id": seller_id,
                    "sku": sku,
                    "available_qty": 0,
                    "reserved_qty": 1,
                    "reorder_level": 1,
                    "warehouse_location": "BLR-VAULT-SAFE",
                    "updated_at": now,
                }
            )
            added_products += 1
        else:
            prod_id = prod["_id"]

        existing_auction = await db["auctions"].find_one({"product_id": prod_id})
        if not existing_auction:
            has_opening_bid = idx % 2 == 0 and admin is not None
            initial_curr = start_bid + inc if has_opening_bid else 0.0
            a_res = await db["auctions"].insert_one(
                {
                    "product_id": prod_id,
                    "seller_id": seller_id,
                    "title": name,
                    "vault_story": story,
                    "starting_bid": start_bid,
                    "current_bid": initial_curr,
                    "min_increment": inc,
                    "reserve_price": reserve,
                    "buy_now_price": buy_now,
                    "highest_bidder_id": admin["_id"] if has_opening_bid else None,
                    "highest_bidder_name": "Collector #04" if has_opening_bid else None,
                    "bid_count": 1 if has_opening_bid else 0,
                    "status": "live",
                    "starts_at": now - timedelta(hours=2),
                    "ends_at": now + timedelta(hours=hrs),
                    "order_id": None,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            if has_opening_bid and admin is not None:
                await db["bids"].insert_one(
                    {
                        "auction_id": a_res.inserted_id,
                        "product_id": prod_id,
                        "user_id": admin["_id"],
                        "bidder_name": "Collector #04",
                        "amount": initial_curr,
                        "is_auto_bid": False,
                        "created_at": now - timedelta(minutes=25),
                    }
                )
            added_auctions += 1

    v2 = await seed_extra_data_v2(db)
    return {"added_products": added_products + v2["added_products"], "added_auctions": added_auctions + v2["added_auctions"]}


async def seed_extra_data_v2(db: AsyncDatabase) -> Dict[str, Any]:
    """Idempotently add extra sellers, delivery agents, 8 more products/auctions, and multi-day orders."""
    now = utc_now()
    added_products = 0
    added_auctions = 0

    cat_docs = await db["categories"].find({}).to_list(length=200)
    brand_docs = await db["brands"].find({}).to_list(length=200)
    cat_map = {c["slug"]: c["_id"] for c in cat_docs}
    brand_map = {b["slug"]: b["_id"] for b in brand_docs}

    # Ensure new category & brand
    if "streetwear-denim" not in cat_map:
        r = await db["categories"].insert_one(
            {
                "name": "Streetwear & Denim",
                "slug": "streetwear-denim",
                "description": "Heavyweight hoodies, selvedge denim, and urban outerwear",
                "parent_id": None,
                "image_url": None,
                "is_active": True,
                "created_at": now,
            }
        )
        cat_map["streetwear-denim"] = r.inserted_id

    if "heritage-looms" not in brand_map:
        r = await db["brands"].insert_one(
            {
                "name": "HERITAGE LOOMS",
                "slug": "heritage-looms",
                "description": "Handwoven Indian textiles & contemporary silhouettes",
                "logo_url": None,
                "country": "Jaipur / Varanasi",
                "is_active": True,
                "created_at": now,
            }
        )
        brand_map["heritage-looms"] = r.inserted_id

    # Extra Sellers (user + seller profile)
    extra_sellers = [
        ("seller2@stylehub.com", "Karan Streetwear", "Kinetix Street Lab", "kinetix-street-lab"),
        ("seller3@stylehub.com", "Meera Looms", "Heritage Looms India", "heritage-looms-india"),
    ]
    seller_ids = []
    main_seller = await db["sellers"].find_one({})
    if main_seller:
        seller_ids.append(main_seller["_id"])

    for email, fname, store_name, slug in extra_sellers:
        u = await db["users"].find_one({"email": email})
        if not u:
            ur = await db["users"].insert_one(
                {
                    "email": email,
                    "password_hash": hash_password("Seller@123"),
                    "full_name": fname,
                    "phone": "+91-9800000099",
                    "role": "seller",
                    "loyalty_points": 150,
                    "is_active": True,
                    "is_verified": True,
                    "created_at": now,
                }
            )
            uid = ur.inserted_id
        else:
            uid = u["_id"]
        s = await db["sellers"].find_one({"slug": slug})
        if not s:
            sr = await db["sellers"].insert_one(
                {
                    "user_id": uid,
                    "store_name": store_name,
                    "slug": slug,
                    "description": f"{store_name} official partner storefront",
                    "gst_number": "29AABCS9999F1Z2",
                    "commission_rate": 10.0,
                    "rating_avg": 4.8,
                    "is_verified": True,
                    "created_at": now,
                }
            )
            seller_ids.append(sr.inserted_id)
        else:
            seller_ids.append(s["_id"])

    # Extra Delivery Agents across Bengaluru hubs (2dsphere)
    extra_agents = [
        ("agent2@stylehub.com", "Arjun Swift", "bike", "KA-03-SH-2219", 12.9352, 77.6245),
        ("agent3@stylehub.com", "Neha Courier", "van", "KA-05-SH-8840", 12.9698, 77.7499),
        ("agent4@stylehub.com", "Vikram Wheels", "scooter", "KA-02-SH-5501", 12.9279, 77.5830),
    ]
    for email, fname, vtype, vnum, lat, lng in extra_agents:
        u = await db["users"].find_one({"email": email})
        if not u:
            ur = await db["users"].insert_one(
                {
                    "email": email,
                    "password_hash": hash_password("Agent@123"),
                    "full_name": fname,
                    "phone": "+91-9800000100",
                    "role": "delivery_agent",
                    "loyalty_points": 50,
                    "is_active": True,
                    "is_verified": True,
                    "created_at": now,
                }
            )
            uid = ur.inserted_id
        else:
            uid = u["_id"]
        if not await db["delivery_agents"].find_one({"user_id": uid}):
            await db["delivery_agents"].insert_one(
                {
                    "user_id": uid,
                    "vehicle_type": vtype,
                    "vehicle_number": vnum,
                    "current_location": GeoPoint.from_lat_lng(lat, lng).model_dump(),
                    "is_available": True,
                    "active_deliveries_count": 0,
                    "rating_avg": 4.9,
                    "created_at": now,
                }
            )

    # 6 More Retail Products
    primary_seller = seller_ids[0]
    more_retail = [
        ("SH-STR-701", "Heavyweight Acid-Wash Boxy Hoodie", "streetwear-denim", "noir-co", 3199.0, 3999.0, ["hoodie", "streetwear", "cotton", "oversized"], "https://images.unsplash.com/photo-1556821840-3a63f95609a7?auto=format&fit=crop&w=700&q=80", 4.8, 41, 35, "standard", None),
        ("SH-STR-702", "Japanese Raw Selvedge Jeans", "streetwear-denim", "kinetic-craft", 4299.0, 5299.0, ["jeans", "denim", "selvedge", "indigo"], "https://images.unsplash.com/photo-1542272604-787c3835535d?auto=format&fit=crop&w=700&q=80", 4.9, 53, 28, "limited_edition", "Batch of 60"),
        ("SH-HER-703", "Handwoven Chanderi Silk Saree", "dresses-kurtas", "heritage-looms", 7999.0, 9999.0, ["saree", "chanderi", "silk", "heritage"], "https://images.unsplash.com/photo-1610030469983-98e550d6193c?auto=format&fit=crop&w=700&q=80", 4.9, 29, 14, "limited_edition", "Batch of 25"),
        ("SH-HER-704", "Block-Printed Organic Cotton Shirt", "dresses-kurtas", "heritage-looms", 1899.0, 2399.0, ["shirt", "cotton", "artisan", "summer"], "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?auto=format&fit=crop&w=700&q=80", 4.6, 22, 48, "standard", None),
        ("SH-ACC-705", "Minimalist Calfskin Cardholder", "accessories-bags", "aurelia-studio", 1499.0, 1999.0, ["wallet", "leather", "minimal", "gift"], "https://images.unsplash.com/photo-1627123424574-724758594e93?auto=format&fit=crop&w=700&q=80", 4.7, 37, 60, "standard", None),
        ("SH-ACT-706", "Merino Knit Running Sneakers", "footwear", "verve-athletics", 3999.0, 4899.0, ["sneakers", "running", "merino", "lightweight"], "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=700&q=80", 4.8, 64, 32, "standard", None),
    ]

    for idx, (sku, name, cslug, bslug, price, comp, tags, img, rating, rcount, stock, ed_type, ed_num) in enumerate(more_retail):
        if await db["products"].find_one({"sku": sku}):
            continue
        res = await db["products"].insert_one(
            {
                "seller_id": primary_seller,
                "category_id": cat_map.get(cslug, list(cat_map.values())[0]),
                "brand_id": brand_map.get(bslug, list(brand_map.values())[0]),
                "sku": sku,
                "name": name,
                "slug": sku.lower() + "-" + name.lower().replace(" ", "-"),
                "description": f"STYLEHUB Curated Piece: {name} crafted with premium textiles and modern ergonomics.",
                "price": price,
                "compare_at_price": comp,
                "tags": tags,
                "attributes": {"edition": ed_num or "Signature"},
                "images": [img],
                "rating_avg": rating,
                "rating_count": rcount,
                "edition_type": ed_type,
                "edition_number": ed_num,
                "authenticity_certificate": "SH-CERT-VERIFIED" if ed_type == "limited_edition" else None,
                "is_auction": False,
                "is_active": True,
                "created_at": now - timedelta(hours=idx + 2),
                "updated_at": now,
            }
        )
        await db["inventory"].insert_one(
            {
                "product_id": res.inserted_id,
                "seller_id": primary_seller,
                "sku": sku,
                "available_qty": stock,
                "reserved_qty": 0,
                "reorder_level": 8,
                "warehouse_location": "BLR-CENTRAL-01",
                "updated_at": now,
            }
        )
        added_products += 1

    # 2 More High-Value Limited-Edition Vault Auctions (total 8)
    more_vault = [
        (
            "SH-VLT-907",
            "Platinum-Bezel Moonphase Dress Watch",
            "fine-horology-archive",
            "atelier-lumiere",
            115000.0,
            "Edition 02 of 04 Collector Grade",
            "CERT-GENEVA-2026-019",
            ["watch", "moonphase", "platinum", "luxury", "vault"],
            "https://images.unsplash.com/photo-1587836374828-4dbafa94cf0e?auto=format&fit=crop&w=800&q=80",
            62000.0,
            85000.0,
            125000.0,
            3000.0,
            54,
            "Hand-finished Geneva moonphase caliber with enamel dial and numbered platinum rotor.",
        ),
        (
            "SH-VLT-908",
            "Banarasi Pure Gold-Zari Bridal Dupatta",
            "dresses-kurtas",
            "heritage-looms",
            44000.0,
            "Edition 01 of 02 Masterloom",
            "CERT-VARANASI-2026-005",
            ["banarasi", "zari", "bridal", "heritage", "vault"],
            "https://images.unsplash.com/photo-1583391733956-6c78276477e2?auto=format&fit=crop&w=800&q=80",
            21000.0,
            30000.0,
            46000.0,
            1200.0,
            40,
            "Woven in Varanasi with pure silver-gold zari threads and signed loom provenance scroll.",
        ),
    ]
    admin = await db["users"].find_one({"email": "admin@stylehub.com"})
    for idx, (sku, name, cslug, bslug, val_price, ed_num, cert, tags, img, start_bid, reserve, buy_now, inc, hrs, story) in enumerate(more_vault):
        prod = await db["products"].find_one({"sku": sku})
        if not prod:
            res = await db["products"].insert_one(
                {
                    "seller_id": primary_seller,
                    "category_id": cat_map.get(cslug, list(cat_map.values())[0]),
                    "brand_id": brand_map.get(bslug, list(brand_map.values())[0]),
                    "sku": sku,
                    "name": name,
                    "slug": sku.lower() + "-" + name.lower().replace(" ", "-"),
                    "description": story,
                    "price": val_price,
                    "compare_at_price": buy_now,
                    "tags": tags,
                    "attributes": {"edition": ed_num, "certificate": cert},
                    "images": [img],
                    "rating_avg": 5.0,
                    "rating_count": 11,
                    "edition_type": "vault_archive",
                    "edition_number": ed_num,
                    "authenticity_certificate": cert,
                    "is_auction": True,
                    "is_active": True,
                    "created_at": now - timedelta(minutes=idx + 1),
                    "updated_at": now,
                }
            )
            prod_id = res.inserted_id
            await db["inventory"].insert_one(
                {
                    "product_id": prod_id,
                    "seller_id": primary_seller,
                    "sku": sku,
                    "available_qty": 0,
                    "reserved_qty": 1,
                    "reorder_level": 1,
                    "warehouse_location": "BLR-VAULT-SAFE",
                    "updated_at": now,
                }
            )
            added_products += 1
        else:
            prod_id = prod["_id"]

        if not await db["auctions"].find_one({"product_id": prod_id}):
            a_res = await db["auctions"].insert_one(
                {
                    "product_id": prod_id,
                    "seller_id": primary_seller,
                    "title": name,
                    "vault_story": story,
                    "starting_bid": start_bid,
                    "current_bid": start_bid + inc if admin else 0.0,
                    "min_increment": inc,
                    "reserve_price": reserve,
                    "buy_now_price": buy_now,
                    "highest_bidder_id": admin["_id"] if admin else None,
                    "highest_bidder_name": "Collector #09" if admin else None,
                    "bid_count": 1 if admin else 0,
                    "status": "live",
                    "starts_at": now - timedelta(hours=1),
                    "ends_at": now + timedelta(hours=hrs),
                    "order_id": None,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            if admin:
                await db["bids"].insert_one(
                    {
                        "auction_id": a_res.inserted_id,
                        "product_id": prod_id,
                        "user_id": admin["_id"],
                        "bidder_name": "Collector #09",
                        "amount": start_bid + inc,
                        "is_auto_bid": False,
                        "created_at": now - timedelta(minutes=15),
                    }
                )
            added_auctions += 1

    # Seed additional multi-day Orders & Shipments for Delivery Agent & Seller Analytics
    shopper = await db["users"].find_one({"email": "shopper@stylehub.com"})
    if shopper and await db["orders"].count_documents({}) < 3:
        sample_prods = await db["products"].find({"is_auction": False}).limit(4).to_list(length=4)
        agent = await db["delivery_agents"].find_one({})
        sample_specs = [
            ("SH-SEED-1002", "confirmed", "packed", 4, 12.9352, 77.6245, "Koramangala 4th Block"),
            ("SH-SEED-1003", "out_for_delivery", "out_for_delivery", 1, 12.9698, 77.7499, "Whitefield Main Rd"),
            ("SH-SEED-1004", "delivered", "delivered", 6, 12.9279, 77.5830, "Jayanagar 3rd Block"),
        ]
        for idx, (ord_num, o_status, s_status, days_ago, lat, lng, area) in enumerate(sample_specs):
            if await db["orders"].find_one({"order_number": ord_num}):
                continue
            p = sample_prods[idx % len(sample_prods)]
            sub = float(p["price"])
            tot = round(sub * 1.08, 2)
            o_time = now - timedelta(days=days_ago)
            o_res = await db["orders"].insert_one(
                {
                    "order_number": ord_num,
                    "user_id": shopper["_id"],
                    "address_id": None,
                    "shipping_address_snapshot": {
                        "label": "Office",
                        "recipient_name": "Maya Sharma",
                        "phone": "+91-9800000004",
                        "line1": f"18 {area}",
                        "city": "Bengaluru",
                        "state": "Karnataka",
                        "postal_code": "560034",
                        "country": "India",
                    },
                    "items": [
                        {
                            "product_id": p["_id"],
                            "seller_id": primary_seller,
                            "sku": p["sku"],
                            "name": p["name"],
                            "qty": 1,
                            "unit_price": sub,
                            "subtotal": sub,
                            "image_url": (p.get("images") or [None])[0],
                        }
                    ],
                    "subtotal": sub,
                    "discount_amount": 0.0,
                    "loyalty_discount": 0.0,
                    "tax_amount": round(sub * 0.08, 2),
                    "shipping_fee": 0.0,
                    "total_amount": tot,
                    "coupon_code": None,
                    "status": o_status,
                    "payment_status": "paid",
                    "created_at": o_time,
                    "updated_at": now,
                }
            )
            await db["payments"].insert_one(
                {
                    "order_id": o_res.inserted_id,
                    "user_id": shopper["_id"],
                    "amount": tot,
                    "currency": "INR",
                    "method": "upi",
                    "provider_ref": f"PAY-{ord_num}",
                    "status": "captured",
                    "refunded_amount": 0.0,
                    "paid_at": o_time,
                    "created_at": o_time,
                }
            )
            await db["shipments"].insert_one(
                {
                    "order_id": o_res.inserted_id,
                    "delivery_agent_id": agent["_id"] if agent else None,
                    "tracking_number": f"TRK-{ord_num.split('-')[-1]}",
                    "carrier": "STYLEHUB Express",
                    "status": s_status,
                    "current_location": GeoPoint.from_lat_lng(lat, lng).model_dump(),
                    "destination_location": GeoPoint.from_lat_lng(lat, lng).model_dump(),
                    "estimated_delivery_at": now + timedelta(days=1),
                    "events": [
                        {"status": s_status, "note": f"Dispatch hub: {area}", "location": None, "timestamp": o_time}
                    ],
                    "created_at": o_time,
                    "updated_at": now,
                }
            )

    v3 = await seed_extra_data_v3(db)
    return {
        "added_products": added_products + v3["added_products"],
        "added_auctions": added_auctions + v3["added_auctions"],
    }


async def seed_extra_data_v3(db: AsyncDatabase) -> Dict[str, Any]:
    """Idempotently add 20 more diverse products (16 retail + 4 vault auctions) across all sellers."""
    now = utc_now()
    added_products = 0
    added_auctions = 0

    cat_docs = await db["categories"].find({}).to_list(length=200)
    brand_docs = await db["brands"].find({}).to_list(length=200)
    seller_docs = await db["sellers"].find({}).to_list(length=50)
    if not cat_docs or not brand_docs or not seller_docs:
        return {"added_products": 0, "added_auctions": 0}

    cat_map = {c["slug"]: c["_id"] for c in cat_docs}
    brand_map = {b["slug"]: b["_id"] for b in brand_docs}
    seller_map = {s["slug"]: s["_id"] for s in seller_docs}
    default_seller = seller_docs[0]["_id"]

    retail_wave3 = [
        ("SH-OUT-801", "Double-Breasted Camel Blazer", "outerwear-jackets", "aurelia-studio", "atelier-vogue-collective", 5299.0, 6799.0, ["blazer", "camel", "tailored", "office"], "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?auto=format&fit=crop&w=700&q=80", 4.8, 34, 24, "standard", None),
        ("SH-OUT-802", "Quilted Down Puffer Vest", "outerwear-jackets", "verve-athletics", "kinetix-street-lab", 2899.0, 3599.0, ["puffer", "vest", "winter", "layering"], "https://images.unsplash.com/photo-1544022613-e87ca75a784a?auto=format&fit=crop&w=700&q=80", 4.6, 19, 30, "standard", None),
        ("SH-OUT-803", "Cropped Bouclé Tweed Jacket", "outerwear-jackets", "atelier-lumiere", "atelier-vogue-collective", 6899.0, 8499.0, ["tweed", "boucle", "jacket", "paris"], "https://images.unsplash.com/photo-1551488831-00ddcb6c6bd3?auto=format&fit=crop&w=700&q=80", 4.9, 27, 15, "limited_edition", "Batch of 35"),
        ("SH-DRS-804", "Satin Slip Evening Gown", "dresses-kurtas", "aurelia-studio", "atelier-vogue-collective", 4999.0, 6299.0, ["satin", "gown", "evening", "dress"], "https://images.unsplash.com/photo-1566174053879-31528523f8ae?auto=format&fit=crop&w=700&q=80", 4.8, 41, 18, "standard", None),
        ("SH-DRS-805", "Embroidered Chikankari Anarkali", "dresses-kurtas", "heritage-looms", "heritage-looms-india", 5499.0, 6999.0, ["chikankari", "anarkali", "ethnic", "cotton"], "https://images.unsplash.com/photo-1617627143750-d86bc21e42bb?auto=format&fit=crop&w=700&q=80", 4.9, 52, 22, "limited_edition", "Batch of 40"),
        ("SH-DRS-806", "Pleated Linen Resort Shirt Dress", "dresses-kurtas", "kinetic-craft", "heritage-looms-india", 2699.0, 3299.0, ["linen", "resort", "summer", "dress"], "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?auto=format&fit=crop&w=700&q=80", 4.7, 25, 36, "standard", None),
        ("SH-FTW-807", "Penny Loafers in Burnished Calf", "footwear", "kinetic-craft", "atelier-vogue-collective", 4599.0, 5699.0, ["loafers", "leather", "formal", "shoes"], "https://images.unsplash.com/photo-1614252369475-531eba835eb1?auto=format&fit=crop&w=700&q=80", 4.8, 39, 26, "standard", None),
        ("SH-FTW-808", "Chunky Vibram Trail Sneakers", "footwear", "verve-athletics", "kinetix-street-lab", 4299.0, 5299.0, ["sneakers", "trail", "streetwear", "chunky"], "https://images.unsplash.com/photo-1600185365483-26d7a4cc7519?auto=format&fit=crop&w=700&q=80", 4.7, 48, 31, "standard", None),
        ("SH-FTW-809", "Strappy Metallic Block Sandals", "footwear", "aurelia-studio", "atelier-vogue-collective", 3199.0, 3999.0, ["sandals", "heels", "party", "metallic"], "https://images.unsplash.com/photo-1543163521-1bf539c55dd2?auto=format&fit=crop&w=700&q=80", 4.6, 21, 29, "standard", None),
        ("SH-STR-810", "Relaxed Carpenter Utility Pants", "streetwear-denim", "noir-co", "kinetix-street-lab", 2999.0, 3699.0, ["cargo", "pants", "utility", "streetwear"], "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?auto=format&fit=crop&w=700&q=80", 4.7, 33, 42, "standard", None),
        ("SH-STR-811", "Graphic Jacquard Knit Overshirt", "streetwear-denim", "noir-co", "kinetix-street-lab", 3599.0, 4499.0, ["knit", "overshirt", "jacquard", "streetwear"], "https://images.unsplash.com/photo-1578932750294-f5075e85f44a?auto=format&fit=crop&w=700&q=80", 4.8, 28, 25, "limited_edition", "Batch of 50"),
        ("SH-ACC-812", "Braided Italian Leather Belt", "accessories-bags", "kinetic-craft", "atelier-vogue-collective", 1699.0, 2199.0, ["belt", "leather", "accessories", "minimal"], "https://images.unsplash.com/photo-1624222247344-550fb60583dc?auto=format&fit=crop&w=700&q=80", 4.7, 44, 55, "standard", None),
        ("SH-ACC-813", "Crossbody Nylon Camera Bag", "accessories-bags", "verve-athletics", "kinetix-street-lab", 2299.0, 2899.0, ["crossbody", "bag", "travel", "streetwear"], "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=700&q=80", 4.8, 37, 40, "standard", None),
        ("SH-ACT-814", "Merino Thermal Compression Zip", "active-athleisure", "verve-athletics", "kinetix-street-lab", 2799.0, 3499.0, ["active", "zip", "running", "merino"], "https://images.unsplash.com/photo-1517838277536-f5f99be501cd?auto=format&fit=crop&w=700&q=80", 4.7, 29, 38, "standard", None),
        ("SH-ACT-815", "Ribbed Modal Loungewear Co-Ord", "active-athleisure", "aurelia-studio", "atelier-vogue-collective", 2399.0, 2999.0, ["lounge", "modal", "coord", "comfort"], "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=700&q=80", 4.9, 63, 44, "standard", None),
        ("SH-HOR-816", "Bauhaus Minimalist Sapphire Watch", "fine-horology-archive", "kinetic-craft", "atelier-vogue-collective", 7999.0, 9999.0, ["watch", "bauhaus", "sapphire", "minimal"], "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=700&q=80", 4.9, 57, 20, "limited_edition", "Batch of 45"),
    ]

    for idx, (sku, name, cslug, bslug, sslug, price, comp, tags, img, rating, rcount, stock, ed_type, ed_num) in enumerate(retail_wave3):
        if await db["products"].find_one({"sku": sku}):
            continue
        sid = seller_map.get(sslug, default_seller)
        res = await db["products"].insert_one(
            {
                "seller_id": sid,
                "category_id": cat_map.get(cslug, list(cat_map.values())[0]),
                "brand_id": brand_map.get(bslug, list(brand_map.values())[0]),
                "sku": sku,
                "name": name,
                "slug": sku.lower() + "-" + name.lower().replace(" ", "-"),
                "description": f"STYLEHUB Curated Collection: {name}. Engineered with sustainably sourced fabrics and precision finishing.",
                "price": price,
                "compare_at_price": comp,
                "tags": tags,
                "attributes": {
                    "sizes": ["S", "M", "L", "XL"],
                    "edition": ed_num or "Signature",
                    "care": "Gentle wash or specialist dry clean",
                },
                "images": [img],
                "rating_avg": rating,
                "rating_count": rcount,
                "edition_type": ed_type,
                "edition_number": ed_num,
                "authenticity_certificate": "SH-CERT-VERIFIED" if ed_type == "limited_edition" else None,
                "is_auction": False,
                "is_active": True,
                "created_at": now - timedelta(hours=idx + 1, minutes=30),
                "updated_at": now,
            }
        )
        await db["inventory"].insert_one(
            {
                "product_id": res.inserted_id,
                "seller_id": sid,
                "sku": sku,
                "available_qty": stock,
                "reserved_qty": 0,
                "reorder_level": 8,
                "warehouse_location": "BLR-CENTRAL-02",
                "updated_at": now,
            }
        )
        added_products += 1

    # 4 More Limited-Edition Vault Auctions (total 12 live lots)
    vault_wave3 = [
        (
            "SH-VLT-909",
            "Skeletonized Bronze Diver Chronograph",
            "fine-horology-archive",
            "atelier-lumiere",
            "atelier-vogue-collective",
            72000.0,
            "Edition 03 of 06 Marine Vault",
            "CERT-GENEVA-2026-104",
            ["watch", "bronze", "chronograph", "diver", "vault"],
            "https://images.unsplash.com/photo-1547996160-81dfa63595aa?auto=format&fit=crop&w=800&q=80",
            36000.0,
            52000.0,
            78000.0,
            2000.0,
            64,
            "300m bronze diver case with exhibition sapphire rotor and numbered titanium buckle.",
        ),
        (
            "SH-VLT-910",
            "Hand-Painted Pichwai Silk Trench Coat",
            "outerwear-jackets",
            "heritage-looms",
            "heritage-looms-india",
            49000.0,
            "Edition 01 of 04 Artisan Couture",
            "CERT-JAIPUR-2026-021",
            ["trench", "silk", "handpainted", "couture", "vault"],
            "https://images.unsplash.com/photo-1520975954732-35dd22299614?auto=format&fit=crop&w=800&q=80",
            24000.0,
            35000.0,
            54000.0,
            1500.0,
            44,
            "One-of-a-kind hand-painted natural pigment motif over heavyweight mulberry raw silk.",
        ),
        (
            "SH-VLT-911",
            "Monogrammed Calfskin Atelier Hat Box",
            "accessories-bags",
            "noir-co",
            "atelier-vogue-collective",
            41000.0,
            "Edition 02 of 09 Archive Trunk",
            "CERT-PARIS-2026-112",
            ["bag", "trunk", "leather", "collector", "vault"],
            "https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=800&q=80",
            19500.0,
            29000.0,
            44000.0,
            1000.0,
            32,
            "Rigid saddle-stitched calfskin travel box with velvet lining and serialized brass lock.",
        ),
        (
            "SH-VLT-912",
            "Reflective Titanium Knit Runner (01/15)",
            "footwear",
            "verve-athletics",
            "kinetix-street-lab",
            29500.0,
            "Edition 01 of 15 Prototype Drop",
            "CERT-TOKYO-2026-115",
            ["sneakers", "prototype", "titanium", "limited", "vault"],
            "https://images.unsplash.com/photo-1606107557195-0e29a4b5b4aa?auto=format&fit=crop&w=800&q=80",
            15000.0,
            21000.0,
            31000.0,
            1000.0,
            28,
            "Prototype woven titanium-thread upper with nitrogen-infused midsole and signed collector card.",
        ),
    ]

    admin = await db["users"].find_one({"email": "admin@stylehub.com"})
    for idx, (sku, name, cslug, bslug, sslug, val_price, ed_num, cert, tags, img, start_bid, reserve, buy_now, inc, hrs, story) in enumerate(vault_wave3):
        sid = seller_map.get(sslug, default_seller)
        prod = await db["products"].find_one({"sku": sku})
        if not prod:
            res = await db["products"].insert_one(
                {
                    "seller_id": sid,
                    "category_id": cat_map.get(cslug, list(cat_map.values())[0]),
                    "brand_id": brand_map.get(bslug, list(brand_map.values())[0]),
                    "sku": sku,
                    "name": name,
                    "slug": sku.lower() + "-" + name.lower().replace(" ", "-"),
                    "description": story,
                    "price": val_price,
                    "compare_at_price": buy_now,
                    "tags": tags,
                    "attributes": {"edition": ed_num, "certificate": cert},
                    "images": [img],
                    "rating_avg": 5.0,
                    "rating_count": 9 + idx,
                    "edition_type": "vault_archive",
                    "edition_number": ed_num,
                    "authenticity_certificate": cert,
                    "is_auction": True,
                    "is_active": True,
                    "created_at": now - timedelta(minutes=idx + 1),
                    "updated_at": now,
                }
            )
            prod_id = res.inserted_id
            await db["inventory"].insert_one(
                {
                    "product_id": prod_id,
                    "seller_id": sid,
                    "sku": sku,
                    "available_qty": 0,
                    "reserved_qty": 1,
                    "reorder_level": 1,
                    "warehouse_location": "BLR-VAULT-SAFE",
                    "updated_at": now,
                }
            )
            added_products += 1
        else:
            prod_id = prod["_id"]

        if not await db["auctions"].find_one({"product_id": prod_id}):
            has_bid = idx % 2 == 1 and admin is not None
            curr = start_bid + inc if has_bid else 0.0
            a_res = await db["auctions"].insert_one(
                {
                    "product_id": prod_id,
                    "seller_id": sid,
                    "title": name,
                    "vault_story": story,
                    "starting_bid": start_bid,
                    "current_bid": curr,
                    "min_increment": inc,
                    "reserve_price": reserve,
                    "buy_now_price": buy_now,
                    "highest_bidder_id": admin["_id"] if has_bid else None,
                    "highest_bidder_name": "Collector #12" if has_bid else None,
                    "bid_count": 1 if has_bid else 0,
                    "status": "live",
                    "starts_at": now - timedelta(hours=1),
                    "ends_at": now + timedelta(hours=hrs),
                    "order_id": None,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            if has_bid and admin:
                await db["bids"].insert_one(
                    {
                        "auction_id": a_res.inserted_id,
                        "product_id": prod_id,
                        "user_id": admin["_id"],
                        "bidder_name": "Collector #12",
                        "amount": curr,
                        "is_auto_bid": False,
                        "created_at": now - timedelta(minutes=12),
                    }
                )
            added_auctions += 1

    return {"added_products": added_products, "added_auctions": added_auctions}


async def _cli() -> None:
    await db_manager.connect()
    await db_manager.ensure_collections_and_indexes()
    result = await seed_database(db_manager.db)
    print(result)
    await db_manager.close()


if __name__ == "__main__":
    asyncio.run(_cli())
