import React, { useEffect, useRef, useState } from "react";
import { CheckCircle2, LocateFixed, MapPin, Navigation, Radio, Route, Truck } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import LocationMapEmbed from "./LocationMapEmbed";

const HUB_PRESETS = [
  { name: "Indiranagar Hub", lat: 12.9784, lng: 77.6408 },
  { name: "Koramangala Hub", lat: 12.9352, lng: 77.6245 },
  { name: "Whitefield Hub", lat: 12.9698, lng: 77.7499 },
  { name: "MG Road Hub", lat: 12.9756, lng: 77.6066 },
];

export default function DeliveryAgentHomeView() {
  const { user, showToast } = useAuth();
  const [agent, setAgent] = useState(null);
  const [shipments, setShipments] = useState([]);
  const [nearbyAgents, setNearbyAgents] = useState([]);
  const [coords, setCoords] = useState({ lat: 12.9716, lng: 77.5946 });
  const [gpsCaptured, setGpsCaptured] = useState(false);
  const [filterStatus, setFilterStatus] = useState("nearest"); // nearest | active | delivered | all
  const [autoTrack, setAutoTrack] = useState(false);
  const [expandedMapId, setExpandedMapId] = useState(null);
  const [showAgentMap, setShowAgentMap] = useState(true);
  const watchIdRef = useRef(null);

  const loadDispatch = async () => {
    try {
      const [meAgent, ships] = await Promise.all([
        api.myDeliveryAgent().catch(() => null),
        filterStatus === "nearest" ? api.myDeliveryRoute() : api.listShipments(),
      ]);
      setAgent(meAgent);
      if (meAgent?.current_location?.coordinates) {
        setCoords({
          lat: meAgent.current_location.coordinates[1],
          lng: meAgent.current_location.coordinates[0],
        });
      }
      setShipments(ships);
      if (ships.length > 0 && !expandedMapId) {
        setExpandedMapId(ships[0]._id);
      }
    } catch (err) {
      showToast(err.message);
    }
  };

  useEffect(() => {
    loadDispatch();
  }, [user?._id, filterStatus]);

  useEffect(() => {
    if (!autoTrack) {
      if (watchIdRef.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchIdRef.current);
        watchIdRef.current = null;
      }
      return;
    }
    if (!navigator.geolocation) {
      showToast("Browser/device GPS is unavailable on this device");
      setAutoTrack(false);
      return;
    }
    watchIdRef.current = navigator.geolocation.watchPosition(
      async (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lng = Number(pos.coords.longitude.toFixed(6));
        setCoords({ lat, lng });
        setGpsCaptured(true);
        try {
          const updated = await api.updateMyAgentLocation({ lat, lng });
          setAgent(updated);
        } catch {
          // ignore transient background update error
        }
      },
      (err) => {
        showToast(`GPS tracking error: ${err.message}`);
        setAutoTrack(false);
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 10000 }
    );
    return () => {
      if (watchIdRef.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchIdRef.current);
      }
    };
  }, [autoTrack]);

  const toggleAvailability = async () => {
    if (!agent) return;
    try {
      const updated = await api.updateDeliveryAgent(agent._id, { is_available: !agent.is_available });
      setAgent(updated);
      showToast(updated.is_available ? "You are now AVAILABLE for dispatch" : "Marked OFFLINE");
    } catch (err) {
      showToast(err.message);
    }
  };

  const broadcastGps = async (latVal = coords.lat, lngVal = coords.lng) => {
    try {
      const updated = await api.updateMyAgentLocation({ lat: Number(latVal), lng: Number(lngVal) });
      setAgent(updated);
      setCoords({ lat: Number(latVal), lng: Number(lngVal) });
      setGpsCaptured(true);
      showToast("Live 2dsphere GPS synced to shipments & customers");
      await loadDispatch();
    } catch (err) {
      showToast(err.message);
    }
  };

  const useDeviceGpsOnce = () => {
    if (!navigator.geolocation) {
      showToast("Geolocation is not supported by this browser");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        broadcastGps(pos.coords.latitude.toFixed(6), pos.coords.longitude.toFixed(6));
      },
      (err) => showToast(`Could not read device GPS: ${err.message}`),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const advanceShipment = async (shipmentId, status) => {
    try {
      await api.updateShipmentStatus(shipmentId, {
        status,
        note: `Marked ${status.replace("_", " ")} by ${user.full_name}`,
        lat: Number(coords.lat),
        lng: Number(coords.lng),
        delivery_agent_id: agent?._id || null,
      });
      showToast(`Shipment updated to ${status}`);
      await loadDispatch();
    } catch (err) {
      showToast(err.message);
    }
  };

  const runNearbyRadar = async () => {
    try {
      const res = await api.findNearbyAgents(Number(coords.lat), Number(coords.lng), 30);
      setNearbyAgents(res);
      showToast(`Found ${res.length} nearby couriers via MongoDB $geoNear`);
    } catch (err) {
      showToast(err.message);
    }
  };

  const filteredShipments = shipments.filter((s) => {
    if (filterStatus === "nearest") return !["delivered", "returned"].includes(s.status);
    if (filterStatus === "active") return !["delivered", "returned"].includes(s.status);
    if (filterStatus === "delivered") return s.status === "delivered";
    return true;
  });

  return (
    <div className="container" style={{ paddingBottom: 60 }}>
      <section className="hero" style={{ background: "linear-gradient(125deg, #13222e 0%, #1f3b4d 60%, #2b6777 100%)" }}>
        <div>
          <span className="pill" style={{ background: "rgba(255,255,255,0.16)", color: "#fff", borderColor: "rgba(255,255,255,0.28)" }}>
            <Truck size={13} /> DELIVERY LOCATION &amp; ROUTE CONSOLE • MongoDB 2dsphere
          </span>
          <h1>Welcome, {user?.full_name}</h1>
          <p>
            Track customer drop-off locations on live maps, get turn-by-turn Google Maps navigation,
            and broadcast real-time device GPS to sync shipment ETA and distance.
          </p>
        </div>
        {agent && (
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            <span className="pill" style={{ background: "#fff", color: "#161514" }}>
              {agent.vehicle_type.toUpperCase()} • {agent.vehicle_number || "Fleet Unit"}
            </span>
            <button
              className={`btn ${agent.is_available ? "btn-accent" : "btn-danger"}`}
              onClick={toggleAvailability}
            >
              <Radio size={15} />
              {agent.is_available ? "Online & Available" : "Offline (Click to Go Online)"}
            </button>
          </div>
        )}
      </section>

      <div className="grid-4" style={{ marginBottom: 20 }}>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Pending / In-Transit</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700 }}>
            {shipments.filter((s) => !["delivered", "returned"].includes(s.status)).length}
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Delivered Total</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700, color: "var(--success)" }}>
            {shipments.filter((s) => s.status === "delivered").length}
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Courier Rating</div>
          <div style={{ fontSize: "1.55rem", fontWeight: 700 }}>{agent?.rating_avg ?? 4.9} ★</div>
        </div>
        <div className="card">
          <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>My Live GPS</div>
          <div style={{ fontSize: "0.95rem", fontWeight: 700, marginTop: 4 }}>
            {Number(coords.lat).toFixed(4)}, {Number(coords.lng).toFixed(4)}
          </div>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 22 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
          <h3 style={{ margin: 0 }}><Navigation size={16} /> Live GPS Tracker &amp; Fleet Radar ($geoNear)</h3>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn btn-primary btn-sm" onClick={useDeviceGpsOnce}>
              <LocateFixed size={14} /> Use My Real GPS
            </button>
            <button
              className={`btn btn-sm ${autoTrack ? "btn-accent" : ""}`}
              onClick={() => setAutoTrack((v) => !v)}
            >
              <Radio size={14} /> {autoTrack ? "Auto-Tracking ON" : "Start Auto-Track"}
            </button>
            <button className="btn btn-sm" onClick={() => setShowAgentMap((v) => !v)}>
              {showAgentMap ? "Hide My Map" : "Show My Map"}
            </button>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginBottom: 12 }}>
          <input type="number" step="0.0001" className="input" style={{ width: 135 }} value={coords.lat} onChange={(e) => setCoords({ ...coords, lat: e.target.value })} />
          <input type="number" step="0.0001" className="input" style={{ width: 135 }} value={coords.lng} onChange={(e) => setCoords({ ...coords, lng: e.target.value })} />
          <button className="btn btn-sm" onClick={() => broadcastGps()}>Update Manual GPS</button>
          <button className="btn btn-sm" onClick={runNearbyRadar}><MapPin size={14} /> Scan Nearby Fleet</button>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {HUB_PRESETS.map((h) => (
            <button key={h.name} className="pill" style={{ cursor: "pointer" }} onClick={() => broadcastGps(h.lat, h.lng)}>
              Move to {h.name}
            </button>
          ))}
        </div>

        {nearbyAgents.length > 0 && (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
            {nearbyAgents.map((a) => (
              <span key={a._id} className="pill success">
                {a.vehicle_type} ({a.vehicle_number || "Agent"}) — {Math.round(a.distance_meters || 0)}m away
              </span>
            ))}
          </div>
        )}

        {showAgentMap && (
          <LocationMapEmbed
            lat={coords.lat}
            lng={coords.lng}
            title="My Current Courier Location"
          />
        )}
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
        <h2 style={{ margin: 0 }}><Route size={18} /> Delivery Locations &amp; Route</h2>
        <div className="tabs" style={{ marginBottom: 0 }}>
          <button className={`tab-btn ${filterStatus === "nearest" ? "active" : ""}`} onClick={() => setFilterStatus("nearest")}>Nearest Stops</button>
          <button className={`tab-btn ${filterStatus === "active" ? "active" : ""}`} onClick={() => setFilterStatus("active")}>Active</button>
          <button className={`tab-btn ${filterStatus === "delivered" ? "active" : ""}`} onClick={() => setFilterStatus("delivered")}>Delivered</button>
          <button className={`tab-btn ${filterStatus === "all" ? "active" : ""}`} onClick={() => setFilterStatus("all")}>All</button>
        </div>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        {filteredShipments.length === 0 ? (
          <div className="card">No shipments in this queue.</div>
        ) : (
          filteredShipments.map((s) => {
            const destCoords = s.destination_location?.coordinates;
            const destLng = destCoords?.[0];
            const destLat = destCoords?.[1];
            const isMapOpen = expandedMapId === s._id;

            return (
              <div key={s._id} className="card">
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
                  <div>
                    <strong>{s.tracking_number}</strong>
                    {s.order_number && <span style={{ marginLeft: 8, color: "var(--muted)", fontSize: "0.85rem" }}>Order {s.order_number}</span>}
                  </div>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    {s.distance_km !== null && s.distance_km !== undefined && (
                      <span className="pill success">
                        {s.distance_km} km away • ~{s.eta_minutes} min
                      </span>
                    )}
                    <span className="pill">{s.carrier}</span>
                    <span className={`pill ${s.status === "delivered" ? "success" : "warning"}`}>{s.status}</span>
                  </div>
                </div>

                {s.destination_address && (
                  <div style={{ marginTop: 8, fontSize: "0.86rem", color: "var(--muted)" }}>
                    <MapPin size={13} style={{ verticalAlign: "middle" }} /> Drop-off:{" "}
                    <strong>{s.destination_address.recipient_name}</strong> — {s.destination_address.line1},{" "}
                    {s.destination_address.city} {s.destination_address.postal_code} ({s.destination_address.phone})
                  </div>
                )}

                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
                  {((destLat !== undefined && destLng !== undefined) || s.destination_address) && (
                    <button
                      className="btn btn-sm"
                      onClick={() => setExpandedMapId(isMapOpen ? null : s._id)}
                    >
                      <MapPin size={14} /> {isMapOpen ? "Hide Route Map" : "Track Drop-Off Map"}
                    </button>
                  )}

                  {s.status !== "delivered" ? (
                    <>
                      <button className="btn btn-sm" onClick={() => advanceShipment(s._id, "packed")}>Mark Packed</button>
                      <button className="btn btn-sm" onClick={() => advanceShipment(s._id, "in_transit")}>In Transit</button>
                      <button className="btn btn-sm" onClick={() => advanceShipment(s._id, "out_for_delivery")}>Out for Delivery</button>
                      <button className="btn btn-sm btn-primary" onClick={() => advanceShipment(s._id, "delivered")}>
                        <CheckCircle2 size={14} /> Complete Delivery
                      </button>
                    </>
                  ) : (
                    <span className="pill success"><CheckCircle2 size={13} /> Completed</span>
                  )}
                </div>

                {isMapOpen && ((destLat !== undefined && destLng !== undefined) || s.destination_address) && (
                  <LocationMapEmbed
                    lat={destLat}
                    lng={destLng}
                    originLat={gpsCaptured ? Number(coords.lat) : undefined}
                    originLng={gpsCaptured ? Number(coords.lng) : undefined}
                    originLabel="Courier GPS"
                    destinationAddress={s.destination_address}
                    useDeviceOrigin={true}
                    preferExplicitOrigin={gpsCaptured}
                    title={`Customer Drop-Off: ${s.destination_address?.recipient_name || s.tracking_number}`}
                    distanceKm={s.distance_km}
                    etaMinutes={s.eta_minutes}
                  />
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
