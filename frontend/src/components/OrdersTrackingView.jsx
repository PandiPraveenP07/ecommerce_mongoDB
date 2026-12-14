import React, { useEffect, useState } from "react";
import { MapPin, Receipt, RotateCcw, Search, Truck } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import LocationMapEmbed from "./LocationMapEmbed";

export default function OrdersTrackingView() {
  const { showToast, refreshUserData } = useAuth();
  const [orders, setOrders] = useState([]);
  const [returns, setReturns] = useState([]);
  const [selectedShipment, setSelectedShipment] = useState(null);
  const [selectedReceipt, setSelectedReceipt] = useState(null);
  const [trackingQuery, setTrackingQuery] = useState("");
  const [returnTarget, setReturnTarget] = useState(null);
  const [returnReason, setReturnReason] = useState("");
  const [routeFromCourier, setRouteFromCourier] = useState(false);

  const loadOrders = async () => {
    try {
      const [ord, rets] = await Promise.all([api.listOrders(), api.listReturns()]);
      setOrders(ord);
      setReturns(rets);
    } catch (err) {
      showToast(err.message);
    }
  };

  useEffect(() => {
    loadOrders();
  }, []);

  const viewShipment = async (orderId) => {
    try {
      const s = await api.getShipmentByOrder(orderId);
      setSelectedShipment(s);
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleTrackByNumber = async (e) => {
    e.preventDefault();
    if (!trackingQuery.trim()) return;
    try {
      const s = await api.trackShipment(trackingQuery.trim());
      setSelectedShipment(s);
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleCancelOrder = async (orderId) => {
    try {
      await api.updateOrderStatus(orderId, { status: "cancelled", note: "Cancelled by customer" });
      showToast("Order cancelled & inventory restored atomically");
      await loadOrders();
      await refreshUserData();
    } catch (err) {
      showToast(err.message);
    }
  };

  const submitReturn = async (e) => {
    e.preventDefault();
    try {
      await api.createReturn({
        order_id: returnTarget.orderId,
        product_id: returnTarget.productId,
        reason: returnReason,
      });
      setReturnTarget(null);
      setReturnReason("");
      showToast("Return request submitted");
      await loadOrders();
    } catch (err) {
      showToast(err.message);
    }
  };

  return (
    <div className="container" style={{ padding: "24px 20px 60px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, marginBottom: 18 }}>
        <h1 style={{ margin: 0 }}>Orders &amp; Live Delivery Tracking</h1>
        <form onSubmit={handleTrackByNumber} style={{ display: "flex", gap: 8 }}>
          <input
            className="input"
            placeholder="Tracking # (e.g. TRK-SH1001)"
            value={trackingQuery}
            onChange={(e) => setTrackingQuery(e.target.value)}
            style={{ width: 220 }}
          />
          <button className="btn btn-primary btn-sm">
            <Search size={14} /> Track
          </button>
        </form>
      </div>

      {selectedShipment && (
        <div className="card" style={{ marginBottom: 20, borderColor: "var(--accent)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Truck size={18} color="#b07d4f" />
              <strong>Tracking {selectedShipment.tracking_number}</strong>
              <span className="pill success">{selectedShipment.status}</span>
            </div>
            <button className="btn btn-sm" onClick={() => setSelectedShipment(null)}>Close</button>
          </div>
          {selectedShipment.destination_address && (
            <div style={{ fontSize: "0.84rem", color: "var(--muted)", marginTop: 6 }}>
              <MapPin size={13} style={{ verticalAlign: "middle" }} /> Destination:{" "}
              <strong>{selectedShipment.destination_address.recipient_name}</strong> —{" "}
              {selectedShipment.destination_address.line1}, {selectedShipment.destination_address.city}{" "}
              {selectedShipment.destination_address.state} {selectedShipment.destination_address.postal_code}
            </div>
          )}
          {selectedShipment.current_location?.coordinates && (
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginTop: 6 }}>
              <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>
                <MapPin size={13} style={{ verticalAlign: "middle" }} /> Live Courier GPS (2dsphere):{" "}
                {selectedShipment.current_location.coordinates[1].toFixed(4)},{" "}
                {selectedShipment.current_location.coordinates[0].toFixed(4)}
                {selectedShipment.distance_km !== null && selectedShipment.distance_km !== undefined
                  ? ` • ${selectedShipment.distance_km} km from destination (~${selectedShipment.eta_minutes} min ETA)`
                  : ""}
              </div>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setRouteFromCourier((v) => !v)}
              >
                {routeFromCourier ? "Switch Origin: My Current Location" : "Switch Origin: Courier GPS"}
              </button>
            </div>
          )}
          {(selectedShipment.destination_location?.coordinates ||
            selectedShipment.destination_address ||
            selectedShipment.current_location?.coordinates) && (
            <LocationMapEmbed
              lat={
                selectedShipment.destination_location?.coordinates?.[1] ??
                selectedShipment.current_location?.coordinates?.[1]
              }
              lng={
                selectedShipment.destination_location?.coordinates?.[0] ??
                selectedShipment.current_location?.coordinates?.[0]
              }
              originLat={selectedShipment.current_location?.coordinates?.[1]}
              originLng={selectedShipment.current_location?.coordinates?.[0]}
              originLabel="Courier GPS"
              destinationAddress={selectedShipment.destination_address}
              useDeviceOrigin={!routeFromCourier}
              preferExplicitOrigin={routeFromCourier}
              directionMode={true}
              title={
                selectedShipment.destination_address
                  ? "Delivery Route to Destination"
                  : "Live Courier Location"
              }
              distanceKm={selectedShipment.distance_km}
              etaMinutes={selectedShipment.eta_minutes}
            />
          )}
          <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 6 }}>
            {(selectedShipment.events || []).map((ev, idx) => (
              <div key={idx} style={{ fontSize: "0.85rem", paddingLeft: 10, borderLeft: "2px solid var(--accent)" }}>
                <strong>{ev.status}</strong> — {ev.note}
                <span style={{ color: "var(--muted)", marginLeft: 8, fontSize: "0.78rem" }}>
                  {new Date(ev.timestamp).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {orders.length === 0 ? (
        <div className="card">No orders placed yet.</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {orders.map((order) => (
            <div key={order._id} className="card">
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
                <div>
                  <strong>{order.order_number}</strong>
                  <span style={{ marginLeft: 10, fontSize: "0.82rem", color: "var(--muted)" }}>
                    {new Date(order.created_at).toLocaleString()}
                  </span>
                </div>
                <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                  <span className="pill">{order.status}</span>
                  <span className="pill success">Pay: {order.payment_status}</span>
                  <strong>₹{Number(order.total_amount).toLocaleString()}</strong>
                </div>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {order.items.map((it) => (
                  <div key={it.product_id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.88rem" }}>
                    <span>{it.qty}x {it.name} ({it.sku})</span>
                    <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <span>₹{Number(it.subtotal).toLocaleString()}</span>
                      <button
                        className="btn btn-sm"
                        onClick={() => setReturnTarget({ orderId: order._id, productId: it.product_id, name: it.name })}
                      >
                        <RotateCcw size={13} /> Return
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ display: "flex", gap: 8, marginTop: 12, flexWrap: "wrap" }}>
                <button className="btn btn-sm" onClick={() => viewShipment(order._id)}>
                  <Truck size={14} /> Track Shipment
                </button>
                <button
                  className="btn btn-sm"
                  onClick={async () => {
                    try {
                      const pay = await api.getPaymentByOrder(order._id);
                      setSelectedReceipt({ order, pay });
                    } catch (err) {
                      showToast(err.message);
                    }
                  }}
                >
                  <Receipt size={14} /> Payment Receipt
                </button>
                {["awaiting_payment", "pending", "confirmed", "processing"].includes(order.status) && (
                  <button className="btn btn-sm btn-danger" onClick={() => handleCancelOrder(order._id)}>
                    Cancel Order
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {returns.length > 0 && (
        <div style={{ marginTop: 28 }}>
          <h2>Return Requests</h2>
          <div className="card">
            <table className="table">
              <thead>
                <tr>
                  <th>Return ID</th>
                  <th>Reason</th>
                  <th>Refund</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {returns.map((r) => (
                  <tr key={r._id}>
                    <td>{r._id.slice(-6)}</td>
                    <td>{r.reason}</td>
                    <td>₹{Number(r.refund_amount).toLocaleString()}</td>
                    <td><span className="pill">{r.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {selectedReceipt && (
        <div className="modal-backdrop" onClick={() => setSelectedReceipt(null)}>
          <div className="modal" style={{ maxWidth: 460 }} onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>Payment Receipt — {selectedReceipt.order.order_number}</h3>
            <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: "0.88rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Gateway</span><strong>{selectedReceipt.pay.gateway || "sandbox"}</strong>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Method</span><strong>{selectedReceipt.pay.method.toUpperCase()}</strong>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Status</span><span className="pill success">{selectedReceipt.pay.status}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Transaction Ref</span><strong>{selectedReceipt.pay.provider_ref || "Pending COD"}</strong>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Subtotal</span><span>₹{Number(selectedReceipt.order.subtotal).toLocaleString()}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Tax (8% GST)</span><span>₹{Number(selectedReceipt.order.tax_amount).toLocaleString()}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", borderTop: "1px solid var(--border)", paddingTop: 8 }}>
                <strong>Total Paid</strong><strong>₹{Number(selectedReceipt.pay.amount).toLocaleString()}</strong>
              </div>
            </div>
            <button className="btn btn-primary btn-sm" style={{ marginTop: 12 }} onClick={() => setSelectedReceipt(null)}>
              Close
            </button>
          </div>
        </div>
      )}

      {returnTarget && (
        <div className="modal-backdrop" onClick={() => setReturnTarget(null)}>
          <div className="modal" style={{ maxWidth: 440 }} onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>Return: {returnTarget.name}</h3>
            <form onSubmit={submitReturn} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <textarea
                className="textarea"
                rows={3}
                required
                minLength={5}
                placeholder="Reason for return..."
                value={returnReason}
                onChange={(e) => setReturnReason(e.target.value)}
              />
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn btn-primary">Submit Return</button>
                <button type="button" className="btn" onClick={() => setReturnTarget(null)}>Cancel</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
