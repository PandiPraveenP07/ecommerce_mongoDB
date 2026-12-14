import React, { useEffect, useState } from "react";
import { Award, Clock, FileText, MapPin, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ProfileLoyaltyView() {
  const { user, refreshUserData, loginWithToken, logout, showToast } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [addresses, setAddresses] = useState([]);
  const [loyalty, setLoyalty] = useState([]);
  const [history, setHistory] = useState([]);
  const [showLegal, setShowLegal] = useState(false);
  const [verifyOtpSent, setVerifyOtpSent] = useState(false);
  const [verifyDevOtp, setVerifyDevOtp] = useState("");
  const [verifyCode, setVerifyCode] = useState("");

  const loadData = async () => {
    try {
      if (user?.role === "customer") {
        const [addrs, loy, hist] = await Promise.all([
          api.listAddresses(),
          api.loyaltyTransactions(),
          api.searchHistory(),
        ]);
        setAddresses(addrs);
        setLoyalty(loy);
        setHistory(hist);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setPhone(user.phone || "");
      loadData();
    }
  }, [user]);

  const saveProfile = async (e) => {
    e.preventDefault();
    try {
      await api.updateProfile({ full_name: fullName, phone: phone || null });
      await refreshUserData();
      showToast("Profile updated");
    } catch (err) {
      showToast(err.message);
    }
  };

  const deleteAddress = async (id) => {
    try {
      await api.deleteAddress(id);
      setAddresses((prev) => prev.filter((a) => a._id !== id));
      showToast("Address deleted");
    } catch (err) {
      showToast(err.message);
    }
  };

  if (!user) return null;

  return (
    <div className="container" style={{ padding: "24px 20px 60px" }}>
      <h1 style={{ marginTop: 0 }}>Account, Addresses &amp; Loyalty</h1>

      <div className="grid-2" style={{ marginBottom: 22 }}>
        <form onSubmit={saveProfile} className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <h3 style={{ margin: 0 }}>Customer Profile</h3>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <span className="pill">Role: {user.role}</span>
            <span className={`pill ${user.is_verified ? "success" : "warning"}`}>
              {user.is_verified ? "Email Verified" : "Email Unverified"}
            </span>
          </div>
          <input className="input" value={user.email} disabled />
          {!user.is_verified && (
            <div className="card" style={{ background: "var(--surface-alt)", padding: 10 }}>
              {!verifyOtpSent ? (
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={async () => {
                    try {
                      const res = await api.requestOtp({ email: user.email, purpose: "verify_email" });
                      setVerifyOtpSent(true);
                      setVerifyDevOtp(res.dev_otp || "");
                      showToast(res.email_sent ? `OTP sent to ${user.email}` : "Verification OTP generated");
                    } catch (err) {
                      showToast(err.message);
                    }
                  }}
                >
                  Send Gmail Verification OTP
                </button>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {verifyDevOtp && <span className="pill success">Dev OTP: {verifyDevOtp}</span>}
                  <div style={{ display: "flex", gap: 8 }}>
                    <input
                      className="input"
                      placeholder="6-digit OTP"
                      value={verifyCode}
                      onChange={(e) => setVerifyCode(e.target.value.replace(/\D/g, ""))}
                    />
                    <button
                      type="button"
                      className="btn btn-sm btn-primary"
                      onClick={async () => {
                        try {
                          const res = await api.verifyOtp({
                            email: user.email,
                            code: verifyCode,
                            purpose: "verify_email",
                          });
                          await loginWithToken(res);
                          setVerifyOtpSent(false);
                          showToast("Email verified!");
                        } catch (err) {
                          showToast(err.message);
                        }
                      }}
                    >
                      Verify
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
          <input className="input" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Full Name" />
          <input className="input" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone" />
          <button className="btn btn-primary btn-sm" style={{ alignSelf: "flex-start" }}>
            Save Changes
          </button>
        </form>

        {user.role === "customer" && (
          <div className="card">
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
              <Award size={20} color="#b07d4f" />
              <h3 style={{ margin: 0 }}>Loyalty Balance: {user.loyalty_points} pts</h3>
            </div>
            <div style={{ maxHeight: 200, overflowY: "auto" }}>
              {loyalty.length === 0 ? (
                <p style={{ color: "var(--muted)" }}>No loyalty transactions yet.</p>
              ) : (
                loyalty.map((tx) => (
                  <div key={tx._id} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid var(--surface-alt)", fontSize: "0.85rem" }}>
                    <span>{tx.description || tx.type}</span>
                    <strong style={{ color: tx.points_delta >= 0 ? "var(--success)" : "var(--danger)" }}>
                      {tx.points_delta >= 0 ? `+${tx.points_delta}` : tx.points_delta} pts
                    </strong>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>

      {user.role === "customer" && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Saved Addresses</h3>
            {addresses.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No addresses saved yet.</p>
            ) : (
              addresses.map((a) => (
                <div key={a._id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 0", borderBottom: "1px solid var(--surface-alt)" }}>
                  <div>
                    <strong><MapPin size={13} /> {a.label} — {a.recipient_name}</strong>
                    <div style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                      {a.line1}, {a.city}, {a.state} {a.postal_code}
                    </div>
                  </div>
                  <button className="btn btn-sm btn-danger" onClick={() => deleteAddress(a._id)}>
                    <Trash2 size={14} />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}><Clock size={16} /> Recent Search History</h3>
            {history.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>Search queries will appear here.</p>
            ) : (
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {history.map((h) => (
                  <span key={h._id} className="pill">
                    "{h.query}" ({h.results_count})
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <div className="card" style={{ marginTop: 22, display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <strong>Privacy, Legal &amp; Account Controls</strong>
          <div style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
            STYLEHUB stores data securely in MongoDB. You may review policies or permanently delete your account.
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn btn-sm" onClick={() => setShowLegal(true)}>
            <FileText size={14} /> Privacy &amp; Terms
          </button>
          <button
            className="btn btn-sm btn-danger"
            onClick={async () => {
              if (!window.confirm("Permanently delete your STYLEHUB account and personal data?")) return;
              try {
                await api.deleteMyAccount();
                showToast("Account deleted");
                logout();
              } catch (err) {
                showToast(err.message);
              }
            }}
          >
            <Trash2 size={14} /> Delete Account
          </button>
        </div>
      </div>

      {showLegal && (
        <div className="modal-backdrop" onClick={() => setShowLegal(false)}>
          <div className="modal" style={{ maxWidth: 560 }} onClick={(e) => e.stopPropagation()}>
            <h2 style={{ marginTop: 0 }}>STYLEHUB Privacy, Terms &amp; Refund Policy</h2>
            <p style={{ fontSize: "0.88rem", color: "var(--muted)", lineHeight: 1.6 }}>
              <strong>Privacy Policy:</strong> We collect only account, address, and order details necessary to fulfill orders, verify payments, and track deliveries. You can delete your account anytime from this screen.
            </p>
            <p style={{ fontSize: "0.88rem", color: "var(--muted)", lineHeight: 1.6 }}>
              <strong>Payments &amp; Refunds:</strong> Online payments are verified via cryptographic HMAC signatures. Cancelled orders and approved returns are refunded to the original payment method.
            </p>
            <p style={{ fontSize: "0.88rem", color: "var(--muted)", lineHeight: 1.6 }}>
              <strong>Bidding Vault Terms:</strong> Winning bids on limited-edition lots are binding and include serialized authenticity certification.
            </p>
            <button className="btn btn-primary btn-sm" onClick={() => setShowLegal(false)}>Close</button>
          </div>
        </div>
      )}
    </div>
  );
}
