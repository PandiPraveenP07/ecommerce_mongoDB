import React from "react";
import { ShoppingBag, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function WishlistView({ onRequireAuth, onSelectProduct }) {
  const { user, wishlist, setWishlist, setCart, showToast } = useAuth();

  if (!user) {
    return (
      <div className="container" style={{ padding: "40px 20px" }}>
        <div className="card" style={{ textAlign: "center", padding: 36 }}>
          <h2>Sign in to view your wishlist</h2>
          <button className="btn btn-primary" onClick={onRequireAuth}>
            Sign In
          </button>
        </div>
      </div>
    );
  }

  const moveToCart = async (productId) => {
    try {
      const updatedCart = await api.moveWishlistToCart(productId);
      setCart(updatedCart);
      const updatedWish = await api.getWishlist();
      setWishlist(updatedWish);
      showToast("Moved to shopping bag");
    } catch (err) {
      showToast(err.message);
    }
  };

  const remove = async (productId) => {
    try {
      const updated = await api.removeFromWishlist(productId);
      setWishlist(updated);
      showToast("Removed from wishlist");
    } catch (err) {
      showToast(err.message);
    }
  };

  return (
    <div className="container" style={{ padding: "24px 20px 60px" }}>
      <h1 style={{ marginTop: 0 }}>Saved Wishlist</h1>
      {!wishlist.items?.length ? (
        <div className="card" style={{ textAlign: "center", padding: 36 }}>
          <p style={{ color: "var(--muted)" }}>Your wishlist is empty. Tap the heart icon on any piece to save it.</p>
        </div>
      ) : (
        <div className="product-grid">
          {wishlist.items.map((item) => (
            <div key={item.product_id} className="product-card">
              <div className="product-img-wrap" onClick={() => onSelectProduct(item.product_id)}>
                <img src={item.image_url || "https://via.placeholder.com/400x500"} alt={item.name} />
              </div>
              <div className="product-body">
                <strong>{item.name}</strong>
                {item.price !== null && <span className="price-now">₹{Number(item.price).toLocaleString()}</span>}
                <div style={{ display: "flex", gap: 8, marginTop: "auto" }}>
                  <button className="btn btn-primary btn-sm" style={{ flex: 1 }} onClick={() => moveToCart(item.product_id)}>
                    <ShoppingBag size={14} /> Move to Bag
                  </button>
                  <button className="btn btn-sm btn-danger" onClick={() => remove(item.product_id)}>
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
