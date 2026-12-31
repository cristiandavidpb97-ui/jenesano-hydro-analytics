"""Shared helpers for the Streamlit pages (data loading, palette, formatting)."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from jenesano import energy as en  # noqa: E402
from jenesano import finance as fin  # noqa: E402
from jenesano import hydrology as hy  # noqa: E402
from jenesano import load_params  # noqa: E402

PALETTE = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "yellow": "#eda100",
           "red": "#e34948", "text": "#0b0b0b", "muted": "#52514e", "grid": "#e4e3df"}
MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

_template = go.layout.Template(pio.templates["plotly_white"])
_template.layout.update(
    font={"family": "Inter, Segoe UI, sans-serif", "size": 13, "color": PALETTE["text"]},
    colorway=[PALETTE["blue"], PALETTE["orange"], PALETTE["aqua"], PALETTE["yellow"]],
    hovermode="x unified",
    margin={"l": 50, "r": 20, "t": 50, "b": 45},
    xaxis={"gridcolor": PALETTE["grid"], "zeroline": False},
    yaxis={"gridcolor": PALETTE["grid"], "zeroline": False},
    legend={"orientation": "h", "y": -0.2},
)
pio.templates["jenesano"] = _template
pio.templates.default = "jenesano"


def setup_page(title: str, icon: str = "💧"):
    st.set_page_config(page_title=f"{title} · Jenesano Hydro", page_icon=icon, layout="wide")
    st.title(title)


@st.cache_data(show_spinner=False)
def params() -> dict:
    return load_params()


@st.cache_data(show_spinner=False)
def daily_series():
    s = hy.load_daily_series()
    return s, s.attrs.get("source", "unknown")


@st.cache_data(show_spinner=False)
def fdc():
    s, source = daily_series()
    return hy.flow_duration_curve(s) if source.startswith("raw") else hy.load_fdc()


@st.cache_data(show_spinner=False)
def typical_year():
    s, source = daily_series()
    return hy.typical_year(s) if source.startswith("raw") else hy.load_typical_year()


def plant_from(p: dict, **overrides) -> en.PlantParams:
    plant = en.PlantParams.from_params(p)
    for k, v in overrides.items():
        setattr(plant, k, v)
    return plant


def finance_from(p: dict, **overrides) -> fin.FinanceParams:
    fp = fin.FinanceParams.from_params(p)
    for k, v in overrides.items():
        setattr(fp, k, v)
    return fp


def cop(x: float, decimals: int = 1) -> str:
    return f"$ {x/1e6:,.{decimals}f} M".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(x: float, decimals: int = 1) -> str:
    return f"{x*100:.{decimals}f} %".replace(".", ",")


def source_badge(source: str):
    if source.startswith("raw"):
        st.caption(f"Fuente de la serie diaria: archivo IDEAM original ({source.split(':')[1]}).")
    else:
        st.caption(
            "Fuente de la serie diaria: reconstruida a partir de la curva de duración de la monografía "
            "(misma distribución de caudales). Para resultados que dependen de la secuencia día a día, "
            "copie el archivo `descargaDhimediario.csv` del IDEAM en `data/raw/`."
        )
