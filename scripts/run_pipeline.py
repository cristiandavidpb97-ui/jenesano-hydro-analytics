# ruff: noqa: E402
"""Run the full pipeline: data → hydrology → energy → finance → Monte Carlo → figures → PDF.

Usage:  python scripts/run_pipeline.py [--mc-runs 10000]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))


from jenesano import DATA_PROCESSED, OUTPUTS, load_params, plots
from jenesano import energy as en
from jenesano import finance as fin
from jenesano import hydrology as hy
from jenesano import montecarlo as mc
from jenesano.report import build_report


def main(mc_runs: int | None = None) -> dict:
    params = load_params()
    plant = en.PlantParams.from_params(params)
    fp = fin.FinanceParams.from_params(params)
    figdir = OUTPUTS / "figures"
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

    # 1. Hydrology ----------------------------------------------------------
    series = hy.load_daily_series()
    source = series.attrs.get("source", "unknown")
    if source.startswith("raw"):
        capped = hy.iqr_capping(series)
        series = capped.series
        fdc = hy.flow_duration_curve(series)
        print(f"[hydrology] raw IDEAM file: {len(series)} days, capped {capped.n_capped} values above {capped.upper_limit:.2f} m³/s")
    else:
        fdc = hy.load_fdc()
        print("[hydrology] raw IDEAM file not found → daily series resampled from the thesis FDC")
    ty = hy.load_typical_year() if not source.startswith("raw") else hy.typical_year(series)
    fdc.to_csv(DATA_PROCESSED / "flow_duration_curve.csv", index=False)
    ty.to_csv(DATA_PROCESSED / "typical_year.csv", index=False)
    hy.describe(series).to_csv(DATA_PROCESSED / "flow_statistics.csv", header=["value"])

    # 2. Energy -------------------------------------------------------------
    sim = en.simulate(plant, series)
    sim.attrs["source"] = source
    summary = en.annual_summary(plant, sim)
    balance = en.monthly_balance(sim, params["demand"]["residential_mwh_2025"])
    edc = en.energy_duration_curve(plant, fdc)
    sweep = en.design_flow_sweep(plant, series)
    sim.to_csv(DATA_PROCESSED / "daily_simulation.csv")
    balance.to_csv(DATA_PROCESSED / "monthly_balance.csv")
    edc.to_csv(DATA_PROCESSED / "energy_duration_curve.csv", index=False)
    sweep.to_csv(DATA_PROCESSED / "design_flow_sweep.csv", index=False)
    print(f"[energy] {summary['power_at_design_flow_kw']:.1f} kW at Q_d, {summary['annual_energy_mwh']:.0f} MWh/yr, "
          f"plant factor {summary['plant_factor_on_nominal']*100:.1f} %")

    # 3. Finance ------------------------------------------------------------
    df_with, ind_with = fin.evaluate(fp, incentives=True)
    df_without, ind_without = fin.evaluate(fp, incentives=False)
    tor = fin.tornado(fp, incentives=True)
    df_with.to_csv(DATA_PROCESSED / "cash_flow_with_incentives.csv")
    df_without.to_csv(DATA_PROCESSED / "cash_flow_without_incentives.csv")
    tor.to_csv(DATA_PROCESSED / "tornado.csv", index=False)
    print(f"[finance] NPV with incentives {ind_with['npv']/1e6:,.1f} M COP (IRR {ind_with['irr']*100:.1f} %), "
          f"without {ind_without['npv']/1e6:,.1f} M COP")

    # 4. Monte Carlo --------------------------------------------------------
    mc_cfg = dict(params["montecarlo"])
    if mc_runs:
        mc_cfg["n_runs"] = mc_runs
    res_with = mc.run(fp, mc_cfg, incentives=True)
    res_without = mc.run(fp, mc_cfg, incentives=False)
    mc_sum = mc.summary(res_with)
    res_with.to_csv(DATA_PROCESSED / "montecarlo_with_incentives.csv", index=False)
    print(f"[montecarlo] P(NPV ≥ 0) with incentives = {mc_sum['prob_npv_positive']*100:.0f} % over {mc_sum['n']:,} runs")

    # 5. Figures ------------------------------------------------------------
    figures = {
        "fdc": figdir / "01_flow_duration_curve.png",
        "typical_year": figdir / "02_typical_year.png",
        "power_duration": figdir / "03_power_duration_curve.png",
        "monthly_balance": figdir / "04_monthly_balance.png",
        "design_sweep": figdir / "05_design_flow_sweep.png",
        "cash_flow": figdir / "06_cumulative_cash_flow.png",
        "tornado": figdir / "07_tornado.png",
        "montecarlo": figdir / "08_montecarlo.png",
    }
    plots.flow_duration(fdc, plant, figures["fdc"])
    plots.typical_year(ty, plant, figures["typical_year"])
    plots.power_duration(edc, plant, figures["power_duration"])
    plots.monthly_balance(balance, figures["monthly_balance"])
    plots.design_sweep(sweep, plant, figures["design_sweep"])
    plots.cash_flow(df_with, df_without, figures["cash_flow"])
    plots.tornado(tor, figures["tornado"])
    plots.montecarlo_hist(res_with, res_without, figures["montecarlo"])

    # 6. Report -------------------------------------------------------------
    note = ("Serie diaria: archivo IDEAM original." if source.startswith("raw")
            else "Serie diaria reconstruida a partir de la curva de duración de la monografía (misma distribución; "
                 "las duraciones de parada son indicativas).")
    build_report(OUTPUTS / "informe_viabilidad_jenesano.pdf", summary, ind_with, ind_without, mc_sum, balance, figures, note)

    results = {"energy": summary, "finance_with_incentives": ind_with, "finance_without_incentives": ind_without, "montecarlo": mc_sum}
    (OUTPUTS / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"[done] outputs in {OUTPUTS}")
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mc-runs", type=int, default=None)
    main(ap.parse_args().mc_runs)
