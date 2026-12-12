import React, { useCallback, useEffect, useState } from "react";
import { Gavel, Heart, ShoppingBag, Sparkles, Star } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function CatalogView({ searchQuery, onSelectProduct, onRequireAuth, onOpenVault }) {
  const { user, setCart, setWishlist, showToast } = useAuth();
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [products, setProducts] = useState([]);
  const [nextCursor, setNextCursor] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [totalEstimate, setTotalEstimate] = useState(0);
  const [recommended, setRecommended] = useState([]);
  const [recentlyViewed, setRecentlyViewed] = useState([]);
  const [loading, setLoading] = useState(true);

  const [filters, setFilters] = useState({
    category_id: "",
    brand_id: "",
    min_price: "",
    max_price: "",
    min_rating: "",
    edition_type: "",
    sort_by: "newest",
  });

  useEffect(() => {
    Promise.all([api.listCategories(), api.listBrands()])
      .then(([cats, brs]) => {
        setCategories(cats);
        setBrands(brs);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!user) {
      setRecommended([]);
      setRecentlyViewed([]);
      return;
    }
    Promise.all([api.recommendations(), api.recentlyViewed()])
      .then(([recs, recents]) => {
        setRecommended(recs);
        setRecentlyViewed(recents);
      })
      .catch(() => {});
  }, [user]);

  const fetchProducts = useCallback(
    async (cursor = null, append = false) => {
      setLoading(true);
      try {
        const res = await api.listProducts({
          q: searchQuery || undefined,
          ...filters,
          cursor: cursor || undefined,
          limit: 8,
        });
        setProducts((prev) => (append ? [...prev, ...res.items] : res.items));
        setNextCursor(res.next_cursor);
        setHasMore(res.has_more);
        setTotalEstimate(res.total_estimate || res.items.length);
      } catch (err) {
        showToast(err.message);
      } finally {
        setLoading(false);
      }
    },
    [filters, searchQuery, showToast]
  );

  useEffect(() => {
    fetchProducts(null, false);
  }, [fetchProducts]);

  const quickAdd = async (e, product) => {
    e.stopPropagation();
    if (!user) return onRequireAuth();
    try {
      const updated = await api.addToCart(product._id, 1);
      setCart(updated);
      showToast(`Added ${product.name} to bag`);
    } catch (err) {
      showToast(err.message);
    }
  };

  const quickWishlist = async (e, product) => {
    e.stopPropagation();
    if (!user) return onRequireAuth();
    try {
      const updated = await api.addToWishlist(product._id);
      setWishlist(updated);
      showToast("Saved to wishlist");
    } catch (err) {
      showToast(err.message);
    }
  };

  return (
    <div className="container">
      <section className="hero">
        <div>
          <span className="pill" style={{ background: "rgba(255,255,255,0.14)", color: "#fff", borderColor: "rgba(255,255,255,0.25)" }}>
            STYLEHUB • MongoDB Atlas + PyMongo Async
          </span>
          <h1>Curated Modern Wardrobe</h1>
          <p>
            Powered by compound MongoDB indexes, full-text search, atomic inventory reservation,
            cursor-based pagination, and multi-document transactional checkout.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <button className="btn btn-accent" onClick={onOpenVault}>
            <Gavel size={16} /> Enter The Bidding Vault
          </button>
        </div>
      </section>

      <div className="mood-strip">
        {[
          { label: "All Pieces", edition: "" },
          { label: "Limited Editions", edition: "limited_edition" },
          { label: "Vault Auction Lots", edition: "vault_archive" },
          { label: "Signature Collection", edition: "standard" },
        ].map((m) => (
          <button
            key={m.label}
            className={`mood-pill ${filters.edition_type === m.edition ? "active" : ""}`}
            onClick={() => setFilters((f) => ({ ...f, edition_type: m.edition }))}
          >
            {m.label}
          </button>
        ))}
      </div>

      {recommended.length > 0 && (
        <section style={{ marginBottom: 26 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
            <Sparkles size={18} color="#b07d4f" />
            <h2 style={{ margin: 0 }}>Recommended For You</h2>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(190px, 1fr))", gap: 14 }}>
            {recommended.slice(0, 4).map((p) => (
              <div
                key={p._id}
                className="card"
                style={{ padding: 10, cursor: "pointer" }}
                onClick={() => onSelectProduct(p._id)}
              >
                <img
                  src={p.images?.[0]}
                  alt={p.name}
                  style={{ width: "100%", height: 140, objectFit: "cover", borderRadius: 8 }}
                />
                <div style={{ fontWeight: 600, fontSize: "0.86rem", marginTop: 8 }}>{p.name}</div>
                <div style={{ color: "var(--accent-dark)", fontWeight: 700, fontSize: "0.88rem" }}>
                  ₹{Number(p.price).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="catalog-layout">
        <aside className="card filter-panel">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <strong style={{ fontSize: "0.95rem" }}>Compound Filters</strong>
            <button
              className="btn btn-sm"
              onClick={() =>
                setFilters({
                  category_id: "",
                  brand_id: "",
                  min_price: "",
                  max_price: "",
                  min_rating: "",
                  edition_type: "",
                  sort_by: "newest",
                })
              }
            >
              Reset
            </button>
          </div>

          <div>
            <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Category</label>
            <select
              className="select"
              value={filters.category_id}
              onChange={(e) => setFilters({ ...filters, category_id: e.target.value })}
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c._id} value={c._id}>{c.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Brand</label>
            <select
              className="select"
              value={filters.brand_id}
              onChange={(e) => setFilters({ ...filters, brand_id: e.target.value })}
            >
              <option value="">All Brands</option>
              {brands.map((b) => (
                <option key={b._id} value={b._id}>{b.name}</option>
              ))}
            </select>
          </div>

          <div className="grid-2">
            <div>
              <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Min ₹</label>
              <input
                type="number"
                className="input"
                placeholder="0"
                value={filters.min_price}
                onChange={(e) => setFilters({ ...filters, min_price: e.target.value })}
              />
            </div>
            <div>
              <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Max ₹</label>
              <input
                type="number"
                className="input"
                placeholder="9999"
                value={filters.max_price}
                onChange={(e) => setFilters({ ...filters, max_price: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Minimum Rating</label>
            <select
              className="select"
              value={filters.min_rating}
              onChange={(e) => setFilters({ ...filters, min_rating: e.target.value })}
            >
              <option value="">Any Rating</option>
              <option value="4.5">4.5★ &amp; above</option>
              <option value="4.0">4.0★ &amp; above</option>
              <option value="3.0">3.0★ &amp; above</option>
            </select>
          </div>

          <div>
            <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Sort By (Indexed)</label>
            <select
              className="select"
              value={filters.sort_by}
              onChange={(e) => setFilters({ ...filters, sort_by: e.target.value })}
            >
              <option value="newest">Newest Arrivals</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="rating">Top Rated</option>
            </select>
          </div>

          {recentlyViewed.length > 0 && (
            <div style={{ marginTop: 10, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
              <strong style={{ fontSize: "0.84rem" }}>Recently Viewed</strong>
              <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 8 }}>
                {recentlyViewed.slice(0, 4).map((rv) => (
                  <div
                    key={rv._id}
                    onClick={() => onSelectProduct(rv._id)}
                    style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer", fontSize: "0.82rem" }}
                  >
                    <img
                      src={rv.images?.[0]}
                      alt={rv.name}
                      style={{ width: 34, height: 34, borderRadius: 6, objectFit: "cover" }}
                    />
                    <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {rv.name}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </aside>

        <main>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
            <span style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
              Showing {products.length} of {totalEstimate} pieces
              {searchQuery ? ` for "${searchQuery}"` : ""}
            </span>
          </div>

          {products.length === 0 && !loading ? (
            <div className="card" style={{ textAlign: "center", padding: 48 }}>
              <h3 style={{ marginTop: 0 }}>No products listed yet</h3>
              <p style={{ color: "var(--muted)", maxWidth: 460, margin: "8px auto 0" }}>
                STYLEHUB only displays products entered by verified Sellers. Sign in as a{" "}
                <strong>Seller</strong> to add and manage products, or adjust your active filters.
              </p>
            </div>
          ) : (
            <div className="product-grid">
              {products.map((product) => (
                <article
                  key={product._id}
                  className="product-card"
                  onClick={() => (product.is_auction ? onOpenVault() : onSelectProduct(product._id))}
                >
                  <div className="product-img-wrap">
                    <img
                      src={product.images?.[0] || "https://via.placeholder.com/400x500?text=STYLEHUB"}
                      alt={product.name}
                    />
                    <span className="stock-chip">
                      {product.is_auction
                        ? "Live Auction"
                        : product.available_qty > 0
                        ? `${product.available_qty} left`
                        : "Sold out"}
                    </span>
                    {product.edition_type && product.edition_type !== "standard" && (
                      <span className="vault-badge">
                        {product.edition_type === "vault_archive" ? "VAULT" : "LIMITED"}
                      </span>
                    )}
                  </div>
                  <div className="product-body">
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{product.sku}</span>
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 3, fontSize: "0.78rem", fontWeight: 600 }}>
                        <Star size={12} fill="#b07d4f" color="#b07d4f" />
                        {product.rating_avg}
                      </span>
                    </div>
                    <strong style={{ fontSize: "0.95rem", lineHeight: 1.3 }}>{product.name}</strong>
                    <div className="price-row">
                      <span className="price-now">
                        {product.is_auction ? "Est. " : ""}₹{Number(product.price).toLocaleString()}
                      </span>
                      {product.compare_at_price && (
                        <span className="price-old">₹{Number(product.compare_at_price).toLocaleString()}</span>
                      )}
                    </div>
                    <div style={{ display: "flex", gap: 8, marginTop: "auto", paddingTop: 6 }}>
                      {product.is_auction ? (
                        <button
                          className="btn btn-accent btn-sm"
                          style={{ flex: 1 }}
                          onClick={(e) => {
                            e.stopPropagation();
                            onOpenVault();
                          }}
                        >
                          <Gavel size={14} /> Bid in Vault
                        </button>
                      ) : (
                        <button
                          className="btn btn-primary btn-sm"
                          style={{ flex: 1 }}
                          disabled={!product.available_qty}
                          onClick={(e) => quickAdd(e, product)}
                        >
                          <ShoppingBag size={14} />
                          Add
                        </button>
                      )}
                      <button className="btn btn-sm" onClick={(e) => quickWishlist(e, product)}>
                        <Heart size={14} />
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}

          {hasMore && (
            <div style={{ textAlign: "center", marginTop: 26 }}>
              <button
                className="btn btn-primary"
                disabled={loading}
                onClick={() => fetchProducts(nextCursor, true)}
              >
                {loading ? "Loading..." : "Load More (Cursor Pagination)"}
              </button>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
