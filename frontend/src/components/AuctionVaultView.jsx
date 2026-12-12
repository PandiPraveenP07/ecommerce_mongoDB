import React, { useEffect, useState } from "react";
import { Gavel, ShieldCheck, Timer, Trophy } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import AuctionDetailModal from "./AuctionDetailModal";

function CountdownChip({ endsAt, status }) {
  const [label, setLabel] = useState("");

  useEffect(() => {
    const update = () => {
      if (status !== "live") {
        setLabel(status.toUpperCase());
        return;
      }
      const diff = new Date(endsAt).getTime() - Date.now();
      if (diff <= 0) {
        setLabel("ENDED");
        return;
      }
      const h = Math.floor(diff / 3600000);
      const m = Math.floor((diff % 3600000) / 60000);
      const s = Math.floor((diff % 60000) / 1000);
      setLabel(`${h}h ${String(m).padStart(2, "0")}m ${String(s).padStart(2, "0")}s`);
    };
    update();
    const t = setInterval(update, 1000);
    return () => clearInterval(t);
  }, [endsAt, status]);

  return (
    <span className={`pill ${status === "live" && label !== "ENDED" ? "success" : "warning"}`}>
      <Timer size={12} /> {label}
    </span>
  );
}

export default function AuctionVaultView({ onRequireAuth, onOrderCreated }) {
  const { user, showToast } = useAuth();
  const [auctions, setAuctions] = useState([]);
  const [myBids, setMyBids] = useState([]);
  const [filter, setFilter] = useState("");
  const [selectedId, setSelectedId] = useState(null);

  const loadVault = async () => {
    try {
      const list = await api.listAuctions(filter || undefined);
      setAuctions(list);
      if (user) {
        api.myBids().then(setMyBids).catch(() => {});
      }
    } catch (err) {
      showToast(err.message);
    }
  };

  useEffect(() => {
    loadVault();
  }, [filter, user]);

  return (
    <div className="container" style={{ paddingBottom: 60 }}>
      <section className="vault-hero">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <span className="live-dot" />
            <span style={{ fontSize: "0.78rem", letterSpacing: "0.1em", textTransform: "uppercase", color: "#e8c8a2", fontWeight: 700 }}>
              STYLEHUB Collector Vault • Live Atomic Auctions
            </span>
          </div>
          <h1 style={{ margin: "0 0 8px", fontSize: "2.4rem" }}>
            Limited-Edition &amp; Archive Bidding
          </h1>
          <p style={{ margin: 0, color: "rgba(255,255,255,0.82)", maxWidth: 620 }}>
            Numbered haute-couture runs, tourbillon horology, and runway archives. Every bid is
            validated atomically in MongoDB with anti-sniping extensions and serialized authenticity certificates.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className={`tab-btn ${filter === "" ? "active" : ""}`} onClick={() => setFilter("")}>
            All Lots
          </button>
          <button className={`tab-btn ${filter === "live" ? "active" : ""}`} onClick={() => setFilter("live")}>
            Live Now
          </button>
          <button className={`tab-btn ${filter === "settled" ? "active" : ""}`} onClick={() => setFilter("settled")}>
            Settled
          </button>
        </div>
      </section>

      {auctions.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: 48 }}>
          <h3 style={{ marginTop: 0 }}>No active auctions in The Vault yet</h3>
          <p style={{ color: "var(--muted)", maxWidth: 480, margin: "8px auto 0" }}>
            Limited-edition and high-value auction lots appear here only after a{" "}
            <strong>Seller</strong> lists them from their Seller Hub.
          </p>
        </div>
      ) : (
        <div className="vault-grid">
          {auctions.map((lot) => {
          const isLeader = user && lot.highest_bidder_id === user._id;
          return (
            <article key={lot._id} className="vault-card">
              <div className="product-img-wrap" style={{ aspectRatio: "16 / 11" }} onClick={() => setSelectedId(lot._id)}>
                <img src={lot.product?.images?.[0]} alt={lot.title} />
                <span className="vault-badge">{lot.product?.edition_number || "VAULT LOT"}</span>
                {lot.product?.authenticity_certificate && (
                  <span className="stock-chip" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                    <ShieldCheck size={12} color="#1f7a55" /> Authenticated
                  </span>
                )}
              </div>
              <div className="product-body" style={{ padding: 16 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                  <CountdownChip endsAt={lot.ends_at} status={lot.status} />
                  <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{lot.bid_count} bids</span>
                </div>

                <h3 style={{ margin: "4px 0 0", fontSize: "1.25rem", cursor: "pointer" }} onClick={() => setSelectedId(lot._id)}>
                  {lot.title}
                </h3>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginTop: 4 }}>
                  <div>
                    <div style={{ fontSize: "0.74rem", color: "var(--muted)" }}>
                      {lot.bid_count > 0 ? "Current Bid" : "Starting Bid"}
                    </div>
                    <strong style={{ fontSize: "1.25rem" }}>
                      ₹{Number(lot.bid_count > 0 ? lot.current_bid : lot.starting_bid).toLocaleString()}
                    </strong>
                  </div>
                  {lot.buy_now_price && (
                    <div style={{ textAlign: "right" }}>
                      <div style={{ fontSize: "0.74rem", color: "var(--muted)" }}>Buy Now</div>
                      <strong style={{ color: "var(--accent-dark)" }}>
                        ₹{Number(lot.buy_now_price).toLocaleString()}
                      </strong>
                    </div>
                  )}
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.78rem" }}>
                  <span style={{ color: lot.reserve_met ? "var(--success)" : "var(--warning)", fontWeight: 600 }}>
                    {lot.reserve_met ? "Reserve Met" : "Reserve Pending"}
                  </span>
                  {isLeader && <span className="pill success"><Trophy size={11} /> Leading</span>}
                </div>

                <button
                  className="btn btn-primary"
                  style={{ marginTop: "auto" }}
                  onClick={() => setSelectedId(lot._id)}
                >
                  <Gavel size={15} />
                  {lot.status === "live" ? "Enter Bidding Room" : "Inspect Lot"}
                </button>
              </div>
            </article>
          );
        })}
        </div>
      )}

      {user && myBids.length > 0 && (
        <div className="card" style={{ marginTop: 28 }}>
          <h3 style={{ marginTop: 0 }}>My Recent Vault Bids</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Bid Amount</th>
                <th>Timestamp</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {myBids.slice(0, 8).map((b) => (
                <tr key={b._id}>
                  <td><strong>₹{Number(b.amount).toLocaleString()}</strong></td>
                  <td>{new Date(b.created_at).toLocaleString()}</td>
                  <td>
                    <button className="btn btn-sm" onClick={() => setSelectedId(b.auction_id)}>
                      View Lot
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selectedId && (
        <AuctionDetailModal
          auctionId={selectedId}
          onClose={() => {
            setSelectedId(null);
            loadVault();
          }}
          onRequireAuth={() => {
            setSelectedId(null);
            onRequireAuth();
          }}
          onOrderCreated={(order) => {
            setSelectedId(null);
            onOrderCreated(order);
          }}
        />
      )}
    </div>
  );
}
