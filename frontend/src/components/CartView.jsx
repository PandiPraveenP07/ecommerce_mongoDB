import React, { useEffect, useState } from "react";
import { Minus, Plus, Tag, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import CheckoutModal from "./CheckoutModal";

export default function CartView({ onRequireAuth, onCheckoutSuccess }) {
  const { user, cart, setCart, showToast } = useAuth();
  const [couponInput, setCouponInput] = useState("");
  const [coupons, setCoupons] = useState([]);
  const [showCheckout, setShowCheckout] = useState(false);

  useEffect(() => {
    api.listCoupons().then(setCoupons).catch(() => {});
  }, []);

  if (!user) {
    return (
      <div className="container" style={{ padding: "40px 20px" }}>
        <div className="card" style={{ textAlign: "center", padding: 36 }}>
          <h2>Sign in to view your shopping bag</h2>
          <button className="btn btn-primary" onClick={onRequireAuth}>
            Sign In
          </button>
        </div>
      </div>
    );
  }

  const updateQty = async (productId, qty) => {
    try {
      const updated = await api.updateCartQty(productId, qty);
      setCart(updated);
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleApplyCoupon = async (code) => {
    try {
      const updated = await api.applyCoupon(code || couponInput);
      setCart(updated);
      showToast(`Applied coupon ${code || couponInput}`);
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleClear = async () => {
    try {
      const updated = await api.clearCart();
      setCart(updated);
      showToast("Cart cleared");
    } catch (err) {
      showToast(err.message);
    }
  };

  return (
    <div className="container" style={{ padding: "24px 20px 60px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <h1 style={{ margin: 0 }}>Shopping Bag</h1>
        {cart.items?.length > 0 && (
          <button className="btn btn-sm btn-danger" onClick={handleClear}>
            Clear Bag
          </button>
        )}
      </div>

      {!cart.items?.length ? (
        <div className="card" style={{ textAlign: "center", padding: 40 }}>
          <h3 style={{ marginTop: 0 }}>Your bag is empty</h3>
          <p style={{ color: "var(--muted)" }}>Explore curated outerwear, dresses, footwear, and accessories.</p>
        </div>
      ) : (
        <div className="grid-2" style={{ gridTemplateColumns: "2fr 1fr", alignItems: "start" }}>
          <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {cart.items.map((item) => (
              <div
                key={item.product_id}
                style={{
                  display: "flex",
                  gap: 14,
                  alignItems: "center",
                  paddingBottom: 14,
                  borderBottom: "1px solid var(--surface-alt)",
                }}
              >
                <img
                  src={item.image_url || "https://via.placeholder.com/80"}
                  alt={item.name}
                  style={{ width: 72, height: 88, objectFit: "cover", borderRadius: 8 }}
                />
                <div style={{ flex: 1 }}>
                  <strong>{item.name}</strong>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>{item.sku}</div>
                  <div style={{ marginTop: 4, fontWeight: 600 }}>₹{Number(item.unit_price).toLocaleString()}</div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <button className="btn btn-sm" onClick={() => updateQty(item.product_id, item.qty - 1)}>
                    <Minus size={14} />
                  </button>
                  <span style={{ minWidth: 24, textAlign: "center", fontWeight: 700 }}>{item.qty}</span>
                  <button className="btn btn-sm" onClick={() => updateQty(item.product_id, item.qty + 1)}>
                    <Plus size={14} />
                  </button>
                </div>
                <div style={{ minWidth: 85, textAlign: "right", fontWeight: 700 }}>
                  ₹{Number(item.subtotal).toLocaleString()}
                </div>
                <button className="btn btn-sm btn-danger" onClick={() => updateQty(item.product_id, 0)}>
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>

          <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <h3 style={{ margin: 0 }}>Order Summary</h3>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Subtotal</span>
              <strong>₹{Number(cart.subtotal).toLocaleString()}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", color: "var(--success)" }}>
              <span>Coupon Discount {cart.coupon_code ? `(${cart.coupon_code})` : ""}</span>
              <strong>-₹{Number(cart.discount_amount || 0).toLocaleString()}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderTop: "1px solid var(--border)", paddingTop: 10 }}>
              <strong>Estimated Total</strong>
              <strong style={{ fontSize: "1.15rem" }}>₹{Number(cart.estimated_total).toLocaleString()}</strong>
            </div>

            <div style={{ display: "flex", gap: 8, marginTop: 6 }}>
              <input
                className="input"
                placeholder="Coupon code (e.g. STYLE20)"
                value={couponInput}
                onChange={(e) => setCouponInput(e.target.value)}
              />
              <button className="btn" onClick={() => handleApplyCoupon()}>
                Apply
              </button>
            </div>

            {coupons.length > 0 && (
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {coupons.slice(0, 3).map((c) => (
                  <button
                    key={c._id}
                    className="pill"
                    style={{ cursor: "pointer" }}
                    onClick={() => handleApplyCoupon(c.code)}
                  >
                    <Tag size={12} /> {c.code}
                  </button>
                ))}
              </div>
            )}

            <button className="btn btn-primary" style={{ marginTop: 8 }} onClick={() => setShowCheckout(true)}>
              Proceed to Atomic Checkout
            </button>
          </div>
        </div>
      )}

      {showCheckout && (
        <CheckoutModal
          onClose={() => setShowCheckout(false)}
          onSuccess={(order) => {
            setShowCheckout(false);
            onCheckoutSuccess(order);
          }}
        />
      )}
    </div>
  );
}
