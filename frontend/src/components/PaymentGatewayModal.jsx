import React, { useEffect, useState } from "react";
import { Building2, CreditCard, Lock, ShieldCheck, Smartphone, Wallet, XCircle } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) return resolve(true);
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export default function PaymentGatewayModal({ session, initialMethod = "upi", onSuccess, onCancel }) {
  const { showToast } = useAuth();
  const [method, setMethod] = useState(initialMethod);
  const [upiId, setUpiId] = useState("maya@okaxis");
  const [cardLast4, setCardLast4] = useState("4242 4242 4242 4242");
  const [cardExp, setCardExp] = useState("08/29");
  const [cardCvv, setCardCvv] = useState("424");
  const [bank, setBank] = useState("HDFC Bank");
  const [busy, setBusy] = useState(false);

  // If live Razorpay or Stripe Checkout is active on backend, launch real provider SDK/Checkout
  useEffect(() => {
    if (session?.gateway === "stripe" && session?.checkout_url) {
      window.location.href = session.checkout_url;
      return;
    }
    if (session?.gateway !== "razorpay") return;
    let cancelled = false;
    (async () => {
      const ok = await loadRazorpayScript();
      if (!ok || cancelled) {
        showToast("Could not load Razorpay SDK");
        return;
      }
      const rzp = new window.Razorpay({
        key: session.key_id,
        amount: session.amount_paise,
        currency: session.currency,
        name: "STYLEHUB",
        description: `Order ${session.order_number}`,
        order_id: session.gateway_order_id,
        prefill: {
          name: session.customer_name,
          email: session.customer_email,
          contact: session.customer_phone || "",
        },
        handler: async (resp) => {
          try {
            const order = await api.verifyPayment({
              order_id: session.order_id,
              gateway_order_id: resp.razorpay_order_id,
              gateway_payment_id: resp.razorpay_payment_id,
              gateway_signature: resp.razorpay_signature,
            });
            onSuccess(order);
          } catch (err) {
            showToast(err.message);
          }
        },
        modal: {
          ondismiss: async () => {
            await api.failPayment({ order_id: session.order_id, reason: "Dismissed by user" }).catch(() => {});
            onCancel();
          },
        },
      });
      rzp.open();
    })();
    return () => {
      cancelled = true;
    };
  }, [session]);

  const handleSandboxAuthorize = async () => {
    setBusy(true);
    try {
      const auth = await api.sandboxAuthorize(session.order_id);
      const order = await api.verifyPayment({
        order_id: session.order_id,
        gateway_order_id: auth.gateway_order_id,
        gateway_payment_id: auth.gateway_payment_id,
        gateway_signature: auth.gateway_signature,
      });
      onSuccess(order);
    } catch (err) {
      showToast(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleFailOrCancel = async (reason) => {
    setBusy(true);
    try {
      await api.failPayment({ order_id: session.order_id, reason });
      showToast("Payment cancelled & inventory restored");
      onCancel();
    } catch (err) {
      showToast(err.message);
      onCancel();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop">
      <div className="modal" style={{ maxWidth: 480 }} onClick={(e) => e.stopPropagation()}>
        <div
          style={{
            background: "linear-gradient(125deg, #161514, #3a2d21)",
            color: "#fff",
            padding: 18,
            borderRadius: 10,
            marginBottom: 16,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontSize: "0.78rem", letterSpacing: "0.08em", textTransform: "uppercase", color: "#e6c79c" }}>
              <Lock size={12} style={{ verticalAlign: "middle" }} /> STYLEHUB Secure Pay ({session.gateway.toUpperCase()})
            </span>
            <span className="pill" style={{ background: "rgba(255,255,255,0.14)", color: "#fff", border: "none" }}>
              {session.order_number}
            </span>
          </div>
          <div style={{ fontSize: "1.85rem", fontWeight: 700, marginTop: 8 }}>
            ₹{Number(session.amount).toLocaleString()}
          </div>
          <div style={{ fontSize: "0.8rem", opacity: 0.8 }}>
            Gateway Order: {session.gateway_order_id}
          </div>
        </div>

        <div className="tabs" style={{ marginBottom: 14 }}>
          <button className={`tab-btn ${method === "upi" ? "active" : ""}`} onClick={() => setMethod("upi")}>
            <Smartphone size={14} /> UPI
          </button>
          <button className={`tab-btn ${method === "card" ? "active" : ""}`} onClick={() => setMethod("card")}>
            <CreditCard size={14} /> Card
          </button>
          <button className={`tab-btn ${method === "netbanking" ? "active" : ""}`} onClick={() => setMethod("netbanking")}>
            <Building2 size={14} /> NetBanking
          </button>
          <button className={`tab-btn ${method === "wallet" ? "active" : ""}`} onClick={() => setMethod("wallet")}>
            <Wallet size={14} /> Wallet
          </button>
        </div>

        {method === "upi" && (
          <div className="card" style={{ marginBottom: 14 }}>
            <label style={{ fontSize: "0.8rem", color: "var(--muted)" }}>UPI ID / VPA (GPay, PhonePe, Paytm)</label>
            <input className="input" style={{ marginTop: 6 }} value={upiId} onChange={(e) => setUpiId(e.target.value)} />
          </div>
        )}

        {method === "card" && (
          <div className="card" style={{ marginBottom: 14, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="input" value={cardLast4} onChange={(e) => setCardLast4(e.target.value)} placeholder="Card Number" />
            <div className="grid-2">
              <input className="input" value={cardExp} onChange={(e) => setCardExp(e.target.value)} placeholder="MM/YY" />
              <input className="input" value={cardCvv} onChange={(e) => setCardCvv(e.target.value)} placeholder="CVV" />
            </div>
          </div>
        )}

        {method === "netbanking" && (
          <div className="card" style={{ marginBottom: 14 }}>
            <select className="select" value={bank} onChange={(e) => setBank(e.target.value)}>
              <option>HDFC Bank</option>
              <option>ICICI Bank</option>
              <option>State Bank of India</option>
              <option>Axis Bank</option>
            </select>
          </div>
        )}

        {method === "wallet" && (
          <div className="card" style={{ marginBottom: 14, fontSize: "0.88rem" }}>
            Paying via <strong>STYLEHUB Pay / Amazon Pay</strong> wallet instant authorization.
          </div>
        )}

        <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.78rem", color: "var(--muted)", marginBottom: 14 }}>
          <ShieldCheck size={15} color="#1f7a55" />
          {session.is_live_gateway
            ? `Redirecting to ${session.gateway.toUpperCase()} secure checkout...`
            : "Test Sandbox Mode (set RAZORPAY_KEY_ID/SECRET or STRIPE_SECRET_KEY in backend/.env for real charges)."}
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn btn-primary" style={{ flex: 1 }} disabled={busy} onClick={handleSandboxAuthorize}>
            {busy ? "Verifying Signature..." : `Pay ₹${Number(session.amount).toLocaleString()} Now`}
          </button>
          <button className="btn btn-danger" disabled={busy} onClick={() => handleFailOrCancel("Payment aborted by customer")}>
            <XCircle size={15} /> Cancel / Fail
          </button>
        </div>
      </div>
    </div>
  );
}
