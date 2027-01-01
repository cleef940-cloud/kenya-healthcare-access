# Mapping Healthcare Access and Spatial Health Inequalities in Kenya

Ward- and sub-county-level analysis of geographic access to health facilities in **Makueni County**.

**Research question.** How does geographical location relate to access to healthcare services in Makueni County?

This repository is a reproducible geospatial epidemiology portfolio project. It is relevant to research roles that combine GIS, travel-time accessibility, and hotspot mapping, including work of the kind done at CEMA, University of Nairobi — for example healthcare accessibility for rabies post-exposure vaccines in rural Kenya, cholera hotspot identification, measles vaccination-gap mapping, geostatistical modelling, and the [CEMA Analytics Hub](https://analytics.cema.africa/).

## Key findings

WorldPop 2025 estimates **1,068,143** people in Makueni. The access network used here has **198** public-sector facilities (**1.85 per 10,000** people). A further 17 mapped sites are private or unmatched OSM points and are shown on facility maps but excluded from the access denominator.

| Indicator | County result |
| --- | --- |
| Population within 5 km of a facility (Euclidean) | **93.4%** |
| Population within 60 minutes by motorised road travel | **99.9%** |
| Population within 60 minutes walking | **75.1%** |
| Mean Euclidean distance | **2.44 km** |
| Mean motorised travel time | **10.3 minutes** |
| Mean walking time | **44.6 minutes** |

Straight-line distance and road travel time are not interchangeable. A 60-minute motorised threshold covers almost the whole county, so it hides gaps that remain visible on the 5 km and walking measures. About **70,000** people live more than 5 km from a mapped facility, and about **266,000** people are more than 60 minutes away on foot.

The lowest 5 km coverage is in **Kiima Kiu/Kalanzoni (71.0%)**, **Masongaleni (80.7%)**, **Thange (86.6%)**, and **Mtito Andei (86.7%)**. Kilome (85.1%) and Kibwezi East (88.0%) are the weakest constituencies.

Global Moran’s I for the ward share of people beyond 5 km is **0.122** (p = 0.083): mild positive clustering that is not significant at 5%. Mean motorised travel time is more clustered (I = **0.198**, p = 0.025). Nine wards, with about **336,000** people, are flagged as underserved: Kiima Kiu/Kalanzoni, Masongaleni, Thange, Mtito Andei, Nguumo, Kiteta/Kisau, Kikumbulyu South, Kikumbulyu North, and Ivingoni/Nzambani.

![Access overview](maps/00_access_overview.png)

![Underserved wards](maps/10_underserved_wards.png)

Full maps, tables, and interpretation are in [`reports/makueni_healthcare_access_report.pdf`](reports/makueni_healthcare_access_report.pdf).

## Methods

1. Clip geoBoundaries county, constituency, and ward polygons to Makueni. Constituencies are used as the six planning sub-counties.
2. Standardise facilities from Maina et al. (2019), attach 2017 KMHFL attributes by name, and add unmatched OSM sites.
3. Aggregate WorldPop 2025 100 m population to wards. Distances use **EPSG:21037** (WGS 84 / UTM 37S).
4. Estimate Euclidean distance and OSM road-network travel time separately, with assumed motorised speeds and 5 km/h walking.
5. Compute facilities per 10,000, population within 5 km / 60 minutes, Moran’s I, LISA, and Getis-Ord Gi*.

Limitations — incomplete facility lists, OSM road gaps, assumed speeds, modelled population, and no measure of quality or capacity — are documented in the report.

## How to reproduce

```bash
python3 -m pip install -r requirements.txt
make reproduce
```

`make reproduce` downloads public sources, rebuilds processed layers, runs accessibility and clustering, exports maps and the QGIS project, builds the dashboard and PDF, and executes the notebooks.

Individual steps:

```bash
python3 scripts/00_download_data.py
python3 scripts/01_clean_data.py
python3 scripts/02_accessibility_analysis.py
python3 scripts/03_make_maps.py
QT_QPA_PLATFORM=offscreen python3 scripts/04_build_qgis.py
python3 scripts/05_build_dashboard.py
python3 scripts/06_build_report.py
```

QGIS 3.x is needed only to rebuild the `.qgz` project. The committed project uses relative paths (`../data/processed/makueni_access.gpkg`) so it opens on Windows after cloning.

### Dashboard

The dashboard is a static Leaflet page with precomputed GeoJSON embedded in the HTML. It does not run analysis at startup.

```bash
python3 -m http.server 8765 --directory dashboard
```

Then open `http://localhost:8765`. You can also open `dashboard/index.html` directly. The dashboard is not published.

### R

```bash
Rscript r/reproduce_access_map.R
```

The script uses `sf` and `tmap` when `tmap` is installed, otherwise base `sf` plotting.

### Power BI

Tidy tables are in `data/powerbi/`.

## Repository structure

```
data/           source notes, small processed layers, Power BI CSVs
notebooks/      cleaning, geospatial analysis, accessibility
maps/           PNG exports and the QGIS project
dashboard/      static interactive map
reports/        research report (PDF and HTML source)
scripts/        command-line pipeline
src/makueni/    analysis package
r/              optional R map
```

Raw national downloads stay in `data/raw/` and are not committed. See [`data/README.md`](data/README.md) for URLs, licences, and the download date (1 January 2027).

## Skills demonstrated

- Geographic data processing and CRS standardisation
- Facility mapping by type, ownership, and KEPH level
- Population aggregation and choropleth mapping
- Euclidean versus road-network accessibility
- Spatial autocorrelation, LISA, and Gi* hotspot mapping
- Reproducible Python workflow, QGIS layout, and a lightweight dashboard
