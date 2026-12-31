import plotly.graph_objects as go
import streamlit as st
from common import PALETTE, cop, finance_from, params, pct, setup_page

from jenesano import finance as fin

setup_page("3 · Finanzas", "💰")
p = params()

with st.sidebar:
    st.header("Supuestos")
    scenario = st.radio("Escenario de venta", [1, 2], format_func=lambda s: "1 · Autogeneración colectiva (tarifa evitada)" if s == 1 else "2 · Venta de toda la energía a la red")
    energy = st.number_input("Energía media anual (MWh)", 200.0, 420.0, float(p["finance"]["annual_energy_mwh"]), 1.0)
    debt = st.slider("Deuda sobre la inversión", 0.0, 0.8, float(p["finance"]["debt_fraction"]), 0.05)
    loan_rate = st.slider("Tasa del crédito (E.A.)", 0.08, 0.25, float(p["finance"]["loan_rate"]), 0.005)
    inflation = st.slider("Inflación", 0.02, 0.10, float(p["finance"]["inflation"]), 0.005)
    capex_mult = st.slider("Multiplicador de la inversión", 0.6, 1.6, 1.0, 0.05)

fp = finance_from(p, scenario=scenario, annual_energy_mwh=energy, debt_fraction=debt, loan_rate=loan_rate, inflation=inflation, capex_mult=capex_mult)
df_w, ind_w = fin.evaluate(fp, True)
df_o, ind_o = fin.evaluate(fp, False)
cx = fin.capex_breakdown(fp)

st.markdown(f"Flujo de caja financiado a **20 años en pesos corrientes**, 40 % de deuda por defecto, WACC **{pct(fp.wacc, 2)}** "
            f"(inversionistas al {pct(fp.investor_rate, 2)} = TES + prima; banco al {pct(fp.loan_rate)} con escudo fiscal).")

c1, c2, c3 = st.columns(3)
c1.metric("Inversión con incentivos", cop(ind_w["capex"]), f"{ind_w['usd_per_kw']:,.0f} USD/kW".replace(",", "."))
c2.metric("VPN con incentivos", cop(ind_w["npv"]), f"TIR {pct(ind_w['irr'])}")
c3.metric("VPN sin incentivos", cop(ind_o["npv"]), f"TIR {pct(ind_o['irr'])}", delta_color="inverse" if ind_o["npv"] < 0 else "normal")

tab1, tab2, tab3 = st.tabs(["Indicadores", "Flujo de caja", "Inversión (CAPEX)"])

with tab1:
    rows = []
    for label, key, f in [("Inversión total", "capex", cop), ("Inversión específica (USD/kW)", "usd_per_kw", lambda x: f"{x:,.0f}".replace(",", ".")),
                          ("WACC", "wacc", lambda x: pct(x, 2)), ("VPN", "npv", cop), ("TIR", "irr", pct),
                          ("Relación B/C", "benefit_cost", lambda x: f"{x:.2f}".replace(".", ",")),
                          ("Recuperación simple (años)", "payback_simple", lambda x: "No se recupera" if x is None else f"{x:.1f}".replace(".", ",")),
                          ("Recuperación descontada (años)", "payback_discounted", lambda x: "No se recupera" if x is None else f"{x:.1f}".replace(".", ",")),
                          ("LCOE real (COP/kWh)", "lcoe_real_cop_kwh", lambda x: f"{x:.0f}"),
                          ("Valor de la energía (COP/kWh)", "price_cop_kwh", lambda x: f"{x:.0f}")]:
        rows.append({"Indicador": label, "Sin incentivos": f(ind_o[key]), "Con incentivos (Ley 1715)": f(ind_w[key])})
    st.table(rows)
    be_w = fin.breakeven_capex(fp, True)
    st.info(f"Inversión máxima con VPN = 0 (con incentivos): **{cop(be_w)}**, es decir, un {be_w/ind_w['capex']*100-100:+.0f} % respecto a la actual.".replace(".", ","))

with tab2:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df_w.index, y=df_w.cumulative_discounted, name="Con incentivos", line={"color": PALETTE["blue"], "width": 2.5},
                             hovertemplate="Año %{x}: %{y:,.0f} COP<extra>Con incentivos</extra>"))
    fig.add_trace(go.Scatter(x=df_o.index, y=df_o.cumulative_discounted, name="Sin incentivos", line={"color": PALETTE["orange"], "width": 2.5},
                             hovertemplate="Año %{x}: %{y:,.0f} COP<extra>Sin incentivos</extra>"))
    fig.add_hline(y=0, line={"color": PALETTE["muted"], "width": 1})
    fig.update_layout(title="Flujo descontado acumulado (recuperación de la inversión)", xaxis_title="Año", yaxis_title="COP", height=430)
    st.plotly_chart(fig, width="stretch")
    which = st.radio("Detalle del flujo", ["Con incentivos", "Sin incentivos"], horizontal=True)
    df = df_w if which == "Con incentivos" else df_o
    cols = ["energy_mwh", "price_cop_kwh", "revenue", "opex", "depreciation", "interest", "ebt", "special_deduction", "income_tax", "net_result", "principal", "net_cash_flow"]
    st.dataframe(df[cols].style.format({c: "{:,.0f}" for c in cols} | {"energy_mwh": "{:.1f}", "price_cop_kwh": "{:.1f}"}), width="stretch", height=420)

with tab3:
    chapters = {k.split(". ", 1)[1][:38]: v * fp.capex_mult for k, v in fp.capex_chapters.items()}
    fig = go.Figure(go.Bar(x=list(chapters.values()), y=list(chapters.keys()), orientation="h", marker_color=PALETTE["blue"],
                           hovertemplate="%{y}: %{x:,.0f} COP<extra></extra>"))
    fig.update_layout(title="Inversión por capítulo (COP de 2026, sin IVA)", xaxis_title="COP", height=400, yaxis={"autorange": "reversed"})
    st.plotly_chart(fig, width="stretch")
    st.markdown(f"""
    | Concepto | COP |
    |---|---|
    | Costo directo | {cop(cx['direct'])} |
    | Imprevistos ({pct(fp.contingency, 0)}) | {cop(cx['contingency'])} |
    | Inversión base | {cop(cx['base'])} |
    | IVA ({pct(fp.vat_rate, 0)} sobre el {pct(fp.vat_fraction, 0)} gravado) | {cop(cx['vat'])} |
    | **Total sin incentivos** | **{cop(cx['total_without_incentives'])}** |
    | **Total con incentivos (sin IVA, Ley 1715)** | **{cop(cx['total_with_incentives'])}** |
    """)
