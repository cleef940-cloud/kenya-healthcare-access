# Data sources and licences

All inputs are public. Raw national files are downloaded by `scripts/00_download_data.py` and are **not** committed. Small clipped products live in `data/processed/`. Download date for this build: **1 January 2027**.

| Dataset | What we use | Source URL | Licence | Download date |
| --- | --- | --- | --- | --- |
| Kenya counties (ADM1) | Makueni County outline | [geoBoundaries API](https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM1/) · [GeoJSON](https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/KEN/ADM1/geoBoundaries-KEN-ADM1.geojson) | Public domain (RCMRD / Africa GeoPortal via geoBoundaries gbOpen) | 2027-01-01 |
| Kenya constituencies (ADM2) | Six Makueni constituencies, used as planning sub-counties | [geoBoundaries API](https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM2/) · [GeoJSON](https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/KEN/ADM2/geoBoundaries-KEN-ADM2.geojson) | CC BY 3.0 IGO (IEBC / OCHA ROSEA via geoBoundaries) | 2027-01-01 |
| Kenya wards (ADM3) | 30 Makueni wards | [geoBoundaries API](https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM3/) · [GeoJSON](https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/KEN/ADM3/geoBoundaries-KEN-ADM3.geojson) | CC BY 4.0 | 2027-01-01 |
| Public health facilities, SSA | Geocoded Makueni facilities (primary access layer) | Maina et al. 2019, [figshare DOI 10.6084/m9.figshare.7725374](https://doi.org/10.6084/m9.figshare.7725374) · [file](https://ndownloader.figshare.com/files/14379593) | CC0 | 2027-01-01 |
| Kenya Master Health Facility List, August 2017 | KEPH level, ownership, ward names; no coordinates | [HDX](https://data.humdata.org/dataset/kenya-health-facilities-in-kenya) · [XLSX](https://data.humdata.org/dataset/7b9c2851-dc37-4a88-9dcb-62e55eb91baf/resource/df6bfc55-3b25-4309-a1b4-74afba434956/download/kenya-health-facilities-2017_08_02.xlsx) | CC BY (Kenya Ministry of Health / HDX) | 2027-01-01 |
| Kenya healthsites | OSM facility points used to fill unmatched sites | [HDX Kenya Healthsites](https://data.humdata.org/dataset/kenya-healthsites) · [GeoJSON](https://data.humdata.org/dataset/df79db22-da00-4c05-bda0-79c14f27132d/resource/a1616a48-1583-4e9f-8f09-7021a63ff5bd/download/kenya.geojson) | ODbL | 2027-01-01 |
| HOT OSM health facilities | Second OSM extract for completeness checks | [HDX HOT OSM Kenya](https://data.humdata.org/dataset/hotosm_ken_health_facilities) · [GeoJSON zip](https://production-raw-data-api.s3.amazonaws.com/ISO3/KEN/health_facilities/hotosm_ken_health_facilities_osm_geojson.zip) | ODbL | 2027-01-01 |
| WorldPop 2025 constrained 100 m | Population surface, clipped to Makueni | [WorldPop R2025A Kenya 2025](https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/KEN/v1/100m/constrained/ken_pop_2025_CN_100m_R2025A_v1.tif) | CC BY 4.0 | 2027-01-01 |
| KNBS 2019 census | County total used only to validate the WorldPop sum | [KNBS 2019 reports](https://www.knbs.or.ke/reports/kenya-census-2019/); figures also reproduced in the Makueni County Statistical Abstract 2024 | Cite KNBS; not redistributed as a census micro-file | 2027-01-01 |
| OpenStreetMap roads | Drive network for travel time | [Kenya PBF, openstreetmap.fr](https://download.openstreetmap.fr/extracts/africa/kenya-latest.osm.pbf), clipped to Makueni with pyrosm. Overpass is only a fallback. | ODbL | 2027-01-01 |

## Why these facility lists

The live Kenya Master Health Facility Registry API (`api.kmhfr.health.go.ke`) did not complete a TLS handshake from this environment on 1 January 2027. The analysis therefore uses the published Maina et al. (2019) geocoded public-sector list, enriched with 2017 KMHFL attributes by name matching, and supplemented with OSM points that fall more than 250 m from an existing facility.

County planning documents report more facilities than these public extracts (Makueni CIDP 2023–2027: about 238 facilities; Statistical Abstract tables for 2019–2023 list roughly 326–365 depending on year and whether private clinics are included). Completeness is treated as a limitation, not as a field-validated census.

## Coordinate reference systems

- Storage and web maps: **EPSG:4326** (WGS 84).
- Distance, area, buffers, and network snapping: **EPSG:21037** (WGS 84 / UTM zone 37S). Makueni lies south of the equator, so the southern UTM zone is the appropriate metric CRS.

## Processed files committed

See `data/processed/` for clipped boundaries, facilities, roads, ward indicators, and a GeoPackage used by QGIS. `data/powerbi/` holds tidy CSVs for Power BI. The national WorldPop GeoTIFF and OSM caches stay in `data/raw/` and are gitignored.

## Attribution

- geoBoundaries: Runfola et al. and source agencies listed above.
- WorldPop: www.worldpop.org, University of Southampton.
- Maina J, Ouma PO, Macharia PM, et al. 2019. *Scientific Data* 6:134.
- OpenStreetMap contributors.
- Kenya Ministry of Health / HDX for the 2017 KMHFL extract.
