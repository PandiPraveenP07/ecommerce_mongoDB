"""End-to-end API tests covering all STYLEHUB MongoDB collections, features, and business logic."""

import pytest
from app.models.domain import COLLECTION_INDEXES, COLLECTION_NAMES


@pytest.mark.asyncio
async def test_collections_and_indexes_initialized(test_db):
    names = await test_db.list_collection_names()
    expected_21 = [
        "users", "sellers", "delivery_agents", "products", "categories", "brands",
        "carts", "wishlists", "orders", "payments", "addresses", "reviews",
        "coupons", "inventory", "shipments", "notifications", "returns",
        "recommendations", "search_history", "recently_viewed", "loyalty_transactions",
    ]
    for col in expected_21:
        assert col in names
    assert "otp_records" in names
    assert "auctions" in names
    assert "bids" in names
    assert len(COLLECTION_NAMES) == 24
    assert len(COLLECTION_INDEXES["products"]) >= 8


@pytest.mark.asyncio
async def test_health_and_seeded_catalog_cursor_pagination(client):
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["database"] == "stylehub_db"

    page1 = await client.get("/api/v1/products?limit=4&sort_by=newest")
    assert page1.status_code == 200
    d1 = page1.json()
    assert len(d1["items"]) == 4
    assert d1["has_more"] is True
    assert d1["next_cursor"]

    page2 = await client.get(f"/api/v1/products?limit=4&sort_by=newest&cursor={d1['next_cursor']}")
    assert page2.status_code == 200
    d2 = page2.json()
    assert len(d2["items"]) == 4
    ids1 = {x["_id"] for x in d1["items"]}
    ids2 = {x["_id"] for x in d2["items"]}
    assert ids1.isdisjoint(ids2)


@pytest.mark.asyncio
async def test_text_search_autocomplete_and_compound_filters(client):
    ac = await client.get("/api/v1/products/autocomplete?q=Trench")
    assert ac.status_code == 200, ac.text
    assert any("Trench" in item["name"] for item in ac.json())

    search = await client.get("/api/v1/products?q=leather&min_price=2000&max_price=4000&min_rating=4.5")
    assert search.status_code == 200, search.text
    items = search.json()["items"]
    assert len(items) >= 1
    assert all(2000 <= p["price"] <= 4000 for p in items)


@pytest.mark.asyncio
async def test_auth_otp_ttl_and_full_customer_checkout_flow(client):
    # 1. Register new customer
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "ananya@example.com",
            "password": "Password123",
            "full_name": "Ananya Verma",
            "role": "customer",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. OTP TTL flow
    otp_req = await client.post("/api/v1/auth/otp/request", json={"email": "ananya@example.com", "purpose": "login"})
    assert otp_req.status_code == 200
    code = otp_req.json()["dev_otp"]
    otp_ver = await client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "ananya@example.com", "code": code, "purpose": "login"},
    )
    assert otp_ver.status_code == 200

    # 3. Create shipping address with Geo coordinates
    addr = await client.post(
        "/api/v1/users/addresses",
        headers=headers,
        json={
            "label": "Work",
            "recipient_name": "Ananya Verma",
            "phone": "+91-9988776655",
            "line1": "MG Road Tower B",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560001",
            "lat": 12.9756,
            "lng": 77.6066,
            "is_default": True,
        },
    )
    assert addr.status_code == 201
    address_id = addr.json()["_id"]

    # 4. Inspect retail product (populates recently_viewed) + add to wishlist & move to cart
    prods = (await client.get("/api/v1/products?is_auction=false&limit=2")).json()["items"]
    prod = prods[0]
    initial_stock = prod["available_qty"]

    det = await client.get(f"/api/v1/products/{prod['_id']}", headers=headers)
    assert det.status_code == 200

    rv = await client.get("/api/v1/engagement/recently-viewed", headers=headers)
    assert rv.status_code == 200
    assert any(p["_id"] == prod["_id"] for p in rv.json())

    wish = await client.post("/api/v1/wishlist/items", headers=headers, json={"product_id": prod["_id"]})
    assert wish.status_code == 200
    moved = await client.post(f"/api/v1/wishlist/items/{prod['_id']}/move-to-cart", headers=headers)
    assert moved.status_code == 200
    assert len(moved.json()["items"]) == 1

    # 5. Apply coupon & checkout
    coup = await client.post("/api/v1/cart/coupon", headers=headers, json={"code": "STYLE20"})
    assert coup.status_code == 200
    assert coup.json()["discount_amount"] > 0

    order_res = await client.post(
        "/api/v1/orders/checkout",
        headers=headers,
        json={"address_id": address_id, "payment_method": "upi", "redeem_loyalty_points": 50},
    )
    assert order_res.status_code == 201
    order = order_res.json()
    assert order["status"] == "confirmed"
    assert order["payment_status"] == "paid"

    # 6. Verify atomic stock deduction
    prod_after = (await client.get(f"/api/v1/products/{prod['_id']}")).json()
    assert prod_after["available_qty"] == initial_stock - 1

    # 7. Verify shipment created & tracking accessible
    ship = await client.get(f"/api/v1/delivery/shipments/order/{order['_id']}", headers=headers)
    assert ship.status_code == 200
    assert ship.json()["tracking_number"].startswith("TRK-")

    # 8. Submit review & verify rating updated
    rev = await client.post(
        "/api/v1/reviews",
        headers=headers,
        json={"product_id": prod["_id"], "rating": 5, "title": "Superb", "comment": "Great fit!"},
    )
    assert rev.status_code == 201
    assert rev.json()["is_verified_purchase"] is True

    # 9. Submit return request
    ret = await client.post(
        "/api/v1/returns",
        headers=headers,
        json={"order_id": order["_id"], "product_id": prod["_id"], "reason": "Need one size larger"},
    )
    assert ret.status_code == 201
    assert ret.json()["status"] == "requested"

    # 10. Verify loyalty transactions & notifications
    loy = await client.get("/api/v1/engagement/loyalty", headers=headers)
    assert loy.status_code == 200
    assert len(loy.json()) >= 2

    notifs = await client.get("/api/v1/notifications", headers=headers)
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 1


@pytest.mark.asyncio
async def test_atomic_oversell_prevention_and_cancel_restore(client):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "shopper@stylehub.com", "password": "Shopper@123"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create a low-stock product as admin
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@stylehub.com", "password": "Admin@123"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    cat_id = (await client.get("/api/v1/categories")).json()[0]["_id"]
    brand_id = (await client.get("/api/v1/brands")).json()[0]["_id"]

    created_prod = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "sku": "SH-LTD-001",
            "name": "Limited Cashmere Scarf",
            "category_id": cat_id,
            "brand_id": brand_id,
            "price": 1500.0,
            "initial_stock": 2,
        },
    )
    assert created_prod.status_code == 201
    pid = created_prod.json()["_id"]

    # Exceeding stock in cart is rejected
    over = await client.post("/api/v1/cart/items", headers=headers, json={"product_id": pid, "qty": 5})
    assert over.status_code == 400

    # Add 2, checkout, then cancel and verify stock restored to 2
    ok = await client.post("/api/v1/cart/items", headers=headers, json={"product_id": pid, "qty": 2})
    assert ok.status_code == 200
    addr_id = (await client.get("/api/v1/users/addresses", headers=headers)).json()[0]["_id"]
    order = (
        await client.post(
            "/api/v1/orders/checkout",
            headers=headers,
            json={"address_id": addr_id, "payment_method": "card"},
        )
    ).json()

    assert (await client.get(f"/api/v1/products/{pid}")).json()["available_qty"] == 0

    cancelled = await client.patch(
        f"/api/v1/orders/{order['_id']}/status",
        headers=headers,
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200
    assert (await client.get(f"/api/v1/products/{pid}")).json()["available_qty"] == 2


@pytest.mark.asyncio
async def test_analytics_aggregation_and_geospatial_delivery(client):
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@stylehub.com", "password": "Admin@123"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    ana = await client.get("/api/v1/analytics/revenue?days=30", headers=admin_headers)
    assert ana.status_code == 200
    data = ana.json()
    assert data["summary"]["total_orders"] >= 1
    assert data["summary"]["total_revenue"] > 0
    assert len(data["top_products"]) >= 1
    assert len(data["revenue_by_category"]) >= 1

    nearby = await client.get("/api/v1/delivery/agents/nearby?lat=12.9716&lng=77.5946&max_distance_km=25")
    assert nearby.status_code == 200
    assert len(nearby.json()) >= 1
    assert "distance_meters" in nearby.json()[0]

    # Delivery Agent updates live GPS -> propagates to active shipments & /my-route returns distance_km/eta_minutes
    agent_tok = (await client.post("/api/v1/auth/login", json={"email": "agent@stylehub.com", "password": "Agent@123"})).json()["access_token"]
    agent_hdr = {"Authorization": f"Bearer {agent_tok}"}
    loc_upd = await client.patch(
        "/api/v1/delivery/agents/location",
        headers=agent_hdr,
        json={"lat": 12.9750, "lng": 77.6200},
    )
    assert loc_upd.status_code == 200
    route = await client.get("/api/v1/delivery/shipments/my-route", headers=agent_hdr)
    assert route.status_code == 200
    assert len(route.json()) >= 1
    assert route.json()[0]["distance_km"] is not None
    assert route.json()[0]["eta_minutes"] >= 2


@pytest.mark.asyncio
async def test_crud_for_sellers_categories_brands_coupons_inventory_shipments_returns(client):
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@stylehub.com", "password": "Admin@123"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # Categories CRUD
    cat_create = await client.post("/api/v1/categories", headers=admin_headers, json={"name": "Denim Edit"})
    assert cat_create.status_code == 201
    cat_id = cat_create.json()["_id"]
    cat_upd = await client.patch(f"/api/v1/categories/{cat_id}", headers=admin_headers, json={"description": "Selvedge denim"})
    assert cat_upd.status_code == 200
    assert cat_upd.json()["description"] == "Selvedge denim"

    # Brands CRUD
    br_create = await client.post("/api/v1/brands", headers=admin_headers, json={"name": "ATELIER NOVA", "country": "Italy"})
    assert br_create.status_code == 201
    br_id = br_create.json()["_id"]

    # Sellers list & update
    sellers = (await client.get("/api/v1/sellers")).json()
    assert len(sellers) >= 1
    seller_upd = await client.patch(
        f"/api/v1/sellers/{sellers[0]['_id']}",
        headers=admin_headers,
        json={"commission_rate": 12.5},
    )
    assert seller_upd.status_code == 200
    assert seller_upd.json()["commission_rate"] == 12.5

    # Coupons CRUD
    coup = await client.post(
        "/api/v1/coupons",
        headers=admin_headers,
        json={
            "code": "FLASH15",
            "discount_type": "percentage",
            "discount_value": 15,
            "min_order_amount": 500,
            "valid_until": "2030-01-01T00:00:00Z",
        },
    )
    assert coup.status_code == 201
    assert coup.json()["code"] == "FLASH15"

    # Inventory restock
    prods = (await client.get("/api/v1/products?limit=1")).json()["items"]
    pid = prods[0]["_id"]
    before_qty = prods[0]["available_qty"]
    inv_upd = await client.patch(f"/api/v1/inventory/{pid}", headers=admin_headers, json={"restock_delta": 15})
    assert inv_upd.status_code == 200
    assert inv_upd.json()["available_qty"] == before_qty + 15

    # Shipments & Payments
    ships = (await client.get("/api/v1/delivery/shipments", headers=admin_headers)).json()
    assert len(ships) >= 1
    ship_upd = await client.patch(
        f"/api/v1/delivery/shipments/{ships[0]['_id']}/status",
        headers=admin_headers,
        json={"status": "out_for_delivery", "lat": 12.976, "lng": 77.62},
    )
    assert ship_upd.status_code == 200
    assert ship_upd.json()["status"] == "out_for_delivery"

    payments = (await client.get("/api/v1/payments", headers=admin_headers)).json()
    assert len(payments) >= 1

    # Recommendations & Search history for customer
    shopper_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "shopper@stylehub.com", "password": "Shopper@123"},
    )
    shopper_headers = {"Authorization": f"Bearer {shopper_login.json()['access_token']}"}
    recs = await client.get("/api/v1/engagement/recommendations", headers=shopper_headers)
    assert recs.status_code == 200
    assert len(recs.json()) >= 1
    await client.get("/api/v1/products?q=trench", headers=shopper_headers)
    sh = await client.get("/api/v1/engagement/search-history", headers=shopper_headers)
    assert sh.status_code == 200
    assert any(item["query"] == "trench" for item in sh.json())

    # Cleanup test category & brand & coupon
    assert (await client.delete(f"/api/v1/categories/{cat_id}", headers=admin_headers)).status_code == 204
    assert (await client.delete(f"/api/v1/brands/{br_id}", headers=admin_headers)).status_code == 204
    assert (await client.delete(f"/api/v1/coupons/{coup.json()['_id']}", headers=admin_headers)).status_code == 204


@pytest.mark.asyncio
async def test_bidding_vault_atomic_bids_outbid_and_settlement(client):
    # 1. Verify 12 seeded vault auctions & 50 expanded catalog products
    auctions_res = await client.get("/api/v1/auctions?status=live")
    assert auctions_res.status_code == 200
    lots = auctions_res.json()
    assert len(lots) == 12

    prods_res = await client.get("/api/v1/products?limit=50")
    assert prods_res.status_code == 200
    assert len(prods_res.json()["items"]) == 50

    # Pick a lot with 0 bids first
    open_lot = next(a for a in lots if a["bid_count"] == 0)
    lot_id = open_lot["_id"]

    # 2. Customer A places opening bid
    shop_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "shopper@stylehub.com", "password": "Shopper@123"},
    )
    hdr_a = {"Authorization": f"Bearer {shop_login.json()['access_token']}"}
    bid1 = await client.post(
        f"/api/v1/auctions/{lot_id}/bids",
        headers=hdr_a,
        json={"amount": open_lot["starting_bid"]},
    )
    assert bid1.status_code == 200, bid1.text
    assert bid1.json()["bid_count"] == 1
    assert bid1.json()["current_bid"] == open_lot["starting_bid"]

    # Same user cannot bid again while already leading
    self_bid = await client.post(
        f"/api/v1/auctions/{lot_id}/bids",
        headers=hdr_a,
        json={"amount": open_lot["starting_bid"] + open_lot["min_increment"]},
    )
    assert self_bid.status_code == 400

    # 3. Register Customer B and outbid Customer A (above reserve)
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "collector_b@example.com",
            "password": "Password123",
            "full_name": "Vikram Collector",
            "role": "customer",
        },
    )
    hdr_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    winning_amount = max(
        open_lot["starting_bid"] + open_lot["min_increment"],
        open_lot["reserve_price"] or open_lot["starting_bid"],
    )
    bid2 = await client.post(
        f"/api/v1/auctions/{lot_id}/bids",
        headers=hdr_b,
        json={"amount": winning_amount},
    )
    assert bid2.status_code == 200
    assert bid2.json()["bid_count"] == 2
    assert bid2.json()["reserve_met"] is True

    # Customer A receives outbid notification
    notifs_a = (await client.get("/api/v1/notifications", headers=hdr_a)).json()
    assert any(n["type"] == "auction_outbid" for n in notifs_a)

    # 4. Admin closes auction & Customer B settles winning lot into an Order
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@stylehub.com", "password": "Admin@123"},
    )
    admin_hdr = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    ended = await client.post(f"/api/v1/auctions/{lot_id}/end", headers=admin_hdr)
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"

    addr_b = await client.post(
        "/api/v1/users/addresses",
        headers=hdr_b,
        json={
            "label": "Vault Delivery",
            "recipient_name": "Vikram Collector",
            "phone": "+91-9900011223",
            "line1": "10 Lavelle Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560001",
        },
    )
    settle = await client.post(
        f"/api/v1/auctions/{lot_id}/settle",
        headers=hdr_b,
        json={"address_id": addr_b.json()["_id"], "payment_method": "card"},
    )
    assert settle.status_code == 201, settle.text
    assert settle.json()["order_number"].startswith("SH-VAULT-")
    assert settle.json()["payment_status"] == "paid"

    # 5. Buy Now test on another live lot
    buy_now_lot = next(a for a in lots if a["_id"] != lot_id)
    bn_res = await client.post(
        f"/api/v1/auctions/{buy_now_lot['_id']}/buy-now",
        headers=hdr_b,
        json={"address_id": addr_b.json()["_id"], "payment_method": "upi"},
    )
    assert bn_res.status_code == 201, bn_res.text
    assert (await client.get(f"/api/v1/auctions/{buy_now_lot['_id']}")).json()["status"] == "settled"


@pytest.mark.asyncio
async def test_role_separation_and_delivery_agent_me(client):
    shop_tok = (await client.post("/api/v1/auth/login", json={"email": "shopper@stylehub.com", "password": "Shopper@123"})).json()["access_token"]
    seller_tok = (await client.post("/api/v1/auth/login", json={"email": "seller@stylehub.com", "password": "Seller@123"})).json()["access_token"]
    agent_tok = (await client.post("/api/v1/auth/login", json={"email": "agent@stylehub.com", "password": "Agent@123"})).json()["access_token"]

    cat_id = (await client.get("/api/v1/categories")).json()[0]["_id"]
    brand_id = (await client.get("/api/v1/brands")).json()[0]["_id"]

    # Customer CANNOT add/sell products
    cust_add = await client.post(
        "/api/v1/products",
        headers={"Authorization": f"Bearer {shop_tok}"},
        json={"sku": "FORBID-1", "name": "Blocked", "category_id": cat_id, "brand_id": brand_id, "price": 100},
    )
    assert cust_add.status_code == 403

    # Seller CANNOT place bids in customer auctions
    lot = (await client.get("/api/v1/auctions?status=live")).json()[0]
    seller_bid = await client.post(
        f"/api/v1/auctions/{lot['_id']}/bids",
        headers={"Authorization": f"Bearer {seller_tok}"},
        json={"amount": lot["min_next_bid"]},
    )
    assert seller_bid.status_code == 403

    # Delivery Agent can fetch their own fleet profile & cannot bid
    agent_me = await client.get("/api/v1/delivery/agents/me", headers={"Authorization": f"Bearer {agent_tok}"})
    assert agent_me.status_code == 200
    assert agent_me.json()["vehicle_type"] in ("bike", "scooter", "van", "car", "cycle")

    agent_bid = await client.post(
        f"/api/v1/auctions/{lot['_id']}/bids",
        headers={"Authorization": f"Bearer {agent_tok}"},
        json={"amount": lot["min_next_bid"]},
    )
    assert agent_bid.status_code == 403


@pytest.mark.asyncio
async def test_empty_store_shows_zero_products_until_seller_inputs(test_db):
    from httpx import ASGITransport, AsyncClient
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Fresh DB has 0 products and 0 auctions (no random products)
        assert (await ac.get("/api/v1/products")).json()["items"] == []
        assert (await ac.get("/api/v1/auctions")).json() == []

        # Register as Seller, create category/brand/product, then verify it shows up
        s_reg = await ac.post(
            "/api/v1/auth/register",
            json={
                "email": "my_seller@example.com",
                "password": "Password123",
                "full_name": "My Seller",
                "role": "seller",
                "store_name": "My Bespoke Shop",
            },
        )
        assert s_reg.status_code == 201
        hdr = {"Authorization": f"Bearer {s_reg.json()['access_token']}"}
        cat = (await ac.post("/api/v1/categories", headers=hdr, json={"name": "Custom Coats"})).json()
        brand = (await ac.post("/api/v1/brands", headers=hdr, json={"name": "Bespoke Label"})).json()
        prod = await ac.post(
            "/api/v1/products",
            headers=hdr,
            json={
                "sku": "MY-001",
                "name": "Bespoke Cashmere Coat",
                "category_id": cat["_id"],
                "brand_id": brand["_id"],
                "price": 5500,
                "initial_stock": 5,
            },
        )
        assert prod.status_code == 201
        items = (await ac.get("/api/v1/products")).json()["items"]
        assert len(items) == 1
        assert items[0]["name"] == "Bespoke Cashmere Coat"

        # Seller updates price & hides product
        upd = await ac.patch(
            f"/api/v1/products/{prod.json()['_id']}",
            headers=hdr,
            json={"price": 5900, "is_active": False},
        )
        assert upd.status_code == 200
        assert upd.json()["price"] == 5900
        assert (await ac.get("/api/v1/products")).json()["items"] == []
        seller_view = await ac.get("/api/v1/products?include_inactive=true", headers=hdr)
        assert len(seller_view.json()["items"]) == 1


@pytest.mark.asyncio
async def test_payment_gateway_hmac_verify_fail_refund_webhook_and_account_delete(client):
    # Register fresh customer
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "payuser@example.com", "password": "Password123", "full_name": "Pay User", "role": "customer"},
    )
    assert reg.status_code == 201
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Add address & item to cart
    addr = (await client.post(
        "/api/v1/users/addresses",
        headers=hdr,
        json={"recipient_name": "Pay User", "phone": "+91-9876543210", "line1": "12 Church St", "city": "Bengaluru", "state": "KA", "postal_code": "560001"},
    )).json()
    prods = (await client.get("/api/v1/products?is_auction=false&limit=1")).json()["items"]
    pid = prods[0]["_id"]
    orig_stock = prods[0]["available_qty"]
    await client.post("/api/v1/cart/items", headers=hdr, json={"product_id": pid, "qty": 2})

    # 0. Check gateway-config endpoint
    gw_cfg = await client.get("/api/v1/payments/gateway-config")
    assert gw_cfg.status_code == 200
    assert gw_cfg.json()["active_gateway"] in ("sandbox", "razorpay", "stripe")

    # 1. Initiate payment & simulate failure -> stock MUST restore atomically
    init_fail = await client.post(
        "/api/v1/payments/initiate",
        headers=hdr,
        json={"address_id": addr["_id"], "payment_method": "upi"},
    )
    assert init_fail.status_code == 200, init_fail.text
    assert (await client.get(f"/api/v1/products/{pid}")).json()["available_qty"] == orig_stock - 2

    failed = await client.post(
        "/api/v1/payments/fail",
        headers=hdr,
        json={"order_id": init_fail.json()["order_id"], "reason": "Bank declined"},
    )
    assert failed.status_code == 200
    assert failed.json()["payment_status"] == "failed"
    assert (await client.get(f"/api/v1/products/{pid}")).json()["available_qty"] == orig_stock

    # 2. Initiate payment again -> reject forged signature -> authorize & verify HMAC -> capture
    init_ok = (await client.post(
        "/api/v1/payments/initiate",
        headers=hdr,
        json={"address_id": addr["_id"], "payment_method": "card"},
    )).json()

    forged = await client.post(
        "/api/v1/payments/verify",
        headers=hdr,
        json={
            "order_id": init_ok["order_id"],
            "gateway_order_id": init_ok["gateway_order_id"],
            "gateway_payment_id": "pay_forged_123",
            "gateway_signature": "bad_sig",
        },
    )
    assert forged.status_code == 400

    auth = (await client.post(f"/api/v1/payments/sandbox-authorize/{init_ok['order_id']}", headers=hdr)).json()
    verified = await client.post(
        "/api/v1/payments/verify",
        headers=hdr,
        json={
            "order_id": init_ok["order_id"],
            "gateway_order_id": auth["gateway_order_id"],
            "gateway_payment_id": auth["gateway_payment_id"],
            "gateway_signature": auth["gateway_signature"],
        },
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["payment_status"] == "paid"
    assert verified.json()["status"] == "confirmed"

    # 3. Admin issues refund via gateway endpoint
    admin_tok = (await client.post("/api/v1/auth/login", json={"email": "admin@stylehub.com", "password": "Admin@123"})).json()["access_token"]
    refund = await client.post(
        f"/api/v1/payments/{init_ok['payment_id']}/refund",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"reason": "Customer requested refund"},
    )
    assert refund.status_code == 200
    assert refund.json()["status"] == "refunded"

    # 4. Password reset via OTP + Play Store account deletion
    otp_req = (await client.post("/api/v1/auth/otp/request", json={"email": "payuser@example.com", "purpose": "password_reset"})).json()
    rst = await client.post(
        "/api/v1/auth/password-reset",
        json={"email": "payuser@example.com", "code": otp_req["dev_otp"], "new_password": "NewPassword99"},
    )
    assert rst.status_code == 200

    relogin = await client.post("/api/v1/auth/login", json={"email": "payuser@example.com", "password": "NewPassword99"})
    assert relogin.status_code == 200
    new_hdr = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    del_acc = await client.delete("/api/v1/users/me", headers=new_hdr)
    assert del_acc.status_code == 204
    assert (await client.get("/api/v1/auth/me", headers=new_hdr)).status_code == 401


@pytest.mark.asyncio
async def test_accurate_otp_attempts_cooldown_single_use_and_gmail_verification(client):
    cfg = await client.get("/api/v1/auth/email-config")
    assert cfg.status_code == 200
    assert cfg.json()["otp_max_attempts"] == 5

    # Register starts with is_verified=False and issues a verify_email OTP
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "pandi.test@gmail.com",
            "password": "Password123",
            "full_name": "Pandi Gmail",
            "role": "customer",
        },
    )
    assert reg.status_code == 201, reg.text
    d = reg.json()
    assert d["user"]["is_verified"] is False
    assert d["verification_required"] is True
    code = d["dev_otp"]
    assert code and len(code) == 6

    # Cooldown prevents immediate resend spam
    spam = await client.post(
        "/api/v1/auth/otp/request",
        json={"email": "pandi.test@gmail.com", "purpose": "verify_email"},
    )
    assert spam.status_code == 429

    # Non-digit OTP rejected cleanly
    non_digit = await client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "pandi.test@gmail.com", "code": "abcdef", "purpose": "verify_email"},
    )
    assert non_digit.status_code == 400

    # Wrong OTP decrements remaining attempts
    wrong1 = await client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "pandi.test@gmail.com", "code": "000000" if code != "000000" else "111111", "purpose": "verify_email"},
    )
    assert wrong1.status_code == 400
    assert "4 attempts remaining" in wrong1.json()["detail"]

    # Correct OTP verifies Gmail and marks is_verified=True
    ok = await client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "pandi.test@gmail.com", "code": code, "purpose": "verify_email"},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["is_verified"] is True

    # Single-use: reusing same OTP fails
    reuse = await client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "pandi.test@gmail.com", "code": code, "purpose": "verify_email"},
    )
    assert reuse.status_code == 400

    # 5 wrong login OTP attempts lock out and invalidate OTP
    login_otp = await client.post(
        "/api/v1/auth/otp/request",
        json={"email": "pandi.test@gmail.com", "purpose": "login"},
    )
    assert login_otp.status_code == 200
    bad_code = "999999" if login_otp.json()["dev_otp"] != "999999" else "888888"
    for idx in range(4):
        r = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": "pandi.test@gmail.com", "code": bad_code, "purpose": "login"},
        )
        assert r.status_code == 400
    lockout = await client.post(
        "/api/v1/auth/otp/verify",
        json={"email": "pandi.test@gmail.com", "code": bad_code, "purpose": "login"},
    )
    assert lockout.status_code == 429


