import React, { useState } from "react";
import { X } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AuthModal({ onClose }) {
  const { loginWithToken, showToast } = useAuth();
  const [mode, setMode] = useState("login"); // login | register | otp | reset
  const [form, setForm] = useState({
    email: "",
    password: "",
    new_password: "",
    full_name: "",
    phone: "",
    role: "customer",
    store_name: "",
    otp_code: "",
  });
  const [devOtp, setDevOtp] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleDemoLogin = async (email, password) => {
    setBusy(true);
    setError("");
    try {
      const res = await api.login({ email, password });
      await loginWithToken(res);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "login") {
        const res = await api.login({ email: form.email, password: form.password });
        await loginWithToken(res);
        onClose();
      } else if (mode === "register") {
        const res = await api.register({
          email: form.email,
          password: form.password,
          full_name: form.full_name,
          phone: form.phone || null,
          role: form.role,
          store_name: form.role === "seller" ? form.store_name : null,
        });
        await loginWithToken(res);
        onClose();
      } else if (mode === "otp") {
        if (!devOtp) {
          const otpRes = await api.requestOtp({ email: form.email, purpose: "login" });
          setDevOtp(otpRes.dev_otp || "SENT");
          showToast(`OTP generated (TTL 300s): ${otpRes.dev_otp || "check email"}`);
        } else {
          const res = await api.verifyOtp({
            email: form.email,
            code: form.otp_code,
            purpose: "login",
          });
          await loginWithToken(res);
          onClose();
        }
      } else if (mode === "reset") {
        if (!devOtp) {
          const otpRes = await api.requestOtp({ email: form.email, purpose: "password_reset" });
          setDevOtp(otpRes.dev_otp || "SENT");
          showToast(`Reset OTP generated: ${otpRes.dev_otp || "check email"}`);
        } else {
          await api.resetPassword({
            email: form.email,
            code: form.otp_code,
            new_password: form.new_password,
          });
          showToast("Password reset! Sign in with your new password.");
          setDevOtp("");
          setMode("login");
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" style={{ maxWidth: 480 }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2 style={{ margin: 0 }}>
            {mode === "login" ? "Sign In to STYLEHUB" : mode === "register" ? "Create Account" : "OTP Sign In (TTL)"}
          </h2>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <div className="tabs" style={{ marginTop: 14 }}>
          <button className={`tab-btn ${mode === "login" ? "active" : ""}`} onClick={() => setMode("login")}>
            Password
          </button>
          <button className={`tab-btn ${mode === "register" ? "active" : ""}`} onClick={() => setMode("register")}>
            Register
          </button>
          <button className={`tab-btn ${mode === "otp" ? "active" : ""}`} onClick={() => { setDevOtp(""); setMode("otp"); }}>
            OTP
          </button>
          <button className={`tab-btn ${mode === "reset" ? "active" : ""}`} onClick={() => { setDevOtp(""); setMode("reset"); }}>
            Reset
          </button>
        </div>

        {error && (
          <div className="pill danger" style={{ marginBottom: 12, width: "100%", padding: "8px 12px" }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {mode === "register" && (
            <>
              <input
                className="input"
                placeholder="Full Name"
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              />
              <select
                className="select"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                <option value="customer">Customer</option>
                <option value="seller">Seller Partner</option>
                <option value="delivery_agent">Delivery Agent</option>
              </select>
              {form.role === "seller" && (
                <input
                  className="input"
                  placeholder="Store Name"
                  required
                  value={form.store_name}
                  onChange={(e) => setForm({ ...form, store_name: e.target.value })}
                />
              )}
            </>
          )}

          <input
            className="input"
            type="email"
            placeholder="Email address"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />

          {mode !== "otp" && mode !== "reset" && (
            <input
              className="input"
              type="password"
              placeholder="Password (min 6 chars)"
              required
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
            />
          )}

          {(mode === "otp" || mode === "reset") && devOtp && (
            <>
              <div className="pill success">Dev OTP generated: {devOtp}</div>
              <input
                className="input"
                placeholder="Enter 6-digit OTP"
                required
                value={form.otp_code}
                onChange={(e) => setForm({ ...form, otp_code: e.target.value })}
              />
              {mode === "reset" && (
                <input
                  className="input"
                  type="password"
                  placeholder="New Password (min 6 chars)"
                  required
                  value={form.new_password}
                  onChange={(e) => setForm({ ...form, new_password: e.target.value })}
                />
              )}
            </>
          )}

          <button className="btn btn-primary" disabled={busy}>
            {busy
              ? "Please wait..."
              : mode === "login"
              ? "Sign In"
              : mode === "register"
              ? "Create Account"
              : mode === "reset"
              ? devOtp
                ? "Confirm Password Reset"
                : "Send Reset OTP"
              : devOtp
              ? "Verify OTP & Sign In"
              : "Send OTP"}
          </button>
        </form>

        <div style={{ marginTop: 18, paddingTop: 14, borderTop: "1px solid var(--border)" }}>
          <div style={{ fontSize: "0.8rem", color: "var(--muted)", marginBottom: 8 }}>
            Quick Demo Accounts (Seeded in MongoDB):
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              className="btn btn-sm"
              disabled={busy}
              onClick={() => handleDemoLogin("shopper@stylehub.com", "Shopper@123")}
            >
              Customer
            </button>
            <button
              className="btn btn-sm"
              disabled={busy}
              onClick={() => handleDemoLogin("seller@stylehub.com", "Seller@123")}
            >
              Seller
            </button>
            <button
              className="btn btn-sm"
              disabled={busy}
              onClick={() => handleDemoLogin("agent@stylehub.com", "Agent@123")}
            >
              Delivery Agent
            </button>
            <button
              className="btn btn-sm"
              disabled={busy}
              onClick={() => handleDemoLogin("admin@stylehub.com", "Admin@123")}
            >
              Admin
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
