"""The energy model must reproduce the thesis figures (objective 2 and 3)."""

import numpy as np
import pytest

from jenesano import energy as en
from jenesano import hydrology as hy
from jenesano import load_params


@pytest.fixture(scope="module")
def plant():
    return en.PlantParams.from_params(load_params())


def test_power_at_design_flow_matches_thesis(plant):
    """Thesis: 47.6 kW at the generator terminals with Q_d = 0.49 m³/s."""
    p, qt = en.electrical_power_kw(plant, [plant.full_load_river_flow_m3s])
    assert qt[0] == pytest.approx(0.49)
    assert p[0] == pytest.approx(47.6, abs=0.1)


def test_plant_never_exceeds_micro_limit(plant):
    p, _ = en.electrical_power_kw(plant, np.linspace(0, 25, 500))
    assert p.max() <= plant.nominal_power_kw


def test_plant_stops_below_technical_minimum(plant):
    p, _ = en.electrical_power_kw(plant, [plant.stop_river_flow_m3s - 0.001])
    assert p[0] == 0.0
    p, _ = en.electrical_power_kw(plant, [plant.stop_river_flow_m3s + 0.001])
    assert p[0] > 0.0


def test_annual_energy_from_fdc_matches_thesis(plant):
    """Thesis: 378 MWh/yr and plant factor ≈ 86 % on 50 kW."""
    fdc = hy.load_fdc()
    edc = en.energy_duration_curve(plant, fdc)
    annual = edc.plant_energy_kwh_day.mean() * 365.25 / 1000
    assert annual == pytest.approx(378, rel=0.01)
    assert annual * 1000 / (50 * 8760) == pytest.approx(0.86, abs=0.01)


def test_resource_energy_order_of_magnitude(plant):
    """Thesis: the river offers ≈ 6,348 MWh/yr with gross head and η = 0.80."""
    fdc = hy.load_fdc()
    edc = en.energy_duration_curve(plant, fdc)
    annual = edc.resource_energy_kwh_day.mean() * 365.25 / 1000
    assert annual == pytest.approx(6348, rel=0.03)


def test_penstock_losses_match_objective_3(plant):
    """Thesis table 25: 0.86 m friction + 0.20 m local losses, v = 1.84 m/s."""
    out = en.penstock_losses(0.49, 0.5818, 240)
    assert out["velocity_ms"] == pytest.approx(1.84, abs=0.01)
    assert out["friction_loss_m"] == pytest.approx(0.86, abs=0.05)
    assert out["total_loss_m"] == pytest.approx(1.06, abs=0.06)


def test_design_flow_sweep_is_monotonic(plant):
    series = hy.resample_daily_from_fdc(hy.load_fdc(), n_days=2000)
    sweep = en.design_flow_sweep(plant, series, flows=(0.30, 0.40, 0.49))
    assert sweep.annual_energy_mwh.is_monotonic_increasing
    assert not sweep.loc[sweep.design_flow_m3s == 0.49, "exceeds_50kw"].item()
