import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import MONTHS, PALETTE, daily_series, fdc, params, pct, plant_from, setup_page, source_badge

from jenesano import energy as en

setup_page("2 · Energía", "⚡")
p = params()
series, source = daily_series()
curve = fdc()

with st.sidebar:
    st.header("Parámetros de la central")
    qd = st.slider("Caudal de diseño Q_d (m³/s)", 0.20, 0.80, float(p["plant"]["design_flow_m3s"]), 0.01)
    head = st.slider("Altura bruta (m)", 10.0, 20.0, float(p["site"]["gross_head_m"]), 0.5)
    qeco = st.slider("Caudal ecológico (m³/s)", 0.20, 0.70, float(p["hydrology"]["ecological_flow_m3s"]), 0.01,
                     help="Q95 = 0,308 m³/s en la monografía; 0,55 m³/s con el criterio de la Resolución 865 de 2004")
    st.caption("Las pérdidas de la tubería se escalan con (Q_t/Q_d)² respecto a 1,06 m con 0,49 m³/s.")

plant = plant_from(p, design_flow_m3s=qd, gross_head_m=head, ecological_flow_m3s=qeco,
                   penstock_losses_at_qd_m=1.06 * (qd / 0.49) ** 2)
sim = en.simulate(plant, series)
summary = en.annual_summary(plant, sim)
balance = en.monthly_balance(sim, p["demand"]["residential_mwh_2025"])
edc = en.energy_duration_curve(plant, curve)
source_badge(source)

over = summary["power_at_design_flow_kw"] > plant.nominal_power_kw
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Potencia en bornes", f"{summary['power_at_design_flow_kw']:.1f} kW", "supera 50 kW" if over else "dentro del límite",
          delta_color="inverse" if over else "normal")
c2.metric("Energía anual", f"{summary['annual_energy_mwh']:.0f} MWh")
c3.metric("Factor de planta (50 kW)", pct(summary["plant_factor_on_nominal"]))
c4.metric("Plena carga / parada", f"{pct(summary['share_full'], 0)} / {pct(summary['share_stopped'], 0)}")
c5.metric("Cobertura residencial", pct(balance.generated_mwh.sum() / balance.demand_mwh.sum()))

tab1, tab2, tab3, tab4 = st.tabs(["Curva de potencia", "Balance mensual", "Caudal de diseño", "Regla de operación"])

with tab1:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=edc.exceedance_pct, y=edc.plant_power_kw, name="Microcentral (bornes)", mode="lines",
                             line={"color": PALETTE["blue"], "width": 2.5}, fill="tozeroy", fillcolor="rgba(42,120,214,0.08)",
                             hovertemplate="%{x:.0f} % del tiempo → %{y:.1f} kW<extra></extra>"))
    fig.add_hline(y=plant.nominal_power_kw, line={"color": PALETTE["muted"], "dash": "dot"}, annotation_text="Límite 50 kW")
    fig.update_layout(title="Curva de duración de potencia", xaxis_title="Probabilidad de excedencia (%)", yaxis_title="Potencia (kW)",
                      height=430, yaxis_range=[0, max(55, summary["power_at_design_flow_kw"] * 1.1)])
    st.plotly_chart(fig, width="stretch")
    st.markdown(f"El río ofrece **{summary['resource_energy_mwh']:,.0f} MWh/año** con la altura bruta y un rendimiento de 0,80; "
                f"la central de 50 kW aprovecha el {summary['annual_energy_mwh']/summary['resource_energy_mwh']*100:.1f} %. "
                "La potencia la limita la clase de central, no el recurso.".replace(",", "."))

with tab2:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=MONTHS, y=balance.generated_mwh, name="Generada", marker_color=PALETTE["blue"],
                         hovertemplate="%{x}: %{y:.1f} MWh<extra>Generada</extra>"))
    fig.add_trace(go.Bar(x=MONTHS, y=balance.demand_mwh, name="Consumo residencial 2025", marker_color=PALETTE["orange"],
                         hovertemplate="%{x}: %{y:.1f} MWh<extra>Demanda</extra>"))
    fig.update_layout(barmode="group", title="Generación mensual frente a demanda residencial", yaxis_title="MWh/mes", height=430)
    st.plotly_chart(fig, width="stretch")
    st.dataframe(balance.assign(month=MONTHS).set_index("month").style.format("{:,.1f}"), width="stretch")

with tab3:
    flows = np.round(np.arange(0.30, 0.71, 0.05), 2)
    sweep = en.design_flow_sweep(plant, series, flows=flows)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sweep.design_flow_m3s, y=sweep.annual_energy_mwh, mode="lines+markers", name="Energía anual",
                             line={"color": PALETTE["blue"]}, marker={"size": 9},
                             customdata=np.stack([sweep.power_kw, sweep.plant_factor_on_terminals * 100], axis=1),
                             hovertemplate="Q_d %{x:.2f} m³/s → %{y:.0f} MWh · %{customdata[0]:.1f} kW · FP %{customdata[1]:.0f} %<extra></extra>"))
    first_over = sweep[sweep.exceeds_50kw]
    if not first_over.empty:
        fig.add_vrect(x0=first_over.design_flow_m3s.min(), x1=flows.max(), fillcolor=PALETTE["red"], opacity=0.07, line_width=0,
                      annotation_text="supera 50 kW", annotation_position="top left")
    fig.update_layout(title="Energía según el caudal de diseño", xaxis_title="Caudal de diseño (m³/s)", yaxis_title="MWh/año", height=420)
    st.plotly_chart(fig, width="stretch")
    st.markdown("La energía crece casi en proporción al caudal de diseño y el factor de planta casi no cambia: "
                "por eso conviene el **mayor caudal que permite el límite de 50 kW**.")

with tab4:
    q = np.linspace(0, 1.5, 300)
    power, qt = en.electrical_power_kw(plant, q)
    df = pd.DataFrame({"river": q, "power": power, "turbined": qt})
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df.river, y=df.power, mode="lines", name="Potencia en bornes", line={"color": PALETTE["blue"], "width": 2.5},
                             hovertemplate="Río %{x:.2f} m³/s → %{y:.1f} kW<extra></extra>"))
    fig.add_vline(x=plant.stop_river_flow_m3s, line={"color": PALETTE["orange"], "dash": "dash"}, annotation_text="Parada")
    fig.add_vline(x=plant.full_load_river_flow_m3s, line={"color": PALETTE["aqua"], "dash": "dash"}, annotation_text="Plena carga")
    fig.update_layout(title="Regla de operación: potencia según el caudal del río", xaxis_title="Caudal del río (m³/s)",
                      yaxis_title="Potencia (kW)", height=420)
    st.plotly_chart(fig, width="stretch")
    st.markdown(
        f"""
        - Caudal disponible = caudal del río − caudal ecológico ({plant.ecological_flow_m3s:.3f} m³/s).
        - La turbina **para** si el disponible es menor que el mínimo técnico (15 % de Q_d = {plant.min_flow_m3s:.3f} m³/s), es decir, río < {plant.stop_river_flow_m3s:.2f} m³/s.
        - Entre {plant.stop_river_flow_m3s:.2f} y {plant.full_load_river_flow_m3s:.2f} m³/s opera a **carga parcial** con el rendimiento de la Tabla 15.
        - Desde {plant.full_load_river_flow_m3s:.2f} m³/s turbina Q_d y entrega la potencia nominal; el exceso sigue por el río.
        """
    )
