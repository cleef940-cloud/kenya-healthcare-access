"""Static cartographic exports for the report, README, and QGIS comparison."""

from __future__ import annotations

import json

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

from makueni.config import CRS_UTM37S, DATA_PROCESSED, MAPS

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.titlesize": 13,
        "axes.titleweight": "semibold",
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.dpi": 160,
    }
)

TYPE_COLORS = {
    "Hospital": "#9b2226",
    "Health centre": "#bb3e03",
    "Dispensary": "#0a9396",
    "Clinic": "#005f73",
    "Other": "#6c757d",
}
OWNER_COLORS = {
    "Public (MoH / county)": "#1d3557",
    "Faith-based": "#6a4c93",
    "NGO": "#2a9d8f",
    "CBO": "#e9c46a",
    "Private": "#e76f51",
    "Other / unknown": "#adb5bd",
}
LISA_COLORS = {
    "High-High": "#d7191c",
    "Low-Low": "#2c7bb6",
    "High-Low": "#fdae61",
    "Low-High": "#abd9e9",
    "Not significant": "#f0f0f0",
}
GISTAR_COLORS = {
    "Hotspot (poor access)": "#d7191c",
    "Coldspot (better access)": "#2c7bb6",
    "Not significant": "#f0f0f0",
}


def _base_ax(ax, county, title):
    county.boundary.plot(ax=ax, color="#212529", linewidth=1.0)
    ax.set_title(title, loc="left", pad=8)
    ax.set_axis_off()
    ax.set_aspect("equal")


def _add_footer(fig, text):
    fig.text(0.01, 0.01, text, fontsize=7, color="#495057")


def _save(fig, name):
    MAPS.mkdir(parents=True, exist_ok=True)
    path = MAPS / name
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def make_maps() -> list[str]:
    county = gpd.read_file(DATA_PROCESSED / "makueni_county.geojson").to_crs(CRS_UTM37S)
    wards = gpd.read_file(DATA_PROCESSED / "makueni_wards_access.geojson").to_crs(CRS_UTM37S)
    sub = gpd.read_file(DATA_PROCESSED / "makueni_subcounties_access.geojson").to_crs(CRS_UTM37S)
    fac = gpd.read_file(DATA_PROCESSED / "makueni_facilities.geojson").to_crs(CRS_UTM37S)
    roads_path = DATA_PROCESSED / "makueni_roads.geojson"
    if roads_path.exists():
        roads = gpd.read_file(roads_path).to_crs(CRS_UTM37S)
    else:
        roads = gpd.read_file(DATA_PROCESSED / "makueni_access.gpkg", layer="roads").to_crs(CRS_UTM37S)
    summary = json.loads((DATA_PROCESSED / "county_access_summary.json").read_text())
    outputs = []

    # 1. Facilities by type
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.boundary.plot(ax=ax, color="#ced4da", linewidth=0.4)
    roads.plot(ax=ax, color="#dee2e6", linewidth=0.25)
    _base_ax(ax, county, "Health facilities by type, Makueni County")
    for ftype, color in TYPE_COLORS.items():
        sel = fac[fac["facility_type"] == ftype]
        if len(sel):
            sel.plot(ax=ax, color=color, markersize=18 if ftype == "Hospital" else 10, label=ftype, zorder=3)
    ax.legend(loc="lower left", frameon=True, fontsize=8, title="Facility type")
    _add_footer(fig, "Sources: Maina et al. 2019; KMHFL 2017 attributes; OSM supplements. CRS EPSG:21037.")
    outputs.append(str(_save(fig, "01_facilities_by_type.png")))

    # 2. Facilities by ownership
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.boundary.plot(ax=ax, color="#ced4da", linewidth=0.4)
    _base_ax(ax, county, "Health facilities by ownership, Makueni County")
    for owner, color in OWNER_COLORS.items():
        sel = fac[fac["ownership"] == owner]
        if len(sel):
            sel.plot(ax=ax, color=color, markersize=12, label=owner, zorder=3)
    ax.legend(loc="lower left", frameon=True, fontsize=8, title="Ownership")
    _add_footer(fig, "Public, faith-based, NGO and CBO facilities form the primary access network.")
    outputs.append(str(_save(fig, "02_facilities_by_ownership.png")))

    # 3. Population choropleth
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.plot(ax=ax, column="population", cmap="YlOrBr", legend=True, edgecolor="#495057", linewidth=0.4,
               legend_kwds={"label": "WorldPop 2025 population", "shrink": 0.6})
    _base_ax(ax, county, "Ward population (WorldPop 2025, 100 m constrained)")
    _add_footer(fig, "Population is the sum of WorldPop 100 m cells whose centres fall inside each ward.")
    outputs.append(str(_save(fig, "03_ward_population.png")))

    # 4. Facilities per 10,000
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.plot(ax=ax, column="facilities_per_10k", cmap="PuBuGn", legend=True, edgecolor="#495057", linewidth=0.4,
               legend_kwds={"label": "Facilities per 10,000 people", "shrink": 0.6})
    fac[fac["in_access_network"]].plot(ax=ax, color="#212529", markersize=6, alpha=0.7)
    _base_ax(ax, county, "Health facilities per 10,000 population by ward")
    _add_footer(fig, "Numerator: public-sector access network. Denominator: WorldPop 2025 ward population.")
    outputs.append(str(_save(fig, "04_facilities_per_10k.png")))

    # 5. Percent within 5 km
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.plot(ax=ax, column="pct_within_5km", cmap="RdYlGn", legend=True, edgecolor="#495057", linewidth=0.4,
               vmin=0, vmax=100, legend_kwds={"label": "% population within 5 km", "shrink": 0.6})
    _base_ax(ax, county, "Share of ward population within 5 km of a facility")
    _add_footer(fig, "Distance is Euclidean in EPSG:21037 from WorldPop cell centres to the nearest access-network facility.")
    outputs.append(str(_save(fig, "05_pct_within_5km.png")))

    # 6. Percent within 60 min
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.plot(ax=ax, column="pct_within_60min", cmap="RdYlGn", legend=True, edgecolor="#495057", linewidth=0.4,
               vmin=0, vmax=100, legend_kwds={"label": "% population within 60 minutes", "shrink": 0.6})
    _base_ax(ax, county, "Share of ward population within 60 minutes by road")
    _add_footer(fig, "Travel time = walk to nearest OSM drive-network node at 5 km/h + motorised time on OSM roads.")
    outputs.append(str(_save(fig, "06_pct_within_60min.png")))

    # 6b. Walking 60 min
    if "pct_within_60min_walk" in wards.columns:
        fig, ax = plt.subplots(figsize=(8.5, 9.5))
        wards.plot(ax=ax, column="pct_within_60min_walk", cmap="RdYlGn", legend=True, edgecolor="#495057", linewidth=0.4,
                   vmin=0, vmax=100, legend_kwds={"label": "% population within 60 minutes walking", "shrink": 0.6})
        _base_ax(ax, county, "Share of ward population within 60 minutes walking")
        _add_footer(fig, "Walking uses the OSM drive network at 5 km/h plus off-network walking to the nearest road.")
        outputs.append(str(_save(fig, "06b_pct_within_60min_walk.png")))

    # 7. Mean travel time
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.plot(ax=ax, column="mean_travel_min", cmap="magma_r", legend=True, edgecolor="#495057", linewidth=0.4,
               legend_kwds={"label": "Population-weighted mean minutes", "shrink": 0.6})
    _base_ax(ax, county, "Mean road-network travel time to the nearest facility")
    outputs.append(str(_save(fig, "07_mean_travel_time.png")))

    # 8. LISA
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    for label, color in LISA_COLORS.items():
        sel = wards[wards["lisa_cluster"] == label]
        if len(sel):
            sel.plot(ax=ax, color=color, edgecolor="#495057", linewidth=0.4)
    _base_ax(ax, county, "LISA clusters of poor access (% beyond 5 km)")
    handles = [mpatches.Patch(color=c, label=l) for l, c in LISA_COLORS.items()]
    ax.legend(handles=handles, loc="lower left", fontsize=8, title="Local Moran")
    _add_footer(fig, "Queen contiguity, 999 permutations, p < 0.05. High-High = cluster of poorly served wards.")
    outputs.append(str(_save(fig, "08_lisa_poor_access.png")))

    # 9. Gi*
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    for label, color in GISTAR_COLORS.items():
        sel = wards[wards["gistar_cluster"] == label]
        if len(sel):
            sel.plot(ax=ax, color=color, edgecolor="#495057", linewidth=0.4)
    _base_ax(ax, county, "Getis-Ord Gi* hotspots of poor access")
    handles = [mpatches.Patch(color=c, label=l) for l, c in GISTAR_COLORS.items()]
    ax.legend(handles=handles, loc="lower left", fontsize=8, title="Gi*")
    outputs.append(str(_save(fig, "09_gistar_hotspots.png")))

    # 10. Underserved wards
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    wards.plot(ax=ax, color="#e9ecef", edgecolor="#495057", linewidth=0.4)
    wards[wards["underserved"]].plot(ax=ax, color="#c1121f", edgecolor="#495057", linewidth=0.4)
    fac[fac["in_access_network"]].plot(ax=ax, color="#1d3557", markersize=7)
    _base_ax(ax, county, "Underserved wards identified by supply, coverage, and Gi*")
    handles = [
        mpatches.Patch(color="#c1121f", label="Underserved ward"),
        mpatches.Patch(color="#e9ecef", label="Other ward"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#1d3557", label="Access-network facility"),
    ]
    ax.legend(handles=handles, loc="lower left", fontsize=8)
    outputs.append(str(_save(fig, "10_underserved_wards.png")))

    # 11. Sub-county comparison
    fig, ax = plt.subplots(figsize=(8.5, 9.5))
    sub.plot(ax=ax, column="pct_within_5km", cmap="RdYlGn", legend=True, edgecolor="#212529", linewidth=0.8,
             vmin=0, vmax=100, legend_kwds={"label": "% within 5 km", "shrink": 0.6})
    for _, row in sub.iterrows():
        c = row.geometry.centroid
        ax.text(c.x, c.y, row["subcounty"], ha="center", va="center", fontsize=8)
    _base_ax(ax, county, "Sub-county / constituency access: population within 5 km")
    outputs.append(str(_save(fig, "11_subcounty_access.png")))

    # 12. Euclidean vs travel time scatter saved as a chart
    ward_tbl = pd.read_csv(DATA_PROCESSED / "ward_access.csv")
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    ax.scatter(ward_tbl["mean_eucl_km"], ward_tbl["mean_travel_min"], c=ward_tbl["pct_beyond_5km"], cmap="YlOrRd", s=40)
    ax.set_xlabel("Population-weighted mean Euclidean distance (km)")
    ax.set_ylabel("Population-weighted mean travel time (minutes)")
    ax.set_title("Straight-line distance and road travel time by ward")
    fig.colorbar(ax.collections[0], ax=ax, label="% beyond 5 km")
    outputs.append(str(_save(fig, "12_distance_vs_travel_time.png")))

    # Overview panel for README
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 7.2))
    wards.plot(ax=axes[0], column="pct_within_5km", cmap="RdYlGn", legend=True, edgecolor="#495057", linewidth=0.3,
               vmin=0, vmax=100, legend_kwds={"shrink": 0.55, "label": "% within 5 km"})
    county.boundary.plot(ax=axes[0], color="black", linewidth=0.8)
    axes[0].set_title("Within 5 km (Euclidean)")
    axes[0].set_axis_off()
    walk_col = "pct_within_60min_walk" if "pct_within_60min_walk" in wards.columns else "pct_within_60min"
    wards.plot(ax=axes[1], column=walk_col, cmap="RdYlGn", legend=True, edgecolor="#495057", linewidth=0.3,
               vmin=0, vmax=100, legend_kwds={"shrink": 0.55, "label": "% within 60 min walking"})
    county.boundary.plot(ax=axes[1], color="black", linewidth=0.8)
    axes[1].set_title("Within 60 minutes walking")
    axes[1].set_axis_off()
    fig.suptitle(
        f"Makueni access: {summary['pct_within_5km']:.1f}% within 5 km; {summary.get('pct_within_60min_walk', summary['pct_within_60min']):.1f}% within 60 min walking",
        fontsize=13,
        fontweight="semibold",
    )
    outputs.append(str(_save(fig, "00_access_overview.png")))
    return outputs
