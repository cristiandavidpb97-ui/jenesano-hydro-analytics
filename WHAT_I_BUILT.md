# What I built vs. what was generated with AI

I use AI coding tools (Claude) the way a junior analyst uses a senior engineer: to go faster and to learn by reading
working code. This file keeps me honest about what I can defend in an interview.

## Mine (thesis work, 2025–2026)

- Problem definition, site selection and field data (Jenesano river, Puente Adriana station).
- Hydrological analysis in the thesis: IQR capping decision, flow-duration curve, choice of Q95 as ecological flow,
  Q50 − Q95 reasoning and the final design flow fixed by the 50 kW limit.
- Operating rule of the plant, turbine and generator efficiency tables (from manufacturer catalogues), penstock sizing
  (Darcy-Weisbach / Colebrook-White), the 47.6 kW and 378 MWh/yr results.
- Financial model in Excel: CAPEX per chapter (including a real penstock quotation), WACC, loan, Law 1715 incentives,
  NPV/IRR/LCOE, sensitivity cases and the Monte Carlo ranges.
- All assumptions in `config/params.yaml` are my numbers.

## Generated with AI, then reviewed by me

- Package structure (`src/jenesano/*`), vectorised implementation of my operating rule, the Python replica of my Excel
  cash flow, Monte Carlo code, Plotly/Matplotlib figures, the Streamlit app, the PDF report builder, tests and CI.
- I verified every output against my thesis and my workbook (tests in `tests/` pin them), ran the app, and read the
  Spanish walkthrough in `docs/GUIA_ES.md` line by line.

## What I can explain in an interview (checklist)

- [ ] Why cap only the high tail of the discharge series, and why Q95 for the ecological flow.
- [ ] How the day-by-day simulation turns flow into power (every term of ρ·g·Q·H·η) and why generator efficiency needs iteration.
- [ ] Why the design flow is 0.49 m³/s and not larger, and what "plant factor" means here.
- [ ] Each line of the cash flow: inflation factor, depreciation (straight-line vs accelerated), loss carry-forward,
      the special deduction cap, how the loan enters (interest in P&L, principal in cash).
- [ ] NPV vs IRR vs LCOE: when each one is the right question.
- [ ] What a triangular distribution is and why the energy upside is capped at +10 %.
- [ ] How `pytest` pins results, and what the GitHub Actions workflow does on every push.
- [ ] How Streamlit caching works and why the Monte Carlo page is cached by (n, seed, incentives).
