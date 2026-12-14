import React from "react";
import { ExternalLink, MapPin, Navigation } from "lucide-react";

export default function LocationMapEmbed({
  lat,
  lng,
  originLat,
  originLng,
  title = "Live Location",
  distanceKm,
  etaMinutes,
}) {
  if (lat === undefined || lat === null || lng === undefined || lng === null) {
    return null;
  }

  const numLat = Number(lat);
  const numLng = Number(lng);
  const delta = 0.012;
  const bbox = `${(numLng - delta).toFixed(5)},${(numLat - delta).toFixed(5)},${(numLng + delta).toFixed(5)},${(numLat + delta).toFixed(5)}`;
  const osmUrl = `https://www.openstreetmap.org/export/embed.html?bbox=${encodeURIComponent(bbox)}&layer=mapnik&marker=${numLat},${numLng}`;

  const mapsDirUrl =
    originLat !== undefined && originLng !== undefined
      ? `https://www.google.com/maps/dir/?api=1&origin=${originLat},${originLng}&destination=${numLat},${numLng}&travelmode=driving`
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
      <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: 6 }}>
        Pin: {numLat.toFixed(5)}, {numLng.toFixed(5)}
      </div>
    </div>
  );
}
