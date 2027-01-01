"""Render the research report to HTML and PDF from precomputed results."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from weasyprint import HTML

from makueni.config import DATA_PROCESSED, MAPS, REPORTS, ROOT


def _fmt(n, d=1):
    return f"{n:,.{d}f}"


def build_report() -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    summary = json.loads((DATA_PROCESSED / "county_access_summary.json").read_text())
    spatial = json.loads((DATA_PROCESSED / "spatial_stats_summary.json").read_text())
    cleaning = json.loads((DATA_PROCESSED / "cleaning_summary.json").read_text())
    wards = pd.read_csv(DATA_PROCESSED / "ward_access.csv")
    sub = pd.read_csv(DATA_PROCESSED / "subcounty_access.csv")
    under = pd.read_csv(DATA_PROCESSED / "underserved_wards.csv")
    if "pct_within_5km" not in under.columns:
        under = under.merge(
            wards[["ward", "pct_within_5km", "pct_within_60min_walk"]],
            on="ward",
            how="left",
        )
    fac = pd.read_csv(DATA_PROCESSED / "facilities.csv")

    worst = wards.sort_values("pct_within_5km").head(8)
    best = wards.sort_values("pct_within_5km", ascending=False).head(5)

    def ward_rows(df):
        rows = []
        for _, r in df.iterrows():
            rows.append(
                "<tr>"
                f"<td>{r['ward']}</td><td>{r['subcounty']}</td>"
                f"<td>{_fmt(r['population'], 0)}</td><td>{int(r['n_facilities'])}</td>"
                f"<td>{_fmt(r['facilities_per_10k'], 2)}</td>"
                f"<td>{_fmt(r['pct_within_5km'])}</td>"
                f"<td>{_fmt(r.get('pct_within_60min_walk', float('nan')))}</td>"
                f"<td>{_fmt(r['mean_travel_min'])}</td>"
                "</tr>"
            )
        return "\n".join(rows)

    def sub_rows():
        rows = []
        for _, r in sub.sort_values("subcounty").iterrows():
            rows.append(
                "<tr>"
                f"<td>{r['subcounty']}</td><td>{_fmt(r['population'], 0)}</td>"
                f"<td>{int(r['n_facilities'])}</td><td>{_fmt(r['facilities_per_10k'], 2)}</td>"
                f"<td>{_fmt(r['pct_within_5km'])}</td>"
                f"<td>{_fmt(r.get('pct_within_60min_walk', float('nan')))}</td>"
                "</tr>"
            )
        return "\n".join(rows)

    type_counts = fac["facility_type"].value_counts().to_dict()
    owner_counts = fac["ownership"].value_counts().to_dict()
    moran = spatial["moran_pct_beyond_5km"]
    moran_t = spatial["moran_mean_travel_min"]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Mapping Healthcare Access and Spatial Health Inequalities in Kenya: Makueni County</title>
<style>
  @page {{ size: A4; margin: 18mm 16mm 20mm 16mm; }}
  body {{ font-family: "DejaVu Sans", sans-serif; color: #1b1f23; line-height: 1.45; font-size: 11pt; }}
  h1 {{ font-size: 18pt; margin-bottom: 0.2em; }}
  h2 {{ font-size: 13.5pt; margin-top: 1.3em; border-bottom: 1px solid #ddd; padding-bottom: 0.15em; }}
  h3 {{ font-size: 12pt; }}
  p, li {{ orphans: 3; widows: 3; }}
  .meta {{ color: #495057; }}
  img {{ width: 100%; margin: 0.4em 0 0.8em; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 9pt; margin: 0.6em 0 1em; }}
  th, td {{ border: 1px solid #ced4da; padding: 3px 5px; text-align: left; }}
  th {{ background: #f1f3f5; }}
  .caption {{ font-size: 9pt; color: #495057; margin-top: -0.4em; }}
</style>
</head>
<body>
<h1>Mapping Healthcare Access and Spatial Health Inequalities in Makueni County, Kenya</h1>
<p class="meta">Ward and sub-county geographic accessibility analysis · January 2027 · Portfolio research report</p>

<h2>Abstract</h2>
<p>This study asks how geographical location relates to access to healthcare services in Makueni County, Kenya. Using public facility lists, WorldPop 2025 population at 100 m, geoBoundaries wards and constituencies, and an OpenStreetMap drive network, it estimates Euclidean distance and road-network travel time from populated cells to the nearest public-sector facility. Of an estimated {_fmt(summary['population_worldpop_2025'], 0)} people, {_fmt(summary['pct_within_5km'])}% live within 5 km of a facility and {_fmt(summary['pct_within_60min_walk'])}% can reach one within 60 minutes on foot. Motorised travel of 60 minutes covers {_fmt(summary['pct_within_60min'])}% of the population, so the walking and straight-line measures are the more discriminating indicators of geographic inequality. Poor Euclidean access is only weakly clustered (Moran’s I = {_fmt(moran['I'], 3)}, p = {_fmt(moran['p_sim'], 3)}), while mean motorised travel time is more clearly clustered (I = {_fmt(moran_t['I'], 3)}, p = {_fmt(moran_t['p_sim'], 3)}). Nine wards, home to about {_fmt(spatial['underserved_population'], 0)} people, are flagged as underserved.</p>

<h2>1. Introduction</h2>
<p>Geographic access is a basic condition for using primary care, referral hospitals, and time-sensitive services. In rural counties, distance, road quality, and the spacing of dispensaries determine whether a household can reach care on foot or must pay for transport. Makueni County, in south-eastern Kenya, combines densely settled western highlands with drier, more sparsely settled eastern wards. That contrast makes it a useful case for ward-level access mapping.</p>
<p>The work is relevant to applied spatial epidemiology of the kind practised by the Center for Epidemiological Modelling and Analysis (CEMA), University of Nairobi. CEMA’s public portfolio includes healthcare accessibility for rabies post-exposure vaccines in rural Kenya, cholera hotspot identification, measles vaccination-gap mapping, geostatistical modelling, and an Analytics Hub (<a href="https://analytics.cema.africa/">https://analytics.cema.africa/</a>). The same skills — reproducible GIS, travel-time estimation, and hotspot detection — are used here for general facility access in Makueni.</p>
<p><strong>Research question.</strong> How does geographical location relate to access to healthcare services in Makueni County at ward and sub-county level?</p>

<h2>2. Methods</h2>
<h3>2.1 Study area and units</h3>
<p>Makueni County is analysed at two levels: 30 electoral wards and 6 constituencies. geoBoundaries labels the constituency layer as ADM2 “sub-counties”; recent county planning tables use the same six names (Kaiti, Kibwezi East, Kibwezi West, Kilome, Makueni, Mbooni). Ward populations are WorldPop aggregates, not KNBS ward counts, because the 2019 census volumes do not publish official ward totals.</p>
<h3>2.2 Coordinate reference system</h3>
<p>Layers are stored in EPSG:4326. All distances, areas, buffers, and network snapping use EPSG:21037 (WGS 84 / UTM zone 37S), which is appropriate because Makueni lies south of the equator.</p>
<h3>2.3 Data</h3>
<p>Facilities come primarily from the geocoded public-sector list of Maina et al. (2019). Names were matched to the 2017 Kenya Master Health Facility List to attach KEPH level and ownership. OpenStreetMap / healthsites points more than 250 m from an existing site were added. The live KMHFR API was unreachable on 1 January 2027. Population is the WorldPop 2025 constrained 100 m surface. Roads are the OpenStreetMap drive network extracted from the Kenya PBF published by openstreetmap.fr. Full source URLs and licences are in <code>data/README.md</code>.</p>
<p>After cleaning, the mapped inventory contains {cleaning['n_facilities']} facilities, of which {summary['n_access_facilities']} form the access network (public, faith-based, NGO/CBO, and Maina public-sector sites). KMHFL name matching attached attributes to {cleaning['facilities']['kmhfl_name_matches']} Maina sites.</p>
<h3>2.4 Access measures</h3>
<ul>
<li><strong>Euclidean distance</strong> from each populated 100 m cell centre to the nearest access-network facility, in metres on EPSG:21037. Coverage threshold: 5 km.</li>
<li><strong>Motorised travel time</strong> on the OSM drive graph, with assumed speeds by highway class (for example trunk 70 km/h, tertiary 40 km/h, residential 25 km/h). Off-network access to the nearest road node is walked at 5 km/h. Coverage threshold: 60 minutes.</li>
<li><strong>Walking travel time</strong> on the same graph at 5 km/h, plus the walk to the road. Coverage threshold: 60 minutes.</li>
<li><strong>Supply:</strong> access-network facilities per 10,000 WorldPop residents.</li>
</ul>
<p>These measures describe geographic availability. They do not measure waiting time, staffing, opening hours, fees, or quality.</p>
<h3>2.5 Spatial statistics</h3>
<p>Ward values of the percentage of people beyond 5 km, and of mean motorised travel time, were tested with global Moran’s I using Queen contiguity and 999 permutations. Local Moran’s I (LISA) and Getis-Ord Gi* locate clusters. A ward is flagged as underserved if it has below-median facilities per 10,000 and above-median share beyond 5 km, or if it is a Gi* hotspot of poor Euclidean access.</p>

<h2>3. Results</h2>
<h3>3.1 Facility distribution</h3>
<p>Mapped facilities are dominated by dispensaries ({type_counts.get('Dispensary', 0)}), followed by health centres ({type_counts.get('Health centre', 0)}), hospitals ({type_counts.get('Hospital', 0)}), clinics ({type_counts.get('Clinic', 0)}), and other sites ({type_counts.get('Other', 0)}). Ownership is mostly public ({owner_counts.get('Public (MoH / county)', 0)}), with faith-based ({owner_counts.get('Faith-based', 0)}), private ({owner_counts.get('Private', 0)}), and other providers. Facilities sit along the more densely settled western and central wards and along the Nairobi–Mombasa corridor towns; the south-eastern rangeland is thinner.</p>
<img src="{(MAPS / '01_facilities_by_type.png').as_uri()}" alt="Facilities by type"/>
<p class="caption">Figure 1. Mapped health facilities by type, with ward boundaries.</p>
<img src="{(MAPS / '03_ward_population.png').as_uri()}" alt="Ward population"/>
<p class="caption">Figure 2. WorldPop 2025 population by ward.</p>

<h3>3.2 County coverage</h3>
<p>Population-weighted mean Euclidean distance is {_fmt(summary['mean_eucl_km'], 2)} km. Mean motorised travel time is {_fmt(summary['mean_travel_min'])} minutes; mean walking time is {_fmt(summary['mean_walk_min'])} minutes. The county has {_fmt(summary['facilities_per_10k'], 2)} access-network facilities per 10,000 people. About {_fmt(summary['population_worldpop_2025'] - summary['pop_within_5km'], 0)} people live more than 5 km from a mapped facility, and about {_fmt(summary['population_worldpop_2025'] - summary['pop_within_60min_walk'], 0)} people are more than 60 minutes away on foot.</p>
<img src="{(MAPS / '00_access_overview.png').as_uri()}" alt="Access overview"/>
<p class="caption">Figure 3. Ward share of population within 5 km (left) and within 60 minutes walking (right).</p>

<h3>3.3 Ward and sub-county inequality</h3>
<p>Western highland wards such as Ilima, Kilungu, Kee, and Wote have essentially complete 5 km coverage. The lowest 5 km coverage is in Kiima Kiu/Kalanzoni ({_fmt(worst.iloc[0]['pct_within_5km'])}%), followed by Masongaleni, Thange, and Mtito Andei. Kilome and Kibwezi East are the weakest constituencies on the 5 km measure.</p>
<table>
<thead><tr><th>Ward</th><th>Sub-county</th><th>Population</th><th>Facilities</th><th>Per 10,000</th><th>% within 5 km</th><th>% walk ≤60 min</th><th>Mean drive min</th></tr></thead>
<tbody>
{ward_rows(worst)}
</tbody>
</table>
<p class="caption">Table 1. Wards with the lowest share of population within 5 km of a facility.</p>
<table>
<thead><tr><th>Sub-county</th><th>Population</th><th>Facilities</th><th>Per 10,000</th><th>% within 5 km</th><th>% walk ≤60 min</th></tr></thead>
<tbody>
{sub_rows()}
</tbody>
</table>
<p class="caption">Table 2. Constituency / planning sub-county access indicators.</p>
<img src="{(MAPS / '04_facilities_per_10k.png').as_uri()}" alt="Facilities per 10,000"/>
<p class="caption">Figure 4. Facilities per 10,000 population by ward.</p>
<img src="{(MAPS / '06b_pct_within_60min_walk.png').as_uri()}" alt="Walking access"/>
<p class="caption">Figure 5. Share of ward population within 60 minutes walking.</p>
<img src="{(MAPS / '11_subcounty_access.png').as_uri()}" alt="Sub-county access"/>
<p class="caption">Figure 6. Constituency share of population within 5 km.</p>
<img src="{(MAPS / '12_distance_vs_travel_time.png').as_uri()}" alt="Distance versus time"/>
<p class="caption">Figure 7. Ward mean Euclidean distance against mean motorised travel time. The two measures rank wards differently where roads are sparse or circuitous.</p>

<h3>3.4 Spatial clustering</h3>
<p>For the percentage of people beyond 5 km, Moran’s I is {_fmt(moran['I'], 3)} (expected {_fmt(moran['EI'], 3)}, permutation p = {_fmt(moran['p_sim'], 3)}). The positive coefficient is consistent with mild clustering, but it is not significant at the conventional 5% level. Mean motorised travel time is more clustered (I = {_fmt(moran_t['I'], 3)}, p = {_fmt(moran_t['p_sim'], 3)}). LISA identifies High-High clusters of poor Euclidean access in {spatial['lisa_counts'].get('High-High', 0)} wards and a Low-Low cluster of better access in {spatial['lisa_counts'].get('Low-Low', 0)} ward. Gi* flags {spatial['gistar_counts'].get('Hotspot (poor access)', 0)} hotspots of poor access and {spatial['gistar_counts'].get('Coldspot (better access)', 0)} coldspots.</p>
<img src="{(MAPS / '08_lisa_poor_access.png').as_uri()}" alt="LISA"/>
<p class="caption">Figure 8. LISA clusters of the ward percentage of people beyond 5 km.</p>
<img src="{(MAPS / '09_gistar_hotspots.png').as_uri()}" alt="Gi star"/>
<p class="caption">Figure 9. Getis-Ord Gi* hotspots and coldspots of poor Euclidean access.</p>

<h3>3.5 Underserved wards</h3>
<p>Nine wards meet the underserved rule: {", ".join(spatial['underserved_wards'])}. Together they contain about {_fmt(spatial['underserved_population'], 0)} people ({_fmt(100 * spatial['underserved_population'] / summary['population_worldpop_2025'])}% of the county WorldPop total). Several of these wards are large, dry, and thinly served relative to population, especially in Kibwezi East, Kibwezi West, and Kilome.</p>
<img src="{(MAPS / '10_underserved_wards.png').as_uri()}" alt="Underserved wards"/>
<p class="caption">Figure 10. Underserved wards and access-network facilities.</p>
<table>
<thead><tr><th>Ward</th><th>Sub-county</th><th>Population</th><th>Facilities</th><th>Per 10,000</th><th>% within 5 km</th><th>% walk ≤60 min</th><th>Mean drive min</th></tr></thead>
<tbody>
{ward_rows(under)}
</tbody>
</table>
<p class="caption">Table 3. Wards flagged as underserved.</p>

<h2>4. Discussion</h2>
<p>Geographical location is strongly related to access in Makueni, but the relationship depends on the travel mode assumed. A 5 km Euclidean buffer leaves a clear east–west and highland–lowland gradient. A 60-minute motorised threshold does not: almost everyone is within an hour of a facility if a vehicle and the assumed speeds are available. Walking for 60 minutes sits between those extremes and is closer to the daily constraint for households without reliable transport.</p>
<p>The weak global clustering of the 5 km gap, alongside stronger clustering of travel time, suggests that poor coverage is not only a contiguous “periphery” problem. Some large wards have internal gaps even when neighbouring wards are better served. Supply per 10,000 also varies: a ward can have complete 5 km coverage and still have few facilities relative to population, or the reverse.</p>
<p>These patterns matter for service planning of the kind used in vaccination-gap and outbreak-access work. A measles or rabies post-exposure strategy that assumes motorised 60-minute access would overstate coverage in Makueni. A walking or 5 km standard would identify the same eastern and north-western wards that this analysis flags.</p>

<h2>5. Limitations</h2>
<ul>
<li>The facility list is incomplete relative to county counts (CIDP 2023–2027 reports about 238 facilities; later statistical abstracts list still more when private clinics are included). Missing sites would overstate distance, especially in towns.</li>
<li>Maina et al. (2019) exclude most private-for-profit clinics and are several years old. OSM coverage of Makueni facilities is sparse.</li>
<li>KMHFL 2017 attributes were joined by name, so some KEPH levels may be unmatched or mismatched.</li>
<li>OSM road completeness varies. Tracks used by boda-boda or on foot may be missing, and some mapped roads may be impassable in the rains.</li>
<li>Speeds are assumed, not observed. They ignore congestion, waiting, and river crossings.</li>
<li>WorldPop 100 m cells are a modelled surface. Cell centres inside a ward are an approximation of residence. The 2025 county sum ({_fmt(summary['population_worldpop_2025'], 0)}) is higher than the KNBS 2019 census count (987,653), as expected for a later projection, but ward totals are not official census figures.</li>
<li>The analysis ignores service quality, staffing, opening hours, commodity stocks, fees, and bypassing of the nearest facility.</li>
<li>Edge effects remain: residents near the county boundary may use facilities in neighbouring counties, which are not included.</li>
<li>With only 30 wards, Moran’s I and LISA have limited power; non-significant global clustering does not mean that local gaps are unimportant.</li>
</ul>

<h2>6. Recommendations</h2>
<ol>
<li>Treat Kiima Kiu/Kalanzoni, Masongaleni, Thange, Mtito Andei, Nguumo, and the Kikumbulyu and Ivingoni/Nzambani wards as priority areas for verifying facility lists and for outreach or new primary-care points.</li>
<li>Use walking time and the 5 km standard, not motorised 60-minute coverage, when reporting geographic access in county plans.</li>
<li>Update the facility layer against a current KMHFR extract when the registry is reachable, and field-check coordinates in the flagged wards.</li>
<li>Pair this geographic analysis with DHIS2 utilisation, stock, and staffing data before any decision to build or upgrade a facility.</li>
<li>For referral services such as rabies post-exposure vaccine or emergency obstetric care, repeat the travel-time model using only hospitals and health centres that actually stock the service.</li>
</ol>

<h2>7. References</h2>
<ol>
<li>Maina J, Ouma PO, Macharia PM, et al. A spatial database of health facilities managed by the public health sector in sub-Saharan Africa. <em>Scientific Data</em>. 2019;6:134.</li>
<li>Kenya Ministry of Health. Kenya Master Health Facility List extract, 2 August 2017. Humanitarian Data Exchange.</li>
<li>WorldPop. Kenya population counts 2025, constrained 100 m, release R2025A. University of Southampton. doi: associated WorldPop product pages.</li>
<li>geoBoundaries. Kenya ADM1–ADM3, gbOpen current snapshot, 2026.</li>
<li>OpenStreetMap contributors. Kenya extract, openstreetmap.fr, January 2027. ODbL.</li>
<li>Kenya National Bureau of Statistics. 2019 Kenya Population and Housing Census, Volume I. Makueni County population 987,653.</li>
<li>County Government of Makueni. Makueni County Integrated Development Plan 2023–2027; Makueni County Statistical Abstract 2024.</li>
<li>Runfola D, et al. geoBoundaries: a global database of political administrative boundaries. <em>PLoS ONE</em>. 2020.</li>
<li>Anselin L. Local indicators of spatial association — LISA. <em>Geographical Analysis</em>. 1995;27:93–115.</li>
<li>Getis A, Ord JK. The analysis of spatial association by use of distance statistics. <em>Geographical Analysis</em>. 1992;24:189–206.</li>
<li>Weiss DJ, Nelson A, Vargas-Ruiz CA, et al. Global maps of travel time to healthcare facilities. <em>Nature Medicine</em>. 2020;26:1835–1838.</li>
<li>CEMA, University of Nairobi. Analytics Hub. https://analytics.cema.africa/</li>
</ol>
<p class="meta">Best-covered wards on the 5 km measure include {", ".join(best['ward'].tolist())}.</p>
</body>
</html>
"""
    html_path = REPORTS / "makueni_healthcare_access_report.html"
    pdf_path = REPORTS / "makueni_healthcare_access_report.pdf"
    html_path.write_text(html, encoding="utf-8")
    HTML(filename=str(html_path), base_url=str(ROOT)).write_pdf(str(pdf_path))
    return pdf_path
