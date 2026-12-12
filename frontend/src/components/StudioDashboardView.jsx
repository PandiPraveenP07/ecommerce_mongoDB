import React, { useEffect, useState } from "react";
import { BarChart3, Box, Gavel, MapPin, Plus, Tag, Trash2, Truck } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function StudioDashboardView() {
  const { user, showToast } = useAuth();
  const [tab, setTab] = useState(user?.role === "delivery_agent" ? "logistics" : "analytics");

  const [analytics, setAnalytics] = useState(null);
  const [products, setProducts] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [coupons, setCoupons] = useState([]);
  const [returns, setReturns] = useState([]);
  const [shipments, setShipments] = useState([]);
  const [auctions, setAuctions] = useState([]);
  const [payments, setPayments] = useState([]);
  const [gatewayConfig, setGatewayConfig] = useState(null);
  const [nearbyAgents, setNearbyAgents] = useState([]);
  const [geoCoords, setGeoCoords] = useState({ lat: 12.9716, lng: 77.5946 });
  const [newAuction, setNewAuction] = useState({
    product_id: "",
    starting_bid: 5000,
    min_increment: 500,
    reserve_price: 8000,
    buy_now_price: 12000,
    duration_hours: 48,
  });

  const [newProduct, setNewProduct] = useState({
    sku: "",
    name: "",
    category_id: "",
    brand_id: "",
    price: 1999,
    initial_stock: 20,
    description: "",
    image: "https://images.unsplash.com/photo-1523381210434-271e8be1f52b?auto=format&fit=crop&w=700&q=80",
  });
  const [newCategory, setNewCategory] = useState("");
  const [newBrand, setNewBrand] = useState("");
  const [newCoupon, setNewCoupon] = useState({
    code: "",
    discount_type: "percentage",
    discount_value: 15,
    min_order_amount: 999,
  });

  const loadAll = async () => {
    try {
      const [cats, brs, prods, coups, rets] = await Promise.all([
        api.listCategories(),
        api.listBrands(),
        api.listProducts({ limit: 50 }),
        api.listCoupons(),
        api.listReturns(),
      ]);
      setCategories(cats);
      setBrands(brs);
      setProducts(prods.items || []);
      setCoupons(coups);
      setReturns(rets);

      if (cats.length && !newProduct.category_id) {
        setNewProduct((p) => ({ ...p, category_id: cats[0]._id }));
      }
      if (brs.length && !newProduct.brand_id) {
        setNewProduct((p) => ({ ...p, brand_id: brs[0]._id }));
      }

      if (["admin", "seller"].includes(user.role)) {
        const [ana, inv, ships, aucs, pays, gw] = await Promise.all([
          api.revenueAnalytics(30),
          api.listInventory(),
          api.listShipments(),
          api.listAuctions(),
          api.listPayments().catch(() => []),
          api.gatewayConfig().catch(() => null),
        ]);
        setAnalytics(ana);
        setInventory(inv);
        setShipments(ships);
        setAuctions(aucs);
        setPayments(pays);
        setGatewayConfig(gw);
        const nonAuctionProds = (prods.items || []).filter((p) => !p.is_auction);
        if (nonAuctionProds.length && !newAuction.product_id) {
          setNewAuction((a) => ({ ...a, product_id: nonAuctionProds[0]._id }));
        }
      } else if (user.role === "delivery_agent") {
        const ships = await api.listShipments();
        setShipments(ships);
      }
    } catch (err) {
      showToast(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, [user]);

  const handleCreateProduct = async (e) => {
    e.preventDefault();
    try {
      await api.createProduct({
        sku: newProduct.sku,
        name: newProduct.name,
        category_id: newProduct.category_id,
        brand_id: newProduct.brand_id,
        price: Number(newProduct.price),
        initial_stock: Number(newProduct.initial_stock),
        description: newProduct.description,
        images: [newProduct.image],
        tags: ["new", "stylehub"],
      });
      setNewProduct({ ...newProduct, sku: "", name: "", description: "" });
      showToast("Product & Inventory created in MongoDB");
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleRestock = async (productId, delta) => {
    try {
      await api.updateInventory(productId, { restock_delta: delta });
      showToast(`Restocked +${delta} units atomically`);
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleDeleteProduct = async (id) => {
    try {
      await api.deleteProduct(id);
      showToast("Product deleted");
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    try {
      await api.createCategory({ name: newCategory });
      setNewCategory("");
      showToast("Category created");
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleCreateBrand = async (e) => {
    e.preventDefault();
    try {
      await api.createBrand({ name: newBrand });
      setNewBrand("");
      showToast("Brand created");
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleCreateCoupon = async (e) => {
    e.preventDefault();
    try {
      const validUntil = new Date(Date.now() + 60 * 86400 * 1000).toISOString();
      await api.createCoupon({
        ...newCoupon,
        discount_value: Number(newCoupon.discount_value),
        min_order_amount: Number(newCoupon.min_order_amount),
        valid_until: validUntil,
      });
      setNewCoupon({ ...newCoupon, code: "" });
      showToast("Coupon created");
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleReturnDecision = async (id, status) => {
    try {
      await api.updateReturnStatus(id, { status, admin_note: `Marked ${status} via Studio` });
      showToast(`Return ${status}`);
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleShipmentUpdate = async (shipmentId, status) => {
    try {
      await api.updateShipmentStatus(shipmentId, {
        status,
        note: `Updated to ${status} by ${user.full_name}`,
        lat: Number(geoCoords.lat),
        lng: Number(geoCoords.lng),
      });
      showToast(`Shipment marked ${status}`);
      await loadAll();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleFindNearby = async () => {
    try {
      const res = await api.findNearbyAgents(Number(geoCoords.lat), Number(geoCoords.lng), 50);
      setNearbyAgents(res);
      showToast(`Found ${res.length} nearby agents via $geoNear`);
    } catch (err) {
      showToast(err.message);
    }
  };

  const maxCatRev = Math.max(...(analytics?.revenue_by_category || []).map((c) => c.revenue), 1);

  return (
    <div className="container" style={{ padding: "24px 20px 60px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 10 }}>
        <div>
          <h1 style={{ margin: 0 }}>STYLEHUB Operations Studio</h1>
          <span style={{ fontSize: "0.85rem", color: "var(--muted)" }}>
            Signed in as {user.full_name} ({user.role})
          </span>
        </div>
      </div>

      <div className="tabs">
        {["admin", "seller"].includes(user.role) && (
          <>
            <button className={`tab-btn ${tab === "analytics" ? "active" : ""}`} onClick={() => setTab("analytics")}>
              <BarChart3 size={14} /> Revenue Analytics
            </button>
            <button className={`tab-btn ${tab === "catalog" ? "active" : ""}`} onClick={() => setTab("catalog")}>
              <Box size={14} /> Products &amp; Inventory
            </button>
            <button className={`tab-btn ${tab === "taxonomy" ? "active" : ""}`} onClick={() => setTab("taxonomy")}>
              Categories &amp; Brands
            </button>
            <button className={`tab-btn ${tab === "promotions" ? "active" : ""}`} onClick={() => setTab("promotions")}>
              <Tag size={14} /> Coupons &amp; Returns
            </button>
            <button className={`tab-btn ${tab === "vault" ? "active" : ""}`} onClick={() => setTab("vault")}>
              <Gavel size={14} /> Bidding Vault
            </button>
            <button className={`tab-btn ${tab === "payments" ? "active" : ""}`} onClick={() => setTab("payments")}>
              Payments &amp; Gateway
            </button>
          </>
        )}
        <button className={`tab-btn ${tab === "logistics" ? "active" : ""}`} onClick={() => setTab("logistics")}>
          <Truck size={14} /> Shipments &amp; Geospatial Delivery
        </button>
      </div>

      {tab === "analytics" && analytics && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="grid-4">
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>30-Day Revenue</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>
                ₹{Number(analytics.summary.total_revenue).toLocaleString()}
              </div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Orders</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>{analytics.summary.total_orders}</div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Avg Order Value</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>
                ₹{Number(analytics.summary.avg_order_value).toLocaleString()}
              </div>
            </div>
            <div className="card">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Discounts Given</div>
              <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>
                ₹{Number(analytics.summary.total_discount).toLocaleString()}
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Revenue by Category ($lookup + $group)</h3>
              {analytics.revenue_by_category.map((row) => (
                <div key={row.category} className="bar-row">
                  <span style={{ minWidth: 130 }}>{row.category}</span>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${(row.revenue / maxCatRev) * 100}%` }} />
                  </div>
                  <strong>₹{Number(row.revenue).toLocaleString()}</strong>
                </div>
              ))}
            </div>

            <div className="card">
              <h3 style={{ marginTop: 0 }}>Top Selling Products ($unwind + $group)</h3>
              <table className="table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Units</th>
                    <th>Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.top_products.map((p) => (
                    <tr key={p.product_id}>
                      <td>{p.name}</td>
                      <td>{p.units_sold}</td>
                      <td>₹{Number(p.revenue).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "catalog" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <form onSubmit={handleCreateProduct} className="card">
            <h3 style={{ marginTop: 0 }}><Plus size={16} /> Add New Product</h3>
            <div className="grid-4" style={{ marginBottom: 10 }}>
              <input className="input" placeholder="SKU (e.g. SH-NEW-901)" required value={newProduct.sku} onChange={(e) => setNewProduct({ ...newProduct, sku: e.target.value })} />
              <input className="input" placeholder="Product Name" required value={newProduct.name} onChange={(e) => setNewProduct({ ...newProduct, name: e.target.value })} />
              <select className="select" value={newProduct.category_id} onChange={(e) => setNewProduct({ ...newProduct, category_id: e.target.value })}>
                {categories.map((c) => <option key={c._id} value={c._id}>{c.name}</option>)}
              </select>
              <select className="select" value={newProduct.brand_id} onChange={(e) => setNewProduct({ ...newProduct, brand_id: e.target.value })}>
                {brands.map((b) => <option key={b._id} value={b._id}>{b.name}</option>)}
              </select>
            </div>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <input type="number" className="input" placeholder="Price" required value={newProduct.price} onChange={(e) => setNewProduct({ ...newProduct, price: e.target.value })} />
              <input type="number" className="input" placeholder="Initial Stock" required value={newProduct.initial_stock} onChange={(e) => setNewProduct({ ...newProduct, initial_stock: e.target.value })} />
              <input className="input" placeholder="Image URL" value={newProduct.image} onChange={(e) => setNewProduct({ ...newProduct, image: e.target.value })} />
            </div>
            <button className="btn btn-primary btn-sm">Create Product &amp; Inventory</button>
          </form>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Products &amp; Atomic Inventory</h3>
            <table className="table">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Name</th>
                  <th>Price</th>
                  <th>Available / Reserved</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {products.map((p) => {
                  const inv = inventory.find((i) => i.product_id === p._id);
                  return (
                    <tr key={p._id}>
                      <td>{p.sku}</td>
                      <td>{p.name}</td>
                      <td>₹{Number(p.price).toLocaleString()}</td>
                      <td>
                        <strong>{inv?.available_qty ?? p.available_qty ?? 0}</strong> / {inv?.reserved_qty ?? 0} reserved
                      </td>
                      <td style={{ display: "flex", gap: 6 }}>
                        <button className="btn btn-sm" onClick={() => handleRestock(p._id, 10)}>+10 Stock</button>
                        <button className="btn btn-sm btn-danger" onClick={() => handleDeleteProduct(p._id)}>
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "taxonomy" && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Categories</h3>
            <form onSubmit={handleCreateCategory} style={{ display: "flex", gap: 8, marginBottom: 12 }}>
              <input className="input" placeholder="New Category Name" required value={newCategory} onChange={(e) => setNewCategory(e.target.value)} />
              <button className="btn btn-primary btn-sm">Add</button>
            </form>
            {categories.map((c) => (
              <div key={c._id} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                <span>{c.name} <small style={{ color: "var(--muted)" }}>({c.slug})</small></span>
                {user.role === "admin" && (
                  <button className="btn btn-sm btn-danger" onClick={() => api.deleteCategory(c._id).then(loadAll)}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Brands</h3>
            <form onSubmit={handleCreateBrand} style={{ display: "flex", gap: 8, marginBottom: 12 }}>
              <input className="input" placeholder="New Brand Name" required value={newBrand} onChange={(e) => setNewBrand(e.target.value)} />
              <button className="btn btn-primary btn-sm">Add</button>
            </form>
            {brands.map((b) => (
              <div key={b._id} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                <span>{b.name} <small style={{ color: "var(--muted)" }}>({b.slug})</small></span>
                {user.role === "admin" && (
                  <button className="btn btn-sm btn-danger" onClick={() => api.deleteBrand(b._id).then(loadAll)}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "promotions" && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Coupons</h3>
            <form onSubmit={handleCreateCoupon} style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 14 }}>
              <div className="grid-3">
                <input className="input" placeholder="CODE" required value={newCoupon.code} onChange={(e) => setNewCoupon({ ...newCoupon, code: e.target.value.toUpperCase() })} />
                <select className="select" value={newCoupon.discount_type} onChange={(e) => setNewCoupon({ ...newCoupon, discount_type: e.target.value })}>
                  <option value="percentage">Percentage</option>
                  <option value="flat">Flat ₹</option>
                </select>
                <input type="number" className="input" placeholder="Value" required value={newCoupon.discount_value} onChange={(e) => setNewCoupon({ ...newCoupon, discount_value: e.target.value })} />
              </div>
              <button className="btn btn-primary btn-sm" style={{ alignSelf: "flex-start" }}>Create Coupon</button>
            </form>
            {coupons.map((c) => (
              <div key={c._id} style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                <span><strong>{c.code}</strong> ({c.discount_value}{c.discount_type === "percentage" ? "%" : "₹"}) • used {c.used_count}/{c.usage_limit}</span>
                {user.role === "admin" && (
                  <button className="btn btn-sm btn-danger" onClick={() => api.deleteCoupon(c._id).then(loadAll)}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Return Requests</h3>
            {returns.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No return requests.</p>
            ) : (
              returns.map((r) => (
                <div key={r._id} style={{ padding: "8px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <strong>₹{r.refund_amount}</strong>
                    <span className="pill">{r.status}</span>
                  </div>
                  <div style={{ fontSize: "0.84rem", color: "var(--muted)", margin: "4px 0" }}>{r.reason}</div>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button className="btn btn-sm" onClick={() => handleReturnDecision(r._id, "approved")}>Approve</button>
                    <button className="btn btn-sm" onClick={() => handleReturnDecision(r._id, "refunded")}>Refund</button>
                    <button className="btn btn-sm btn-danger" onClick={() => handleReturnDecision(r._id, "rejected")}>Reject</button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {tab === "vault" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <form
            className="card"
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await api.createAuction({
                  product_id: newAuction.product_id,
                  starting_bid: Number(newAuction.starting_bid),
                  min_increment: Number(newAuction.min_increment),
                  reserve_price: newAuction.reserve_price ? Number(newAuction.reserve_price) : null,
                  buy_now_price: newAuction.buy_now_price ? Number(newAuction.buy_now_price) : null,
                  duration_hours: Number(newAuction.duration_hours),
                });
                showToast("Vault Auction launched & 1 unit reserved atomically!");
                await loadAll();
              } catch (err) {
                showToast(err.message);
              }
            }}
          >
            <h3 style={{ marginTop: 0 }}><Gavel size={16} /> Launch Limited-Edition Auction</h3>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <select
                className="select"
                value={newAuction.product_id}
                onChange={(e) => setNewAuction({ ...newAuction, product_id: e.target.value })}
                required
              >
                {products.filter((p) => !p.is_auction && (p.available_qty || 0) > 0).map((p) => (
                  <option key={p._id} value={p._id}>{p.name} ({p.available_qty} in stock)</option>
                ))}
              </select>
              <input type="number" className="input" placeholder="Starting Bid ₹" required value={newAuction.starting_bid} onChange={(e) => setNewAuction({ ...newAuction, starting_bid: e.target.value })} />
              <input type="number" className="input" placeholder="Min Increment ₹" required value={newAuction.min_increment} onChange={(e) => setNewAuction({ ...newAuction, min_increment: e.target.value })} />
            </div>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <input type="number" className="input" placeholder="Reserve Price ₹" value={newAuction.reserve_price} onChange={(e) => setNewAuction({ ...newAuction, reserve_price: e.target.value })} />
              <input type="number" className="input" placeholder="Buy Now Price ₹" value={newAuction.buy_now_price} onChange={(e) => setNewAuction({ ...newAuction, buy_now_price: e.target.value })} />
              <input type="number" className="input" placeholder="Duration (hours)" required value={newAuction.duration_hours} onChange={(e) => setNewAuction({ ...newAuction, duration_hours: e.target.value })} />
            </div>
            <button className="btn btn-primary btn-sm">Publish to Bidding Vault</button>
          </form>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Auction Lots</h3>
            <table className="table">
              <thead>
                <tr>
                  <th>Lot Title</th>
                  <th>Status</th>
                  <th>Current / Start Bid</th>
                  <th>Bids</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {auctions.map((a) => (
                  <tr key={a._id}>
                    <td><strong>{a.title}</strong></td>
                    <td><span className="pill">{a.status}</span></td>
                    <td>₹{Number(a.bid_count > 0 ? a.current_bid : a.starting_bid).toLocaleString()}</td>
                    <td>{a.bid_count}</td>
                    <td style={{ display: "flex", gap: 6 }}>
                      {a.status === "live" && (
                        <>
                          <button className="btn btn-sm" onClick={() => api.endAuction(a._id).then(loadAll)}>Close Lot</button>
                          <button className="btn btn-sm btn-danger" onClick={() => api.cancelAuction(a._id).then(loadAll)}>Cancel</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "payments" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
              <div>
                <h3 style={{ margin: "0 0 4px" }}>Payment Gateway Status</h3>
                <div style={{ fontSize: "0.85rem", color: "var(--muted)" }}>
                  Configured in <code>backend/.env</code> (Razorpay, Stripe Checkout, or HMAC Sandbox)
                </div>
              </div>
              {gatewayConfig && (
                <span className={`pill ${gatewayConfig.is_live_gateway ? "success" : "warning"}`}>
                  Active: {gatewayConfig.active_gateway.toUpperCase()} ({gatewayConfig.is_live_gateway ? "LIVE KEYS" : "SANDBOX"})
                </span>
              )}
            </div>
            {gatewayConfig && !gatewayConfig.is_live_gateway && (
              <p style={{ margin: "10px 0 0", fontSize: "0.84rem", color: "var(--warning)" }}>
                To process real money or Razorpay/Stripe test cards, add <code>RAZORPAY_KEY_ID</code> &amp; <code>RAZORPAY_KEY_SECRET</code> (or <code>STRIPE_SECRET_KEY</code>) to <code>backend/.env</code> and set <code>PAYMENT_GATEWAY_PROVIDER=razorpay</code> or <code>stripe</code>.
              </p>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Transactions &amp; Refunds ({payments.length})</h3>
            {payments.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No payment transactions yet.</p>
            ) : (
              <table className="table">
                <thead>
                  <tr>
                    <th>Gateway / Method</th>
                    <th>Ref</th>
                    <th>Amount</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {payments.map((p) => (
                    <tr key={p._id}>
                      <td>{(p.gateway || "sandbox").toUpperCase()} / {p.method.toUpperCase()}</td>
                      <td>{p.provider_ref || p.gateway_order_id || "-"}</td>
                      <td>₹{Number(p.amount).toLocaleString()}</td>
                      <td><span className="pill">{p.status}</span></td>
                      <td>
                        {p.status === "captured" && (
                          <button
                            className="btn btn-sm btn-danger"
                            onClick={() =>
                              api
                                .refundPayment(p._id, { reason: "Refund issued by Admin" })
                                .then(() => {
                                  showToast("Refund processed");
                                  loadAll();
                                })
                                .catch((e) => showToast(e.message))
                            }
                          >
                            Refund
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {tab === "logistics" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="card">
            <h3 style={{ marginTop: 0 }}><MapPin size={16} /> Geospatial Delivery Agent Finder (2dsphere $geoNear)</h3>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
              <input className="input" style={{ width: 140 }} type="number" step="0.0001" value={geoCoords.lat} onChange={(e) => setGeoCoords({ ...geoCoords, lat: e.target.value })} placeholder="Latitude" />
              <input className="input" style={{ width: 140 }} type="number" step="0.0001" value={geoCoords.lng} onChange={(e) => setGeoCoords({ ...geoCoords, lng: e.target.value })} placeholder="Longitude" />
              <button className="btn btn-primary btn-sm" onClick={handleFindNearby}>Find Nearby Agents</button>
              {user.role === "delivery_agent" && (
                <button
                  className="btn btn-sm"
                  onClick={() =>
                    api
                      .updateMyAgentLocation({ lat: Number(geoCoords.lat), lng: Number(geoCoords.lng) })
                      .then(() => showToast("GPS location updated"))
                  }
                >
                  Broadcast My GPS
                </button>
              )}
            </div>
            {nearbyAgents.length > 0 && (
              <div style={{ marginTop: 12, display: "flex", gap: 10, flexWrap: "wrap" }}>
                {nearbyAgents.map((a) => (
                  <div key={a._id} className="pill success">
                    {a.vehicle_type} ({a.vehicle_number || "Agent"}) — {Math.round(a.distance_meters || 0)}m away
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Active Shipments</h3>
            <table className="table">
              <thead>
                <tr>
                  <th>Tracking #</th>
                  <th>Status</th>
                  <th>Carrier</th>
                  <th>Update Status</th>
                </tr>
              </thead>
              <tbody>
                {shipments.map((s) => (
                  <tr key={s._id}>
                    <td><strong>{s.tracking_number}</strong></td>
                    <td><span className="pill">{s.status}</span></td>
                    <td>{s.carrier}</td>
                    <td style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {["packed", "in_transit", "out_for_delivery", "delivered"].map((st) => (
                        <button key={st} className="btn btn-sm" onClick={() => handleShipmentUpdate(s._id, st)}>
                          {st.replace("_", " ")}
                        </button>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
