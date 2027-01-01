#!/usr/bin/env python3
"""Export static maps."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.maps import make_maps

if __name__ == "__main__":
    for path in make_maps():
        print(path)
