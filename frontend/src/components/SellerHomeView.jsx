import React, { useEffect, useState } from "react";
import { BarChart3, Box, Edit3, Gavel, Package, Plus, Store, Tag, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function SellerHomeView() {
  const { user, showToast } = useAuth();
  const [subTab, setSubTab] = useState("catalog"); // catalog | orders | vault | analytics | coupons
  const [seller, setSeller] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [products, setProducts] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [orders, setOrders] = useState([]);
  const [returns, setReturns] = useState([]);
  const [auctions, setAuctions] = useState([]);
  const [coupons, setCoupons] = useState([]);

  const [quickCategory, setQuickCategory] = useState("");
  const [quickBrand, setQuickBrand] = useState("");
  const [editingProduct, setEditingProduct] = useState(null);
  const [editStockQty, setEditStockQty] = useState(0);

  const [newProduct, setNewProduct] = useState({
    sku: "",
    name: "",
    category_id: "",
    brand_id: "",
    price: "",
    compare_at_price: "",
    initial_stock: 10,
    edition_type: "standard",
    edition_number: "",
    authenticity_certificate: "",
    tags: "",
    description: "",
    image: "",
  });

  const [newAuction, setNewAuction] = useState({
    product_id: "",
    starting_bid: "",
    min_increment: 500,
    reserve_price: "",
    buy_now_price: "",
    duration_hours: 48,
  });

  const [newCoupon, setNewCoupon] = useState({
    code: "",
    discount_type: "percentage",
    discount_value: 15,
    min_order_amount: 500,
  });

  const loadSellerPortal = async () => {
    try {
      const myStore = await api.mySeller().catch(() => null);
      setSeller(myStore);
      const [cats, brs, prods, inv, ords, rets, ana, aucs, coups] = await Promise.all([
        api.listCategories(),
        api.listBrands(),
        api.listProducts({ seller_id: myStore?._id, include_inactive: true, limit: 50 }),
        api.listInventory(),
        api.listOrders(),
        api.listReturns(),
        api.revenueAnalytics(30),
        api.listAuctions(),
        api.listCoupons(),
      ]);
      setCategories(cats);
      setBrands(brs);
      const sellerProds = prods.items || [];
      setProducts(sellerProds);
      setInventory(inv);
      setOrders(ords);
      setReturns(rets);
      setAnalytics(ana);
      setAuctions(myStore ? aucs.filter((a) => a.seller_id === myStore._id) : aucs);
      setCoupons(coups);

      if (cats.length && !newProduct.category_id) {
        setNewProduct((p) => ({ ...p, category_id: cats[0]._id }));
      }
      if (brs.length && !newProduct.brand_id) {
        setNewProduct((p) => ({ ...p, brand_id: brs[0]._id }));
      }
      const eligible = sellerProds.filter((p) => !p.is_auction && (p.available_qty || 0) > 0);
      if (eligible.length && !newAuction.product_id) {
        setNewAuction((a) => ({ ...a, product_id: eligible[0]._id }));
      }
    } catch (err) {
      showToast(err.message);
    }
  };

  useEffect(() => {
    loadSellerPortal();
  }, [user?._id]);

  const lowStockCount = inventory.filter((i) => i.available_qty <= i.reorder_level).length;

  const handleQuickCategory = async (e) => {
    e.preventDefault();
    if (!quickCategory.trim()) return;
    try {
      const created = await api.createCategory({ name: quickCategory.trim() });
      setQuickCategory("");
      setNewProduct((p) => ({ ...p, category_id: created._id }));
      showToast(`Category "${created.name}" created`);
      await loadSellerPortal();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleQuickBrand = async (e) => {
    e.preventDefault();
    if (!quickBrand.trim()) return;
    try {
      const created = await api.createBrand({ name: quickBrand.trim() });
      setQuickBrand("");
      setNewProduct((p) => ({ ...p, brand_id: created._id }));
      showToast(`Brand "${created.name}" created`);
      await loadSellerPortal();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleCreateProduct = async (e) => {
    e.preventDefault();
    if (!newProduct.category_id || !newProduct.brand_id) {
      showToast("Please create/select a category and brand first");
      return;
    }
    try {
      await api.createProduct({
        sku: newProduct.sku,
        name: newProduct.name,
        category_id: newProduct.category_id,
        brand_id: newProduct.brand_id,
        price: Number(newProduct.price),
        compare_at_price: newProduct.compare_at_price ? Number(newProduct.compare_at_price) : null,
        initial_stock: Number(newProduct.initial_stock),
        edition_type: newProduct.edition_type,
        edition_number: newProduct.edition_number || null,
        authenticity_certificate: newProduct.authenticity_certificate || null,
        description: newProduct.description,
        images: newProduct.image.trim() ? [newProduct.image.trim()] : [],
        tags: newProduct.tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setNewProduct((p) => ({
        ...p,
        sku: "",
        name: "",
        price: "",
        compare_at_price: "",
        edition_number: "",
        authenticity_certificate: "",
        tags: "",
        description: "",
        image: "",
      }));
      showToast("Product published to STYLEHUB catalog");
      await loadSellerPortal();
    } catch (err) {
      showToast(err.message);
    }
  };

  const openEditModal = (product) => {
    const inv = inventory.find((i) => i.product_id === product._id);
    setEditingProduct({
      _id: product._id,
      name: product.name,
      category_id: product.category_id,
      brand_id: product.brand_id,
      price: product.price,
      compare_at_price: product.compare_at_price || "",
      edition_type: product.edition_type || "standard",
      edition_number: product.edition_number || "",
      authenticity_certificate: product.authenticity_certificate || "",
      description: product.description || "",
      image: (product.images && product.images[0]) || "",
      is_active: product.is_active !== false,
    });
    setEditStockQty(inv?.available_qty ?? product.available_qty ?? 0);
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    try {
      await api.updateProduct(editingProduct._id, {
        name: editingProduct.name,
        category_id: editingProduct.category_id,
        brand_id: editingProduct.brand_id,
        price: Number(editingProduct.price),
        compare_at_price: editingProduct.compare_at_price ? Number(editingProduct.compare_at_price) : null,
        edition_type: editingProduct.edition_type,
        edition_number: editingProduct.edition_number || null,
        authenticity_certificate: editingProduct.authenticity_certificate || null,
        description: editingProduct.description,
        images: editingProduct.image.trim() ? [editingProduct.image.trim()] : [],
        is_active: editingProduct.is_active,
      });
      await api.updateInventory(editingProduct._id, {
        available_qty: Number(editStockQty),
      });
      setEditingProduct(null);
      showToast("Product & inventory updated in MongoDB");
      await loadSellerPortal();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleOrderAdvance = async (orderId, status) => {
    try {
      await api.updateOrderStatus(orderId, { status, note: `Updated by ${seller?.store_name || "Seller"}` });
      showToast(`Order marked ${status}`);
      await loadSellerPortal();
    } catch (err) {
      showToast(err.message);
    }
  };

  const maxCatRev = Math.max(...(analytics?.revenue_by_category || []).map((c) => c.revenue), 1);

  return (
    <div className="container" style={{ paddingBottom: 60 }}>
      <section className="hero" style={{ background: "linear-gradient(125deg, #1b2420 0%, #2d4237 60%, #7d5b36 100%)" }}>
        <div>
          <span className="pill" style={{ background: "rgba(255,255,255,0.16)", color: "#fff", borderColor: "rgba(255,255,255,0.28)" }}>
            <Store size={13} /> SELLER PORTAL • {seller?.is_verified ? "Verified Partner" : "Storefront"}
          </span>
          <h1>{seller?.store_name || `${user?.full_name}'s Store`}</h1>
          <p>
            Only products you publish or update here appear in STYLEHUB. Manage your catalog,
            inventory stock, Vault auctions, and incoming customer orders directly.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <span className="pill" style={{ background: "#fff", color: "#161514" }}>
            Commission: {seller?.commission_rate ?? 10}%
          </span>
          <span className="pill" style={{ background: "#fff", color: "#161514" }}>
            Store Rating: {seller?.rating_avg ?? 5.0} ★
          </span>
        </div>
      </section>

      <div className="grid-4" style={{ marginBottom: 20 }}>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>30-Day Store Revenue</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700 }}>
            ₹{Number(analytics?.summary?.total_revenue || 0).toLocaleString()}
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Store Orders</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700 }}>{orders.length}</div>
        </div>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>My Published Products</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700 }}>{products.length}</div>
        </div>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Low Stock Alerts</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700, color: lowStockCount > 0 ? "var(--warning)" : "var(--success)" }}>
            {lowStockCount}
          </div>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab-btn ${subTab === "catalog" ? "active" : ""}`} onClick={() => setSubTab("catalog")}>
          <Box size={14} /> Add &amp; Update Products ({products.length})
        </button>
        <button className={`tab-btn ${subTab === "vault" ? "active" : ""}`} onClick={() => setSubTab("vault")}>
          <Gavel size={14} /> Vault Auctions ({auctions.length})
        </button>
        <button className={`tab-btn ${subTab === "orders" ? "active" : ""}`} onClick={() => setSubTab("orders")}>
          <Package size={14} /> Incoming Orders &amp; Returns ({orders.length})
        </button>
        <button className={`tab-btn ${subTab === "analytics" ? "active" : ""}`} onClick={() => setSubTab("analytics")}>
          <BarChart3 size={14} /> Store Analytics
        </button>
        <button className={`tab-btn ${subTab === "coupons" ? "active" : ""}`} onClick={() => setSubTab("coupons")}>
          <Tag size={14} /> Store Coupons
        </button>
      </div>

      {subTab === "catalog" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="grid-2">
            <form onSubmit={handleQuickCategory} className="card" style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <input className="input" placeholder="Create Category (e.g. Outerwear)" value={quickCategory} onChange={(e) => setQuickCategory(e.target.value)} />
              <button className="btn btn-sm">+ Category</button>
            </form>
            <form onSubmit={handleQuickBrand} className="card" style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <input className="input" placeholder="Create Brand (e.g. Studio Noir)" value={quickBrand} onChange={(e) => setQuickBrand(e.target.value)} />
              <button className="btn btn-sm">+ Brand</button>
            </form>
          </div>

          <form onSubmit={handleCreateProduct} className="card">
            <h3 style={{ marginTop: 0 }}><Plus size={16} /> Input New Product</h3>
            <div className="grid-4" style={{ marginBottom: 10 }}>
              <input className="input" placeholder="SKU (e.g. SH-001)" required value={newProduct.sku} onChange={(e) => setNewProduct({ ...newProduct, sku: e.target.value })} />
              <input className="input" placeholder="Product Name" required value={newProduct.name} onChange={(e) => setNewProduct({ ...newProduct, name: e.target.value })} />
              <select className="select" value={newProduct.category_id} onChange={(e) => setNewProduct({ ...newProduct, category_id: e.target.value })} required>
                {categories.length === 0 && <option value="">Create a category above first</option>}
                {categories.map((c) => <option key={c._id} value={c._id}>{c.name}</option>)}
              </select>
              <select className="select" value={newProduct.brand_id} onChange={(e) => setNewProduct({ ...newProduct, brand_id: e.target.value })} required>
                {brands.length === 0 && <option value="">Create a brand above first</option>}
                {brands.map((b) => <option key={b._id} value={b._id}>{b.name}</option>)}
              </select>
            </div>
            <div className="grid-4" style={{ marginBottom: 10 }}>
              <input type="number" className="input" placeholder="Price ₹" required min={0} value={newProduct.price} onChange={(e) => setNewProduct({ ...newProduct, price: e.target.value })} />
              <input type="number" className="input" placeholder="Compare At Price ₹ (optional)" min={0} value={newProduct.compare_at_price} onChange={(e) => setNewProduct({ ...newProduct, compare_at_price: e.target.value })} />
              <input type="number" className="input" placeholder="Stock Quantity" required min={0} value={newProduct.initial_stock} onChange={(e) => setNewProduct({ ...newProduct, initial_stock: e.target.value })} />
              <select className="select" value={newProduct.edition_type} onChange={(e) => setNewProduct({ ...newProduct, edition_type: e.target.value })}>
                <option value="standard">Standard Collection</option>
                <option value="limited_edition">Limited Edition</option>
                <option value="vault_archive">Vault Collector Piece</option>
              </select>
            </div>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <input className="input" placeholder="Edition Label (e.g. Edition 1 of 10)" value={newProduct.edition_number} onChange={(e) => setNewProduct({ ...newProduct, edition_number: e.target.value })} />
              <input className="input" placeholder="Image URL" value={newProduct.image} onChange={(e) => setNewProduct({ ...newProduct, image: e.target.value })} />
              <input className="input" placeholder="Tags (comma-separated)" value={newProduct.tags} onChange={(e) => setNewProduct({ ...newProduct, tags: e.target.value })} />
            </div>
            <textarea
              className="textarea"
              rows={2}
              placeholder="Product description, fabric details, sizing..."
              value={newProduct.description}
              onChange={(e) => setNewProduct({ ...newProduct, description: e.target.value })}
              style={{ marginBottom: 10 }}
            />
            <button className="btn btn-primary btn-sm">Publish Product</button>
          </form>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>My Store Products ({products.length})</h3>
            {products.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No products added yet. Use the form above to add your first product.</p>
            ) : (
              <table className="table">
                <thead>
                  <tr>
                    <th>SKU</th>
                    <th>Product</th>
                    <th>Tier</th>
                    <th>Price</th>
                    <th>Stock</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {products.map((p) => {
                    const inv = inventory.find((i) => i.product_id === p._id);
                    return (
                      <tr key={p._id}>
                        <td>{p.sku}</td>
                        <td><strong>{p.name}</strong></td>
                        <td><span className="pill">{p.edition_type || "standard"}</span></td>
                        <td>₹{Number(p.price).toLocaleString()}</td>
                        <td><strong>{inv?.available_qty ?? p.available_qty ?? 0}</strong> ({inv?.reserved_qty ?? 0} reserved)</td>
                        <td>
                          <span className={`pill ${p.is_active ? "success" : "warning"}`}>
                            {p.is_active ? "Visible" : "Hidden"}
                          </span>
                        </td>
                        <td style={{ display: "flex", gap: 6 }}>
                          <button className="btn btn-sm" onClick={() => openEditModal(p)}>
                            <Edit3 size={13} /> Edit
                          </button>
                          <button className="btn btn-sm" onClick={() => api.updateInventory(p._id, { restock_delta: 10 }).then(loadSellerPortal)}>
                            +10 Stock
                          </button>
                          <button className="btn btn-sm btn-danger" onClick={() => api.deleteProduct(p._id).then(loadSellerPortal)}>
                            <Trash2 size={14} />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {subTab === "vault" && (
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
                showToast("Auction listed in The Vault!");
                await loadSellerPortal();
              } catch (err) {
                showToast(err.message);
              }
            }}
          >
            <h3 style={{ marginTop: 0 }}><Gavel size={16} /> Auction a High-Value / Limited Piece</h3>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <select className="select" value={newAuction.product_id} onChange={(e) => setNewAuction({ ...newAuction, product_id: e.target.value })} required>
                {products.filter((p) => !p.is_auction && (p.available_qty || 0) > 0).length === 0 && (
                  <option value="">Add a product with stock &gt; 0 first</option>
                )}
                {products.filter((p) => !p.is_auction && (p.available_qty || 0) > 0).map((p) => (
                  <option key={p._id} value={p._id}>{p.name} ({p.available_qty} left)</option>
                ))}
              </select>
              <input type="number" className="input" placeholder="Starting Bid ₹" required value={newAuction.starting_bid} onChange={(e) => setNewAuction({ ...newAuction, starting_bid: e.target.value })} />
              <input type="number" className="input" placeholder="Min Increment ₹" required value={newAuction.min_increment} onChange={(e) => setNewAuction({ ...newAuction, min_increment: e.target.value })} />
            </div>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <input type="number" className="input" placeholder="Reserve Price ₹ (optional)" value={newAuction.reserve_price} onChange={(e) => setNewAuction({ ...newAuction, reserve_price: e.target.value })} />
              <input type="number" className="input" placeholder="Buy Now Price ₹ (optional)" value={newAuction.buy_now_price} onChange={(e) => setNewAuction({ ...newAuction, buy_now_price: e.target.value })} />
              <input type="number" className="input" placeholder="Duration (Hours)" required value={newAuction.duration_hours} onChange={(e) => setNewAuction({ ...newAuction, duration_hours: e.target.value })} />
            </div>
            <button className="btn btn-primary btn-sm">Launch Vault Lot</button>
          </form>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>My Vault Auctions</h3>
            {auctions.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No auctions created yet.</p>
            ) : (
              <table className="table">
                <thead>
                  <tr>
                    <th>Lot</th>
                    <th>Status</th>
                    <th>Current / Opening Bid</th>
                    <th>Bids</th>
                    <th>Controls</th>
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
                            <button className="btn btn-sm" onClick={() => api.endAuction(a._id).then(loadSellerPortal)}>Close Lot</button>
                            <button className="btn btn-sm btn-danger" onClick={() => api.cancelAuction(a._id).then(loadSellerPortal)}>Cancel</button>
                          </>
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

      {subTab === "orders" && (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Orders to Fulfill</h3>
            {orders.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No customer orders yet.</p>
            ) : (
              orders.map((o) => (
                <div key={o._id} style={{ padding: "10px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>{o.order_number}</strong>
                    <span className="pill">{o.status}</span>
                  </div>
                  <div style={{ fontSize: "0.83rem", color: "var(--muted)", margin: "4px 0" }}>
                    {o.items.map((i) => `${i.qty}x ${i.name}`).join(", ")} • ₹{Number(o.total_amount).toLocaleString()}
                  </div>
                  <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                    {o.status === "confirmed" && (
                      <button className="btn btn-sm btn-primary" onClick={() => handleOrderAdvance(o._id, "processing")}>
                        Mark Processing
                      </button>
                    )}
                    {["confirmed", "processing"].includes(o.status) && (
                      <button className="btn btn-sm" onClick={() => handleOrderAdvance(o._id, "shipped")}>
                        Dispatch / Ship
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Return Requests</h3>
            {returns.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No return requests.</p>
            ) : (
              returns.map((r) => (
                <div key={r._id} style={{ padding: "10px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <strong>Refund ₹{Number(r.refund_amount).toLocaleString()}</strong>
                    <span className="pill">{r.status}</span>
                  </div>
                  <p style={{ margin: "4px 0 8px", fontSize: "0.84rem", color: "var(--muted)" }}>{r.reason}</p>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button className="btn btn-sm" onClick={() => api.updateReturnStatus(r._id, { status: "approved" }).then(loadSellerPortal)}>
                      Approve
                    </button>
                    <button className="btn btn-sm btn-danger" onClick={() => api.updateReturnStatus(r._id, { status: "rejected" }).then(loadSellerPortal)}>
                      Reject
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {subTab === "analytics" && analytics && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Revenue by Category</h3>
            {analytics.revenue_by_category.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>Revenue analytics will populate as orders are placed.</p>
            ) : (
              analytics.revenue_by_category.map((row) => (
                <div key={row.category} className="bar-row">
                  <span style={{ minWidth: 130 }}>{row.category}</span>
                  <div className="bar-track">
                    <div className="bar-fill" style={{ width: `${(row.revenue / maxCatRev) * 100}%` }} />
                  </div>
                  <strong>₹{Number(row.revenue).toLocaleString()}</strong>
                </div>
              ))
            )}
          </div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Top Performing Products</h3>
            {analytics.top_products.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No sales data yet.</p>
            ) : (
              <table className="table">
                <thead>
                  <tr><th>Item</th><th>Units</th><th>Revenue</th></tr>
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
            )}
          </div>
        </div>
      )}

      {subTab === "coupons" && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Create &amp; View Store Coupons</h3>
          <form
            style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 14 }}
            onSubmit={async (e) => {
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
                await loadSellerPortal();
              } catch (err) {
                showToast(err.message);
              }
            }}
          >
            <input className="input" style={{ width: 150 }} placeholder="CODE" required value={newCoupon.code} onChange={(e) => setNewCoupon({ ...newCoupon, code: e.target.value.toUpperCase() })} />
            <select className="select" style={{ width: 140 }} value={newCoupon.discount_type} onChange={(e) => setNewCoupon({ ...newCoupon, discount_type: e.target.value })}>
              <option value="percentage">Percentage %</option>
              <option value="flat">Flat ₹</option>
            </select>
            <input type="number" className="input" style={{ width: 120 }} placeholder="Value" required value={newCoupon.discount_value} onChange={(e) => setNewCoupon({ ...newCoupon, discount_value: e.target.value })} />
            <input type="number" className="input" style={{ width: 140 }} placeholder="Min Order ₹" required value={newCoupon.min_order_amount} onChange={(e) => setNewCoupon({ ...newCoupon, min_order_amount: e.target.value })} />
            <button className="btn btn-primary btn-sm">Add Coupon</button>
          </form>
          {coupons.length === 0 ? (
            <p style={{ color: "var(--muted)" }}>No coupons created yet.</p>
          ) : (
            <table className="table">
              <thead>
                <tr><th>Code</th><th>Discount</th><th>Min Order</th><th>Used</th></tr>
              </thead>
              <tbody>
                {coupons.map((c) => (
                  <tr key={c._id}>
                    <td><strong>{c.code}</strong></td>
                    <td>{c.discount_value}{c.discount_type === "percentage" ? "%" : "₹"}</td>
                    <td>₹{c.min_order_amount}</td>
                    <td>{c.used_count} / {c.usage_limit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {editingProduct && (
        <div className="modal-backdrop" onClick={() => setEditingProduct(null)}>
          <div className="modal" style={{ maxWidth: 600 }} onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h2 style={{ margin: 0 }}>Update Product</h2>
              <button className="btn btn-sm" onClick={() => setEditingProduct(null)}><X size={16} /></button>
            </div>
            <form onSubmit={handleSaveEdit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <input className="input" placeholder="Product Name" required value={editingProduct.name} onChange={(e) => setEditingProduct({ ...editingProduct, name: e.target.value })} />
              <div className="grid-2">
                <select className="select" value={editingProduct.category_id} onChange={(e) => setEditingProduct({ ...editingProduct, category_id: e.target.value })}>
                  {categories.map((c) => <option key={c._id} value={c._id}>{c.name}</option>)}
                </select>
                <select className="select" value={editingProduct.brand_id} onChange={(e) => setEditingProduct({ ...editingProduct, brand_id: e.target.value })}>
                  {brands.map((b) => <option key={b._id} value={b._id}>{b.name}</option>)}
                </select>
              </div>
              <div className="grid-3">
                <input type="number" className="input" placeholder="Price ₹" required value={editingProduct.price} onChange={(e) => setEditingProduct({ ...editingProduct, price: e.target.value })} />
                <input type="number" className="input" placeholder="Compare At ₹" value={editingProduct.compare_at_price} onChange={(e) => setEditingProduct({ ...editingProduct, compare_at_price: e.target.value })} />
                <input type="number" className="input" placeholder="Available Stock" min={0} required value={editStockQty} onChange={(e) => setEditStockQty(e.target.value)} />
              </div>
              <div className="grid-2">
                <select className="select" value={editingProduct.edition_type} onChange={(e) => setEditingProduct({ ...editingProduct, edition_type: e.target.value })}>
                  <option value="standard">Standard Collection</option>
                  <option value="limited_edition">Limited Edition</option>
                  <option value="vault_archive">Vault Collector Piece</option>
                </select>
                <input className="input" placeholder="Edition Label" value={editingProduct.edition_number} onChange={(e) => setEditingProduct({ ...editingProduct, edition_number: e.target.value })} />
              </div>
              <input className="input" placeholder="Image URL" value={editingProduct.image} onChange={(e) => setEditingProduct({ ...editingProduct, image: e.target.value })} />
              <textarea className="textarea" rows={3} placeholder="Description" value={editingProduct.description} onChange={(e) => setEditingProduct({ ...editingProduct, description: e.target.value })} />
              <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.88rem" }}>
                <input type="checkbox" checked={editingProduct.is_active} onChange={(e) => setEditingProduct({ ...editingProduct, is_active: e.target.checked })} />
                Visible to Customers on Storefront
              </label>
              <button className="btn btn-primary">Save Product Updates</button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
