"""Compare up to three named scenarios side by side (technical + financial)."""

import plotly.graph_objects as go
import streamlit as st
from common import PALETTE, cop, daily_series, finance_from, params, pct, plant_from, setup_page

from jenesano import energy as en
from jenesano import finance as fin

setup_page("5 · Escenarios", "🧪")
p = params()
series, _ = daily_series()

PRESETS = {
    "Base (monografía)": {},
    "Año seco (energía −31 %)": {"energy_mult": 0.69},
    "Sobrecosto de obra +20 %": {"capex_mult": 1.2},
    "Venta a la red (escenario 2)": {"scenario": 2},
    "Sin deuda (100 % capital propio)": {"debt_fraction": 0.0},
    "Caudal ecológico 0,55 m³/s (Res. 865/2004)": {"ecological_flow_m3s": 0.55},
    "Central de 100 kW (límite CREG)": {"design_flow_m3s": 1.03, "nominal_power_kw": 100.0, "capex_mult": 1.6},
}
FIN_KEYS = {"energy_mult", "capex_mult", "scenario", "debt_fraction", "price_mult", "opex_mult", "inflation"}

st.markdown("Elija hasta tres escenarios. Los que cambian la central (caudal ecológico, tamaño) se simulan de nuevo día a día "
            "y su energía alimenta el flujo de caja; los demás solo cambian el modelo financiero.")
chosen = st.multiselect("Escenarios", list(PRESETS), default=["Base (monografía)", "Año seco (energía −31 %)", "Sobrecosto de obra +20 %"], max_selections=3)


def evaluate(name: str):
    ov = PRESETS[name]
    plant_ov = {k: v for k, v in ov.items() if k not in FIN_KEYS}
    if "design_flow_m3s" in plant_ov:
        plant_ov["penstock_losses_at_qd_m"] = 1.06 * (plant_ov["design_flow_m3s"] / 0.49) ** 2
    plant = plant_from(p, **plant_ov)
    summary = en.annual_summary(plant, en.simulate(plant, series))
    fin_ov = {k: v for k, v in ov.items() if k in FIN_KEYS}
    fp = finance_from(p, annual_energy_mwh=summary["annual_energy_mwh"], nominal_power_kw=plant.nominal_power_kw, **fin_ov)
    _, ind_w = fin.evaluate(fp, True)
    _, ind_o = fin.evaluate(fp, False)
    return summary, ind_w, ind_o


results = {name: evaluate(name) for name in chosen}
if results:
    cols = st.columns(len(results))
    for col, (name, (s, w, o)) in zip(cols, results.items(), strict=True):
        with col:
            st.subheader(name)
            st.metric("Potencia en bornes", f"{s['power_at_design_flow_kw']:.1f} kW")
            st.metric("Energía anual", f"{s['annual_energy_mwh']:.0f} MWh", f"FP {pct(s['plant_factor_on_nominal'], 0)}")
            st.metric("VPN con incentivos", cop(w["npv"]), f"TIR {pct(w['irr'])}", delta_color="normal" if w["npv"] >= 0 else "inverse")
            st.metric("VPN sin incentivos", cop(o["npv"]), f"TIR {pct(o['irr'])}", delta_color="normal" if o["npv"] >= 0 else "inverse")
            st.metric("LCOE con incentivos", f"{w['lcoe_real_cop_kwh']:.0f} COP/kWh")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=list(results), y=[r[1]["npv"] for r in results.values()], name="Con incentivos", marker_color=PALETTE["blue"],
                         hovertemplate="%{x}: %{y:,.0f} COP<extra>Con incentivos</extra>"))
    fig.add_trace(go.Bar(x=list(results), y=[r[2]["npv"] for r in results.values()], name="Sin incentivos", marker_color=PALETTE["orange"],
                         hovertemplate="%{x}: %{y:,.0f} COP<extra>Sin incentivos</extra>"))
    fig.add_hline(y=0, line={"color": PALETTE["red"], "dash": "dash"})
    fig.update_layout(barmode="group", title="VPN por escenario", yaxis_title="COP", height=400, hovermode="closest")
    st.plotly_chart(fig, width="stretch")
    st.caption("El escenario de 100 kW es ilustrativo: supone un sobrecosto del 60 % y no revisa la tubería ni los trámites de la CREG.")
