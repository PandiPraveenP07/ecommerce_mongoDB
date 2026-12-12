import React, { useEffect, useState } from "react";
import { Award, Gavel, ShieldCheck, X, Zap } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import PaymentGatewayModal from "./PaymentGatewayModal";

function formatRemaining(endsAt) {
  const diff = new Date(endsAt).getTime() - Date.now();
  if (diff <= 0) return "Ended";
  const hrs = Math.floor(diff / 3600000);
  const mins = Math.floor((diff % 3600000) / 60000);
  const secs = Math.floor((diff % 60000) / 1000);
  return `${String(hrs).padStart(2, "0")}h ${String(mins).padStart(2, "0")}m ${String(secs).padStart(2, "0")}s`;
}

export default function AuctionDetailModal({ auctionId, onClose, onRequireAuth, onOrderCreated }) {
  const { user, refreshUserData, showToast } = useAuth();
  const [auction, setAuction] = useState(null);
  const [bidAmount, setBidAmount] = useState("");
  const [countdown, setCountdown] = useState("");
  const [addresses, setAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("upi");
  const [busy, setBusy] = useState(false);
  const [gatewaySession, setGatewaySession] = useState(null);

  const loadAuction = async () => {
    try {
      const data = await api.getAuction(auctionId);
      setAuction(data);
      setBidAmount(String(data.min_next_bid));
      setCountdown(formatRemaining(data.ends_at));
    } catch (err) {
      showToast(err.message);
    }
  };

  useEffect(() => {
    loadAuction();
    if (user) {
      api
        .listAddresses()
        .then((list) => {
          setAddresses(list);
          if (list.length) setSelectedAddressId(list[0]._id);
        })
        .catch(() => {});
    }
  }, [auctionId, user]);

  useEffect(() => {
    if (!auction?.ends_at) return;
    const id = setInterval(() => setCountdown(formatRemaining(auction.ends_at)), 1000);
    return () => clearInterval(id);
  }, [auction?.ends_at]);

  const handlePlaceBid = async (amountToBid) => {
    if (!user) return onRequireAuth();
    setBusy(true);
    try {
      const updated = await api.placeBid(auctionId, Number(amountToBid));
      setAuction(updated);
      setBidAmount(String(updated.min_next_bid));
      showToast(`Bid of ₹${Number(amountToBid).toLocaleString()} accepted!`);
    } catch (err) {
      showToast(err.message);
      await loadAuction();
    } finally {
      setBusy(false);
    }
  };

  const handleSettlement = async (buyNow) => {
    if (!user) return onRequireAuth();
    if (!selectedAddressId) {
      showToast("Add a shipping address in Profile/Checkout first");
      return;
    }
    setBusy(true);
    try {
      const session = await api.initiatePayment({
        address_id: selectedAddressId,
        payment_method: paymentMethod,
        auction_id: auctionId,
        buy_now: buyNow,
      });
      setGatewaySession(session);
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
          showToast(`Vault Lot Secured! Order ${order.order_number}`);
          onOrderCreated(order);
        }}
        onCancel={async () => {
          setGatewaySession(null);
          await loadAuction();
        }}
      />
    );
  }

  if (!auction) {
    return (
      <div className="modal-backdrop" onClick={onClose}>
        <div className="modal" onClick={(e) => e.stopPropagation()}>Loading lot...</div>
      </div>
    );
  }

  const isLeader = user && auction.highest_bidder_id === user._id;
  const isEnded = auction.status === "ended" || countdown === "Ended";
  const canClaimWin = isEnded && auction.status !== "settled" && isLeader && auction.reserve_met;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" style={{ maxWidth: 860 }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <span className="pill" style={{ background: "#1b1917", color: "#fff" }}>
              {auction.product?.edition_number || "Limited Vault Lot"}
            </span>
            {auction.product?.authenticity_certificate && (
              <span className="pill success">
                <ShieldCheck size={13} /> {auction.product.authenticity_certificate}
              </span>
            )}
            <span className={`pill ${auction.status === "live" && !isEnded ? "success" : "warning"}`}>
              {isEnded ? auction.status.toUpperCase() : `LIVE • ${countdown}`}
            </span>
          </div>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <div className="grid-2" style={{ gap: 22 }}>
          <div>
            <img
              src={auction.product?.images?.[0]}
              alt={auction.title}
              style={{ width: "100%", borderRadius: 12, objectFit: "cover", maxHeight: 380 }}
            />
            <p style={{ color: "var(--muted)", fontSize: "0.88rem", lineHeight: 1.55, marginTop: 12 }}>
              {auction.vault_story || auction.product?.description}
            </p>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <h2 style={{ margin: 0, fontSize: "1.8rem" }}>{auction.title}</h2>

            <div className="card" style={{ background: "var(--surface-alt)", padding: 14 }}>
              <div className="grid-2">
                <div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                    {auction.bid_count > 0 ? "Current Highest Bid" : "Opening Bid"}
                  </div>
                  <div style={{ fontSize: "1.55rem", fontWeight: 700 }}>
                    ₹{Number(auction.bid_count > 0 ? auction.current_bid : auction.starting_bid).toLocaleString()}
                  </div>
                </div>
                <div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Bids &amp; Reserve</div>
                  <div style={{ fontWeight: 600, marginTop: 4 }}>
                    {auction.bid_count} bids •{" "}
                    <span style={{ color: auction.reserve_met ? "var(--success)" : "var(--warning)" }}>
                      {auction.reserve_met ? "Reserve Met" : "Reserve Not Met"}
                    </span>
                  </div>
                </div>
              </div>
              {auction.highest_bidder_name && (
                <div style={{ marginTop: 8, fontSize: "0.83rem" }}>
                  Leader: <strong>{auction.highest_bidder_name}</strong>{" "}
                  {isLeader && <span className="pill success">You are leading</span>}
                </div>
              )}
            </div>

            {auction.status === "live" && !isEnded && (
              <div className="card" style={{ padding: 14 }}>
                <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: 8 }}>
                  Minimum next bid: <strong>₹{Number(auction.min_next_bid).toLocaleString()}</strong> (Anti-sniping +2m active)
                </div>

                <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
                  {[1, 2, 5].map((mult) => {
                    const target = auction.min_next_bid + (mult - 1) * auction.min_increment;
                    return (
                      <button
                        key={mult}
                        className="btn btn-sm"
                        disabled={busy || isLeader}
                        onClick={() => handlePlaceBid(target)}
                      >
                        Bid ₹{Number(target).toLocaleString()}
                      </button>
                    );
                  })}
                </div>

                <div style={{ display: "flex", gap: 8 }}>
                  <input
                    type="number"
                    className="input"
                    min={auction.min_next_bid}
                    value={bidAmount}
                    onChange={(e) => setBidAmount(e.target.value)}
                  />
                  <button
                    className="btn btn-primary"
                    disabled={busy || isLeader}
                    onClick={() => handlePlaceBid(bidAmount)}
                  >
                    <Gavel size={15} /> Place Bid
                  </button>
                </div>
              </div>
            )}

            {(auction.buy_now_price && auction.status === "live" && !isEnded) || canClaimWin ? (
              <div className="card" style={{ padding: 14, borderColor: "var(--accent)" }}>
                <strong style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Zap size={15} color="#b07d4f" />
                  {canClaimWin
                    ? `Claim Winning Lot (₹${Number(auction.current_bid).toLocaleString()})`
                    : `Instant Buy Now (₹${Number(auction.buy_now_price).toLocaleString()})`}
                </strong>
                {user ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 8 }}>
                    <select
                      className="select"
                      value={selectedAddressId}
                      onChange={(e) => setSelectedAddressId(e.target.value)}
                    >
                      {addresses.length === 0 && <option value="">No saved address — add in Checkout</option>}
                      {addresses.map((a) => (
                        <option key={a._id} value={a._id}>
                          {a.label}: {a.line1}, {a.city}
                        </option>
                      ))}
                    </select>
                    <div style={{ display: "flex", gap: 8 }}>
                      <select
                        className="select"
                        value={paymentMethod}
                        onChange={(e) => setPaymentMethod(e.target.value)}
                      >
                        <option value="card">Card</option>
                        <option value="upi">UPI</option>
                        <option value="netbanking">Net Banking</option>
                      </select>
                      <button
                        className="btn btn-accent"
                        disabled={busy || !selectedAddressId}
                        onClick={() => handleSettlement(!canClaimWin)}
                      >
                        {canClaimWin ? "Settle & Pay" : "Buy Now"}
                      </button>
                    </div>
                  </div>
                ) : (
                  <button className="btn btn-primary btn-sm" style={{ marginTop: 8 }} onClick={onRequireAuth}>
                    Sign in to Buy Now or Bid
                  </button>
                )}
              </div>
            ) : null}

            <div className="card" style={{ padding: 14 }}>
              <strong style={{ fontSize: "0.88rem" }}>
                <Award size={14} /> Immutable Bid Ledger ({auction.recent_bids?.length || 0})
              </strong>
              <div style={{ maxHeight: 150, overflowY: "auto", marginTop: 8 }}>
                {!auction.recent_bids?.length ? (
                  <div style={{ color: "var(--muted)", fontSize: "0.83rem" }}>No bids placed yet — open the bidding!</div>
                ) : (
                  auction.recent_bids.map((b) => (
                    <div
                      key={b._id}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        padding: "5px 0",
                        borderBottom: "1px solid var(--surface-alt)",
                        fontSize: "0.83rem",
                      }}
                    >
                      <span>{b.bidder_name}</span>
                      <strong>₹{Number(b.amount).toLocaleString()}</strong>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
