# Jenesano Hydro Analytics

**Techno-economic feasibility analytics for a 50 kW run-of-river micro-hydro plant on the Jenesano river (Boyacá, Colombia).**

[![CI](https://github.com/<your-user>/jenesano-hydro-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/<your-user>/jenesano-hydro-analytics/actions)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

This repository turns my engineering thesis (Mechatronics Engineering, UNIAGRARIA, 2026) into a reproducible data product:
20 years of daily streamflow from Colombia's hydrological service (IDEAM) → flow-duration analysis → day-by-day energy
simulation of the plant → 20-year financed cash flow with and without the renewable-energy incentives of **Law 1715/2014**
→ one-at-a-time sensitivity and a 10,000-run **Monte Carlo** of the NPV → an interactive Streamlit app and an auto-generated PDF report.

![Flow-duration curve](outputs/figures/01_flow_duration_curve.png)

## Key results

| Indicator | Value |
|---|---|
| Design flow / net head | 0.49 m³/s / 13.7 m (gross head 15 m, 240 m HDPE penstock DN 630) |
| Power at generator terminals | **47.6 kW** (micro-hydro limit: 50 kW) |
| Mean annual energy | **378 MWh/yr** · plant factor 86 % on 50 kW |
| Time at full load / partial load / stopped | 87 % / 8 % / 6 % |
| Coverage of residential demand (Jenesano town, 2025) | 29 % |
| Investment (with / without incentives) | COP 1,264 M / 1,432 M (≈ 7,990 / 9,050 USD/kW) |
| NPV with Law 1715 incentives | **COP +183.7 M** · IRR 18.3 % vs WACC 15.1 % · payback 6.2 yr |
| NPV without incentives | COP −107.6 M · IRR 13.4 % |
| Real LCOE | 603 COP/kWh vs avoided tariff 749 COP/kWh |
| Monte Carlo (10,000 runs) | P(NPV ≥ 0) ≈ 60 % with incentives |

The plant is *technically* limited by the 50 kW class, not by the river (which offers ≈ 6,350 MWh/yr): a bigger design flow
would exceed the micro-hydro category. It is *economically* viable only under the self-generation scheme (avoided tariff) **and**
with the Law 1715 incentives; selling all energy to the grid at wholesale contract prices is not viable.

## What is inside

```
jenesano-hydro-analytics/
├── app/                    Streamlit app (Home + 5 pages: hydrology, energy, finance, risk, scenarios)
├── config/params.yaml      Every assumption in one place (site, plant, demand, finance, Monte Carlo)
├── data/raw/               Flow-duration curve, typical year and statistics derived from IDEAM daily data
├── data/processed/         Pipeline outputs (CSV)
├── docs/                   Spanish walkthrough, interview Q&A, architecture notes
├── outputs/                Figures + auto-generated PDF report + results.json
├── scripts/run_pipeline.py One command runs everything end to end
├── src/jenesano/           Library: hydrology · energy · finance · montecarlo · plots · report
└── tests/                  19 tests that pin the results to the thesis and to the Excel model
```

### Modules

| Module | What it does | Validated against |
|---|---|---|
| `hydrology.py` | Loads IDEAM DHIME exports (or resamples the FDC), IQR capping, flow-duration curve, typical year, monthly stats | Q50 = 4.09, Q95 = 0.308 m³/s (thesis) |
| `energy.py` | Vectorised operating rule (ecological flow, technical minimum, design flow, load-dependent efficiencies), Darcy-Weisbach/Colebrook penstock losses, design-flow sweep | 47.6 kW, 378 MWh/yr, 1.06 m penstock loss (thesis tables 14, 20, 23, 25) |
| `finance.py` | Line-by-line replica of the thesis Excel model: CAPEX with VAT/tariffs, French loan, WACC, accelerated depreciation, loss carry-forward, 50 % special deduction, NPV/IRR/B-C/paybacks/real LCOE, break-even CAPEX, tornado | Every indicator equals the recalculated workbook to the peso |
| `montecarlo.py` | Triangular sampling of 6 inputs, NPV/IRR distribution, Spearman input importance | 58 % in the thesis vs 60 % here |
| `plots.py`, `report.py` | Static figures (one palette, one axis per chart) and a reportlab PDF | — |

## Quick start

```bash
git clone https://github.com/<your-user>/jenesano-hydro-analytics.git
cd jenesano-hydro-analytics
python -m venv .venv && .venv\Scripts\activate      # Windows (use source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt

pytest -q                               # 19 tests
python scripts/run_pipeline.py          # figures, CSVs, results.json and outputs/informe_viabilidad_jenesano.pdf
streamlit run app/Home.py               # interactive app at http://localhost:8501
```

To use the original daily series instead of the FDC-resampled one, drop IDEAM's `descargaDhimediario.csv` into `data/raw/`
(the loader detects the date/value columns automatically). It is git-ignored because IDEAM data should be downloaded from
the source: <https://www.datos.gov.co> or DHIME (<http://dhime.ideam.gov.co>).

## Methodology in one paragraph

Daily discharges (2005–2024) are capped above Q3 + 1.5·IQR to remove flood spikes without touching the low flows that
govern a run-of-river design. The flow-duration curve fixes the ecological flow (Q95) and shows that the river could
supply hundreds of kW; the micro-hydro limit (50 kW, UPME/OLADE) therefore sets the design flow: Q_d = 0.49 m³/s with a
net head of 13.71 m (gross 15 m minus 0.23 m fixed losses and 1.06 m penstock losses). Each day is converted to power
with a cross-flow (Michell-Banki) turbine efficiency curve and a load-dependent generator efficiency, giving 378 MWh/yr.
The financial model is a 20-year financed cash flow in current pesos (5 % inflation, 40 % debt at 16 %, WACC 15.07 %)
that compares the "no incentives" case with Law 1715 (VAT exclusion, 33 % accelerated depreciation, 50 % special deduction
capped at 50 % of taxable income over 15 years). Risk is assessed with a tornado and a Monte Carlo over energy, price,
CAPEX, OPEX, inflation and WACC.

## Data sources

- IDEAM – daily mean discharge, Puente Adriana station, 2005–2024 (DHIME / datos.gov.co)
- SUI – Superservicios: residential electricity consumption, Jenesano, 2025
- EBSA tariffs (CU − Cv, NT1) and wholesale contract prices (XM) for the energy value
- Obraductos quotation No. 10.457 (Nov-2026) for the HDPE penstock; Gobernación de Boyacá unit prices for trenching
- Law 1715 of 2014, CREG Res. 174/2021, UPME micro-hydro classification

## Author

Cristian Pérez – electromechanical technician and mechatronics engineer moving into data analytics.
Built as the first project of my data portfolio; see `WHAT_I_BUILT.md` for how the work was split between me and AI tooling.
