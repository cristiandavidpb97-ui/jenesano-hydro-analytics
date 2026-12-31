"""Monte Carlo risk analysis of the NPV.

Six uncertain inputs are sampled from triangular distributions whose
limits come from the thesis sensitivity analysis (dry year −31 %, price
±20 %, capex −10/+30 %, opex ±20 %, inflation 3–7 %, WACC ±2 points). The
output is the empirical distribution of the NPV with and without Law 1715
incentives, plus the probability of a positive NPV.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from .finance import FinanceParams, evaluate


def _tri(rng: np.random.Generator, spec: dict, n: int) -> np.ndarray:
    return rng.triangular(spec["low"], spec["mode"], spec["high"], n)


def sample_inputs(mc: dict, n: int | None = None, seed: int | None = None) -> pd.DataFrame:
    rng = np.random.default_rng(mc["seed"] if seed is None else seed)
    n = n or mc["n_runs"]
    return pd.DataFrame(
        {
            "energy_mult": _tri(rng, mc["energy_rel"], n),
            "price_mult": _tri(rng, mc["price_rel"], n),
            "capex_mult": _tri(rng, mc["capex_rel"], n),
            "opex_mult": _tri(rng, mc["opex_rel"], n),
            "inflation": _tri(rng, mc["inflation"], n),
            "wacc_shift": _tri(rng, mc["wacc_shift"], n),
        }
    )


def run(fp: FinanceParams, mc: dict, incentives: bool = True, n: int | None = None, seed: int | None = None) -> pd.DataFrame:
    """Evaluate the cash flow for every sampled input set."""
    inputs = sample_inputs(mc, n, seed)
    npv, irr = np.empty(len(inputs)), np.empty(len(inputs))
    for i, row in enumerate(inputs.itertuples(index=False)):
        p = replace(
            fp,
            energy_mult=row.energy_mult,
            price_mult=row.price_mult,
            capex_mult=row.capex_mult,
            opex_mult=row.opex_mult,
            inflation=row.inflation,
            wacc_shift=row.wacc_shift,
        )
        _, ind = evaluate(p, incentives)
        npv[i], irr[i] = ind["npv"], ind["irr"]
    inputs["npv"], inputs["irr"] = npv, irr
    return inputs


def summary(results: pd.DataFrame) -> dict:
    npv = results["npv"]
    return {
        "n": len(npv),
        "npv_mean": float(npv.mean()),
        "npv_median": float(npv.median()),
        "npv_p5": float(npv.quantile(0.05)),
        "npv_p95": float(npv.quantile(0.95)),
        "prob_npv_positive": float((npv >= 0).mean()),
        "irr_mean": float(results["irr"].mean()),
    }


def input_importance(results: pd.DataFrame) -> pd.Series:
    """Spearman correlation of each input with the NPV (global sensitivity)."""
    cols = ["energy_mult", "price_mult", "capex_mult", "opex_mult", "inflation", "wacc_shift"]
    return results[cols + ["npv"]].corr(method="spearman")["npv"].drop("npv").sort_values(key=abs, ascending=False)
