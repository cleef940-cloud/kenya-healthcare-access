"""Power BI-ready tables and a short findings JSON."""

from __future__ import annotations

import json

import pandas as pd

from makueni.config import DATA_POWERBI, DATA_PROCESSED


def export_powerbi() -> None:
    DATA_POWERBI.mkdir(parents=True, exist_ok=True)
    wards = pd.read_csv(DATA_PROCESSED / "ward_access.csv")
    sub = pd.read_csv(DATA_PROCESSED / "subcounty_access.csv")
    fac = pd.read_csv(DATA_PROCESSED / "facilities.csv")
    wards.to_csv(DATA_POWERBI / "ward_access.csv", index=False)
    sub.to_csv(DATA_POWERBI / "subcounty_access.csv", index=False)
    fac.to_csv(DATA_POWERBI / "facilities.csv", index=False)
    summary = json.loads((DATA_PROCESSED / "county_access_summary.json").read_text())
    pd.DataFrame([summary]).to_csv(DATA_POWERBI / "county_summary.csv", index=False)
