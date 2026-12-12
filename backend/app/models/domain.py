"""Collection definitions, BSON $jsonSchema validators, and index specs for stylehub_db."""

from typing import Any, Dict, List
from pymongo import ASCENDING, DESCENDING, GEOSPHERE, TEXT, IndexModel


COLLECTION_NAMES: List[str] = [
    "users",
    "sellers",
    "delivery_agents",
    "products",
    "categories",
    "brands",
    "carts",
    "wishlists",
    "orders",
    "payments",
    "addresses",
    "reviews",
    "coupons",
    "inventory",
    "shipments",
    "notifications",
    "returns",
    "recommendations",
    "search_history",
    "recently_viewed",
    "loyalty_transactions",
    "otp_records",
    "auctions",
    "bids",
]


def _oid_or_null() -> Dict[str, Any]:
    return {"bsonType": ["objectId", "null"]}


def _date_or_null() -> Dict[str, Any]:
    return {"bsonType": ["date", "null"]}


COLLECTION_VALIDATORS: Dict[str, Dict[str, Any]] = {
    "users": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["email", "password_hash", "full_name", "role", "is_active", "created_at"],
            "properties": {
                "email": {"bsonType": "string"},
                "password_hash": {"bsonType": "string"},
                "full_name": {"bsonType": "string"},
                "phone": {"bsonType": ["string", "null"]},
                "role": {"enum": ["customer", "seller", "delivery_agent", "admin"]},
                "loyalty_points": {"bsonType": ["int", "long", "double"], "minimum": 0},
                "is_active": {"bsonType": "bool"},
                "is_verified": {"bsonType": "bool"},
            },
        }
    },
    "sellers": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "store_name", "slug", "is_verified", "created_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "store_name": {"bsonType": "string"},
                "slug": {"bsonType": "string"},
                "commission_rate": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 100},
                "rating_avg": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 5},
                "is_verified": {"bsonType": "bool"},
            },
        }
    },
    "delivery_agents": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "vehicle_type", "is_available", "created_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "vehicle_type": {"enum": ["bike", "scooter", "van", "car", "cycle"]},
                "is_available": {"bsonType": "bool"},
                "active_deliveries_count": {"bsonType": ["int", "long"], "minimum": 0},
                "current_location": {
                    "bsonType": ["object", "null"],
                    "properties": {
                        "type": {"enum": ["Point"]},
                        "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2},
                    },
                },
            },
        }
    },
    "products": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "seller_id",
                "category_id",
                "brand_id",
                "sku",
                "name",
                "slug",
                "price",
                "is_active",
                "created_at",
            ],
            "properties": {
                "seller_id": {"bsonType": "objectId"},
                "category_id": {"bsonType": "objectId"},
                "brand_id": {"bsonType": "objectId"},
                "sku": {"bsonType": "string"},
                "name": {"bsonType": "string"},
                "slug": {"bsonType": "string"},
                "price": {"bsonType": ["double", "int", "decimal"], "minimum": 0},
                "rating_avg": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 5},
                "rating_count": {"bsonType": ["int", "long"], "minimum": 0},
                "is_active": {"bsonType": "bool"},
            },
        }
    },
    "categories": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["name", "slug", "is_active", "created_at"],
            "properties": {
                "name": {"bsonType": "string"},
                "slug": {"bsonType": "string"},
                "parent_id": _oid_or_null(),
                "is_active": {"bsonType": "bool"},
            },
        }
    },
    "brands": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["name", "slug", "is_active", "created_at"],
            "properties": {
                "name": {"bsonType": "string"},
                "slug": {"bsonType": "string"},
                "is_active": {"bsonType": "bool"},
            },
        }
    },
    "carts": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "items", "updated_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "items": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["product_id", "qty", "unit_price"],
                        "properties": {
                            "product_id": {"bsonType": "objectId"},
                            "qty": {"bsonType": ["int", "long"], "minimum": 1},
                            "unit_price": {"bsonType": ["double", "int"], "minimum": 0},
                        },
                    },
                },
            },
        }
    },
    "wishlists": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "items", "updated_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "items": {"bsonType": "array"},
            },
        }
    },
    "orders": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "order_number",
                "user_id",
                "items",
                "subtotal",
                "total_amount",
                "status",
                "payment_status",
                "created_at",
            ],
            "properties": {
                "order_number": {"bsonType": "string"},
                "user_id": {"bsonType": "objectId"},
                "address_id": _oid_or_null(),
                "items": {"bsonType": "array", "minItems": 1},
                "subtotal": {"bsonType": ["double", "int"], "minimum": 0},
                "discount_amount": {"bsonType": ["double", "int"], "minimum": 0},
                "total_amount": {"bsonType": ["double", "int"], "minimum": 0},
                "status": {
                    "enum": [
                        "awaiting_payment",
                        "pending",
                        "confirmed",
                        "processing",
                        "shipped",
                        "out_for_delivery",
                        "delivered",
                        "cancelled",
                        "returned",
                    ]
                },
                "payment_status": {"enum": ["pending", "paid", "failed", "refunded", "partially_refunded"]},
            },
        }
    },
    "payments": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["order_id", "user_id", "amount", "currency", "method", "status", "created_at"],
            "properties": {
                "order_id": {"bsonType": "objectId"},
                "user_id": {"bsonType": "objectId"},
                "amount": {"bsonType": ["double", "int"], "minimum": 0},
                "currency": {"bsonType": "string"},
                "method": {"enum": ["card", "upi", "netbanking", "wallet", "cod"]},
                "status": {"enum": ["pending", "authorized", "captured", "failed", "refunded"]},
            },
        }
    },
    "addresses": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "recipient_name", "phone", "line1", "city", "state", "postal_code", "country"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "recipient_name": {"bsonType": "string"},
                "city": {"bsonType": "string"},
                "country": {"bsonType": "string"},
                "is_default": {"bsonType": "bool"},
            },
        }
    },
    "reviews": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["product_id", "user_id", "rating", "created_at"],
            "properties": {
                "product_id": {"bsonType": "objectId"},
                "user_id": {"bsonType": "objectId"},
                "order_id": _oid_or_null(),
                "rating": {"bsonType": ["int", "long"], "minimum": 1, "maximum": 5},
            },
        }
    },
    "coupons": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["code", "discount_type", "discount_value", "is_active", "valid_until"],
            "properties": {
                "code": {"bsonType": "string"},
                "discount_type": {"enum": ["percentage", "flat"]},
                "discount_value": {"bsonType": ["double", "int"], "minimum": 0},
                "used_count": {"bsonType": ["int", "long"], "minimum": 0},
                "is_active": {"bsonType": "bool"},
            },
        }
    },
    "inventory": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["product_id", "seller_id", "sku", "available_qty", "reserved_qty", "updated_at"],
            "properties": {
                "product_id": {"bsonType": "objectId"},
                "seller_id": {"bsonType": "objectId"},
                "sku": {"bsonType": "string"},
                "available_qty": {"bsonType": ["int", "long"], "minimum": 0},
                "reserved_qty": {"bsonType": ["int", "long"], "minimum": 0},
            },
        }
    },
    "shipments": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["order_id", "tracking_number", "status", "created_at"],
            "properties": {
                "order_id": {"bsonType": "objectId"},
                "delivery_agent_id": _oid_or_null(),
                "tracking_number": {"bsonType": "string"},
                "status": {
                    "enum": ["pending", "packed", "in_transit", "out_for_delivery", "delivered", "failed", "returned"]
                },
            },
        }
    },
    "notifications": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "type", "title", "message", "is_read", "created_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "reference_id": _oid_or_null(),
                "is_read": {"bsonType": "bool"},
                "expires_at": _date_or_null(),
            },
        }
    },
    "returns": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["order_id", "user_id", "product_id", "reason", "status", "created_at"],
            "properties": {
                "order_id": {"bsonType": "objectId"},
                "user_id": {"bsonType": "objectId"},
                "product_id": {"bsonType": "objectId"},
                "status": {"enum": ["requested", "approved", "rejected", "picked_up", "refunded"]},
                "refund_amount": {"bsonType": ["double", "int"], "minimum": 0},
            },
        }
    },
    "recommendations": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "product_ids", "generated_at", "expires_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "product_ids": {"bsonType": "array"},
            },
        }
    },
    "search_history": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "query", "created_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "query": {"bsonType": "string"},
            },
        }
    },
    "recently_viewed": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "product_id", "viewed_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "product_id": {"bsonType": "objectId"},
            },
        }
    },
    "loyalty_transactions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "points_delta", "balance_after", "type", "created_at"],
            "properties": {
                "user_id": {"bsonType": "objectId"},
                "order_id": _oid_or_null(),
                "points_delta": {"bsonType": ["int", "long"]},
                "balance_after": {"bsonType": ["int", "long"], "minimum": 0},
                "type": {"enum": ["earned", "redeemed", "bonus", "adjusted"]},
            },
        }
    },
    "otp_records": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["email", "purpose", "code_hash", "expires_at", "created_at"],
            "properties": {
                "email": {"bsonType": "string"},
                "purpose": {"enum": ["login", "verify_email", "password_reset"]},
                "code_hash": {"bsonType": "string"},
            },
        }
    },
    "auctions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "product_id",
                "seller_id",
                "title",
                "starting_bid",
                "current_bid",
                "min_increment",
                "bid_count",
                "status",
                "starts_at",
                "ends_at",
                "created_at",
            ],
            "properties": {
                "product_id": {"bsonType": "objectId"},
                "seller_id": {"bsonType": "objectId"},
                "highest_bidder_id": _oid_or_null(),
                "order_id": _oid_or_null(),
                "starting_bid": {"bsonType": ["double", "int"], "minimum": 1},
                "current_bid": {"bsonType": ["double", "int"], "minimum": 0},
                "min_increment": {"bsonType": ["double", "int"], "minimum": 1},
                "reserve_price": {"bsonType": ["double", "int", "null"], "minimum": 0},
                "buy_now_price": {"bsonType": ["double", "int", "null"], "minimum": 0},
                "bid_count": {"bsonType": ["int", "long"], "minimum": 0},
                "status": {"enum": ["scheduled", "live", "ended", "settled", "cancelled"]},
            },
        }
    },
    "bids": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["auction_id", "product_id", "user_id", "amount", "created_at"],
            "properties": {
                "auction_id": {"bsonType": "objectId"},
                "product_id": {"bsonType": "objectId"},
                "user_id": {"bsonType": "objectId"},
                "amount": {"bsonType": ["double", "int"], "minimum": 1},
            },
        }
    },
}


COLLECTION_INDEXES: Dict[str, List[IndexModel]] = {
    "users": [
        IndexModel([("email", ASCENDING)], unique=True, name="idx_users_email_unique"),
        IndexModel([("role", ASCENDING), ("is_active", ASCENDING)], name="idx_users_role_active"),
        IndexModel([("created_at", DESCENDING)], name="idx_users_created_at"),
    ],
    "sellers": [
        IndexModel([("user_id", ASCENDING)], unique=True, name="idx_sellers_user_unique"),
        IndexModel([("slug", ASCENDING)], unique=True, name="idx_sellers_slug_unique"),
        IndexModel([("is_verified", ASCENDING)], name="idx_sellers_verified"),
    ],
    "delivery_agents": [
        IndexModel([("user_id", ASCENDING)], unique=True, name="idx_delivery_user_unique"),
        IndexModel([("current_location", GEOSPHERE)], name="idx_delivery_geo_2dsphere"),
        IndexModel(
            [("is_available", ASCENDING), ("active_deliveries_count", ASCENDING)],
            name="idx_delivery_availability",
        ),
    ],
    "products": [
        IndexModel([("sku", ASCENDING)], unique=True, name="idx_products_sku_unique"),
        IndexModel([("slug", ASCENDING)], unique=True, name="idx_products_slug_unique"),
        IndexModel(
            [("name", TEXT), ("description", TEXT), ("tags", TEXT), ("sku", TEXT)],
            weights={"name": 10, "tags": 5, "sku": 4, "description": 1},
            name="idx_products_text_search",
        ),
        IndexModel(
            [
                ("is_active", ASCENDING),
                ("category_id", ASCENDING),
                ("brand_id", ASCENDING),
                ("price", ASCENDING),
                ("rating_avg", DESCENDING),
            ],
            name="idx_products_compound_filter",
        ),
        IndexModel([("category_id", ASCENDING), ("price", ASCENDING)], name="idx_products_category_price"),
        IndexModel([("brand_id", ASCENDING), ("price", ASCENDING)], name="idx_products_brand_price"),
        IndexModel([("seller_id", ASCENDING), ("is_active", ASCENDING)], name="idx_products_seller_active"),
        IndexModel([("created_at", DESCENDING), ("_id", DESCENDING)], name="idx_products_cursor_newest"),
        IndexModel([("price", ASCENDING), ("_id", ASCENDING)], name="idx_products_cursor_price"),
    ],
    "categories": [
        IndexModel([("slug", ASCENDING)], unique=True, name="idx_categories_slug_unique"),
        IndexModel([("parent_id", ASCENDING)], name="idx_categories_parent"),
    ],
    "brands": [
        IndexModel([("slug", ASCENDING)], unique=True, name="idx_brands_slug_unique"),
        IndexModel([("name", ASCENDING)], name="idx_brands_name"),
    ],
    "carts": [
        IndexModel([("user_id", ASCENDING)], unique=True, name="idx_carts_user_unique"),
        IndexModel([("updated_at", DESCENDING)], name="idx_carts_updated"),
    ],
    "wishlists": [
        IndexModel([("user_id", ASCENDING)], unique=True, name="idx_wishlists_user_unique"),
    ],
    "orders": [
        IndexModel([("order_number", ASCENDING)], unique=True, name="idx_orders_number_unique"),
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_orders_user_created"),
        IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="idx_orders_status_created"),
        IndexModel([("items.seller_id", ASCENDING), ("created_at", DESCENDING)], name="idx_orders_seller_created"),
        IndexModel([("created_at", DESCENDING), ("_id", DESCENDING)], name="idx_orders_cursor_created"),
    ],
    "payments": [
        IndexModel([("order_id", ASCENDING)], unique=True, name="idx_payments_order_unique"),
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_payments_user_created"),
        IndexModel([("status", ASCENDING)], name="idx_payments_status"),
    ],
    "addresses": [
        IndexModel([("user_id", ASCENDING), ("is_default", DESCENDING)], name="idx_addresses_user_default"),
        IndexModel([("location", GEOSPHERE)], name="idx_addresses_geo_2dsphere"),
    ],
    "reviews": [
        IndexModel([("product_id", ASCENDING), ("created_at", DESCENDING)], name="idx_reviews_product_created"),
        IndexModel([("product_id", ASCENDING), ("user_id", ASCENDING)], unique=True, name="idx_reviews_product_user_unique"),
    ],
    "coupons": [
        IndexModel([("code", ASCENDING)], unique=True, name="idx_coupons_code_unique"),
        IndexModel([("is_active", ASCENDING), ("valid_until", ASCENDING)], name="idx_coupons_active_expiry"),
    ],
    "inventory": [
        IndexModel([("product_id", ASCENDING)], unique=True, name="idx_inventory_product_unique"),
        IndexModel([("sku", ASCENDING)], unique=True, name="idx_inventory_sku_unique"),
        IndexModel([("seller_id", ASCENDING), ("available_qty", ASCENDING)], name="idx_inventory_seller_stock"),
    ],
    "shipments": [
        IndexModel([("order_id", ASCENDING)], unique=True, name="idx_shipments_order_unique"),
        IndexModel([("tracking_number", ASCENDING)], unique=True, name="idx_shipments_tracking_unique"),
        IndexModel([("current_location", GEOSPHERE)], name="idx_shipments_geo_2dsphere"),
        IndexModel([("delivery_agent_id", ASCENDING), ("status", ASCENDING)], name="idx_shipments_agent_status"),
    ],
    "notifications": [
        IndexModel(
            [("user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)],
            name="idx_notifications_user_read",
        ),
        IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="idx_notifications_ttl"),
    ],
    "returns": [
        IndexModel([("order_id", ASCENDING), ("product_id", ASCENDING)], name="idx_returns_order_product"),
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_returns_user_created"),
        IndexModel([("status", ASCENDING)], name="idx_returns_status"),
    ],
    "recommendations": [
        IndexModel([("user_id", ASCENDING), ("generated_at", DESCENDING)], name="idx_recommendations_user"),
        IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="idx_recommendations_ttl"),
    ],
    "search_history": [
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_search_history_user_created"),
        IndexModel([("query", ASCENDING)], name="idx_search_history_query"),
    ],
    "recently_viewed": [
        IndexModel([("user_id", ASCENDING), ("product_id", ASCENDING)], unique=True, name="idx_recently_viewed_unique"),
        IndexModel([("user_id", ASCENDING), ("viewed_at", DESCENDING)], name="idx_recently_viewed_user_time"),
        IndexModel([("viewed_at", ASCENDING)], expireAfterSeconds=7776000, name="idx_recently_viewed_ttl_90d"),
    ],
    "loyalty_transactions": [
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_loyalty_user_created"),
        IndexModel([("order_id", ASCENDING)], name="idx_loyalty_order"),
    ],
    "otp_records": [
        IndexModel([("email", ASCENDING), ("purpose", ASCENDING)], name="idx_otp_email_purpose"),
        IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="idx_otp_ttl"),
    ],
    "auctions": [
        IndexModel([("product_id", ASCENDING), ("status", ASCENDING)], name="idx_auctions_product_status"),
        IndexModel([("status", ASCENDING), ("ends_at", ASCENDING)], name="idx_auctions_status_ends"),
        IndexModel([("seller_id", ASCENDING), ("created_at", DESCENDING)], name="idx_auctions_seller_created"),
    ],
    "bids": [
        IndexModel([("auction_id", ASCENDING), ("amount", DESCENDING), ("created_at", ASCENDING)], name="idx_bids_auction_amount"),
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_bids_user_created"),
    ],
}
