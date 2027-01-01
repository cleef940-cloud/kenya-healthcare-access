"""Project paths, CRS choices, and documented analysis parameters."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
DATA_POWERBI = ROOT / "data" / "powerbi"
MAPS = ROOT / "maps"
DASHBOARD = ROOT / "dashboard"
REPORTS = ROOT / "reports"
NOTEBOOKS = ROOT / "notebooks"

# Geographic CRS for storage and web maps; projected CRS for distance.
CRS_WGS84 = "EPSG:4326"
CRS_UTM37S = "EPSG:21037"  # WGS 84 / UTM zone 37S — Makueni lies south of the equator

COUNTY_NAME = "Makueni"
DOWNLOAD_DATE = "2027-01-01"

# Access thresholds used in the literature and Kenyan health-sector planning.
EUCLIDEAN_KM = 5.0
TRAVEL_MINUTES = 60.0
WALK_KMH = 5.0

# Assumed motorised speeds (km/h) by OSM highway class. Rural Kenyan roads are
# often slower than posted maxima; these are conservative planning speeds.
DRIVE_SPEEDS_KMH = {
    "motorway": 80,
    "motorway_link": 50,
    "trunk": 70,
    "trunk_link": 45,
    "primary": 60,
    "primary_link": 40,
    "secondary": 50,
    "secondary_link": 35,
    "tertiary": 40,
    "tertiary_link": 30,
    "unclassified": 30,
    "residential": 25,
    "living_street": 15,
    "service": 20,
    "track": 15,
    "road": 25,
}

# Spatial statistics
MORAN_PERMUTATIONS = 999
RANDOM_SEED = 42

# Source catalogue — keep in sync with data/README.md
SOURCES = {
    "geoboundaries_adm1": {
        "url": "https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM1/",
        "file_url": "https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/KEN/ADM1/geoBoundaries-KEN-ADM1.geojson",
        "licence": "Public Domain (geoBoundaries gbOpen; source RCMRD / Africa GeoPortal)",
    },
    "geoboundaries_adm2": {
        "url": "https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM2/",
        "file_url": "https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/KEN/ADM2/geoBoundaries-KEN-ADM2.geojson",
        "licence": "CC BY 3.0 IGO (IEBC / OCHA ROSEA via geoBoundaries)",
    },
    "geoboundaries_adm3": {
        "url": "https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM3/",
        "file_url": "https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/KEN/ADM3/geoBoundaries-KEN-ADM3.geojson",
        "licence": "CC BY 4.0 (geoBoundaries; Kenya County Assembly ward boundaries)",
    },
    "maina_facilities": {
        "url": "https://doi.org/10.6084/m9.figshare.7725374",
        "file_url": "https://ndownloader.figshare.com/files/14379593",
        "licence": "CC0 (Maina et al. 2019, figshare)",
    },
    "kmhfl_2017": {
        "url": "https://data.humdata.org/dataset/kenya-health-facilities-in-kenya",
        "file_url": "https://data.humdata.org/dataset/7b9c2851-dc37-4a88-9dcb-62e55eb91baf/resource/df6bfc55-3b25-4309-a1b4-74afba434956/download/kenya-health-facilities-2017_08_02.xlsx",
        "licence": "CC BY (Kenya Ministry of Health / HDX)",
    },
    "healthsites": {
        "url": "https://data.humdata.org/dataset/kenya-healthsites",
        "file_url": "https://data.humdata.org/dataset/df79db22-da00-4c05-bda0-79c14f27132d/resource/a1616a48-1583-4e9f-8f09-7021a63ff5bd/download/kenya.geojson",
        "licence": "ODbL (OpenStreetMap / healthsites.io via HDX)",
    },
    "hotosm_health": {
        "url": "https://data.humdata.org/dataset/hotosm_ken_health_facilities",
        "file_url": "https://production-raw-data-api.s3.amazonaws.com/ISO3/KEN/health_facilities/hotosm_ken_health_facilities_osm_geojson.zip",
        "licence": "ODbL (OpenStreetMap / HOT via HDX)",
    },
    "worldpop_2025": {
        "url": "https://hub.worldpop.org/geodata/summary?id=49730",
        "file_url": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/KEN/v1/100m/constrained/ken_pop_2025_CN_100m_R2025A_v1.tif",
        "licence": "CC BY 4.0 (WorldPop, University of Southampton)",
    },
    "osm_roads": {
        "url": "https://www.openstreetmap.org/",
        "file_url": "https://download.openstreetmap.fr/extracts/africa/kenya-latest.osm.pbf (clipped to Makueni; Overpass used only as fallback)",
        "licence": "ODbL (OpenStreetMap contributors)",
    },
    "knbs_2019": {
        "url": "https://www.knbs.or.ke/reports/kenya-census-2019/",
        "file_url": "County totals transcribed from KNBS 2019 KPHC Volume I / Makueni County Statistical Abstract 2024",
        "licence": "Kenya National Bureau of Statistics — cite KNBS; figures used for validation only",
    },
}
