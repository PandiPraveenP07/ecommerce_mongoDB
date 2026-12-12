import React, { useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { api } from "./api/client";
import Navbar from "./components/Navbar";
import AuthModal from "./components/AuthModal";
import CatalogView from "./components/CatalogView";
import ProductDetailModal from "./components/ProductDetailModal";
import CartView from "./components/CartView";
import WishlistView from "./components/WishlistView";
import OrdersTrackingView from "./components/OrdersTrackingView";
import ProfileLoyaltyView from "./components/ProfileLoyaltyView";
import StudioDashboardView from "./components/StudioDashboardView";
import AuctionVaultView from "./components/AuctionVaultView";
import SellerHomeView from "./components/SellerHomeView";
import DeliveryAgentHomeView from "./components/DeliveryAgentHomeView";
import MobileBottomNav from "./components/MobileBottomNav";

function getHomeTab(role) {
  if (role === "seller") return "seller_home";
  if (role === "delivery_agent") return "delivery_home";
  if (role === "admin") return "studio";
  return "shop";
}

function Shell() {
  const { user, loading, refreshUserData, showToast } = useAuth();
  const [activeTab, setActiveTab] = useState("shop");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedProductId, setSelectedProductId] = useState(null);
  const [showAuthModal, setShowAuthModal] = useState(false);

  // Handle Stripe Hosted Checkout return redirects
  useEffect(() => {
    if (!user) return;
    const params = new URLSearchParams(window.location.search);
    const stripeStatus = params.get("stripe_status");
    const orderId = params.get("order_id");
    const sessionId = params.get("session_id");
    if (!stripeStatus || !orderId) return;

    window.history.replaceState({}, document.title, window.location.pathname);
    if (stripeStatus === "success" && sessionId) {
      api
        .verifyPayment({
          order_id: orderId,
          gateway_order_id: sessionId,
          stripe_session_id: sessionId,
        })
        .then(async (order) => {
          await refreshUserData();
          showToast(`Stripe Payment Verified! Order ${order.order_number} confirmed.`);
          setActiveTab("orders");
        })
        .catch((err) => showToast(err.message));
    } else if (stripeStatus === "cancel") {
      api
        .failPayment({ order_id: orderId, reason: "Cancelled on Stripe Checkout" })
        .then(async () => {
          await refreshUserData();
          showToast("Stripe checkout cancelled & stock restored");
        })
        .catch(() => {});
    }
  }, [user?._id]);

  // Switch home page automatically when user role changes (login / logout / role switch)
  useEffect(() => {
    if (!loading) {
      setActiveTab(getHomeTab(user?.role));
    }
  }, [user?._id, user?.role, loading]);

  return (
    <>
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onOpenAuth={() => setShowAuthModal(true)}
        onSelectSearchProduct={(id) => setSelectedProductId(id)}
        onSubmitSearch={(q) => setSearchQuery(q)}
      />

      {activeTab === "shop" && (
        <CatalogView
          searchQuery={searchQuery}
          onSelectProduct={(id) => setSelectedProductId(id)}
          onRequireAuth={() => setShowAuthModal(true)}
          onOpenVault={() => setActiveTab("vault")}
        />
      )}

      {activeTab === "vault" && (
        <AuctionVaultView
          onRequireAuth={() => setShowAuthModal(true)}
          onOrderCreated={() => setActiveTab("orders")}
        />
      )}

      {activeTab === "cart" && (!user || user.role === "customer") && (
        <CartView
          onRequireAuth={() => setShowAuthModal(true)}
          onCheckoutSuccess={() => setActiveTab("orders")}
        />
      )}

      {activeTab === "wishlist" && (!user || user.role === "customer") && (
        <WishlistView
          onRequireAuth={() => setShowAuthModal(true)}
          onSelectProduct={(id) => setSelectedProductId(id)}
        />
      )}

      {activeTab === "orders" && user?.role === "customer" && <OrdersTrackingView />}
      {activeTab === "seller_home" && user?.role === "seller" && <SellerHomeView />}
      {activeTab === "delivery_home" && user?.role === "delivery_agent" && <DeliveryAgentHomeView />}
      {activeTab === "studio" && user?.role === "admin" && <StudioDashboardView />}
      {activeTab === "profile" && user && <ProfileLoyaltyView />}

      {selectedProductId && (
        <ProductDetailModal
          productId={selectedProductId}
          onClose={() => setSelectedProductId(null)}
          onRequireAuth={() => {
            setSelectedProductId(null);
            setShowAuthModal(true);
          }}
        />
      )}

      {showAuthModal && <AuthModal onClose={() => setShowAuthModal(false)} />}

      <MobileBottomNav
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onOpenAuth={() => setShowAuthModal(true)}
      />
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}
