import numpy as np
import pandas as pd
import pytest

from jenesano import hydrology as hy


def test_fdc_is_monotonic_and_matches_design_percentiles():
    fdc = hy.load_fdc()
    assert fdc.flow_m3s.is_monotonic_decreasing
    assert hy.exceedance_flow(fdc, 50) == pytest.approx(4.09, abs=0.01)
    assert hy.exceedance_flow(fdc, 95) == pytest.approx(0.308, abs=0.001)
    assert hy.exceedance_flow(fdc, 70) == pytest.approx(1.88, abs=0.01)


def test_iqr_capping_only_touches_high_tail():
    s = pd.Series(np.concatenate([np.random.default_rng(0).gamma(1.2, 5, 5000), [300, 330]]))
    out = hy.iqr_capping(s)
    assert out.series.max() == pytest.approx(out.upper_limit)
    assert out.series.min() == s.min()
    assert out.n_capped >= 2


def test_resampled_series_keeps_distribution():
    fdc = hy.load_fdc()
    s = hy.resample_daily_from_fdc(fdc, n_days=50000)
    rebuilt = hy.flow_duration_curve(s)
    for p in (10, 50, 90):
        assert hy.exceedance_flow(rebuilt, p) == pytest.approx(hy.exceedance_flow(fdc, p), rel=0.03)


def test_typical_year_has_365_days():
    ty = hy.load_typical_year()
    assert len(ty) == 365
    assert ty.flow_m3s.idxmax() in range(150, 240)  # wet season June–August


def test_raw_loader_tolerates_dhime_layout(tmp_path):
    p = tmp_path / "descargaDhimediario.csv"
    p.write_text("CodigoEstacion;NombreEstacion;Fecha;Valor\n1;Puente Adriana;2020-01-01 00:00;3,5\n1;Puente Adriana;2020-01-02 00:00;4,0\n", encoding="utf-8")
    s = hy.load_raw_daily(p)
    assert len(s) == 2 and s.iloc[1] == pytest.approx(4.0)
    assert hy.find_raw_file(tmp_path) == p
