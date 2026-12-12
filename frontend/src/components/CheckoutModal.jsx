import React, { useEffect, useState } from "react";
import { MapPin, ShieldCheck, X } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import PaymentGatewayModal from "./PaymentGatewayModal";

export default function CheckoutModal({ onClose, onSuccess }) {
  const { user, cart, refreshUserData, showToast } = useAuth();
  const [addresses, setAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("upi");
  const [redeemPoints, setRedeemPoints] = useState(0);
  const [notes, setNotes] = useState("");
  const [showNewAddress, setShowNewAddress] = useState(false);
  const [busy, setBusy] = useState(false);
  const [gatewaySession, setGatewaySession] = useState(null);
  const [gatewayInfo, setGatewayInfo] = useState(null);

  const [addrForm, setAddrForm] = useState({
    label: "Home",
    recipient_name: user?.full_name || "",
    phone: user?.phone || "+91-9800000000",
    line1: "",
    city: "Bengaluru",
    state: "Karnataka",
    postal_code: "560001",
    country: "India",
    lat: 12.9716,
    lng: 77.5946,
    is_default: true,
  });

  const loadAddresses = async () => {
    try {
      const list = await api.listAddresses();
      setAddresses(list);
      if (list.length > 0 && !selectedAddressId) {
        setSelectedAddressId(list[0]._id);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadAddresses();
    api.gatewayConfig().then(setGatewayInfo).catch(() => {});
  }, []);

  const handleCreateAddress = async (e) => {
    e.preventDefault();
    try {
      const created = await api.createAddress(addrForm);
      setAddresses((prev) => [created, ...prev]);
      setSelectedAddressId(created._id);
      setShowNewAddress(false);
      showToast("Address saved");
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleCheckout = async () => {
    if (!selectedAddressId) {
      showToast("Please select or create a shipping address");
      return;
    }
    setBusy(true);
    try {
      if (paymentMethod === "cod") {
        const order = await api.checkout({
          address_id: selectedAddressId,
          payment_method: "cod",
          coupon_code: cart.coupon_code || null,
          redeem_loyalty_points: Number(redeemPoints) || 0,
          notes: notes || null,
        });
        await refreshUserData();
        showToast(`Order ${order.order_number} placed (Cash on Delivery)!`);
        onSuccess(order);
      } else {
        const session = await api.initiatePayment({
          address_id: selectedAddressId,
          payment_method: paymentMethod,
          coupon_code: cart.coupon_code || null,
          redeem_loyalty_points: Number(redeemPoints) || 0,
          notes: notes || null,
        });
        setGatewaySession(session);
      }
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (gatewaySession) {
    return (
      <PaymentGatewayModal
        session={gatewaySession}
        initialMethod={paymentMethod}
        onSuccess={async (order) => {
          setGatewaySession(null);
          await refreshUserData();
          showToast(`Payment verified! Order ${order.order_number} confirmed.`);
          onSuccess(order);
        }}
        onCancel={async () => {
          setGatewaySession(null);
          await refreshUserData();
        }}
      />
    );
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" style={{ maxWidth: 620 }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <h2 style={{ margin: 0 }}>Secure Checkout &amp; Payment Gateway</h2>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
              <strong>1. Shipping Address</strong>
              <button className="btn btn-sm" onClick={() => setShowNewAddress((v) => !v)}>
                <MapPin size={14} /> {showNewAddress ? "Cancel" : "Add Address"}
              </button>
            </div>

            {showNewAddress ? (
              <form onSubmit={handleCreateAddress} className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div className="grid-2">
                  <input className="input" placeholder="Recipient Name" required value={addrForm.recipient_name} onChange={(e) => setAddrForm({ ...addrForm, recipient_name: e.target.value })} />
                  <input className="input" placeholder="Phone" required value={addrForm.phone} onChange={(e) => setAddrForm({ ...addrForm, phone: e.target.value })} />
                </div>
                <input className="input" placeholder="Street Address (Line 1)" required value={addrForm.line1} onChange={(e) => setAddrForm({ ...addrForm, line1: e.target.value })} />
                <div className="grid-3">
                  <input className="input" placeholder="City" required value={addrForm.city} onChange={(e) => setAddrForm({ ...addrForm, city: e.target.value })} />
                  <input className="input" placeholder="State" required value={addrForm.state} onChange={(e) => setAddrForm({ ...addrForm, state: e.target.value })} />
                  <input className="input" placeholder="Postal Code" required value={addrForm.postal_code} onChange={(e) => setAddrForm({ ...addrForm, postal_code: e.target.value })} />
                </div>
                <button className="btn btn-primary btn-sm">Save Address</button>
              </form>
            ) : addresses.length === 0 ? (
              <p style={{ color: "var(--muted)", fontSize: "0.88rem" }}>No saved addresses yet. Click Add Address above.</p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {addresses.map((addr) => (
                  <label
                    key={addr._id}
                    className="card"
                    style={{
                      padding: 12,
                      cursor: "pointer",
                      borderColor: selectedAddressId === addr._id ? "var(--ink)" : "var(--border)",
                      display: "flex",
                      gap: 10,
                      alignItems: "center",
                    }}
                  >
                    <input
                      type="radio"
                      name="addr"
                      checked={selectedAddressId === addr._id}
                      onChange={() => setSelectedAddressId(addr._id)}
                    />
                    <div>
                      <strong>{addr.label} — {addr.recipient_name}</strong>
                      <div style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                        {addr.line1}, {addr.city}, {addr.state} {addr.postal_code} • {addr.phone}
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="grid-2">
            <div>
              <strong>2. Payment Method</strong>
              <select
                className="select"
                style={{ marginTop: 8 }}
                value={paymentMethod}
                onChange={(e) => setPaymentMethod(e.target.value)}
              >
                <option value="upi">UPI Instant (GPay / PhonePe)</option>
                <option value="card">Credit / Debit Card</option>
                <option value="netbanking">Net Banking</option>
                <option value="wallet">STYLEHUB Wallet</option>
                <option value="cod">Cash on Delivery (COD)</option>
              </select>
            </div>
            <div>
              <strong>3. Redeem Loyalty ({user?.loyalty_points || 0} pts)</strong>
              <input
                type="number"
                className="input"
                style={{ marginTop: 8 }}
                min={0}
                max={user?.loyalty_points || 0}
                value={redeemPoints}
                onChange={(e) => setRedeemPoints(Number(e.target.value) || 0)}
              />
            </div>
          </div>

          <input
            className="input"
            placeholder="Delivery instructions (optional)"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />

          <div className="card" style={{ background: "var(--surface-alt)", padding: 12, fontSize: "0.85rem" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6, fontWeight: 600 }}>
              <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <ShieldCheck size={16} color="#1f7a55" />
                Atomic Inventory + Gateway Verification
              </span>
              {gatewayInfo && (
                <span className={`pill ${gatewayInfo.is_live_gateway ? "success" : "warning"}`}>
                  {gatewayInfo.is_live_gateway
                    ? `LIVE: ${gatewayInfo.active_gateway.toUpperCase()}`
                    : "SANDBOX TEST MODE"}
                </span>
              )}
            </div>
            <div style={{ color: "var(--muted)", marginTop: 4 }}>
              Stock is reserved before opening the payment gateway and automatically restored if payment is cancelled.
            </div>
          </div>

          <button className="btn btn-primary" disabled={busy} onClick={handleCheckout}>
            {busy
              ? "Connecting to Gateway..."
              : paymentMethod === "cod"
              ? `Place COD Order (Est. ₹${Number(cart.estimated_total).toLocaleString()})`
              : `Proceed to Pay (Est. ₹${Number(cart.estimated_total).toLocaleString()})`}
          </button>
        </div>
      </div>
    </div>
  );
}
