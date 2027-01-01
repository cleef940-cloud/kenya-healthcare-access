#!/usr/bin/env python3
"""Render the research report PDF."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.report import build_report

if __name__ == "__main__":
    print(build_report())
