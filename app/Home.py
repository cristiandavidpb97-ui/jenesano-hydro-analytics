"""Landing page: headline indicators and navigation."""

import streamlit as st
from common import cop, daily_series, fdc, finance_from, params, pct, plant_from, setup_page, source_badge

from jenesano import energy as en
from jenesano import finance as fin

setup_page("Microcentral hidroeléctrica de Jenesano · 50 kW", "💧")

p = params()
plant = plant_from(p)
fp = finance_from(p)
series, source = daily_series()
sim = en.simulate(plant, series)
summary = en.annual_summary(plant, sim)
_, ind_with = fin.evaluate(fp, True)
_, ind_without = fin.evaluate(fp, False)

st.markdown(
    """
    Estudio de viabilidad **técnica y económica** de una microcentral de pasada sobre el río Jenesano (Boyacá, Colombia),
    construido a partir de 20 años de caudales diarios del IDEAM (estación Puente Adriana), el consumo residencial del SUI
    y un modelo financiero a 20 años con y sin los incentivos de la **Ley 1715 de 2014**.
    """
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Potencia en bornes", f"{summary['power_at_design_flow_kw']:.1f} kW", "límite de microcentral: 50 kW")
c2.metric("Energía media anual", f"{summary['annual_energy_mwh']:.0f} MWh", f"factor de planta {pct(summary['plant_factor_on_nominal'], 0)}")
c3.metric("VPN con incentivos", cop(ind_with["npv"]), f"TIR {pct(ind_with['irr'])} · WACC {pct(ind_with['wacc'])}")
c4.metric("VPN sin incentivos", cop(ind_without["npv"]), f"LCOE {ind_without['lcoe_real_cop_kwh']:.0f} COP/kWh", delta_color="inverse")

mc_runs = f"{p['montecarlo']['n_runs']:,}".replace(",", ".")
st.divider()
left, right = st.columns([1.2, 1])
with left:
    st.subheader("Cómo se construye el resultado")
    st.markdown(
        f"""
        1. **Hidrología** – serie diaria 2005–2024, limpieza de atípicos (IQR) y curva de duración de caudales.
           Caudal ecológico = Q95 = {plant.ecological_flow_m3s:.3f} m³/s.
        2. **Energía** – simulación día a día con la regla de operación de la central: caudal de diseño
           {str(round(plant.design_flow_m3s, 2)).replace('.', ',')} m³/s, altura neta 13,7 m, rendimientos de turbina Michell-Banki y generador
           dependientes de la carga. La central está a plena carga el {pct(summary['share_full'], 0)} del tiempo.
        3. **Finanzas** – flujo de caja a 20 años en pesos corrientes, 40 % deuda, WACC {pct(ind_with['wacc'], 2)},
           tarifa evitada {fp.price:.0f} COP/kWh (autogeneración colectiva, EBSA).
        4. **Riesgo** – sensibilidad una variable a la vez y Monte Carlo de {mc_runs} casos.
        """
    )
with right:
    st.subheader("Navegación")
    st.page_link("pages/1_Hidrologia.py", label="1 · Hidrología: serie, año típico y curva de duración", icon="🌊")
    st.page_link("pages/2_Energia.py", label="2 · Energía: simulación de la microcentral", icon="⚡")
    st.page_link("pages/3_Finanzas.py", label="3 · Finanzas: flujo de caja e indicadores", icon="💰")
    st.page_link("pages/4_Riesgo.py", label="4 · Riesgo: sensibilidad y Monte Carlo", icon="🎲")
    st.page_link("pages/5_Escenarios.py", label="5 · Escenarios: cambie supuestos y compare", icon="🧪")

st.divider()
source_badge(source)
st.caption("Datos: IDEAM (2024), SUI – Superservicios (2026), EBSA, Obraductos (cotización nov-2026). Autor: Cristian Pérez, UNIAGRARIA.")
st.caption(f"Percentiles de la curva de duración: Q50 = {fdc().flow_m3s.iloc[50]:.2f} m³/s, Q95 = {fdc().flow_m3s.iloc[95]:.3f} m³/s.")
