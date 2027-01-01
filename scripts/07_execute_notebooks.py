#!/usr/bin/env python3
"""Execute the analysis notebooks in place so outputs are saved."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = [
    ROOT / "notebooks" / "01_data_cleaning.ipynb",
    ROOT / "notebooks" / "02_geospatial_analysis.ipynb",
    ROOT / "notebooks" / "03_accessibility_analysis.ipynb",
]


def main() -> None:
    for nb in NOTEBOOKS:
        print(f"Executing {nb.name}")
        subprocess.check_call(
            [
                sys.executable,
                "-m",
                "nbconvert",
                "--to",
                "notebook",
                "--execute",
                "--inplace",
                "--ExecutePreprocessor.timeout=600",
                str(nb),
            ],
            cwd=str(ROOT),
        )


if __name__ == "__main__":
    main()
