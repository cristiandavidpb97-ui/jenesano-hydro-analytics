"""Static figures (matplotlib) for the report and the README.

One palette, one axis per chart, thin marks and a recessive grid. The same
hex values are reused by the Streamlit app (Plotly) so both look alike.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PALETTE = {
    "blue": "#2a78d6",
    "orange": "#eb6834",
    "aqua": "#1baf7a",
    "yellow": "#eda100",
    "violet": "#6250d6",
    "red": "#e34948",
    "text": "#0b0b0b",
    "muted": "#52514e",
    "grid": "#e4e3df",
    "surface": "#fcfcfb",
}
SERIES = [PALETTE["blue"], PALETTE["orange"], PALETTE["aqua"], PALETTE["yellow"]]
MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

plt.rcParams.update(
    {
        "figure.facecolor": PALETTE["surface"],
        "axes.facecolor": PALETTE["surface"],
        "axes.edgecolor": PALETTE["grid"],
        "axes.labelcolor": PALETTE["muted"],
        "axes.titlecolor": PALETTE["text"],
        "axes.titleweight": "bold",
        "axes.titlesize": 12,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": PALETTE["grid"],
        "grid.linewidth": 0.6,
        "xtick.color": PALETTE["muted"],
        "ytick.color": PALETTE["muted"],
        "legend.frameon": False,
        "font.size": 9.5,
        "lines.linewidth": 2,
    }
)


def _save(fig, path: Path | None):
    fig.tight_layout()
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=160)
        plt.close(fig)
    return fig


def _cop_millions(x, _pos=None):
    return f"{x/1e6:,.0f} M"


def flow_duration(fdc: pd.DataFrame, plant, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(fdc.exceedance_pct, fdc.flow_m3s, color=PALETTE["blue"])
    ax.fill_between(fdc.exceedance_pct, fdc.flow_m3s, color=PALETTE["blue"], alpha=0.08)
    for y, label, c, va in [
        (plant.full_load_river_flow_m3s, f"Plena carga: río ≥ {plant.full_load_river_flow_m3s:.2f} m³/s", PALETTE["aqua"], "bottom"),
        (plant.stop_river_flow_m3s, f"Parada: río < {plant.stop_river_flow_m3s:.2f} m³/s", PALETTE["orange"], "bottom"),
        (plant.ecological_flow_m3s, f"Caudal ecológico Q95 = {plant.ecological_flow_m3s:.3f} m³/s", PALETTE["red"], "top"),
    ]:
        ax.axhline(y, color=c, linestyle="--", linewidth=1.2)
        ax.text(1.5, y * (1.06 if va == "bottom" else 0.94), label, ha="left", va=va, fontsize=8.5, color=c)
    ax.set_yscale("log")
    ax.set_xlabel("Probabilidad de excedencia (%)")
    ax.set_ylabel("Caudal (m³/s, escala log)")
    ax.set_title("Curva de duración de caudales – río Jenesano, Puente Adriana")
    ax.set_xlim(0, 100)
    return _save(fig, path)


def power_duration(edc: pd.DataFrame, plant, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(edc.exceedance_pct, edc.plant_power_kw, color=PALETTE["blue"], label="Microcentral (bornes)")
    ax.fill_between(edc.exceedance_pct, edc.plant_power_kw, color=PALETTE["blue"], alpha=0.1)
    ax.axhline(plant.nominal_power_kw, color=PALETTE["muted"], linestyle=":", linewidth=1)
    ax.text(1, plant.nominal_power_kw + 1, "Límite de microcentral: 50 kW", fontsize=8.5, color=PALETTE["muted"])
    ax.set_xlabel("Probabilidad de excedencia (%)")
    ax.set_ylabel("Potencia (kW)")
    ax.set_title("Curva de duración de potencia de la microcentral")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, plant.nominal_power_kw * 1.15)
    return _save(fig, path)


def monthly_balance(balance: pd.DataFrame, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = np.arange(12)
    w = 0.38
    ax.bar(x - w / 2, balance.generated_mwh, w, color=PALETTE["blue"], label="Generada por la microcentral")
    ax.bar(x + w / 2, balance.demand_mwh, w, color=PALETTE["orange"], label="Consumo residencial 2025")
    for i, v in enumerate(balance.coverage_pct):
        ax.text(x[i] - w / 2, balance.generated_mwh.iloc[i] + 2, f"{v:.0f} %", ha="center", fontsize=7.5, color=PALETTE["muted"])
    ax.set_xticks(x, MONTHS)
    ax.set_ylabel("Energía (MWh/mes)")
    ax.set_title("Balance mensual: generación frente a demanda residencial (cobertura en %)")
    ax.set_ylim(0, balance.demand_mwh.max() * 1.25)
    ax.legend(loc="upper right", ncol=2)
    return _save(fig, path)


def typical_year(ty: pd.DataFrame, plant, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(ty.doy, ty.flow_m3s, color=PALETTE["blue"], linewidth=1.4)
    ax.axhline(plant.full_load_river_flow_m3s, color=PALETTE["aqua"], linestyle="--", linewidth=1.2)
    ax.text(2, plant.full_load_river_flow_m3s + 0.2, "Caudal para plena carga", fontsize=8.5, color=PALETTE["aqua"])
    starts = np.cumsum([0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30]) + 1
    ax.set_xticks(starts, MONTHS)
    ax.set_ylabel("Caudal promedio multianual (m³/s)")
    ax.set_title("Año típico de caudales diarios (promedio 2005–2024, con capping IQR)")
    ax.set_xlim(1, 365)
    return _save(fig, path)


def cash_flow(df_with: pd.DataFrame, df_without: pd.DataFrame, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(df_with.index, df_with.cumulative_discounted, color=PALETTE["blue"], label="Con incentivos Ley 1715")
    ax.plot(df_without.index, df_without.cumulative_discounted, color=PALETTE["orange"], label="Sin incentivos")
    ax.axhline(0, color=PALETTE["muted"], linewidth=0.8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(_cop_millions))
    ax.set_xlabel("Año")
    ax.set_xticks(range(0, int(df_with.index.max()) + 1, 2))
    ax.set_ylabel("Flujo descontado acumulado (COP)")
    ax.set_title("Recuperación de la inversión (flujo de caja descontado al WACC)")
    ax.legend(loc="upper left")
    return _save(fig, path)


def tornado(tor: pd.DataFrame, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    base = tor.npv_base.iloc[0]
    y = np.arange(len(tor))[::-1]
    ax.barh(y, tor.npv_low - base, left=base, color=PALETTE["orange"], height=0.55, label="Caso desfavorable")
    ax.barh(y, tor.npv_high - base, left=base, color=PALETTE["blue"], height=0.55, label="Caso favorable")
    ax.axvline(base, color=PALETTE["muted"], linewidth=0.8)
    ax.axvline(0, color=PALETTE["red"], linewidth=0.8, linestyle="--")
    ax.set_yticks(y, tor.variable)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(_cop_millions))
    ax.set_xlabel("VPN (COP)")
    ax.set_title("Sensibilidad del VPN (con incentivos): una variable a la vez")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    return _save(fig, path)


def montecarlo_hist(results_with: pd.DataFrame, results_without: pd.DataFrame | None, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    bins = np.linspace(
        min(results_with.npv.min(), results_without.npv.min() if results_without is not None else 0),
        max(results_with.npv.max(), results_without.npv.max() if results_without is not None else 0),
        60,
    )
    ax.hist(results_with.npv, bins=bins, color=PALETTE["blue"], alpha=0.75, label="Con incentivos")
    if results_without is not None:
        ax.hist(results_without.npv, bins=bins, color=PALETTE["orange"], alpha=0.6, label="Sin incentivos")
    ax.axvline(0, color=PALETTE["red"], linestyle="--", linewidth=1)
    p = (results_with.npv >= 0).mean() * 100
    ax.text(0.02, 0.95, f"P(VPN ≥ 0) con incentivos = {p:.0f} %", transform=ax.transAxes, fontsize=9, color=PALETTE["text"], va="top",
            bbox=dict(boxstyle="round,pad=0.3", facecolor=PALETTE["surface"], edgecolor=PALETTE["grid"]))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(_cop_millions))
    ax.set_xlabel("VPN (COP)")
    ax.set_ylabel("Casos")
    ax.set_title(f"Monte Carlo del VPN ({len(results_with):,} casos)")
    ax.legend(loc="upper right")
    return _save(fig, path)


def design_sweep(sweep: pd.DataFrame, plant, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(sweep.design_flow_m3s, sweep.annual_energy_mwh, color=PALETTE["blue"], marker="o", markersize=5)
    for _, r in sweep.iterrows():
        ax.annotate(f"{r.power_kw:.1f} kW", (r.design_flow_m3s, r.annual_energy_mwh), textcoords="offset points",
                    xytext=(0, 7), ha="center", fontsize=8, color=PALETTE["muted"])
    ax.axvline(plant.design_flow_m3s, color=PALETTE["aqua"], linestyle="--", linewidth=1.2)
    ax.text(plant.design_flow_m3s + 0.005, sweep.annual_energy_mwh.min(), "Q_d elegido", fontsize=8.5, color=PALETTE["aqua"])
    ax.set_xlabel("Caudal de diseño (m³/s)")
    ax.set_ylabel("Energía anual (MWh)")
    ax.set_title("Energía según el caudal de diseño (la potencia en bornes se anota en cada punto)")
    return _save(fig, path)
