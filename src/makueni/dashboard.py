"""Build a fast, self-contained Leaflet dashboard from precomputed layers."""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd

from makueni.config import CRS_WGS84, DASHBOARD, DATA_PROCESSED


def _simplify(gdf: gpd.GeoDataFrame, tol=0.001) -> gpd.GeoDataFrame:
    out = gdf.to_crs(CRS_WGS84).copy()
    out["geometry"] = out.geometry.simplify(tol, preserve_topology=True)
    return out


def build_dashboard() -> str:
    DASHBOARD.mkdir(parents=True, exist_ok=True)
    wards = _simplify(gpd.read_file(DATA_PROCESSED / "makueni_wards_access.geojson"), 0.0008)
    fac = gpd.read_file(DATA_PROCESSED / "makueni_facilities.geojson").to_crs(CRS_WGS84)
    county = _simplify(gpd.read_file(DATA_PROCESSED / "makueni_county.geojson"), 0.001)
    summary = json.loads((DATA_PROCESSED / "county_access_summary.json").read_text())
    spatial = json.loads((DATA_PROCESSED / "spatial_stats_summary.json").read_text())
    underserved = pd.read_csv(DATA_PROCESSED / "underserved_wards.csv")

    keep_w = [
        "ward",
        "subcounty",
        "population",
        "n_facilities",
        "facilities_per_10k",
        "pct_within_5km",
        "pct_within_60min",
        "pct_within_60min_walk",
        "mean_eucl_km",
        "mean_travel_min",
        "lisa_cluster",
        "gistar_cluster",
        "underserved",
        "geometry",
    ]
    wards = wards[[c for c in keep_w if c in wards.columns]]
    fac_keep = ["facility_id", "name", "facility_type", "ownership", "keph_level", "ward", "in_access_network", "geometry"]
    fac = fac[[c for c in fac_keep if c in fac.columns]]

    payload = {
        "summary": summary,
        "spatial": spatial,
        "wards": json.loads(wards.to_json()),
        "facilities": json.loads(fac.to_json()),
        "county": json.loads(county.to_json()),
        "underserved": underserved.to_dict(orient="records"),
    }
    (DASHBOARD / "data.json").write_text(json.dumps(payload), encoding="utf-8")

    html = DASHBOARD_HTML.replace("/*DATA_PLACEHOLDER*/", json.dumps(payload))
    out = DASHBOARD / "index.html"
    out.write_text(html, encoding="utf-8")
    return str(out)


DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Makueni healthcare access</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <style>
    :root { --ink:#1b1f23; --muted:#5c6770; --panel:#f7f4ef; --accent:#9b2226; --line:#e4ddd2; }
    * { box-sizing: border-box; }
    body { margin:0; font-family: "Segoe UI", "DejaVu Sans", sans-serif; color:var(--ink); background:#fff; }
    header { padding:16px 20px 10px; border-bottom:1px solid var(--line); background:var(--panel); }
    header h1 { margin:0 0 4px; font-size:1.25rem; }
    header p { margin:0; color:var(--muted); font-size:0.92rem; }
    .layout { display:grid; grid-template-columns: 320px 1fr; min-height: calc(100vh - 78px); }
    aside { padding:14px 16px; border-right:1px solid var(--line); overflow:auto; background:#fff; }
    #map { min-height: 640px; }
    .stat { display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid #f0ebe3; font-size:0.9rem; }
    .stat b { font-variant-numeric: tabular-nums; }
    label { display:block; margin:10px 0 4px; font-size:0.82rem; color:var(--muted); }
    select { width:100%; padding:6px; }
    table { width:100%; border-collapse:collapse; font-size:0.8rem; margin-top:8px; }
    th, td { text-align:left; padding:4px 3px; border-bottom:1px solid #f0ebe3; }
    .note { font-size:0.78rem; color:var(--muted); margin-top:12px; line-height:1.35; }
    @media (max-width: 860px) { .layout { grid-template-columns: 1fr; } #map { min-height: 480px; } }
  </style>
</head>
<body>
  <header>
    <h1>Mapping healthcare access in Makueni County</h1>
    <p>Ward-level geographic access to public-sector health facilities. Precomputed results — no live analysis.</p>
  </header>
  <div class="layout">
    <aside>
      <div class="stat"><span>WorldPop 2025 population</span><b id="s-pop"></b></div>
      <div class="stat"><span>Access-network facilities</span><b id="s-fac"></b></div>
      <div class="stat"><span>Within 5 km</span><b id="s-5"></b></div>
      <div class="stat"><span>Within 60 min motorised</span><b id="s-60"></b></div>
      <div class="stat"><span>Within 60 min walking</span><b id="s-60w"></b></div>
      <div class="stat"><span>Facilities per 10,000</span><b id="s-rate"></b></div>
      <div class="stat"><span>Moran's I (beyond 5 km)</span><b id="s-moran"></b></div>
      <label for="metric">Ward choropleth</label>
      <select id="metric">
        <option value="pct_within_5km">% within 5 km (Euclidean)</option>
        <option value="pct_within_60min">% within 60 minutes motorised</option>
        <option value="pct_within_60min_walk">% within 60 minutes walking</option>
        <option value="facilities_per_10k">Facilities per 10,000</option>
        <option value="mean_travel_min">Mean travel time (min)</option>
        <option value="population">Population</option>
        <option value="underserved">Underserved wards</option>
      </select>
      <label><input type="checkbox" id="show-fac" checked /> Show facilities</label>
      <h3 style="margin:14px 0 4px; font-size:0.95rem;">Underserved wards</h3>
      <table id="under-table"><thead><tr><th>Ward</th><th>% &gt;5 km</th><th>Fac/10k</th></tr></thead><tbody></tbody></table>
      <p class="note">Straight-line 5 km and 60-minute road travel are different measures. OSM roads and assumed speeds are incomplete. Facility lists under-count recent private and some public sites. This dashboard is a local file and is not published.</p>
    </aside>
    <div id="map"></div>
  </div>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const DATA = /*DATA_PLACEHOLDER*/;
    const s = DATA.summary, sp = DATA.spatial;
    const fmt = (n, d=1) => Number(n).toLocaleString(undefined, {maximumFractionDigits:d});
    document.getElementById("s-pop").textContent = fmt(s.population_worldpop_2025, 0);
    document.getElementById("s-fac").textContent = s.n_access_facilities;
    document.getElementById("s-5").textContent = fmt(s.pct_within_5km) + "%";
    document.getElementById("s-60").textContent = fmt(s.pct_within_60min) + "%";
    document.getElementById("s-60w").textContent = fmt(s.pct_within_60min_walk) + "%";
    document.getElementById("s-rate").textContent = fmt(s.facilities_per_10k, 2);
    document.getElementById("s-moran").textContent = fmt(sp.moran_pct_beyond_5km.I, 3) + " (p=" + fmt(sp.moran_pct_beyond_5km.p_sim, 3) + ")";

    const tbody = document.querySelector("#under-table tbody");
    DATA.underserved.forEach(r => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${r.ward}</td><td>${fmt(r.pct_beyond_5km)}</td><td>${fmt(r.facilities_per_10k,2)}</td>`;
      tbody.appendChild(tr);
    });

    const map = L.map("map");
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18, attribution: "&copy; OpenStreetMap"
    }).addTo(map);

    const countyLayer = L.geoJSON(DATA.county, {style:{color:"#212529", weight:2, fill:false}}).addTo(map);
    map.fitBounds(countyLayer.getBounds(), {padding:[12,12]});

    function colorFor(metric, value, feature) {
      if (metric === "underserved") return feature.properties.underserved ? "#c1121f" : "#e9ecef";
      const vals = DATA.wards.features.map(f => +f.properties[metric]).filter(v => !isNaN(v));
      const min = Math.min(...vals), max = Math.max(...vals);
      const t = max === min ? 0.5 : (value - min) / (max - min);
      const invert = metric === "mean_travel_min";
      const u = invert ? 1 - t : t;
      const r = Math.round(215 - u * 160);
      const g = Math.round(48 + u * 140);
      const b = Math.round(39 + u * 40);
      return `rgb(${r},${g},${b})`;
    }

    let wardLayer;
    function drawWards(metric) {
      if (wardLayer) map.removeLayer(wardLayer);
      wardLayer = L.geoJSON(DATA.wards, {
        style: f => ({
          color: "#495057", weight: 0.7, fillOpacity: 0.75,
          fillColor: colorFor(metric, +f.properties[metric], f)
        }),
        onEachFeature: (f, layer) => {
          const p = f.properties;
          layer.bindPopup(
            `<b>${p.ward}</b><br>${p.subcounty}<br>` +
            `Population: ${fmt(p.population,0)}<br>` +
            `Facilities: ${p.n_facilities} (${fmt(p.facilities_per_10k,2)} / 10,000)<br>` +
            `Within 5 km: ${fmt(p.pct_within_5km)}%<br>` +
            `Within 60 min motorised: ${fmt(p.pct_within_60min)}%<br>` +
            `Within 60 min walking: ${fmt(p.pct_within_60min_walk)}%<br>` +
            `Mean travel: ${fmt(p.mean_travel_min)} min<br>` +
            `LISA: ${p.lisa_cluster || "—"}<br>Gi*: ${p.gistar_cluster || "—"}`
          );
        }
      }).addTo(map);
    }

    const typeColor = {Hospital:"#9b2226","Health centre":"#bb3e03",Dispensary:"#0a9396",Clinic:"#005f73",Other:"#6c757d"};
    const facLayer = L.geoJSON(DATA.facilities, {
      pointToLayer: (f, latlng) => L.circleMarker(latlng, {
        radius: f.properties.facility_type === "Hospital" ? 6 : 4,
        color: "#fff", weight: 0.6,
        fillColor: typeColor[f.properties.facility_type] || "#6c757d",
        fillOpacity: 0.9
      }),
      onEachFeature: (f, layer) => {
        const p = f.properties;
        layer.bindPopup(`<b>${p.name}</b><br>${p.facility_type}<br>${p.ownership}<br>${p.ward || ""}`);
      }
    }).addTo(map);
    document.getElementById("show-fac").addEventListener("change", e => {
      if (e.target.checked) { facLayer.addTo(map); facLayer.bringToFront(); }
      else map.removeLayer(facLayer);
    });
    drawWards("pct_within_5km");
    facLayer.bringToFront();
    document.getElementById("metric").addEventListener("change", e => {
      drawWards(e.target.value);
      if (map.hasLayer(facLayer)) facLayer.bringToFront();
    });
  </script>
</body>
</html>
"""
