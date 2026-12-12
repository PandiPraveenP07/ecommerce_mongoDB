import React, { useEffect, useState } from "react";
import {
  Bell,
  Gavel,
  Heart,
  LayoutDashboard,
  LogIn,
  LogOut,
  Package,
  Search,
  ShoppingBag,
  Store,
  Truck,
  User,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Navbar({
  activeTab,
  setActiveTab,
  onOpenAuth,
  onSelectSearchProduct,
  onSubmitSearch,
}) {
  const { user, cart, wishlist, notifications, setNotifications, logout } = useAuth();
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const [showNotifs, setShowNotifs] = useState(false);

  const role = user?.role || "guest";
  const isShopperView = role === "guest" || role === "customer" || role === "admin";
  const unreadCount = notifications.filter((n) => !n.is_read).length;
  const cartCount = (cart.items || []).reduce((acc, it) => acc + it.qty, 0);

  useEffect(() => {
    if (!isShopperView) return;
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(() => {
      api
        .autocompleteProducts(trimmed)
        .then(setSuggestions)
        .catch(() => setSuggestions([]));
    }, 180);
    return () => clearTimeout(timer);
  }, [query, isShopperView]);

  const handleMarkAllRead = async () => {
    try {
      await api.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // ignore
    }
  };

  const homeTabForRole =
    role === "seller"
      ? "seller_home"
      : role === "delivery_agent"
      ? "delivery_home"
      : role === "admin"
      ? "studio"
      : "shop";

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <div className="brand-logo" onClick={() => setActiveTab(homeTabForRole)}>
          <span className="brand-title">STYLEHUB</span>
          <span className="brand-pill">
            {role === "guest" ? "MongoDB" : role.replace("_", " ")}
          </span>
        </div>

        {isShopperView ? (
          <form
            className="search-wrap"
            onSubmit={(e) => {
              e.preventDefault();
              setSuggestions([]);
              onSubmitSearch(query);
              setActiveTab("shop");
            }}
          >
            <Search size={16} className="search-icon" />
            <input
              className="search-input"
              placeholder="Search coats, sneakers, denim, silk..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            {suggestions.length > 0 && (
              <div className="autocomplete-dropdown">
                {suggestions.map((item) => (
                  <div
                    key={item.id}
                    className="autocomplete-item"
                    onClick={() => {
                      setSuggestions([]);
                      setQuery(item.name);
                      onSelectSearchProduct(item.id);
                    }}
                  >
                    <span>{item.name}</span>
                    <strong>₹{Number(item.price).toLocaleString()}</strong>
                  </div>
                ))}
              </div>
            )}
          </form>
        ) : (
          <div style={{ flex: 1, fontSize: "0.86rem", color: "var(--muted)" }}>
            {role === "seller"
              ? "Seller Operations Workspace — Catalog, Orders & Vault Lots"
              : "Delivery Fleet Console — Live 2dsphere Dispatch & Route Tracking"}
          </div>
        )}

        <nav className="nav-actions">
          {/* Customer & Guest navigation */}
          {(role === "guest" || role === "customer") && (
            <>
              <button
                className={`nav-btn ${activeTab === "shop" ? "active" : ""}`}
                onClick={() => setActiveTab("shop")}
              >
                Shop
              </button>
              <button
                className={`nav-btn ${activeTab === "vault" ? "active" : ""}`}
                onClick={() => setActiveTab("vault")}
                style={activeTab === "vault" ? {} : { color: "var(--accent-dark)" }}
              >
                <Gavel size={15} />
                The Vault
              </button>
              <button
                className={`nav-btn ${activeTab === "wishlist" ? "active" : ""}`}
                onClick={() => setActiveTab("wishlist")}
              >
                <Heart size={16} />
                Wishlist
                {wishlist.items?.length > 0 && <span className="badge">{wishlist.items.length}</span>}
              </button>
              <button
                className={`nav-btn ${activeTab === "cart" ? "active" : ""}`}
                onClick={() => setActiveTab("cart")}
              >
                <ShoppingBag size={16} />
                Bag
                {cartCount > 0 && <span className="badge">{cartCount}</span>}
              </button>
              {user && (
                <button
                  className={`nav-btn ${activeTab === "orders" ? "active" : ""}`}
                  onClick={() => setActiveTab("orders")}
                >
                  <Package size={16} />
                  Orders
                </button>
              )}
            </>
          )}

          {/* Seller navigation */}
          {role === "seller" && (
            <button
              className={`nav-btn ${activeTab === "seller_home" ? "active" : ""}`}
              onClick={() => setActiveTab("seller_home")}
            >
              <Store size={16} />
              Seller Hub
            </button>
          )}

          {/* Delivery Agent navigation */}
          {role === "delivery_agent" && (
            <button
              className={`nav-btn ${activeTab === "delivery_home" ? "active" : ""}`}
              onClick={() => setActiveTab("delivery_home")}
            >
              <Truck size={16} />
              Dispatch Console
            </button>
          )}

          {/* Admin navigation */}
          {role === "admin" && (
            <>
              <button
                className={`nav-btn ${activeTab === "studio" ? "active" : ""}`}
                onClick={() => setActiveTab("studio")}
              >
                <LayoutDashboard size={16} />
                Admin Console
              </button>
              <button
                className={`nav-btn ${activeTab === "shop" ? "active" : ""}`}
                onClick={() => setActiveTab("shop")}
              >
                Storefront
              </button>
              <button
                className={`nav-btn ${activeTab === "vault" ? "active" : ""}`}
                onClick={() => setActiveTab("vault")}
              >
                <Gavel size={15} />
                The Vault
              </button>
            </>
          )}

          {user ? (
            <>
              <div style={{ position: "relative" }}>
                <button className="nav-btn" onClick={() => setShowNotifs((v) => !v)}>
                  <Bell size={16} />
                  {unreadCount > 0 && <span className="badge">{unreadCount}</span>}
                </button>
                {showNotifs && (
                  <div
                    className="autocomplete-dropdown"
                    style={{ width: 320, right: 0, left: "auto", padding: 10 }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        marginBottom: 8,
                      }}
                    >
                      <strong style={{ fontSize: "0.85rem" }}>Notifications</strong>
                      <button className="btn btn-sm" onClick={handleMarkAllRead}>
                        Mark all read
                      </button>
                    </div>
                    {notifications.length === 0 ? (
                      <div style={{ color: "var(--muted)", fontSize: "0.83rem", padding: 8 }}>
                        No notifications yet.
                      </div>
                    ) : (
                      notifications.slice(0, 6).map((n) => (
                        <div
                          key={n._id}
                          style={{
                            padding: "8px 6px",
                            borderBottom: "1px solid var(--surface-alt)",
                            opacity: n.is_read ? 0.65 : 1,
                          }}
                        >
                          <div style={{ fontWeight: 600, fontSize: "0.83rem" }}>{n.title}</div>
                          <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{n.message}</div>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>

              <button
                className={`nav-btn ${activeTab === "profile" ? "active" : ""}`}
                onClick={() => setActiveTab("profile")}
              >
                <User size={16} />
                {user.full_name.split(" ")[0]}
              </button>

              <button className="nav-btn" onClick={logout} title="Sign Out">
                <LogOut size={16} />
              </button>
            </>
          ) : (
            <button className="btn btn-primary btn-sm" onClick={onOpenAuth}>
              <LogIn size={15} />
              Sign In
            </button>
          )}
        </nav>
      </div>
    </header>
  );
}
