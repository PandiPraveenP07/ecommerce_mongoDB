import React, { useEffect, useState } from "react";
import { ExternalLink, MapPin, Navigation } from "lucide-react";

export function formatDestinationAddress(addr) {
  if (!addr) return "";
  if (typeof addr === "string") return addr.trim();
  const parts = [
    addr.line1,
    addr.line2,
    addr.city,
    addr.state,
    addr.postal_code,
    addr.country,
  ]
    .map((p) => (p ? String(p).trim() : ""))
    .filter(Boolean);
  return parts.join(", ");
}

export default function LocationMapEmbed({
  lat,
  lng,
  originLat,
  originLng,
  originLabel = "Current Location",
  destinationAddress,
  useDeviceOrigin = true,
  preferExplicitOrigin = false,
  directionMode = false,
  title = "Live Location",
  distanceKm,
  etaMinutes,
}) {
  const [deviceOrigin, setDeviceOrigin] = useState(null);

  useEffect(() => {
    if (!useDeviceOrigin || typeof navigator === "undefined" || !navigator.geolocation) {
      return;
    }
    let cancelled = false;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        if (!cancelled) {
          setDeviceOrigin({
            lat: pos.coords.latitude,
            lng: pos.coords.longitude,
          });
        }
      },
      () => {
        // Silently leave null; Google Maps omits origin and uses "Your location"
      },
      { enableHighAccuracy: true, timeout: 6000, maximumAge: 60000 }
    );
    return () => {
      cancelled = true;
    };
  }, [useDeviceOrigin]);

  const hasCoords =
    lat !== undefined &&
    lat !== null &&
    lng !== undefined &&
    lng !== null &&
    !Number.isNaN(Number(lat)) &&
    !Number.isNaN(Number(lng));
  const destText = formatDestinationAddress(destinationAddress);

  if (!hasCoords && !destText) {
    return null;
  }

  const numLat = hasCoords ? Number(lat) : null;
  const numLng = hasCoords ? Number(lng) : null;
  const delta = 0.012;
  const osmUrl = hasCoords
    ? `https://www.openstreetmap.org/export/embed.html?bbox=${encodeURIComponent(
        `${(numLng - delta).toFixed(5)},${(numLat - delta).toFixed(5)},${(numLng + delta).toFixed(5)},${(numLat + delta).toFixed(5)}`
      )}&layer=mapnik&marker=${numLat},${numLng}`
    : null;

  const hasExplicitOrigin =
    originLat !== undefined &&
    originLat !== null &&
    originLng !== undefined &&
    originLng !== null &&
    !Number.isNaN(Number(originLat)) &&
    !Number.isNaN(Number(originLng));

  const isDirections = Boolean(destText || directionMode || hasExplicitOrigin);
  const destQuery = destText || `${numLat},${numLng}`;

  let effectiveOrigin = null;
  let originDescription = "Your Current Location (Google Maps GPS)";

  if (isDirections) {
    if (preferExplicitOrigin && hasExplicitOrigin) {
      effectiveOrigin = `${Number(originLat)},${Number(originLng)}`;
      originDescription = `${originLabel} (${Number(originLat).toFixed(4)}, ${Number(originLng).toFixed(4)})`;
    } else if (useDeviceOrigin && deviceOrigin) {
      effectiveOrigin = `${deviceOrigin.lat},${deviceOrigin.lng}`;
      originDescription = `Your Current GPS (${deviceOrigin.lat.toFixed(4)}, ${deviceOrigin.lng.toFixed(4)})`;
    } else if (!useDeviceOrigin && hasExplicitOrigin) {
      effectiveOrigin = `${Number(originLat)},${Number(originLng)}`;
      originDescription = `${originLabel} (${Number(originLat).toFixed(4)}, ${Number(originLng).toFixed(4)})`;
    }
  }

  const mapsDirUrl = isDirections
    ? `https://www.google.com/maps/dir/?api=1${
        effectiveOrigin ? `&origin=${encodeURIComponent(effectiveOrigin)}` : ""
      }&destination=${encodeURIComponent(destQuery)}&travelmode=driving`
    : `https://www.google.com/maps/search/?api=1&query=${numLat},${numLng}`;

  return (
    <div className="card" style={{ padding: 12, background: "var(--surface-alt)", marginTop: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.86rem", fontWeight: 600 }}>
          <MapPin size={15} color="#b07d4f" />
          <span>{title}</span>
          {distanceKm !== undefined && distanceKm !== null && (
            <span className="pill success">
              {distanceKm} km • ~{etaMinutes || 5} min
            </span>
          )}
        </div>
        <a
          href={mapsDirUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="btn btn-primary btn-sm"
        >
          <Navigation size={13} /> Navigate in Google Maps <ExternalLink size={12} />
        </a>
      </div>

      {isDirections && (
        <div style={{ fontSize: "0.8rem", color: "var(--muted)", marginBottom: 8, lineHeight: 1.45 }}>
          <div>
            <strong>From:</strong> {originDescription}
          </div>
          <div>
            <strong>To:</strong> {destQuery}
          </div>
        </div>
      )}

      {osmUrl && (
        <iframe
          title={title}
          src={osmUrl}
          style={{
            width: "100%",
            height: 220,
            border: "1px solid var(--border)",
            borderRadius: 10,
            background: "#e9e5df",
          }}
          loading="lazy"
        />
      )}
      {hasCoords && (
        <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: 6 }}>
          Pin: {numLat.toFixed(5)}, {numLng.toFixed(5)}
        </div>
      )}
    </div>
  );
}
