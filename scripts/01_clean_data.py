#!/usr/bin/env python3
"""Clean and standardise Makueni boundaries, facilities, population, and roads."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.clean import clean_all

if __name__ == "__main__":
    summary = clean_all()
    print(summary)
