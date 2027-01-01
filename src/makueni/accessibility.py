"""Euclidean and road-network accessibility to health facilities."""

from __future__ import annotations

import json

import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from scipy.spatial import cKDTree

from makueni.config import (
    CRS_UTM37S,
    CRS_WGS84,
    DATA_PROCESSED,
    DATA_RAW,
    DRIVE_SPEEDS_KMH,
    EUCLIDEAN_KM,
    TRAVEL_MINUTES,
    WALK_KMH,
)
from makueni.io_utils import write_json


def _load_layers():
    county = gpd.read_file(DATA_PROCESSED / "makueni_county.geojson")
    wards = gpd.read_file(DATA_PROCESSED / "makueni_wards.geojson")
    sub = gpd.read_file(DATA_PROCESSED / "makueni_subcounties.geojson")
    facilities = gpd.read_file(DATA_PROCESSED / "makueni_facilities.geojson")
    cells = pd.read_csv(DATA_PROCESSED / "population_cells.csv")
    cells = gpd.GeoDataFrame(cells, geometry=gpd.points_from_xy(cells.lon, cells.lat), crs=CRS_WGS84)
    return county, wards, sub, facilities, cells


def _speed_for_highway(highway) -> float:
    if isinstance(highway, list):
        highway = highway[0] if highway else "unclassified"
    key = str(highway)
    return float(DRIVE_SPEEDS_KMH.get(key, 25))


def build_drive_graph():
    graph_path = DATA_RAW / "osm" / "makueni_drive.graphml"
    pkl_path = graph_path.with_suffix(".pkl")
    if graph_path.exists():
        graph = ox.load_graphml(graph_path)
    elif pkl_path.exists():
        import pickle
        with open(pkl_path, "rb") as handle:
            graph = pickle.load(handle)
    else:
        from makueni.clean import download_roads

        county = gpd.read_file(DATA_PROCESSED / "makueni_county.geojson")
        graph, _ = download_roads(county)
        graph_path.parent.mkdir(parents=True, exist_ok=True)
        ox.save_graphml(graph, graph_path)

    for u, v, k, data in graph.edges(keys=True, data=True):
        speed = _speed_for_highway(data.get("highway", "unclassified"))
        length_m = float(data.get("length", 0.0))
        data["speed_kph"] = speed
        data["travel_time"] = (length_m / 1000.0) / speed * 60.0  # minutes
    return graph


def euclidean_access(cells_utm: gpd.GeoDataFrame, facilities_utm: gpd.GeoDataFrame) -> pd.DataFrame:
    fac_xy = np.column_stack([facilities_utm.geometry.x, facilities_utm.geometry.y])
    cell_xy = np.column_stack([cells_utm.geometry.x, cells_utm.geometry.y])
    tree = cKDTree(fac_xy)
    dist_m, idx = tree.query(cell_xy, k=1)
    out = pd.DataFrame(
        {
            "cell_id": cells_utm["cell_id"].values,
            "eucl_m": dist_m,
            "eucl_km": dist_m / 1000.0,
            "nearest_facility_idx": idx,
            "within_5km": dist_m <= EUCLIDEAN_KM * 1000.0,
        }
    )
    return out


def network_access(cells_utm, facilities_utm, graph, speed_mode="drive") -> pd.DataFrame:
    graph_proj = ox.project_graph(graph, to_crs=CRS_UTM37S)
    if speed_mode == "walk":
        for _, _, _, data in graph_proj.edges(keys=True, data=True):
            length_m = float(data.get("length", 0.0) or 0.0)
            data["travel_time"] = (length_m / 1000.0) / WALK_KMH * 60.0
    nodes = ox.graph_to_gdfs(graph_proj, edges=False)
    node_xy = np.column_stack([nodes.geometry.x, nodes.geometry.y])
    node_ids = nodes.index.to_numpy()
    node_tree = cKDTree(node_xy)

    fac_xy = np.column_stack([facilities_utm.geometry.x, facilities_utm.geometry.y])
    _, fac_node_i = node_tree.query(fac_xy, k=1)
    facility_nodes = list({int(node_ids[i]) for i in fac_node_i})

    # Travel time from every node to the nearest facility node.
    undirected = graph_proj.to_undirected()
    lengths = nx.multi_source_dijkstra_path_length(undirected, facility_nodes, weight="travel_time")

    cell_xy = np.column_stack([cells_utm.geometry.x, cells_utm.geometry.y])
    dist_to_node_m, cell_node_i = node_tree.query(cell_xy, k=1)
    cell_nodes = node_ids[cell_node_i]
    walk_min = (dist_to_node_m / 1000.0) / WALK_KMH * 60.0

    net_min = []
    reachable = []
    for node, walk in zip(cell_nodes, walk_min):
        t = lengths.get(int(node))
        if t is None:
            net_min.append(np.nan)
            reachable.append(False)
        else:
            net_min.append(float(t) + float(walk))
            reachable.append(True)

    return pd.DataFrame(
        {
            "cell_id": cells_utm["cell_id"].values,
            "walk_to_road_min": walk_min,
            "travel_min": net_min,
            "within_60min": np.array(net_min, dtype=float) <= TRAVEL_MINUTES,
            "network_reachable": reachable,
        }
    )


def _aggregate(cells: pd.DataFrame, key: str) -> pd.DataFrame:
    rows = []
    for name, grp in cells.groupby(key):
        pop = grp["pop"].sum()
        rows.append(
            {
                key: name,
                "population": pop,
                "pop_within_5km": grp.loc[grp["within_5km"], "pop"].sum(),
                "pop_within_60min": grp.loc[grp["within_60min"].fillna(False), "pop"].sum(),
                "pop_within_60min_walk": grp.loc[grp["within_60min_walk"].fillna(False), "pop"].sum(),
                "mean_walk_min": np.average(grp["walk_travel_min"].fillna(grp["walk_travel_min"].median()), weights=grp["pop"])
                if pop
                else np.nan,
                "mean_eucl_km": np.average(grp["eucl_km"], weights=grp["pop"]) if pop else np.nan,
                "mean_travel_min": np.average(grp["travel_min"].fillna(grp["travel_min"].max()), weights=grp["pop"])
                if pop
                else np.nan,
                "median_eucl_km": grp["eucl_km"].median(),
                "median_travel_min": grp["travel_min"].median(),
            }
        )
    out = pd.DataFrame(rows)
    out["pct_within_5km"] = 100 * out["pop_within_5km"] / out["population"]
    out["pct_within_60min"] = 100 * out["pop_within_60min"] / out["population"]
    out["pct_within_60min_walk"] = 100 * out["pop_within_60min_walk"] / out["population"]
    out["pct_beyond_5km"] = 100 - out["pct_within_5km"]
    out["pct_beyond_60min"] = 100 - out["pct_within_60min"]
    out["pct_beyond_60min_walk"] = 100 - out["pct_within_60min_walk"]
    return out


def run_accessibility() -> dict:
    county, wards, sub, facilities, cells = _load_layers()
    access_fac = facilities[facilities["in_access_network"]].copy()
    if access_fac.empty:
        access_fac = facilities.copy()

    cells_utm = cells.to_crs(CRS_UTM37S)
    fac_utm = access_fac.to_crs(CRS_UTM37S)
    wards_utm = wards.to_crs(CRS_UTM37S)

    eucl = euclidean_access(cells_utm, fac_utm)
    graph = build_drive_graph()
    net = network_access(cells_utm, fac_utm, graph, speed_mode="drive")
    walk = network_access(cells_utm, fac_utm, graph, speed_mode="walk").rename(
        columns={
            "travel_min": "walk_travel_min",
            "within_60min": "within_60min_walk",
            "network_reachable": "walk_reachable",
            "walk_to_road_min": "walk_to_road_min_check",
        }
    )

    cells = cells.merge(eucl, on="cell_id").merge(net, on="cell_id").merge(
        walk[["cell_id", "walk_travel_min", "within_60min_walk"]], on="cell_id"
    )
    cells_w = gpd.sjoin(cells.to_crs(CRS_WGS84), wards[["ward", "subcounty", "constituency", "geometry"]], how="left", predicate="within")
    cells_w = cells_w.drop(columns=["index_right"], errors="ignore")

    ward_acc = _aggregate(cells_w.dropna(subset=["ward"]), "ward")
    sub_acc = _aggregate(cells_w.dropna(subset=["subcounty"]), "subcounty")

    # Facility supply
    fac_counts = (
        access_fac.groupby("ward")
        .agg(
            n_facilities=("facility_id", "count"),
            n_hospitals=("facility_type", lambda s: int((s == "Hospital").sum())),
            n_health_centres=("facility_type", lambda s: int((s == "Health centre").sum())),
            n_dispensaries=("facility_type", lambda s: int((s == "Dispensary").sum())),
        )
        .reset_index()
    )
    ward_acc = ward_acc.merge(fac_counts, on="ward", how="left")
    for col in ["n_facilities", "n_hospitals", "n_health_centres", "n_dispensaries"]:
        ward_acc[col] = ward_acc[col].fillna(0).astype(int)
    ward_acc["facilities_per_10k"] = np.where(
        ward_acc["population"] > 0, 10000 * ward_acc["n_facilities"] / ward_acc["population"], np.nan
    )

    sub_counts = access_fac.groupby("subcounty").size().rename("n_facilities").reset_index()
    sub_acc = sub_acc.merge(sub_counts, on="subcounty", how="left")
    sub_acc["n_facilities"] = sub_acc["n_facilities"].fillna(0).astype(int)
    sub_acc["facilities_per_10k"] = np.where(
        sub_acc["population"] > 0, 10000 * sub_acc["n_facilities"] / sub_acc["population"], np.nan
    )

    wards_out = wards.merge(ward_acc.drop(columns=["population"]), on="ward", how="left")
    sub_out = sub.merge(sub_acc.drop(columns=["population"]), on="subcounty", how="left")

    # County totals
    pop = float(cells["pop"].sum())
    county_stats = {
        "population_worldpop_2025": pop,
        "n_access_facilities": int(len(access_fac)),
        "n_all_mapped_facilities": int(len(facilities)),
        "facilities_per_10k": 10000 * len(access_fac) / pop,
        "pop_within_5km": float(cells.loc[cells["within_5km"], "pop"].sum()),
        "pop_within_60min": float(cells.loc[cells["within_60min"].fillna(False), "pop"].sum()),
        "pop_within_60min_walk": float(cells.loc[cells["within_60min_walk"].fillna(False), "pop"].sum()),
        "pct_within_5km": 100 * float(cells.loc[cells["within_5km"], "pop"].sum()) / pop,
        "pct_within_60min": 100 * float(cells.loc[cells["within_60min"].fillna(False), "pop"].sum()) / pop,
        "pct_within_60min_walk": 100 * float(cells.loc[cells["within_60min_walk"].fillna(False), "pop"].sum()) / pop,
        "mean_walk_min": float(np.average(cells["walk_travel_min"].fillna(cells["walk_travel_min"].median()), weights=cells["pop"])),
        "mean_eucl_km": float(np.average(cells["eucl_km"], weights=cells["pop"])),
        "mean_travel_min": float(np.average(cells["travel_min"].fillna(cells["travel_min"].median()), weights=cells["pop"])),
        "median_eucl_km": float(cells["eucl_km"].median()),
        "median_travel_min": float(cells["travel_min"].median()),
        "euclidean_threshold_km": EUCLIDEAN_KM,
        "travel_threshold_min": TRAVEL_MINUTES,
        "walk_kmh": WALK_KMH,
        "drive_speeds_kmh": DRIVE_SPEEDS_KMH,
        "crs_analysis": CRS_UTM37S,
    }

    cells_w.drop(columns="geometry").to_csv(DATA_PROCESSED / "population_access.csv", index=False)
    ward_acc.to_csv(DATA_PROCESSED / "ward_access.csv", index=False)
    sub_acc.to_csv(DATA_PROCESSED / "subcounty_access.csv", index=False)
    wards_out.to_file(DATA_PROCESSED / "makueni_wards_access.geojson", driver="GeoJSON")
    sub_out.to_file(DATA_PROCESSED / "makueni_subcounties_access.geojson", driver="GeoJSON")

    gpkg = DATA_PROCESSED / "makueni_access.gpkg"
    wards_out.to_crs(CRS_UTM37S).to_file(gpkg, layer="wards_access", driver="GPKG")
    sub_out.to_crs(CRS_UTM37S).to_file(gpkg, layer="subcounties_access", driver="GPKG")

    write_json(DATA_PROCESSED / "county_access_summary.json", county_stats)
    return county_stats
