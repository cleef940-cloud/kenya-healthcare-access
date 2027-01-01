#!/usr/bin/env python3
"""Estimate Euclidean and road-network access, then run spatial clustering tests."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.accessibility import run_accessibility
from makueni.spatial_stats import run_spatial_stats

if __name__ == "__main__":
    access = run_accessibility()
    print("County access:", access)
    stats = run_spatial_stats()
    print("Spatial stats:", stats)
