import numpy as np
import plotly.graph_objects as go
import streamlit as st
from common import PALETTE, cop, finance_from, params, pct, setup_page

from jenesano import finance as fin
from jenesano import montecarlo as mc

setup_page("4 · Riesgo", "🎲")
p = params()
fp = finance_from(p)

tab1, tab2 = st.tabs(["Sensibilidad (una variable a la vez)", "Monte Carlo"])

with tab1:
    inc = st.toggle("Con incentivos de la Ley 1715", value=True)
    tor = fin.tornado(fp, inc)
    base = tor.npv_base.iloc[0]
    fig = go.Figure()
    fig.add_trace(go.Bar(y=tor.variable, x=tor.npv_low - base, base=base, orientation="h", name="Caso desfavorable",
                         marker_color=PALETTE["orange"], hovertemplate="%{y}: VPN %{customdata:,.0f} COP<extra></extra>", customdata=tor.npv_low))
    fig.add_trace(go.Bar(y=tor.variable, x=tor.npv_high - base, base=base, orientation="h", name="Caso favorable",
                         marker_color=PALETTE["blue"], hovertemplate="%{y}: VPN %{customdata:,.0f} COP<extra></extra>", customdata=tor.npv_high))
    fig.add_vline(x=0, line={"color": PALETTE["red"], "dash": "dash"})
    fig.add_vline(x=base, line={"color": PALETTE["muted"]})
    fig.update_layout(barmode="overlay", title=f"Sensibilidad del VPN (base {cop(base)})", xaxis_title="VPN (COP)", height=430,
                      yaxis={"autorange": "reversed"}, hovermode="closest")
    st.plotly_chart(fig, width="stretch")
    st.markdown("La energía y el valor de la energía mueven el VPN por igual (ambos multiplican el ingreso). "
                "La inversión es la tercera variable: un sobrecosto del 20 % deja el VPN cerca de cero.")

with tab2:
    st.markdown("Cada caso sortea seis entradas (energía, precio, inversión, costos de operación, inflación y WACC) "
                "de distribuciones triangulares y recalcula el flujo de caja completo.")
    n = st.select_slider("Número de casos", [500, 1000, 2000, 5000, 10000], value=1000)
    seed = st.number_input("Semilla", 0, 9999, int(p["montecarlo"]["seed"]))
    @st.cache_data(show_spinner="Simulando…")
    def _run(n_runs: int, seed_: int, incentives: bool):
        return mc.run(fp, p["montecarlo"], incentives, n=n_runs, seed=seed_)

    res_w = _run(n, int(seed), True)
    res_o = _run(n, int(seed), False)
    s_w, s_o = mc.summary(res_w), mc.summary(res_o)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("P(VPN ≥ 0) con incentivos", pct(s_w["prob_npv_positive"], 0))
    c2.metric("P(VPN ≥ 0) sin incentivos", pct(s_o["prob_npv_positive"], 0))
    c3.metric("VPN mediano con incentivos", cop(s_w["npv_median"]))
    c4.metric("Percentil 5 / 95", f"{cop(s_w['npv_p5'], 0)} / {cop(s_w['npv_p95'], 0)}")
    bins = np.linspace(min(res_w.npv.min(), res_o.npv.min()), max(res_w.npv.max(), res_o.npv.max()), 60)
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=res_w.npv, xbins={"start": bins[0], "end": bins[-1], "size": bins[1] - bins[0]}, name="Con incentivos",
                               marker_color=PALETTE["blue"], opacity=0.75))
    fig.add_trace(go.Histogram(x=res_o.npv, xbins={"start": bins[0], "end": bins[-1], "size": bins[1] - bins[0]}, name="Sin incentivos",
                               marker_color=PALETTE["orange"], opacity=0.6))
    fig.add_vline(x=0, line={"color": PALETTE["red"], "dash": "dash"})
    fig.update_layout(barmode="overlay", title=f"Distribución del VPN ({n:,} casos)".replace(",", "."), xaxis_title="VPN (COP)", yaxis_title="Casos", height=430, hovermode="closest")
    st.plotly_chart(fig, width="stretch")
    imp = mc.input_importance(res_w)
    names = {"energy_mult": "Energía", "price_mult": "Valor de la energía", "capex_mult": "Inversión", "opex_mult": "Costos de operación",
             "inflation": "Inflación", "wacc_shift": "WACC"}
    fig2 = go.Figure(go.Bar(x=imp.values, y=[names[i] for i in imp.index], orientation="h",
                            marker_color=[PALETTE["blue"] if v > 0 else PALETTE["orange"] for v in imp.values],
                            hovertemplate="%{y}: ρ = %{x:.2f}<extra></extra>"))
    fig2.update_layout(title="Qué entrada explica más el VPN (correlación de Spearman)", xaxis_title="ρ", height=360, yaxis={"autorange": "reversed"}, hovermode="closest")
    st.plotly_chart(fig2, width="stretch")
