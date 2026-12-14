const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

function getToken() {
  return localStorage.getItem("stylehub_token");
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return null;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  // Health
  health: () => request("/health"),

  // Auth & OTP
  register: (payload) => request("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) => request("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  requestOtp: (payload) => request("/auth/otp/request", { method: "POST", body: JSON.stringify(payload) }),
  verifyOtp: (payload) => request("/auth/otp/verify", { method: "POST", body: JSON.stringify(payload) }),
  resetPassword: (payload) => request("/auth/password-reset", { method: "POST", body: JSON.stringify(payload) }),
  emailConfig: () => request("/auth/email-config"),
  me: () => request("/auth/me"),

  // Users & Addresses
  updateProfile: (payload) => request("/users/me", { method: "PATCH", body: JSON.stringify(payload) }),
  deleteMyAccount: () => request("/users/me", { method: "DELETE" }),
  listCustomers: () => request("/users/customers"),
  listAddresses: () => request("/users/addresses"),
  createAddress: (payload) => request("/users/addresses", { method: "POST", body: JSON.stringify(payload) }),
  updateAddress: (id, payload) => request(`/users/addresses/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteAddress: (id) => request(`/users/addresses/${id}`, { method: "DELETE" }),

  // Sellers
  listSellers: () => request("/sellers"),
  mySeller: () => request("/sellers/me"),
  createSeller: (payload) => request("/sellers", { method: "POST", body: JSON.stringify(payload) }),
  updateSeller: (id, payload) => request(`/sellers/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  // Categories & Brands
  listCategories: () => request("/categories"),
  createCategory: (payload) => request("/categories", { method: "POST", body: JSON.stringify(payload) }),
  deleteCategory: (id) => request(`/categories/${id}`, { method: "DELETE" }),
  listBrands: () => request("/brands"),
  createBrand: (payload) => request("/brands", { method: "POST", body: JSON.stringify(payload) }),
  deleteBrand: (id) => request(`/brands/${id}`, { method: "DELETE" }),

  // Products & Inventory
  listProducts: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    return request(`/products?${qs.toString()}`);
  },
  autocompleteProducts: (q) => request(`/products/autocomplete?q=${encodeURIComponent(q)}`),
  getProduct: (id) => request(`/products/${id}`),
  createProduct: (payload) => request("/products", { method: "POST", body: JSON.stringify(payload) }),
  updateProduct: (id, payload) => request(`/products/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteProduct: (id) => request(`/products/${id}`, { method: "DELETE" }),
  listInventory: () => request("/inventory"),
  updateInventory: (productId, payload) =>
    request(`/inventory/${productId}`, { method: "PATCH", body: JSON.stringify(payload) }),

  // Cart & Wishlist
  getCart: () => request("/cart"),
  addToCart: (product_id, qty = 1) =>
    request("/cart/items", { method: "POST", body: JSON.stringify({ product_id, qty }) }),
  updateCartQty: (productId, qty) =>
    request(`/cart/items/${productId}`, { method: "PATCH", body: JSON.stringify({ qty }) }),
  removeCartItem: (productId) => request(`/cart/items/${productId}`, { method: "DELETE" }),
  applyCoupon: (code) => request("/cart/coupon", { method: "POST", body: JSON.stringify({ code }) }),
  clearCart: () => request("/cart/clear", { method: "DELETE" }),

  getWishlist: () => request("/wishlist"),
  addToWishlist: (product_id) =>
    request("/wishlist/items", { method: "POST", body: JSON.stringify({ product_id }) }),
  removeFromWishlist: (productId) => request(`/wishlist/items/${productId}`, { method: "DELETE" }),
  moveWishlistToCart: (productId) =>
    request(`/wishlist/items/${productId}/move-to-cart`, { method: "POST" }),

  // Orders & Payments
  checkout: (payload) => request("/orders/checkout", { method: "POST", body: JSON.stringify(payload) }),
  listOrders: () => request("/orders"),
  getOrder: (id) => request(`/orders/${id}`),
  updateOrderStatus: (id, payload) =>
    request(`/orders/${id}/status`, { method: "PATCH", body: JSON.stringify(payload) }),
  listPayments: () => request("/payments"),
  gatewayConfig: () => request("/payments/gateway-config"),
  getPaymentByOrder: (orderId) => request(`/payments/order/${orderId}`),
  initiatePayment: (payload) => request("/payments/initiate", { method: "POST", body: JSON.stringify(payload) }),
  sandboxAuthorize: (orderId) => request(`/payments/sandbox-authorize/${orderId}`, { method: "POST" }),
  verifyPayment: (payload) => request("/payments/verify", { method: "POST", body: JSON.stringify(payload) }),
  failPayment: (payload) => request("/payments/fail", { method: "POST", body: JSON.stringify(payload) }),
  refundPayment: (paymentId, payload) =>
    request(`/payments/${paymentId}/refund`, { method: "POST", body: JSON.stringify(payload) }),

  // Coupons
  listCoupons: () => request("/coupons"),
  createCoupon: (payload) => request("/coupons", { method: "POST", body: JSON.stringify(payload) }),
  deleteCoupon: (id) => request(`/coupons/${id}`, { method: "DELETE" }),

  // Reviews & Returns
  listProductReviews: (productId) => request(`/reviews/product/${productId}`),
  createReview: (payload) => request("/reviews", { method: "POST", body: JSON.stringify(payload) }),
  deleteReview: (id) => request(`/reviews/${id}`, { method: "DELETE" }),
  listReturns: () => request("/returns"),
  createReturn: (payload) => request("/returns", { method: "POST", body: JSON.stringify(payload) }),
  updateReturnStatus: (id, payload) =>
    request(`/returns/${id}/status`, { method: "PATCH", body: JSON.stringify(payload) }),

  // Delivery & Geospatial Tracking
  listDeliveryAgents: () => request("/delivery/agents"),
  myDeliveryAgent: () => request("/delivery/agents/me"),
  updateDeliveryAgent: (id, payload) =>
    request(`/delivery/agents/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  findNearbyAgents: (lat, lng, maxDistanceKm = 25) =>
    request(`/delivery/agents/nearby?lat=${lat}&lng=${lng}&max_distance_km=${maxDistanceKm}`),
  updateMyAgentLocation: (payload) =>
    request("/delivery/agents/location", { method: "PATCH", body: JSON.stringify(payload) }),
  listShipments: () => request("/delivery/shipments"),
  myDeliveryRoute: () => request("/delivery/shipments/my-route"),
  getShipmentByOrder: (orderId) => request(`/delivery/shipments/order/${orderId}`),
  trackShipment: (trackingNumber) => request(`/delivery/shipments/track/${encodeURIComponent(trackingNumber)}`),
  updateShipmentStatus: (shipmentId, payload) =>
    request(`/delivery/shipments/${shipmentId}/status`, { method: "PATCH", body: JSON.stringify(payload) }),

  // Analytics, Notifications & Engagement
  revenueAnalytics: (days = 30) => request(`/analytics/revenue?days=${days}`),
  listNotifications: () => request("/notifications"),
  markNotificationRead: (id) => request(`/notifications/${id}/read`, { method: "PATCH" }),
  markAllNotificationsRead: () => request("/notifications/read-all", { method: "POST" }),
  recommendations: () => request("/engagement/recommendations"),
  recentlyViewed: () => request("/engagement/recently-viewed"),
  searchHistory: () => request("/engagement/search-history"),
  loyaltyTransactions: () => request("/engagement/loyalty"),

  // Limited-Edition Bidding Vault (Auctions)
  listAuctions: (status) => request(status ? `/auctions?status=${encodeURIComponent(status)}` : "/auctions"),
  getAuction: (id) => request(`/auctions/${id}`),
  myBids: () => request("/auctions/my-bids"),
  createAuction: (payload) => request("/auctions", { method: "POST", body: JSON.stringify(payload) }),
  placeBid: (auctionId, amount) =>
    request(`/auctions/${auctionId}/bids`, { method: "POST", body: JSON.stringify({ amount }) }),
  endAuction: (auctionId) => request(`/auctions/${auctionId}/end`, { method: "POST" }),
  cancelAuction: (auctionId) => request(`/auctions/${auctionId}/cancel`, { method: "POST" }),
  settleAuction: (auctionId, payload) =>
    request(`/auctions/${auctionId}/settle`, { method: "POST", body: JSON.stringify(payload) }),
  buyNowAuction: (auctionId, payload) =>
    request(`/auctions/${auctionId}/buy-now`, { method: "POST", body: JSON.stringify(payload) }),
};
