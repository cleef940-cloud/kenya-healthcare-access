#!/usr/bin/env python3
"""Create the QGIS project, print layout, and layout PNG."""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from makueni.qgis_project import build_qgis_project

if __name__ == "__main__":
    print(build_qgis_project())
