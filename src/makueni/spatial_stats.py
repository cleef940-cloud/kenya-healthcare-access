"""Global and local spatial autocorrelation of poor healthcare access."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
from esda.getisord import G_Local
from esda.moran import Moran, Moran_Local
from libpysal.weights import Queen

from makueni.config import CRS_UTM37S, DATA_PROCESSED, MORAN_PERMUTATIONS, RANDOM_SEED
from makueni.io_utils import write_json


def _lisa_labels(q, p, alpha=0.05):
    labels = []
    for qi, pi in zip(q, p):
        if pi >= alpha:
            labels.append("Not significant")
        elif qi == 1:
            labels.append("High-High")
        elif qi == 2:
            labels.append("Low-High")
        elif qi == 3:
            labels.append("Low-Low")
        elif qi == 4:
            labels.append("High-Low")
        else:
            labels.append("Not significant")
    return labels


def _gistar_labels(z, p, alpha=0.05):
    labels = []
    for zi, pi in zip(z, p):
        if pi >= alpha:
            labels.append("Not significant")
        elif zi > 0:
            labels.append("Hotspot (poor access)")
        else:
            labels.append("Coldspot (better access)")
    return labels


def run_spatial_stats() -> dict:
    wards = gpd.read_file(DATA_PROCESSED / "makueni_wards_access.geojson").to_crs(CRS_UTM37S)
    wards = wards.sort_values("ward").reset_index(drop=True)
    y = wards["pct_beyond_5km"].astype(float).to_numpy()
    y_time = wards["mean_travel_min"].astype(float).to_numpy()

    w = Queen.from_dataframe(wards, use_index=False)
    w.transform = "r"
    w_star = Queen.from_dataframe(wards, use_index=False)
    w_star.transform = "r"

    np.random.seed(RANDOM_SEED)
    moran_5km = Moran(y, w, permutations=MORAN_PERMUTATIONS)
    moran_time = Moran(y_time, w, permutations=MORAN_PERMUTATIONS)
    lisa = Moran_Local(y, w, permutations=MORAN_PERMUTATIONS, seed=RANDOM_SEED)
    gistar = G_Local(y, w_star, star=0.5, permutations=MORAN_PERMUTATIONS, seed=RANDOM_SEED)

    wards["lisa_q"] = lisa.q
    wards["lisa_p"] = lisa.p_sim
    wards["lisa_I"] = lisa.Is
    wards["lisa_cluster"] = _lisa_labels(lisa.q, lisa.p_sim)
    wards["gistar_z"] = gistar.Zs
    wards["gistar_p"] = gistar.p_sim
    wards["gistar_cluster"] = _gistar_labels(gistar.Zs, gistar.p_sim)

    # Underserved: below-median supply AND above-median share beyond 5 km,
    # or a Gi* hotspot of poor Euclidean access.
    supply_cut = wards["facilities_per_10k"].median()
    gap_cut = wards["pct_beyond_5km"].median()
    wards["underserved"] = (
        ((wards["facilities_per_10k"] <= supply_cut) & (wards["pct_beyond_5km"] >= gap_cut))
        | (wards["gistar_cluster"] == "Hotspot (poor access)")
    )

    wards.to_file(DATA_PROCESSED / "makueni_wards_access.geojson", driver="GeoJSON")
    wards.to_file(DATA_PROCESSED / "makueni_access.gpkg", layer="wards_access", driver="GPKG")
    wards.drop(columns="geometry").to_csv(DATA_PROCESSED / "ward_access.csv", index=False)

    underserved = (
        wards.loc[wards["underserved"], ["ward", "subcounty", "population", "n_facilities", "facilities_per_10k", "pct_beyond_5km", "pct_within_60min", "mean_travel_min", "lisa_cluster", "gistar_cluster"]]
        .sort_values(["pct_beyond_5km", "facilities_per_10k"], ascending=[False, True])
    )
    underserved.to_csv(DATA_PROCESSED / "underserved_wards.csv", index=False)

    summary = {
        "variable_lisa_gistar": "pct_beyond_5km",
        "weights": "Queen contiguity, row-standardised",
        "permutations": MORAN_PERMUTATIONS,
        "moran_pct_beyond_5km": {
            "I": float(moran_5km.I),
            "EI": float(moran_5km.EI),
            "p_sim": float(moran_5km.p_sim),
            "z_sim": float(moran_5km.z_sim),
        },
        "moran_mean_travel_min": {
            "I": float(moran_time.I),
            "EI": float(moran_time.EI),
            "p_sim": float(moran_time.p_sim),
            "z_sim": float(moran_time.z_sim),
        },
        "lisa_counts": wards["lisa_cluster"].value_counts().to_dict(),
        "gistar_counts": wards["gistar_cluster"].value_counts().to_dict(),
        "n_underserved_wards": int(wards["underserved"].sum()),
        "underserved_wards": underserved["ward"].tolist(),
        "underserved_population": float(wards.loc[wards["underserved"], "population"].sum()),
    }
    write_json(DATA_PROCESSED / "spatial_stats_summary.json", summary)
    return summary
