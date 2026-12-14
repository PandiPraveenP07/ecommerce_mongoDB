import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [cart, setCart] = useState({ items: [], subtotal: 0, discount_amount: 0, estimated_total: 0 });
  const [wishlist, setWishlist] = useState({ items: [] });
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");

  const showToast = useCallback((msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  }, []);

  const refreshUserData = useCallback(async () => {
    const token = localStorage.getItem("stylehub_token");
    if (!token) {
      setUser(null);
      setCart({ items: [], subtotal: 0, discount_amount: 0, estimated_total: 0 });
      setWishlist({ items: [] });
      setNotifications([]);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setUser(me);
      if (me.role === "customer") {
        const [c, w, n] = await Promise.all([
          api.getCart().catch(() => ({ items: [], subtotal: 0, discount_amount: 0, estimated_total: 0 })),
          api.getWishlist().catch(() => ({ items: [] })),
          api.listNotifications().catch(() => []),
        ]);
        setCart(c);
        setWishlist(w);
        setNotifications(n);
      } else {
        setCart({ items: [], subtotal: 0, discount_amount: 0, estimated_total: 0 });
        setWishlist({ items: [] });
        const n = await api.listNotifications().catch(() => []);
        setNotifications(n);
      }
    } catch {
      localStorage.removeItem("stylehub_token");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUserData();
  }, [refreshUserData]);

  // Connect WebSocket for real-time MongoDB Change Stream order notifications
  useEffect(() => {
    if (!user?._id) return;
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const wsUrl = `${proto}://${window.location.host}/api/v1/ws/notifications/${user._id}`;
    let ws;
    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data);
          if (data.event === "payment_captured") {
            showToast(`Payment confirmed for ${data.order_number}`);
          } else if (data.event === "payment_failed") {
            showToast(`Payment failed for ${data.order_number}`);
          } else if (data.event === "shipment_location") {
            showToast(`Courier location updated for ${data.order_number}`);
          } else {
            showToast(`Order ${data.order_number}: ${data.status}`);
          }
          api.listNotifications().then(setNotifications).catch(() => {});
        } catch {
          // ignore malformed event
        }
      };
    } catch {
      // ignore ws fallback
    }
    return () => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.close();
    };
  }, [user?._id, showToast]);

  const loginWithToken = useCallback(
    async (res) => {
      localStorage.setItem("stylehub_token", res.access_token);
      await refreshUserData();
      showToast(`Welcome, ${res.user.full_name}`);
    },
    [refreshUserData, showToast]
  );

  const logout = useCallback(() => {
    localStorage.removeItem("stylehub_token");
    setUser(null);
    setCart({ items: [], subtotal: 0, discount_amount: 0, estimated_total: 0 });
    setWishlist({ items: [] });
    setNotifications([]);
    showToast("Signed out");
  }, [showToast]);

  return (
    <AuthContext.Provider
      value={{
        user,
        cart,
        setCart,
        wishlist,
        setWishlist,
        notifications,
        setNotifications,
        loading,
        toast,
        showToast,
        refreshUserData,
        loginWithToken,
        logout,
      }}
    >
      {children}
      {toast ? <div className="toast">{toast}</div> : null}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
