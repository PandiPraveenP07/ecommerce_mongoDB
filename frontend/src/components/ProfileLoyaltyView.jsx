import React, { useEffect, useState } from "react";
import { Award, Clock, MapPin, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function ProfileLoyaltyView() {
  const { user, refreshUserData, showToast } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [addresses, setAddresses] = useState([]);
  const [loyalty, setLoyalty] = useState([]);
  const [history, setHistory] = useState([]);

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
          <span className="pill" style={{ alignSelf: "flex-start" }}>Role: {user.role}</span>
          <input className="input" value={user.email} disabled />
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
    </div>
  );
}
