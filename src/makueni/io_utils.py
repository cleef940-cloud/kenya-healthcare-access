"""Shared I/O helpers."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

from makueni.config import DATA_PROCESSED, DATA_RAW


def ensure_dirs() -> None:
    for path in (DATA_RAW, DATA_PROCESSED):
        path.mkdir(parents=True, exist_ok=True)


def download_file(url: str, dest: Path, timeout: int = 180) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    headers = {"User-Agent": "makueni-healthcare-access/1.0 (research portfolio)"}
    with requests.get(url, stream=True, timeout=timeout, headers=headers) as response:
        response.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as handle:
            for chunk in response.iter_content(chunk_size=1 << 16):
                if chunk:
                    handle.write(chunk)
        tmp.replace(dest)
    return dest


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def read_processed(name: str) -> gpd.GeoDataFrame:
    return gpd.read_file(DATA_PROCESSED / name)


def read_table(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA_PROCESSED / name)
