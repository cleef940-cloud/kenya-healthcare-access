"""Clean and standardise boundaries, facilities, population, and roads."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask
from rasterio.warp import Resampling, calculate_default_transform, reproject
from shapely.geometry import Point, mapping
from shapely.ops import unary_union

from makueni.config import (
    COUNTY_NAME,
    CRS_UTM37S,
    CRS_WGS84,
    DATA_PROCESSED,
    DATA_RAW,
)
from makueni.download import RAW_FILES
from makueni.io_utils import ensure_dirs, write_json

# KNBS 2019 KPHC Volume I / Makueni County Statistical Abstract 2024.
KNBS_2019 = {
    "county": COUNTY_NAME,
    "population": 987653,
    "male": 489691,
    "female": 497942,
    "households": 244669,
    "area_km2": 8177,
    "density": 121,
    "source": "KNBS 2019 Kenya Population and Housing Census, Volume I",
}

# County planning sub-counties (aligned with the six constituencies).
SUBCOUNTY_FROM_CONSTITUENCY = {
    "Kaiti": "Kaiti",
    "Kibwezi East": "Kibwezi East",
    "Kibwezi West": "Kibwezi West",
    "Kilome": "Kilome",
    "Makueni": "Makueni",
    "Mbooni": "Mbooni",
}

WARD_NAME_FIXES = {
    "Kisau/Kiteta": "Kiteta/Kisau",
    "Muvau/Kikuumini": "Muvau/Kikumini",
    "Waia/Kako": "Waia/Kako",
    "Kiima Kiu/Kalanzoni": "Kiima Kiu/Kalanzoni",
}


def _norm_name(value: str) -> str:
    text = str(value).upper()
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    for token in (
        "DISPENSARY",
        "DISP",
        "HEALTH CENTRE",
        "HEALTH CENTER",
        "SUB COUNTY",
        "SUBCOUNTY",
        "HOSPITAL",
        "MEDICAL",
        "CLINIC",
        "NURSING HOME",
        "THE",
        "MAKUENI",
    ):
        text = text.replace(token, " ")
    return re.sub(r"\s+", " ", text).strip()


def _standard_ward_name(name: str) -> str:
    return WARD_NAME_FIXES.get(name, name)


def load_makueni_boundaries() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    adm1 = gpd.read_file(RAW_FILES["adm1"]).to_crs(CRS_WGS84)
    county = adm1[adm1["shapeName"].str.contains(COUNTY_NAME, case=False)].copy()
    if county.empty:
        raise RuntimeError("Makueni County not found in geoBoundaries ADM1")
    county = county.dissolve().reset_index(drop=True)
    county["county"] = COUNTY_NAME
    county = county[["county", "geometry"]]

    adm2 = gpd.read_file(RAW_FILES["adm2"]).to_crs(CRS_WGS84)
    adm2_utm = adm2.to_crs(CRS_UTM37S)
    county_utm = county.to_crs(CRS_UTM37S)
    adm2_utm["centroid"] = adm2_utm.geometry.centroid
    keep = adm2_utm.set_geometry("centroid").within(county_utm.geometry.iloc[0])
    sub = adm2_utm.loc[keep].drop(columns=["centroid"]).copy()
    sub["constituency"] = sub["shapeName"]
    sub["subcounty"] = sub["constituency"].map(SUBCOUNTY_FROM_CONSTITUENCY).fillna(sub["constituency"])
    sub = sub[["constituency", "subcounty", "shapeID", "geometry"]].to_crs(CRS_WGS84)

    adm3 = gpd.read_file(RAW_FILES["adm3"]).to_crs(CRS_WGS84)
    adm3_utm = adm3.to_crs(CRS_UTM37S)
    adm3_utm["centroid"] = adm3_utm.geometry.centroid
    keep_w = adm3_utm.set_geometry("centroid").within(county_utm.geometry.iloc[0])
    wards = adm3_utm.loc[keep_w].drop(columns=["centroid"]).copy()
    wards["ward"] = wards["shapeName"].map(_standard_ward_name)
    wards = wards[["ward", "shapeID", "geometry"]].to_crs(CRS_WGS84)

    # Attach constituency / sub-county by ward centroid.
    wards_utm = wards.to_crs(CRS_UTM37S)
    cents = wards_utm.copy()
    cents["geometry"] = cents.geometry.centroid
    joined = gpd.sjoin(cents, sub.to_crs(CRS_UTM37S)[["constituency", "subcounty", "geometry"]], how="left", predicate="within")
    wards["constituency"] = joined["constituency"].values
    wards["subcounty"] = joined["subcounty"].values
    return county, sub, wards


def _facility_points_from_osm(path: Path, county: gpd.GeoDataFrame, source_label: str) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        gdf = gdf.set_crs(CRS_WGS84)
    else:
        gdf = gdf.to_crs(CRS_WGS84)
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf = gdf.to_crs(CRS_UTM37S)
    gdf["geometry"] = gdf.geometry.centroid
    gdf = gdf.to_crs(CRS_WGS84)
    clipped = gpd.clip(gdf, county)
    if clipped.empty:
        return gpd.GeoDataFrame(columns=["name", "geometry", "source_layer"], geometry="geometry", crs=CRS_WGS84)
    name_col = "name" if "name" in clipped.columns else clipped.columns[0]
    out = gpd.GeoDataFrame(
        {
            "name": clipped[name_col].fillna("Unnamed OSM facility"),
            "amenity": clipped["amenity"] if "amenity" in clipped.columns else None,
            "healthcare": clipped["healthcare"] if "healthcare" in clipped.columns else None,
            "operator_type": clipped["operator_type"] if "operator_type" in clipped.columns else None,
            "source_layer": source_label,
            "geometry": clipped.geometry,
        },
        crs=CRS_WGS84,
    )
    # Drop pharmacies and dentists from the access layer; keep hospitals/clinics/doctors.
    amenity = out["amenity"].fillna("").str.lower()
    healthcare = out["healthcare"].fillna("").str.lower()
    drop = amenity.isin(["pharmacy", "dentist"]) | healthcare.isin(["pharmacy", "dentist"])
    return out.loc[~drop].reset_index(drop=True)


def _map_maina_type(value: str) -> str:
    text = str(value).lower()
    if "hospital" in text:
        return "Hospital"
    if "health centre" in text or "health center" in text:
        return "Health centre"
    if "dispensary" in text:
        return "Dispensary"
    if "clinic" in text:
        return "Clinic"
    return "Other"


def _map_maina_owner(value: str) -> str:
    text = str(value).strip().lower()
    if text in {"moh", "government", "gok", "public"}:
        return "Public (MoH / county)"
    if "fbo" in text or "faith" in text or "mission" in text:
        return "Faith-based"
    if "ngo" in text:
        return "NGO"
    if "cbo" in text:
        return "CBO"
    if "private" in text:
        return "Private"
    return "Other / unknown"


def _map_kmhfl_owner(value: str) -> str:
    text = str(value).lower()
    if "ministry" in text or "county" in text or "government" in text:
        return "Public (MoH / county)"
    if any(k in text for k in ("faith", "catholic", "christian", "church", "mission")):
        return "Faith-based"
    if "ngo" in text or "non-governmental" in text:
        return "NGO"
    if "private" in text or "company" in text:
        return "Private"
    return "Other / unknown"


def _map_kmhfl_type(facility_type: str, keph: str) -> str:
    text = str(facility_type).lower()
    level = str(keph).lower()
    if "hospital" in text or "level 4" in level or "level 5" in level:
        return "Hospital"
    if "primary health" in text or "level 3" in level:
        return "Health centre"
    if "dispensar" in text or "level 2" in level:
        return "Dispensary"
    if "clinic" in text:
        return "Clinic"
    return "Other"


def _best_match(name: str, candidates: list[str], threshold: float = 0.82) -> int | None:
    from rapidfuzz import fuzz

    target = _norm_name(name)
    if not target:
        return None
    best_i, best_score = None, 0.0
    for i, cand in enumerate(candidates):
        score = fuzz.token_sort_ratio(target, cand) / 100.0
        if score > best_score:
            best_i, best_score = i, score
    if best_score >= threshold:
        return best_i
    return None


def build_facilities(county: gpd.GeoDataFrame, wards: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, dict]:
    maina = pd.read_excel(RAW_FILES["maina"])
    maina = maina[maina["Admin1"].astype(str).str.contains(COUNTY_NAME, case=False)].copy()
    n_maina = len(maina)
    maina = maina.dropna(subset=["Lat", "Long"])
    maina_gdf = gpd.GeoDataFrame(
        maina,
        geometry=gpd.points_from_xy(maina["Long"], maina["Lat"]),
        crs=CRS_WGS84,
    )
    county_buf = county.to_crs(CRS_UTM37S).buffer(500).to_crs(CRS_WGS84)
    maina_gdf = gpd.clip(maina_gdf, county_buf)

    kmhfl = pd.read_excel(RAW_FILES["kmhfl"])
    kmhfl = kmhfl[kmhfl["County"].astype(str).str.contains(COUNTY_NAME, case=False)].copy()
    kmhfl = kmhfl[kmhfl["Operation status"].astype(str).str.contains("Operational", case=False)]
    kmhfl_names = [_norm_name(n) for n in kmhfl["Name"]]

    records = []
    matched = 0
    for _, row in maina_gdf.iterrows():
        rec = {
            "facility_id": f"MAINA-{len(records)+1:03d}",
            "name": row["Facility name"],
            "facility_type": _map_maina_type(row["Facility type"]),
            "facility_type_raw": row["Facility type"],
            "ownership": _map_maina_owner(row["Ownership"]),
            "ownership_raw": row["Ownership"],
            "keph_level": None,
            "kmhfl_ward": None,
            "kmhfl_name": None,
            "coordinate_source": row.get("LL source"),
            "source": "Maina et al. 2019 public-sector MFL",
            "geometry": row.geometry,
        }
        idx = _best_match(row["Facility name"], kmhfl_names)
        if idx is not None:
            krow = kmhfl.iloc[idx]
            rec["keph_level"] = krow["Keph level"]
            rec["kmhfl_ward"] = krow["Ward"]
            rec["kmhfl_name"] = krow["Name"]
            rec["ownership"] = _map_kmhfl_owner(krow["Owner"])
            rec["facility_type"] = _map_kmhfl_type(krow["Facility type"], krow["Keph level"])
            matched += 1
        records.append(rec)

    facilities = gpd.GeoDataFrame(records, crs=CRS_WGS84)

    # Add OSM facilities that are not already represented within 250 m.
    osm_frames = []
    healthsites_path = RAW_FILES["healthsites"]
    if healthsites_path.exists():
        osm_frames.append(_facility_points_from_osm(healthsites_path, county, "healthsites.io / OSM"))
    hotosm_path = DATA_RAW / "facilities" / "hotosm" / "health_facilities.geojson"
    if not hotosm_path.exists():
        zpath = RAW_FILES["hotosm_zip"]
        if zpath.exists():
            with zipfile.ZipFile(zpath) as zf:
                zf.extractall(hotosm_path.parent)
    if hotosm_path.exists():
        osm_frames.append(_facility_points_from_osm(hotosm_path, county, "HOT OSM export"))

    osm_added = 0
    if osm_frames:
        osm = pd.concat(osm_frames, ignore_index=True)
        osm = gpd.GeoDataFrame(osm, geometry="geometry", crs=CRS_WGS84)
        osm_utm = osm.to_crs(CRS_UTM37S)
        fac_utm = facilities.to_crs(CRS_UTM37S)
        existing = unary_union(fac_utm.geometry.buffer(250))
        for _, row in osm_utm.iterrows():
            if existing.contains(row.geometry) or existing.intersects(row.geometry.buffer(1)):
                continue
            amenity = str(row.get("amenity") or row.get("healthcare") or "").lower()
            if "hospital" in amenity:
                ftype = "Hospital"
            elif "clinic" in amenity or "doctor" in amenity:
                ftype = "Clinic"
            else:
                ftype = "Other"
            owner_raw = str(row.get("operator_type") or "").lower()
            if "government" in owner_raw or "public" in owner_raw:
                owner = "Public (MoH / county)"
            elif "religious" in owner_raw or "faith" in owner_raw:
                owner = "Faith-based"
            elif "ngo" in owner_raw:
                owner = "NGO"
            elif "private" in owner_raw:
                owner = "Private"
            else:
                owner = "Other / unknown"
            facilities = pd.concat(
                [
                    facilities,
                    gpd.GeoDataFrame(
                        [
                            {
                                "facility_id": f"OSM-{osm_added+1:03d}",
                                "name": row["name"],
                                "facility_type": ftype,
                                "facility_type_raw": amenity,
                                "ownership": owner,
                                "ownership_raw": row.get("operator_type"),
                                "keph_level": None,
                                "kmhfl_ward": None,
                                "kmhfl_name": None,
                                "coordinate_source": "OpenStreetMap",
                                "source": row["source_layer"],
                                "geometry": gpd.GeoSeries([row.geometry], crs=CRS_UTM37S).to_crs(CRS_WGS84).iloc[0],
                            }
                        ],
                        crs=CRS_WGS84,
                    ),
                ],
                ignore_index=True,
            )
            osm_added += 1
            existing = unary_union([existing, row.geometry.buffer(250)])

    facilities = gpd.GeoDataFrame(facilities, geometry="geometry", crs=CRS_WGS84)
    facilities = gpd.clip(facilities, county)
    # Spatial join to wards
    fac_utm = facilities.to_crs(CRS_UTM37S)
    wards_utm = wards.to_crs(CRS_UTM37S)
    joined = gpd.sjoin(fac_utm, wards_utm[["ward", "constituency", "subcounty", "geometry"]], how="left", predicate="within")
    facilities["ward"] = joined["ward"].values
    facilities["constituency"] = joined["constituency"].values
    facilities["subcounty"] = joined["subcounty"].values
    facilities["lon"] = facilities.geometry.x
    facilities["lat"] = facilities.geometry.y
    facilities["in_access_network"] = facilities["ownership"].isin(
        ["Public (MoH / county)", "Faith-based", "NGO", "CBO"]
    ) | facilities["source"].str.contains("Maina")

    meta = {
        "maina_makueni_rows": int(n_maina),
        "maina_with_coordinates": int(len(maina_gdf)),
        "kmhfl_2017_makueni": int(len(kmhfl)),
        "kmhfl_name_matches": int(matched),
        "osm_facilities_added": int(osm_added),
        "analysis_facilities": int(len(facilities)),
        "access_network_facilities": int(facilities["in_access_network"].sum()),
    }
    return facilities, meta


def clip_worldpop(county: gpd.GeoDataFrame) -> Path:
    src_path = RAW_FILES["worldpop"]
    out_wgs = DATA_PROCESSED / "makueni_worldpop_2025_100m.tif"
    county_wgs = county.to_crs(CRS_WGS84)
    with rasterio.open(src_path) as src:
        geoms = [mapping(geom) for geom in county_wgs.geometry]
        data, transform = mask(src, geoms, crop=True, nodata=0)
        profile = src.profile.copy()
        profile.update(
            height=data.shape[1],
            width=data.shape[2],
            transform=transform,
            nodata=0,
            compress="deflate",
            tiled=True,
        )
        data = np.where(np.isfinite(data), data, 0)
        data = np.where(data < 0, 0, data)
        with rasterio.open(out_wgs, "w", **profile) as dst:
            dst.write(data)
    return out_wgs


def population_cells(raster_path: Path, county: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    with rasterio.open(raster_path) as src:
        band = src.read(1)
        transform = src.transform
        rows, cols = np.where(band > 0)
        values = band[rows, cols]
        xs, ys = rasterio.transform.xy(transform, rows, cols, offset="center")
        cells = gpd.GeoDataFrame(
            {"pop": values.astype(float), "row": rows, "col": cols},
            geometry=gpd.points_from_xy(xs, ys),
            crs=src.crs,
        )
    cells = cells.to_crs(CRS_WGS84)
    cells = gpd.clip(cells, county)
    cells = cells[cells["pop"] > 0].reset_index(drop=True)
    cells["cell_id"] = np.arange(len(cells))
    return cells


def zonal_population(cells: gpd.GeoDataFrame, polygons: gpd.GeoDataFrame, key: str) -> pd.DataFrame:
    joined = gpd.sjoin(cells.to_crs(CRS_WGS84), polygons[[key, "geometry"]], how="left", predicate="within")
    summary = joined.groupby(key, dropna=False)["pop"].sum().rename("population").reset_index()
    return summary


OVERPASS_ENDPOINTS = [
    "https://overpass.kumi.systems/api",
    "https://overpass.private.coffee/api",
    "https://overpass-api.de/api",
]


def _graph_from_local_pbf(county: gpd.GeoDataFrame):
    """Build a drive graph from a Kenya OSM extract, avoiding Overpass rate limits."""
    import osmnx as ox
    from pyrosm import OSM

    pbf = DATA_RAW / "osm" / "kenya-latest.osm.pbf"
    if not pbf.exists():
        return None
    county_wgs = county.to_crs(CRS_WGS84)
    buffered = (
        county_wgs.to_crs(CRS_UTM37S).buffer(2000).to_crs(CRS_WGS84).iloc[0]
    )
    minx, miny, maxx, maxy = buffered.bounds
    osm = OSM(str(pbf), bounding_box=[minx, miny, maxx, maxy])
    nodes, edges = osm.get_network(network_type="driving", nodes=True)
    if nodes is None or edges is None or len(edges) == 0:
        raise RuntimeError("Local OSM extract returned no driving roads for Makueni")
    graph = osm.to_graph(nodes, edges, graph_type="networkx")
    graph.graph["crs"] = CRS_WGS84
    try:
        graph = ox.distance.add_edge_lengths(graph)
    except Exception:
        pass
    return graph


def download_roads(county: gpd.GeoDataFrame):
    import osmnx as ox

    graph_path = DATA_RAW / "osm" / "makueni_drive.graphml"
    pkl_path = graph_path.with_suffix(".pkl")
    if graph_path.exists():
        graph = ox.load_graphml(graph_path)
    elif pkl_path.exists():
        import pickle
        with open(pkl_path, "rb") as handle:
            graph = pickle.load(handle)
    else:
        graph = None
        try:
            graph = _graph_from_local_pbf(county)
        except Exception as exc:  # noqa: BLE001
            print(f"Local OSM extract failed: {exc}")
            graph = None
        if graph is None:
            ox.settings.use_cache = True
            ox.settings.cache_folder = str(DATA_RAW / "osmnx_cache")
            ox.settings.log_console = False
            ox.settings.requests_timeout = 180
            ox.settings.overpass_rate_limit = True
            polygon = (
                county.to_crs(CRS_UTM37S).buffer(2000).to_crs(CRS_WGS84).geometry.iloc[0]
            )
            last_error = None
            for endpoint in OVERPASS_ENDPOINTS:
                try:
                    ox.settings.overpass_url = endpoint
                    graph = ox.graph_from_polygon(polygon, network_type="drive", simplify=True)
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    print(f"Overpass endpoint failed ({endpoint}): {exc}")
            if graph is None:
                raise RuntimeError(f"Could not build OSM road graph: {last_error}")
        graph_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            ox.save_graphml(graph, graph_path)
        except Exception:
            import pickle
            with open(graph_path.with_suffix(".pkl"), "wb") as handle:
                pickle.dump(graph, handle)

    edges = ox.graph_to_gdfs(graph, nodes=False).reset_index()
    keep_cols = [c for c in ["u", "v", "key", "highway", "name", "length", "geometry"] if c in edges.columns]
    edges = edges[keep_cols]
    if edges.crs is None:
        edges = edges.set_crs(CRS_WGS84)
    else:
        edges = edges.to_crs(CRS_WGS84)
    return graph, edges


def clean_all() -> dict:
    ensure_dirs()
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    county, sub, wards = load_makueni_boundaries()
    facilities, fac_meta = build_facilities(county, wards)
    raster_path = clip_worldpop(county)
    cells = population_cells(raster_path, county)

    county_utm = county.to_crs(CRS_UTM37S)
    wards_utm = wards.to_crs(CRS_UTM37S)
    sub_utm = sub.to_crs(CRS_UTM37S)
    wards = wards.copy()
    sub = sub.copy()
    county = county.copy()
    wards["area_km2"] = wards_utm.geometry.area / 1e6
    sub["area_km2"] = sub_utm.geometry.area / 1e6
    county["area_km2"] = float(county_utm.geometry.area.iloc[0] / 1e6)

    ward_pop = zonal_population(cells, wards, "ward")
    sub_pop = zonal_population(cells, sub, "subcounty")
    wards = wards.merge(ward_pop, on="ward", how="left")
    sub = sub.merge(sub_pop, on="subcounty", how="left")
    wards["population"] = wards["population"].fillna(0)
    sub["population"] = sub["population"].fillna(0)
    county["population_worldpop_2025"] = float(cells["pop"].sum())
    county["population_knbs_2019"] = KNBS_2019["population"]

    graph, edges = download_roads(county)

    # Persist compact processed layers (WGS84 GeoJSON + UTM GeoPackage).
    county.to_file(DATA_PROCESSED / "makueni_county.geojson", driver="GeoJSON")
    wards.to_file(DATA_PROCESSED / "makueni_wards.geojson", driver="GeoJSON")
    sub.to_file(DATA_PROCESSED / "makueni_subcounties.geojson", driver="GeoJSON")
    facilities.to_file(DATA_PROCESSED / "makueni_facilities.geojson", driver="GeoJSON")
    roads_map = edges.to_crs(CRS_UTM37S).copy()
    roads_map["geometry"] = roads_map.geometry.simplify(50, preserve_topology=True)
    roads_map = roads_map.to_crs(CRS_WGS84)
    roads_map.to_file(DATA_PROCESSED / "makueni_roads.geojson", driver="GeoJSON")

    gpkg = DATA_PROCESSED / "makueni_access.gpkg"
    if gpkg.exists():
        gpkg.unlink()
    county.to_crs(CRS_UTM37S).to_file(gpkg, layer="county", driver="GPKG")
    wards.to_crs(CRS_UTM37S).to_file(gpkg, layer="wards", driver="GPKG")
    sub.to_crs(CRS_UTM37S).to_file(gpkg, layer="subcounties", driver="GPKG")
    facilities.to_crs(CRS_UTM37S).to_file(gpkg, layer="facilities", driver="GPKG")
    roads_map.to_crs(CRS_UTM37S).to_file(gpkg, layer="roads", driver="GPKG")

    # Population cells can be large as GeoJSON; store a thinned CSV of centroids for reuse.
    cells_out = cells[["cell_id", "pop", "geometry"]].copy()
    cells_out["lon"] = cells_out.geometry.x
    cells_out["lat"] = cells_out.geometry.y
    cells_out.drop(columns="geometry").to_csv(DATA_PROCESSED / "population_cells.csv", index=False)

    wards.drop(columns="geometry").to_csv(DATA_PROCESSED / "wards_base.csv", index=False)
    sub.drop(columns="geometry").to_csv(DATA_PROCESSED / "subcounties_base.csv", index=False)
    facilities.drop(columns="geometry").to_csv(DATA_PROCESSED / "facilities.csv", index=False)
    pd.DataFrame([KNBS_2019]).to_csv(DATA_PROCESSED / "knbs_2019_makueni.csv", index=False)

    summary = {
        "crs_storage": CRS_WGS84,
        "crs_analysis": CRS_UTM37S,
        "n_wards": int(len(wards)),
        "n_subcounties": int(len(sub)),
        "n_facilities": int(len(facilities)),
        "n_population_cells": int(len(cells)),
        "worldpop_2025_sum": float(cells["pop"].sum()),
        "knbs_2019": KNBS_2019,
        "county_area_km2": float(county["area_km2"].iloc[0]),
        "n_road_edges": int(len(edges)),
        "facilities": fac_meta,
    }
    write_json(DATA_PROCESSED / "cleaning_summary.json", summary)
    return summary
