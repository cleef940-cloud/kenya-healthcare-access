#!/usr/bin/env python3
"""Build the static dashboard and Power BI extracts."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.dashboard import build_dashboard
from makueni.exports import export_powerbi

if __name__ == "__main__":
    export_powerbi()
    print(build_dashboard())
