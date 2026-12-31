"""Finance: a faithful Python replica of the thesis cash-flow workbook.

The workbook (``Modelo_financiero_microcentral_50kW...xlsx``) evaluates the
plant over 20 years in current pesos with and without the incentives of
Law 1715/2014 (VAT exclusion, accelerated depreciation and the 50 % special
deduction). This module reproduces every line of that sheet so the numbers
can be verified cell by cell (see ``tests/test_finance.py``).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import numpy_financial as npf
import pandas as pd


@dataclass
class FinanceParams:
    horizon_years: int = 20
    annual_energy_mwh: float = 377.77
    availability: float = 0.95
    degradation: float = 0.0
    scenario: int = 1
    price_self_generation: float = 748.91
    price_grid: float = 326.58
    inflation: float = 0.05
    vat_rate: float = 0.19
    vat_fraction: float = 0.70
    imported_fraction: float = 0.0
    tariff_rate: float = 0.05
    contingency: float = 0.10
    maintenance_fraction: float = 0.015
    insurance_fraction: float = 0.005
    operation: float = 36_000_000
    admin: float = 8_000_000
    water_fee: float = 1_000_000
    overhaul_fraction: float = 0.10
    overhaul_year: int = 10
    depreciation_life: int = 20
    accelerated_rate: float = 1 / 3
    income_tax: float = 0.35
    deduction_fraction: float = 0.50
    deduction_years: int = 15
    deduction_cap: float = 0.50
    debt_fraction: float = 0.40
    loan_rate: float = 0.16
    loan_term: int = 10
    tes_rate: float = 0.1318
    risk_premium: float = 0.05
    trm: float = 3163.76
    nominal_power_kw: float = 50.0
    capex_chapters: dict = field(default_factory=dict)
    equipment_chapter: str = ""
    # multipliers used by sensitivity / Monte Carlo (1.0 = base case)
    energy_mult: float = 1.0
    price_mult: float = 1.0
    capex_mult: float = 1.0
    opex_mult: float = 1.0
    wacc_shift: float = 0.0

    @classmethod
    def from_params(cls, params: dict) -> FinanceParams:
        f = params["finance"]
        return cls(
            horizon_years=f["horizon_years"],
            annual_energy_mwh=f["annual_energy_mwh"],
            availability=f["availability"],
            degradation=f["degradation"],
            scenario=f["scenario"],
            price_self_generation=f["price_self_generation_cop_kwh"],
            price_grid=f["price_grid_cop_kwh"],
            inflation=f["inflation"],
            vat_rate=f["vat_rate"],
            vat_fraction=f["vat_fraction"],
            imported_fraction=f["imported_fraction"],
            tariff_rate=f["tariff_rate"],
            contingency=f["contingency"],
            maintenance_fraction=f["maintenance_fraction"],
            insurance_fraction=f["insurance_fraction"],
            operation=f["operation_cop_year"],
            admin=f["admin_cop_year"],
            water_fee=f["water_fee_cop_year"],
            overhaul_fraction=f["overhaul_fraction"],
            overhaul_year=f["overhaul_year"],
            depreciation_life=f["depreciation_life_years"],
            accelerated_rate=f["accelerated_rate"],
            income_tax=f["income_tax"],
            deduction_fraction=f["special_deduction_fraction"],
            deduction_years=f["special_deduction_years"],
            deduction_cap=f["special_deduction_cap"],
            debt_fraction=f["debt_fraction"],
            loan_rate=f["loan_rate"],
            loan_term=f["loan_term_years"],
            tes_rate=f["tes_rate"],
            risk_premium=f["risk_premium"],
            trm=f["trm_cop_usd"],
            nominal_power_kw=params["plant"]["nominal_power_kw"],
            capex_chapters=dict(f["capex_chapters_cop"]),
            equipment_chapter=f["equipment_chapter"],
        )

    # derived quantities ------------------------------------------------- #
    @property
    def price(self) -> float:
        base = self.price_self_generation if self.scenario == 1 else self.price_grid
        return base * self.price_mult

    @property
    def investor_rate(self) -> float:
        return self.tes_rate + self.risk_premium

    @property
    def wacc(self) -> float:
        equity = (1 - self.debt_fraction) * self.investor_rate
        debt = self.debt_fraction * self.loan_rate * (1 - self.income_tax)
        return equity + debt + self.wacc_shift


# --------------------------------------------------------------------------- #
# CAPEX
# --------------------------------------------------------------------------- #
def capex_breakdown(fp: FinanceParams) -> dict:
    direct = sum(fp.capex_chapters.values()) * fp.capex_mult
    contingency = direct * fp.contingency
    base = direct + contingency
    equipment = fp.capex_chapters.get(fp.equipment_chapter, 0.0) * fp.capex_mult * (1 + fp.contingency)
    vat = fp.vat_rate * fp.vat_fraction * base
    tariffs = fp.tariff_rate * fp.imported_fraction * equipment
    return {
        "direct": direct,
        "contingency": contingency,
        "base": base,
        "equipment": equipment,
        "vat": vat,
        "tariffs": tariffs,
        "total_without_incentives": base + vat + tariffs,
        "total_with_incentives": base,
        "usd_per_kw_without": (base + vat + tariffs) / fp.trm / fp.nominal_power_kw,
        "usd_per_kw_with": base / fp.trm / fp.nominal_power_kw,
    }


def loan_schedule(amount: float, rate: float, term: int, horizon: int) -> pd.DataFrame:
    """French amortisation: constant annual payment (Excel PMT)."""
    years = np.arange(0, horizon + 1)
    payment = npf.pmt(rate, term, -amount) if amount > 0 else 0.0
    balance, rows = amount, []
    for t in years:
        if t == 0:
            rows.append((t, 0.0, 0.0, 0.0, balance))
            continue
        if t <= term:
            interest = balance * rate
            principal = payment - interest
            balance -= principal
            rows.append((t, payment, interest, principal, balance))
        else:
            rows.append((t, 0.0, 0.0, 0.0, balance))
    return pd.DataFrame(rows, columns=["year", "payment", "interest", "principal", "balance"]).set_index("year")


# --------------------------------------------------------------------------- #
# Cash flow
# --------------------------------------------------------------------------- #
def cash_flow(fp: FinanceParams, incentives: bool = True) -> pd.DataFrame:
    """Year-by-year financed net cash flow (year 0 = investment)."""
    cx = capex_breakdown(fp)
    capex = cx["total_with_incentives"] if incentives else cx["total_without_incentives"]
    loan = loan_schedule(fp.debt_fraction * capex, fp.loan_rate, fp.loan_term, fp.horizon_years)
    N = fp.horizon_years
    years = np.arange(1, N + 1)
    infl = (1 + fp.inflation) ** (years - 1)
    energy = fp.annual_energy_mwh * fp.energy_mult * fp.availability * (1 - fp.degradation) ** (years - 1)
    price = fp.price * infl
    revenue = energy * 1000 * price
    maintenance = fp.maintenance_fraction * cx["base"] * infl * fp.opex_mult
    operation = fp.operation * infl * fp.opex_mult
    insurance = fp.insurance_fraction * cx["base"] * infl * fp.opex_mult
    admin = (fp.admin + fp.water_fee) * infl * fp.opex_mult
    overhaul = np.where(years == fp.overhaul_year, fp.overhaul_fraction * cx["equipment"] * infl, 0.0) * fp.opex_mult
    opex = maintenance + operation + insurance + admin + overhaul

    # depreciation
    dep = np.zeros(N)
    if incentives:
        cum = 0.0
        for i in range(N):
            dep[i] = min(capex * fp.accelerated_rate, capex - cum)
            if dep[i] < 1.0:  # floating-point crumbs (0.3333… × 3 ≠ 1 exactly)
                dep[i] = 0.0
            cum += dep[i]
    else:
        dep[:] = np.where(years <= fp.depreciation_life, capex / fp.depreciation_life, 0.0)
    salvage = np.where(years == N, capex - dep.sum(), 0.0)
    interest = loan.loc[1:N, "interest"].values
    principal = loan.loc[1:N, "principal"].values

    ebt = revenue - (opex + dep) - interest + salvage
    loss = np.maximum(-ebt, 0)
    carry_begin, carry_end, comp = np.zeros(N), np.zeros(N), np.zeros(N)
    ded_begin, ded_end, deduction = np.zeros(N), np.zeros(N), np.zeros(N)
    net_income_before = np.zeros(N)
    prev_carry = 0.0
    prev_ded = fp.deduction_fraction * capex if incentives else 0.0
    for i, t in enumerate(years):
        carry_begin[i] = prev_carry
        comp[i] = min(carry_begin[i], max(ebt[i], 0))
        carry_end[i] = carry_begin[i] - comp[i] + loss[i]
        net_income_before[i] = max(ebt[i], 0) - comp[i]
        ded_begin[i] = prev_ded
        if incentives and t <= fp.deduction_years:
            deduction[i] = min(ded_begin[i], fp.deduction_cap * net_income_before[i])
        ded_end[i] = ded_begin[i] - deduction[i]
        prev_carry, prev_ded = carry_end[i], ded_end[i]
    taxable = net_income_before - deduction
    tax = fp.income_tax * taxable
    net = ebt - tax
    cash = net + dep - principal

    df = pd.DataFrame(
        {
            "inflation_factor": infl, "energy_mwh": energy, "price_cop_kwh": price, "revenue": revenue,
            "maintenance": maintenance, "operation": operation, "insurance": insurance, "admin_water": admin,
            "overhaul": overhaul, "opex": opex, "depreciation": dep, "interest": interest, "salvage": salvage,
            "ebt": ebt, "tax_loss": loss, "loss_compensation": comp, "loss_carry_end": carry_end,
            "net_income_before_deduction": net_income_before, "special_deduction": deduction,
            "deduction_balance_end": ded_end, "taxable_income": taxable, "income_tax": tax,
            "net_result": net, "principal": principal, "net_cash_flow": cash,
        },
        index=pd.Index(years, name="year"),
    )
    year0 = pd.DataFrame({"net_cash_flow": [-capex + fp.debt_fraction * capex]}, index=pd.Index([0], name="year"))
    df = pd.concat([year0, df]).fillna(0.0)
    wacc = fp.wacc
    df["discounted_cash_flow"] = df["net_cash_flow"] / (1 + wacc) ** df.index.values
    df["cumulative_cash_flow"] = df["net_cash_flow"].cumsum()
    df["cumulative_discounted"] = df["discounted_cash_flow"].cumsum()
    df.attrs.update({"capex": capex, "wacc": wacc, "incentives": incentives, "capex_breakdown": cx})
    return df


def _payback(cumulative: pd.Series, flows: pd.Series) -> float | None:
    for t in cumulative.index[1:]:
        prev, cur = cumulative.loc[t - 1], cumulative.loc[t]
        if prev < 0 <= cur:
            return float((t - 1) - prev / flows.loc[t])
    return None


def indicators(df: pd.DataFrame, fp: FinanceParams) -> dict:
    """NPV, IRR, paybacks, B/C and real LCOE, exactly as the workbook does."""
    wacc, capex = df.attrs["wacc"], df.attrs["capex"]
    years = df.index.values[1:]
    disc = 1 / (1 + wacc) ** years
    flows = df["net_cash_flow"]
    npv = float(flows.iloc[0] + (flows.iloc[1:].values * disc).sum())
    irr = float(npf.irr(flows.values))
    bc = ((df["revenue"].iloc[1:].values * disc).sum() + (df["salvage"].iloc[1:].values * disc).sum()) / (
        capex + (df["opex"].iloc[1:].values * disc).sum()
    )
    real_df = 1 / ((1 + wacc) / (1 + fp.inflation)) ** years
    opex_real = df["opex"].iloc[1:].values / df["inflation_factor"].iloc[1:].values
    lcoe = (capex + (opex_real * real_df).sum()) / (df["energy_mwh"].iloc[1:].values * real_df).sum() / 1000
    return {
        "capex": capex,
        "usd_per_kw": capex / fp.trm / fp.nominal_power_kw,
        "wacc": wacc,
        "npv": npv,
        "irr": irr,
        "benefit_cost": float(bc),
        "payback_simple": _payback(df["cumulative_cash_flow"], flows),
        "payback_discounted": _payback(df["cumulative_discounted"], df["discounted_cash_flow"]),
        "lcoe_real_cop_kwh": float(lcoe),
        "price_cop_kwh": fp.price,
        "viable": npv >= 0,
    }


def evaluate(fp: FinanceParams, incentives: bool = True) -> tuple[pd.DataFrame, dict]:
    df = cash_flow(fp, incentives)
    return df, indicators(df, fp)


# --------------------------------------------------------------------------- #
# Sensitivity helpers
# --------------------------------------------------------------------------- #
def breakeven_capex(fp: FinanceParams, incentives: bool = True, lo: float = 0.1, hi: float = 3.0) -> float:
    """Investment (COP) at which NPV = 0, found by bisection on capex_mult."""
    def f(m):
        return evaluate(replace(fp, capex_mult=m), incentives)[1]["npv"]
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    cx = capex_breakdown(replace(fp, capex_mult=(lo + hi) / 2))
    return cx["total_with_incentives"] if incentives else cx["total_without_incentives"]


def tornado(fp: FinanceParams, incentives: bool = True) -> pd.DataFrame:
    """One-at-a-time sensitivity of NPV (same cases as the workbook)."""
    base = evaluate(fp, incentives)[1]["npv"]
    cases = {
        "Energía ±20 %": (replace(fp, energy_mult=0.8), replace(fp, energy_mult=1.2)),
        "Valor de la energía ±20 %": (replace(fp, price_mult=0.8), replace(fp, price_mult=1.2)),
        "Inversión ±20 %": (replace(fp, capex_mult=1.2), replace(fp, capex_mult=0.8)),
        "Inflación 3 % / 7 %": (replace(fp, inflation=0.03), replace(fp, inflation=0.07)),
        "WACC ±2 puntos": (replace(fp, wacc_shift=0.02), replace(fp, wacc_shift=-0.02)),
        "Costos de operación ±20 %": (replace(fp, opex_mult=1.2), replace(fp, opex_mult=0.8)),
    }
    rows = [
        {"variable": k, "npv_low": evaluate(lo, incentives)[1]["npv"], "npv_high": evaluate(hi, incentives)[1]["npv"]}
        for k, (lo, hi) in cases.items()
    ]
    out = pd.DataFrame(rows)
    out["npv_base"] = base
    out["swing"] = (out.npv_high - out.npv_low).abs()
    return out.sort_values("swing", ascending=False).reset_index(drop=True)
