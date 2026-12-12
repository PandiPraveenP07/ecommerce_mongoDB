import React, { useEffect, useState } from "react";
import { Heart, ShoppingBag, Star, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ProductDetailModal({ productId, onClose, onRequireAuth }) {
  const { user, setCart, setWishlist, showToast } = useAuth();
  const [product, setProduct] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [qty, setQty] = useState(1);
  const [reviewForm, setReviewForm] = useState({ rating: 5, title: "", comment: "" });
  const [loading, setLoading] = useState(true);

  const loadDetail = async () => {
    setLoading(true);
    try {
      const [prod, revs] = await Promise.all([
        api.getProduct(productId),
        api.listProductReviews(productId),
      ]);
      setProduct(prod);
      setReviews(revs);
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [productId]);

  const handleAddToCart = async () => {
    if (!user) return onRequireAuth();
    try {
      const updated = await api.addToCart(product._id, qty);
      setCart(updated);
      showToast(`Added ${qty}x ${product.name} to bag`);
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleWishlist = async () => {
    if (!user) return onRequireAuth();
    try {
      const updated = await api.addToWishlist(product._id);
      setWishlist(updated);
      showToast("Saved to wishlist");
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleReviewSubmit = async (e) => {
    e.preventDefault();
    if (!user) return onRequireAuth();
    try {
      await api.createReview({ product_id: product._id, ...reviewForm });
      setReviewForm({ rating: 5, title: "", comment: "" });
      showToast("Review published");
      await loadDetail();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleDeleteReview = async (id) => {
    try {
      await api.deleteReview(id);
      showToast("Review deleted");
      await loadDetail();
    } catch (err) {
      showToast(err.message);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <span className="pill">SKU: {product?.sku || "..."}</span>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        {loading || !product ? (
          <p>Loading product...</p>
        ) : (
          <>
            <div className="grid-2" style={{ gap: 22 }}>
              <img
                src={product.images?.[0] || "https://via.placeholder.com/500x600?text=STYLEHUB"}
                alt={product.name}
                style={{ width: "100%", borderRadius: 12, objectFit: "cover", maxHeight: 360 }}
              />
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <h2 style={{ margin: 0, fontSize: "1.8rem" }}>{product.name}</h2>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="pill">
                    <Star size={13} fill="#b07d4f" color="#b07d4f" />
                    {product.rating_avg} ({product.rating_count} reviews)
                  </span>
                  <span className={`pill ${product.available_qty > 0 ? "success" : "danger"}`}>
                    {product.available_qty > 0 ? `${product.available_qty} in stock` : "Out of stock"}
                  </span>
                </div>

                <div className="price-row">
                  <span className="price-now" style={{ fontSize: "1.4rem" }}>
                    ₹{Number(product.price).toLocaleString()}
                  </span>
                  {product.compare_at_price && (
                    <span className="price-old">
                      ₹{Number(product.compare_at_price).toLocaleString()}
                    </span>
                  )}
                </div>

                <p style={{ margin: 0, color: "var(--muted)", fontSize: "0.92rem", lineHeight: 1.55 }}>
                  {product.description}
                </p>

                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {(product.tags || []).map((t) => (
                    <span key={t} className="pill">#{t}</span>
                  ))}
                </div>

                <div style={{ display: "flex", gap: 10, marginTop: "auto", paddingTop: 10 }}>
                  <input
                    type="number"
                    min={1}
                    max={Math.max(1, product.available_qty || 1)}
                    value={qty}
                    onChange={(e) => setQty(Number(e.target.value) || 1)}
                    className="input"
                    style={{ width: 80 }}
                  />
                  <button
                    className="btn btn-primary"
                    style={{ flex: 1 }}
                    disabled={!product.available_qty}
                    onClick={handleAddToCart}
                  >
                    <ShoppingBag size={16} />
                    Add to Bag
                  </button>
                  <button className="btn" onClick={handleWishlist} title="Save to Wishlist">
                    <Heart size={16} />
                  </button>
                </div>
              </div>
            </div>

            <hr style={{ margin: "24px 0", border: "none", borderTop: "1px solid var(--border)" }} />

            <h3 style={{ margin: "0 0 12px" }}>Customer Reviews</h3>
            <form onSubmit={handleReviewSubmit} className="card" style={{ marginBottom: 16 }}>
              <div className="grid-2" style={{ marginBottom: 10 }}>
                <select
                  className="select"
                  value={reviewForm.rating}
                  onChange={(e) => setReviewForm({ ...reviewForm, rating: Number(e.target.value) })}
                >
                  {[5, 4, 3, 2, 1].map((r) => (
                    <option key={r} value={r}>{r} Stars</option>
                  ))}
                </select>
                <input
                  className="input"
                  placeholder="Review headline"
                  value={reviewForm.title}
                  onChange={(e) => setReviewForm({ ...reviewForm, title: e.target.value })}
                />
              </div>
              <textarea
                className="textarea"
                rows={2}
                placeholder="Share fit, material quality, or sizing notes..."
                value={reviewForm.comment}
                onChange={(e) => setReviewForm({ ...reviewForm, comment: e.target.value })}
              />
              <button className="btn btn-primary btn-sm" style={{ marginTop: 10 }}>
                Submit Review
              </button>
            </form>

            {reviews.length === 0 ? (
              <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>No reviews yet. Be the first!</p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {reviews.map((rev) => (
                  <div key={rev._id} className="card" style={{ padding: 14 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <strong>{rev.user_name}</strong>
                        <span className="pill">{rev.rating} ★</span>
                        {rev.is_verified_purchase && <span className="pill success">Verified Purchase</span>}
                      </div>
                      {(user?._id === rev.user_id || user?.role === "admin") && (
                        <button className="btn btn-sm btn-danger" onClick={() => handleDeleteReview(rev._id)}>
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                    {rev.title && <div style={{ fontWeight: 600, marginTop: 6 }}>{rev.title}</div>}
                    {rev.comment && <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: "0.88rem" }}>{rev.comment}</p>}
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
