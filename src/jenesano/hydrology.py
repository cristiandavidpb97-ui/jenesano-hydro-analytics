"""Hydrology: loading IDEAM series, outlier capping, flow-duration curve.

Two data paths are supported:

* **Raw path** – the daily discharge export from IDEAM's DHIME portal
  (``descargaDhimediario.csv``). Column names vary between exports, so the
  loader looks for a date-like and a value-like column.
* **Derived path** – the three CSV files produced during the thesis
  (flow-duration curve, typical year, statistics summary). When the raw file
  is not present, a daily series is *resampled from the flow-duration curve*
  so every downstream module still runs. The ``source`` attribute of the
  returned series says which path was used.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import DATA_RAW

RAW_CANDIDATES = ("descargaDhimediario.csv", "dhime_diario.csv", "caudal_diario.csv")


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def _read_semicolon_csv(path: Path) -> pd.DataFrame:
    """Read the Colombian-style CSV (``;`` separator, ``,`` decimal)."""
    return pd.read_csv(path, sep=";", decimal=",")


def load_fdc(path: Path | None = None) -> pd.DataFrame:
    """Flow-duration curve as computed in the thesis (0–100 % exceedance)."""
    df = _read_semicolon_csv(path or DATA_RAW / "curva_duracion_caudales.csv")
    df.columns = ["exceedance_pct", "flow_m3s"]
    return df


def load_typical_year(path: Path | None = None) -> pd.DataFrame:
    """Multi-annual daily mean (365 rows) after IQR capping."""
    df = _read_semicolon_csv(path or DATA_RAW / "anio_tipico_caudal_diario.csv")
    df.columns = ["month", "day", "flow_m3s", "n_years"]
    df["doy"] = np.arange(1, len(df) + 1)
    return df


def load_summary(path: Path | None = None) -> pd.DataFrame:
    """Statistics summary table (monthly/daily, raw vs. cleaned)."""
    df = _read_semicolon_csv(path or DATA_RAW / "resumen_estadistico.csv")
    df = df.rename(columns={df.columns[0]: "statistic"}).set_index("statistic")
    return df


def find_raw_file(folder: Path | None = None) -> Path | None:
    folder = folder or DATA_RAW
    for name in RAW_CANDIDATES:
        p = folder / name
        if p.exists():
            return p
    return None


def load_raw_daily(path: Path) -> pd.Series:
    """Parse a DHIME daily export into a date-indexed series (m³/s).

    The exporter changes column names from time to time, so we locate the
    date and value columns by keyword instead of by position.
    """
    for sep in (";", ",", "|"):
        try:
            df = pd.read_csv(path, sep=sep, decimal=",", encoding="utf-8")
            if df.shape[1] > 1:
                break
        except Exception:  # pragma: no cover - fallback path
            continue
    date_col = next(c for c in df.columns if "fecha" in c.lower() or "date" in c.lower())
    val_col = next(c for c in df.columns if "valor" in c.lower() or "value" in c.lower())
    s = pd.Series(
        pd.to_numeric(df[val_col].astype(str).str.replace(",", "."), errors="coerce").values,
        index=pd.to_datetime(df[date_col], errors="coerce"),
        name="flow_m3s",
    ).dropna()
    s = s[~s.index.isna()].sort_index()
    s = s.groupby(s.index.normalize()).mean()  # one value per day
    s.attrs["source"] = f"raw:{path.name}"
    return s


def resample_daily_from_fdc(fdc: pd.DataFrame, n_days: int = 5663, seed: int = 7) -> pd.Series:
    """Build a synthetic daily series whose distribution matches the FDC.

    This keeps the *statistics* of the river (every percentile) but not the
    day-to-day sequence, so results that depend on persistence (length of
    shutdowns, number of start-ups) are indicative only.
    """
    rng = np.random.default_rng(seed)
    u = rng.uniform(0, 100, n_days)
    flows = np.interp(u, fdc["exceedance_pct"], fdc["flow_m3s"])
    idx = pd.date_range("2005-01-01", periods=n_days, freq="D")
    s = pd.Series(flows, index=idx, name="flow_m3s")
    s.attrs["source"] = "fdc_resampled"
    return s


def load_daily_series(folder: Path | None = None) -> pd.Series:
    """Return the daily flow series, preferring the raw IDEAM export."""
    raw = find_raw_file(folder)
    if raw is not None:
        return load_raw_daily(raw)
    return resample_daily_from_fdc(load_fdc((folder or DATA_RAW) / "curva_duracion_caudales.csv"))


# --------------------------------------------------------------------------- #
# Cleaning and statistics
# --------------------------------------------------------------------------- #
@dataclass
class CappingResult:
    series: pd.Series
    upper_limit: float
    n_capped: int


def iqr_capping(series: pd.Series, k: float = 1.5) -> CappingResult:
    """Cap values above Q3 + k·IQR (the rule used in the thesis).

    Only the high tail is capped: floods are measurement-prone, while low
    flows are the ones that matter for a run-of-river design and must be
    preserved untouched.
    """
    q1, q3 = series.quantile([0.25, 0.75])
    upper = q3 + k * (q3 - q1)
    capped = series.clip(upper=upper)
    out = CappingResult(capped, float(upper), int((series > upper).sum()))
    out.series.attrs.update(series.attrs)
    return out


def flow_duration_curve(series: pd.Series, step: float = 1.0) -> pd.DataFrame:
    """Flow-duration curve: flow equalled or exceeded p % of the time."""
    pct = np.arange(0, 100 + step, step)
    flows = np.percentile(series.dropna().values, 100 - pct)
    return pd.DataFrame({"exceedance_pct": pct, "flow_m3s": flows})


def exceedance_flow(fdc: pd.DataFrame, pct: float) -> float:
    """Q_p: flow exceeded ``pct`` % of the time (linear interpolation)."""
    return float(np.interp(pct, fdc["exceedance_pct"], fdc["flow_m3s"]))


def typical_year(series: pd.Series) -> pd.DataFrame:
    """Average flow for each calendar day across all years."""
    df = series.to_frame("flow_m3s")
    df["month"], df["day"] = df.index.month, df.index.day
    out = df[(df.month != 2) | (df.day != 29)].groupby(["month", "day"]).agg(
        flow_m3s=("flow_m3s", "mean"), n_years=("flow_m3s", "count")
    )
    out = out.reset_index()
    out["doy"] = np.arange(1, len(out) + 1)
    return out


def monthly_stats(series: pd.Series) -> pd.DataFrame:
    """Median, quartiles and mean of daily flow per calendar month."""
    g = series.groupby(series.index.month)
    out = pd.DataFrame(
        {
            "mean": g.mean(),
            "median": g.median(),
            "q25": g.quantile(0.25),
            "q75": g.quantile(0.75),
            "min": g.min(),
            "max": g.max(),
        }
    )
    out.index.name = "month"
    return out


def describe(series: pd.Series) -> pd.Series:
    """Compact statistics in the same spirit as the thesis summary table."""
    q = series.quantile([0.25, 0.5, 0.75])
    return pd.Series(
        {
            "records": int(series.count()),
            "mean": series.mean(),
            "median": series.median(),
            "std": series.std(),
            "min": series.min(),
            "max": series.max(),
            "q25": q[0.25],
            "q75": q[0.75],
            "Q50": series.quantile(0.50),
            "Q70": series.quantile(0.30),
            "Q95": series.quantile(0.05),
        }
    )
