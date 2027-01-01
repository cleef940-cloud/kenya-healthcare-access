#!/usr/bin/env python3
"""Download public datasets used in the Makueni healthcare access study."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.download import download_all

if __name__ == "__main__":
    manifest = download_all()
    print("Downloaded sources:")
    for key, path in manifest["files"].items():
        print(f"  {key}: {path}")
