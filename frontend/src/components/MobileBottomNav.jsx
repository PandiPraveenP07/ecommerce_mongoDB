import React from "react";
import { Gavel, Heart, LayoutDashboard, Package, ShoppingBag, Store, Truck, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function MobileBottomNav({ activeTab, setActiveTab, onOpenAuth }) {
  const { user, cart } = useAuth();
  const role = user?.role || "guest";
  const cartCount = (cart.items || []).reduce((acc, it) => acc + it.qty, 0);

  let tabs = [];
  if (role === "seller") {
    tabs = [
      { id: "seller_home", label: "Seller Hub", icon: Store },
      { id: "profile", label: "Account", icon: User },
    ];
  } else if (role === "delivery_agent") {
    tabs = [
      { id: "delivery_home", label: "Dispatch", icon: Truck },
      { id: "profile", label: "Account", icon: User },
    ];
  } else if (role === "admin") {
    tabs = [
      { id: "studio", label: "Admin", icon: LayoutDashboard },
      { id: "shop", label: "Shop", icon: ShoppingBag },
      { id: "vault", label: "Vault", icon: Gavel },
      { id: "profile", label: "Account", icon: User },
    ];
  } else {
    tabs = [
      { id: "shop", label: "Shop", icon: ShoppingBag },
      { id: "vault", label: "Vault", icon: Gavel },
      { id: "wishlist", label: "Saved", icon: Heart },
      { id: "cart", label: cartCount > 0 ? `Bag (${cartCount})` : "Bag", icon: ShoppingBag },
      { id: user ? "orders" : "signin", label: user ? "Orders" : "Sign In", icon: user ? Package : User },
    ];
  }

  return (
    <nav className="mobile-bottom-nav" aria-label="Mobile Navigation">
      {tabs.map((t) => {
        const Icon = t.icon;
        const active = activeTab === t.id;
        return (
          <button
            key={t.id}
            className={`mobile-nav-item ${active ? "active" : ""}`}
            onClick={() => (t.id === "signin" ? onOpenAuth() : setActiveTab(t.id))}
          >
            <Icon size={18} />
            <span>{t.label}</span>
          </button>
        );
      })}
    </nav>
  );
}
