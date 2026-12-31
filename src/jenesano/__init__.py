"""Jenesano Hydro Analytics.

End-to-end analytics for a 50 kW run-of-river micro-hydro plant on the
Jenesano river (Boyacá, Colombia): hydrology, energy simulation, financial
evaluation and Monte Carlo risk analysis.
"""

from __future__ import annotations

from pathlib import Path

import yaml

__version__ = "1.0.0"

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent.parent
CONFIG_PATH = REPO_DIR / "config" / "params.yaml"
DATA_RAW = REPO_DIR / "data" / "raw"
DATA_PROCESSED = REPO_DIR / "data" / "processed"
OUTPUTS = REPO_DIR / "outputs"


def load_params(path: Path | str | None = None) -> dict:
    """Load the YAML parameter file that drives every module."""
    with open(path or CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)
