import React, { useEffect, useState } from "react";
import { MailCheck, ShieldCheck, X } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AuthModal({ onClose }) {
  const { loginWithToken, showToast } = useAuth();
  const [mode, setMode] = useState("login"); // login | register | verify_email | otp | reset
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
  const [otpSent, setOtpSent] = useState(false);
  const [devOtp, setDevOtp] = useState("");
  const [emailSentViaSmtp, setEmailSentViaSmtp] = useState(false);
  const [emailCfg, setEmailCfg] = useState(null);
  const [cooldown, setCooldown] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.emailConfig().then(setEmailCfg).catch(() => {});
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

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

  const handleResendOtp = async (purpose) => {
    setBusy(true);
    setError("");
    try {
      const otpRes = await api.requestOtp({ email: form.email, purpose });
      setOtpSent(true);
      setEmailSentViaSmtp(Boolean(otpRes.email_sent));
      setDevOtp(otpRes.dev_otp || "");
      setCooldown(otpRes.cooldown_seconds || 30);
      showToast(otpRes.email_sent ? `OTP sent to ${form.email}` : "New OTP generated");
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
        // Move into accurate Gmail / Email OTP Verification step
        setOtpSent(true);
        setEmailSentViaSmtp(Boolean(res.email_sent));
        setDevOtp(res.dev_otp || "");
        setCooldown(30);
        setMode("verify_email");
        showToast(res.email_sent ? `Verification code sent to ${form.email}` : "Enter 6-digit verification code");
      } else if (mode === "verify_email") {
        const res = await api.verifyOtp({
          email: form.email,
          code: form.otp_code.trim(),
          purpose: "verify_email",
        });
        await loginWithToken(res);
        showToast("Email verified & signed in!");
        onClose();
      } else if (mode === "otp") {
        if (!otpSent) {
          const otpRes = await api.requestOtp({ email: form.email, purpose: "login" });
          setOtpSent(true);
          setEmailSentViaSmtp(Boolean(otpRes.email_sent));
          setDevOtp(otpRes.dev_otp || "");
          setCooldown(otpRes.cooldown_seconds || 30);
          showToast(otpRes.email_sent ? `OTP sent to ${form.email}` : "OTP generated (TTL 300s)");
        } else {
          const res = await api.verifyOtp({
            email: form.email,
            code: form.otp_code.trim(),
            purpose: "login",
          });
          await loginWithToken(res);
          onClose();
        }
      } else if (mode === "reset") {
        if (!otpSent) {
          const otpRes = await api.requestOtp({ email: form.email, purpose: "password_reset" });
          setOtpSent(true);
          setEmailSentViaSmtp(Boolean(otpRes.email_sent));
          setDevOtp(otpRes.dev_otp || "");
          setCooldown(otpRes.cooldown_seconds || 30);
          showToast(otpRes.email_sent ? `Reset OTP sent to ${form.email}` : "Reset OTP generated");
        } else {
          await api.resetPassword({
            email: form.email,
            code: form.otp_code.trim(),
            new_password: form.new_password,
          });
          showToast("Password reset! Sign in with your new password.");
          setOtpSent(false);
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
            {mode === "login"
              ? "Sign In to STYLEHUB"
              : mode === "register"
              ? "Create Account"
              : mode === "verify_email"
              ? "Verify Your Gmail / Email"
              : mode === "reset"
              ? "Reset Password via OTP"
              : "OTP Sign In (TTL)"}
          </h2>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        {emailCfg && (
          <div style={{ marginTop: 8 }}>
            <span className={`pill ${emailCfg.smtp_configured ? "success" : "warning"}`}>
              <MailCheck size={12} />
              {emailCfg.smtp_configured
                ? "Gmail SMTP Delivery Active"
                : "Dev OTP Mode (add SMTP_USER & SMTP_PASSWORD in backend/.env for real Gmail delivery)"}
            </span>
          </div>
        )}

        {mode !== "verify_email" && (
          <div className="tabs" style={{ marginTop: 14 }}>
            <button className={`tab-btn ${mode === "login" ? "active" : ""}`} onClick={() => { setError(""); setMode("login"); }}>
              Password
            </button>
            <button className={`tab-btn ${mode === "register" ? "active" : ""}`} onClick={() => { setError(""); setMode("register"); }}>
              Register
            </button>
            <button className={`tab-btn ${mode === "otp" ? "active" : ""}`} onClick={() => { setError(""); setOtpSent(false); setDevOtp(""); setMode("otp"); }}>
              OTP
            </button>
            <button className={`tab-btn ${mode === "reset" ? "active" : ""}`} onClick={() => { setError(""); setOtpSent(false); setDevOtp(""); setMode("reset"); }}>
              Reset
            </button>
          </div>
        )}

        {error && (
          <div className="pill danger" style={{ marginBottom: 12, width: "100%", padding: "8px 12px" }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: mode === "verify_email" ? 14 : 0 }}>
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
            placeholder="Gmail / Email address"
            required
            disabled={mode === "verify_email"}
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />

          {(mode === "login" || mode === "register") && (
            <input
              className="input"
              type="password"
              placeholder="Password (min 6 chars)"
              required
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
            />
          )}

          {(mode === "verify_email" || ((mode === "otp" || mode === "reset") && otpSent)) && (
            <>
              {emailSentViaSmtp ? (
                <div className="pill success">
                  <ShieldCheck size={13} /> 6-digit OTP sent to {form.email} (valid 5 min)
                </div>
              ) : devOtp ? (
                <div className="pill success">Dev Preview OTP: {devOtp}</div>
              ) : null}

              <input
                className="input"
                placeholder="Enter 6-digit OTP"
                inputMode="numeric"
                pattern="[0-9]{4,8}"
                maxLength={6}
                required
                value={form.otp_code}
                onChange={(e) => setForm({ ...form, otp_code: e.target.value.replace(/\D/g, "") })}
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
              <button
                type="button"
                className="btn btn-sm"
                disabled={busy || cooldown > 0}
                onClick={() => handleResendOtp(mode === "verify_email" ? "verify_email" : mode === "reset" ? "password_reset" : "login")}
              >
                {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
              </button>
            </>
          )}

          <button className="btn btn-primary" disabled={busy}>
            {busy
              ? "Please wait..."
              : mode === "login"
              ? "Sign In"
              : mode === "register"
              ? "Register & Send Gmail OTP"
              : mode === "verify_email"
              ? "Verify Gmail & Complete Sign Up"
              : mode === "reset"
              ? otpSent
                ? "Confirm Password Reset"
                : "Send Reset OTP"
              : otpSent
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
