import numpy as np
import plotly.graph_objects as go
import streamlit as st
from common import MONTHS, PALETTE, daily_series, fdc, params, plant_from, setup_page, source_badge, typical_year

from jenesano import hydrology as hy

setup_page("1 · Hidrología", "🌊")
p = params()
plant = plant_from(p)
series, source = daily_series()
curve = fdc()
ty = typical_year()
source_badge(source)

tab1, tab2, tab3 = st.tabs(["Curva de duración", "Año típico", "Estadísticas"])

with tab1:
    st.markdown(
        "La **curva de duración de caudales** dice qué porcentaje del tiempo el río iguala o supera cada caudal. "
        "Es la herramienta con la que se fija el caudal de diseño de una central de pasada."
    )
    log = st.toggle("Escala logarítmica", value=True)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=curve.exceedance_pct, y=curve.flow_m3s, mode="lines", name="Caudal",
                             line={"color": PALETTE["blue"], "width": 2.5}, fill="tozeroy", fillcolor="rgba(42,120,214,0.08)",
                             hovertemplate="Excedencia %{x:.0f} % → %{y:.2f} m³/s<extra></extra>"))
    for y, label, c in [(plant.full_load_river_flow_m3s, "Plena carga", PALETTE["aqua"]),
                        (plant.stop_river_flow_m3s, "Parada", PALETTE["orange"]),
                        (plant.ecological_flow_m3s, "Caudal ecológico (Q95)", PALETTE["red"])]:
        fig.add_hline(y=y, line={"color": c, "dash": "dash", "width": 1.5}, annotation_text=f"{label}: {y:.2f} m³/s",
                      annotation_position="top left", annotation_font_color=c)
    fig.update_layout(title="Curva de duración de caudales – Puente Adriana (2005–2024)",
                      xaxis_title="Probabilidad de excedencia (%)", yaxis_title="Caudal (m³/s)",
                      yaxis_type="log" if log else "linear", height=460, showlegend=False)
    st.plotly_chart(fig, width="stretch")
    c1, c2, c3, c4 = st.columns(4)
    for col, q in zip((c1, c2, c3, c4), (30, 50, 70, 95), strict=True):
        col.metric(f"Q{q}", f"{hy.exceedance_flow(curve, q):.2f} m³/s")

with tab2:
    st.markdown("Promedio multianual de cada día del calendario. Los meses de **junio a agosto** son los de mayor caudal; "
                "el estiaje va de **diciembre a marzo**, cuando ocurren casi todas las paradas de la central.")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ty.doy, y=ty.flow_m3s, mode="lines", name="Caudal promedio", line={"color": PALETTE["blue"], "width": 2},
                             hovertemplate="Día %{x} → %{y:.2f} m³/s<extra></extra>"))
    fig.add_hline(y=plant.full_load_river_flow_m3s, line={"color": PALETTE["aqua"], "dash": "dash"},
                  annotation_text="Caudal para plena carga", annotation_font_color=PALETTE["aqua"])
    starts = np.cumsum([0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30]) + 1
    fig.update_layout(title="Año típico de caudales diarios", xaxis={"tickvals": starts, "ticktext": MONTHS},
                      yaxis_title="Caudal (m³/s)", height=430, showlegend=False)
    st.plotly_chart(fig, width="stretch")

with tab3:
    st.markdown("Estadísticas de la serie diaria y distribución por mes (caja = cuartiles, línea = mediana).")
    ms = hy.monthly_stats(series)
    fig = go.Figure()
    fig.add_trace(go.Box(x=np.repeat(MONTHS, 1), q1=ms["q25"], median=ms["median"], q3=ms["q75"], lowerfence=ms["min"], upperfence=ms["max"],
                         name="Caudal", marker_color=PALETTE["blue"], line={"width": 1.5}))
    fig.update_layout(title="Distribución mensual del caudal diario", yaxis_title="Caudal (m³/s)", height=420, showlegend=False)
    st.plotly_chart(fig, width="stretch")
    desc = hy.describe(series).rename("valor").to_frame()
    st.dataframe(desc.style.format("{:,.3f}"), width="content")
