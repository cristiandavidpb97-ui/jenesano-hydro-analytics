"""The finance module must reproduce the Excel workbook cell by cell.

Reference values were obtained by recalculating the workbook
(``Modelo_financiero_microcentral_50kW...xlsx``) with LibreOffice.
"""

import pytest

from jenesano import finance as fin
from jenesano import load_params

EXCEL = {
    True: dict(capex=1_263_985_709.26, npv=183_743_755.26, irr=0.183304, bc=1.201335,
               payback=6.2226, payback_disc=13.0198, lcoe=603.291, usd_kw=7990.40),
    False: dict(capex=1_432_095_808.59, npv=-107_571_120.45, irr=0.134491, bc=1.102057,
                payback=9.9842, payback_disc=None, lcoe=656.775, usd_kw=9053.13),
}


@pytest.fixture(scope="module")
def fp():
    return fin.FinanceParams.from_params(load_params())


def test_wacc(fp):
    assert fp.wacc == pytest.approx(0.15068, abs=1e-5)


@pytest.mark.parametrize("incentives", [True, False])
def test_indicators_match_workbook(fp, incentives):
    _, ind = fin.evaluate(fp, incentives)
    ref = EXCEL[incentives]
    assert ind["capex"] == pytest.approx(ref["capex"], rel=1e-6)
    assert ind["npv"] == pytest.approx(ref["npv"], rel=1e-6)
    assert ind["irr"] == pytest.approx(ref["irr"], abs=1e-5)
    assert ind["benefit_cost"] == pytest.approx(ref["bc"], abs=1e-5)
    assert ind["payback_simple"] == pytest.approx(ref["payback"], abs=1e-3)
    if ref["payback_disc"] is None:
        assert ind["payback_discounted"] is None
    else:
        assert ind["payback_discounted"] == pytest.approx(ref["payback_disc"], abs=1e-3)
    assert ind["lcoe_real_cop_kwh"] == pytest.approx(ref["lcoe"], abs=0.01)
    assert ind["usd_per_kw"] == pytest.approx(ref["usd_kw"], abs=0.01)


def test_cash_flow_structure(fp):
    df, _ = fin.evaluate(fp, True)
    assert list(df.index) == list(range(21))
    assert df.loc[0, "net_cash_flow"] == pytest.approx(-(1 - fp.debt_fraction) * df.attrs["capex"])
    # accelerated depreciation: 3 years and then nothing, total = capex
    assert (df.depreciation > 0).sum() == 3
    assert df.depreciation.sum() == pytest.approx(df.attrs["capex"])
    assert df.loc[10, "overhaul"] > 0 and df.loc[9, "overhaul"] == 0


def test_breakeven_capex_matches_workbook(fp):
    assert fin.breakeven_capex(fp, True) == pytest.approx(1_445_546_933.6, rel=1e-5)
    assert fin.breakeven_capex(fp, False) == pytest.approx(1_315_460_049.6, rel=1e-5)


def test_tornado_matches_workbook(fp):
    tor = fin.tornado(fp, True).set_index("variable")
    assert tor.loc["Energía ±20 %", "npv_low"] == pytest.approx(-172_671_821.4, rel=1e-6)
    assert tor.loc["Inversión ±20 %", "npv_high"] == pytest.approx(429_461_333.1, rel=1e-6)
    assert tor.loc["WACC ±2 puntos", "npv_low"] == pytest.approx(63_690_276.1, rel=1e-6)


def test_grid_sale_scenario_is_not_viable(fp):
    from dataclasses import replace
    _, ind = fin.evaluate(replace(fp, scenario=2), True)
    assert ind["npv"] < 0
