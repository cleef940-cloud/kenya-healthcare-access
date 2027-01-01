"""Download public source files into data/raw."""

from __future__ import annotations

import zipfile
from pathlib import Path

from makueni.config import DATA_RAW, SOURCES
from makueni.io_utils import download_file, ensure_dirs, write_json


RAW_FILES = {
    "adm1": DATA_RAW / "boundaries" / "geoBoundaries-KEN-ADM1.geojson",
    "adm2": DATA_RAW / "boundaries" / "geoBoundaries-KEN-ADM2.geojson",
    "adm3": DATA_RAW / "boundaries" / "geoBoundaries-KEN-ADM3.geojson",
    "maina": DATA_RAW / "facilities" / "maina_ssa_mfl_2019.xlsx",
    "kmhfl": DATA_RAW / "facilities" / "kmhfl_2017.xlsx",
    "healthsites": DATA_RAW / "facilities" / "kenya_healthsites.geojson",
    "hotosm_zip": DATA_RAW / "facilities" / "hotosm_ken_health_facilities.geojson.zip",
    "worldpop": DATA_RAW / "worldpop" / "ken_pop_2025_CN_100m_R2025A_v1.tif",
    "osm_pbf": DATA_RAW / "osm" / "kenya-latest.osm.pbf",
}


def download_all(force: bool = False) -> dict:
    ensure_dirs()
    if force:
        for path in RAW_FILES.values():
            if path.exists():
                path.unlink()

    download_file(SOURCES["geoboundaries_adm1"]["file_url"], RAW_FILES["adm1"])
    download_file(SOURCES["geoboundaries_adm2"]["file_url"], RAW_FILES["adm2"])
    download_file(SOURCES["geoboundaries_adm3"]["file_url"], RAW_FILES["adm3"])
    download_file(SOURCES["maina_facilities"]["file_url"], RAW_FILES["maina"])
    download_file(SOURCES["kmhfl_2017"]["file_url"], RAW_FILES["kmhfl"])
    download_file(SOURCES["healthsites"]["file_url"], RAW_FILES["healthsites"])
    download_file(SOURCES["hotosm_health"]["file_url"], RAW_FILES["hotosm_zip"])
    download_file(SOURCES["worldpop_2025"]["file_url"], RAW_FILES["worldpop"], timeout=300)
    download_file(
        "https://download.openstreetmap.fr/extracts/africa/kenya-latest.osm.pbf",
        RAW_FILES["osm_pbf"],
        timeout=300,
    )

    hotosm_dir = DATA_RAW / "facilities" / "hotosm"
    hotosm_dir.mkdir(parents=True, exist_ok=True)
    geojson = hotosm_dir / "health_facilities.geojson"
    if not geojson.exists():
        with zipfile.ZipFile(RAW_FILES["hotosm_zip"]) as zf:
            zf.extractall(hotosm_dir)

    manifest = {
        "download_date": "2027-01-01",
        "files": {key: str(path.relative_to(DATA_RAW.parent.parent)) for key, path in RAW_FILES.items()},
        "sources": SOURCES,
    }
    write_json(DATA_RAW / "download_manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    download_all()
