"""Energy: day-by-day simulation of the run-of-river micro-hydro plant.

Operating rule (thesis, objective 2):

1. Available flow = river flow − ecological flow (Q95).
2. If available flow < technical minimum (0.15·Q_d) → plant stopped.
3. Turbined flow = min(available flow, Q_d).
4. Net head = gross head − fixed losses − penstock losses·(Q_t/Q_d)².
5. Electrical power = ρ·g·Q_t·H_n·η_turbine(q)·η_transmission·η_generator(c),
   where η_generator depends on the load fraction c = P/P_nominal and is
   solved by fixed-point iteration.
6. Daily energy = P × 24 h (constant power within the day).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class PlantParams:
    gross_head_m: float = 15.0
    design_flow_m3s: float = 0.49
    ecological_flow_m3s: float = 0.308
    nominal_power_kw: float = 50.0
    min_technical_fraction: float = 0.15
    fixed_losses_m: float = 0.23
    penstock_losses_at_qd_m: float = 1.06
    transmission_efficiency: float = 0.97
    resource_efficiency: float = 0.80
    water_density: float = 1000.0
    gravity: float = 9.81
    turbine_q: list[float] = field(default_factory=lambda: [0.15, 0.20, 0.33, 0.50, 0.67, 0.80, 1.00])
    turbine_eta: list[float] = field(default_factory=lambda: [0.62, 0.68, 0.78, 0.81, 0.82, 0.81, 0.81])
    generator_c: list[float] = field(default_factory=lambda: [0.10, 0.25, 0.50, 0.75, 1.00])
    generator_eta: list[float] = field(default_factory=lambda: [0.83, 0.88, 0.91, 0.92, 0.92])

    @classmethod
    def from_params(cls, params: dict) -> PlantParams:
        p, s, h = params["plant"], params["site"], params["hydrology"]
        return cls(
            gross_head_m=s["gross_head_m"],
            design_flow_m3s=p["design_flow_m3s"],
            ecological_flow_m3s=h["ecological_flow_m3s"],
            nominal_power_kw=p["nominal_power_kw"],
            min_technical_fraction=p["min_technical_fraction"],
            fixed_losses_m=p["fixed_losses_m"],
            penstock_losses_at_qd_m=p["penstock_losses_at_qd_m"],
            transmission_efficiency=p["transmission_efficiency"],
            resource_efficiency=p["resource_efficiency"],
            water_density=p["water_density"],
            gravity=p["gravity"],
            turbine_q=p["turbine_curve"]["q_fraction"],
            turbine_eta=p["turbine_curve"]["efficiency"],
            generator_c=p["generator_curve"]["load_fraction"],
            generator_eta=p["generator_curve"]["efficiency"],
        )

    # efficiency curves -------------------------------------------------- #
    def turbine_efficiency(self, q_fraction):
        return np.interp(q_fraction, self.turbine_q, self.turbine_eta)

    def generator_efficiency(self, load_fraction):
        return np.interp(load_fraction, self.generator_c, self.generator_eta)

    @property
    def min_flow_m3s(self) -> float:
        return self.min_technical_fraction * self.design_flow_m3s

    @property
    def stop_river_flow_m3s(self) -> float:
        """River flow below which the plant stops."""
        return self.ecological_flow_m3s + self.min_flow_m3s

    @property
    def full_load_river_flow_m3s(self) -> float:
        """River flow from which the plant runs at full load."""
        return self.ecological_flow_m3s + self.design_flow_m3s


# --------------------------------------------------------------------------- #
# Core physics (vectorised)
# --------------------------------------------------------------------------- #
def net_head(plant: PlantParams, turbined_flow) -> np.ndarray:
    q = np.asarray(turbined_flow, dtype=float) / plant.design_flow_m3s
    return plant.gross_head_m - plant.fixed_losses_m - plant.penstock_losses_at_qd_m * q**2


def electrical_power_kw(plant: PlantParams, river_flow, n_iter: int = 25) -> tuple[np.ndarray, np.ndarray]:
    """Power at the generator terminals (kW) and turbined flow for river flows.

    Returns ``(power_kw, turbined_flow_m3s)`` as arrays.
    """
    Q = np.asarray(river_flow, dtype=float)
    available = np.clip(Q - plant.ecological_flow_m3s, 0, None)
    running = available >= plant.min_flow_m3s
    qt = np.where(running, np.minimum(available, plant.design_flow_m3s), 0.0)
    q_frac = qt / plant.design_flow_m3s
    hn = net_head(plant, qt)
    eta_t = plant.turbine_efficiency(q_frac)
    hydraulic = plant.water_density * plant.gravity * qt * hn * eta_t * plant.transmission_efficiency / 1000.0
    power = hydraulic * plant.generator_eta[-1]
    for _ in range(n_iter):  # generator efficiency depends on its own load
        c = np.clip(power / plant.nominal_power_kw, 0, 1)
        power = hydraulic * plant.generator_efficiency(c)
    power = np.where(running, power, 0.0)
    return power, qt


def resource_power_kw(plant: PlantParams, river_flow) -> np.ndarray:
    """What the river *offers* with gross head and a constant 0.80 efficiency."""
    Q = np.clip(np.asarray(river_flow, dtype=float) - plant.ecological_flow_m3s, 0, None)
    return plant.water_density * plant.gravity * Q * plant.gross_head_m * plant.resource_efficiency / 1000.0


# --------------------------------------------------------------------------- #
# Simulation and summaries
# --------------------------------------------------------------------------- #
def simulate(plant: PlantParams, series: pd.Series) -> pd.DataFrame:
    """Daily simulation. Index = dates, columns = flows, power, energy, state."""
    power, qt = electrical_power_kw(plant, series.values)
    df = pd.DataFrame(
        {
            "river_flow_m3s": series.values,
            "turbined_flow_m3s": qt,
            "net_head_m": net_head(plant, qt),
            "power_kw": power,
            "energy_kwh": power * 24.0,
            "resource_power_kw": resource_power_kw(plant, series.values),
        },
        index=series.index,
    )
    df["resource_energy_kwh"] = df["resource_power_kw"] * 24.0
    df["state"] = np.select(
        [df.power_kw <= 0, df.turbined_flow_m3s < plant.design_flow_m3s - 1e-9],
        ["stopped", "partial"],
        default="full",
    )
    return df


def annual_summary(plant: PlantParams, sim: pd.DataFrame) -> dict:
    """Headline indicators of the supply profile."""
    daily_mean = sim["energy_kwh"].mean()
    annual_mwh = daily_mean * 365.25 / 1000
    p_full, _ = electrical_power_kw(plant, [plant.full_load_river_flow_m3s])
    states = sim["state"].value_counts(normalize=True)
    energy_share = sim.groupby("state")["energy_kwh"].sum() / sim["energy_kwh"].sum()
    # start-ups: transitions from stopped to running
    running = (sim["power_kw"] > 0).astype(int)
    startups = int(((running.diff() == 1)).sum())
    years = max(len(sim) / 365.25, 1e-9)
    return {
        "power_at_design_flow_kw": float(p_full[0]),
        "annual_energy_mwh": float(annual_mwh),
        "resource_energy_mwh": float(sim["resource_energy_kwh"].mean() * 365.25 / 1000),
        "plant_factor_on_nominal": float(annual_mwh * 1000 / (plant.nominal_power_kw * 8760)),
        "plant_factor_on_terminals": float(annual_mwh * 1000 / (p_full[0] * 8760)),
        "daily_energy_median_kwh": float(sim["energy_kwh"].median()),
        "daily_energy_mean_kwh": float(daily_mean),
        "share_full": float(states.get("full", 0)),
        "share_partial": float(states.get("partial", 0)),
        "share_stopped": float(states.get("stopped", 0)),
        "energy_share_partial": float(energy_share.get("partial", 0)),
        "startups_per_year": startups / years,
        "stop_river_flow_m3s": plant.stop_river_flow_m3s,
        "full_load_river_flow_m3s": plant.full_load_river_flow_m3s,
        "n_days": len(sim),
        "source": sim.attrs.get("source", "unknown"),
    }


def monthly_balance(sim: pd.DataFrame, demand_mwh: list[float]) -> pd.DataFrame:
    """Generated vs. available vs. residential demand per calendar month."""
    g = sim.groupby(sim.index.month)
    days_in_month = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
    out = pd.DataFrame(
        {
            "generated_mwh": g["energy_kwh"].mean().values * days_in_month / 1000,
            "available_mwh": g["resource_energy_kwh"].mean().values * days_in_month / 1000,
            "demand_mwh": demand_mwh,
        },
        index=pd.Index(range(1, 13), name="month"),
    )
    out["utilisation_pct"] = 100 * out.generated_mwh / out.available_mwh
    out["coverage_pct"] = 100 * out.generated_mwh / out.demand_mwh
    return out


def design_flow_sweep(plant: PlantParams, series: pd.Series, flows=(0.30, 0.35, 0.40, 0.45, 0.49, 0.55, 0.60)) -> pd.DataFrame:
    """Energy, power and plant factor for alternative design flows."""
    rows = []
    for qd in flows:
        p = PlantParams(**{**plant.__dict__, "design_flow_m3s": qd})
        sim = simulate(p, series)
        s = annual_summary(p, sim)
        rows.append(
            {
                "design_flow_m3s": qd,
                "power_kw": s["power_at_design_flow_kw"],
                "annual_energy_mwh": s["annual_energy_mwh"],
                "plant_factor_on_terminals": s["plant_factor_on_terminals"],
                "share_stopped": s["share_stopped"],
                "exceeds_50kw": s["power_at_design_flow_kw"] > plant.nominal_power_kw,
            }
        )
    return pd.DataFrame(rows)


def energy_duration_curve(plant: PlantParams, fdc: pd.DataFrame) -> pd.DataFrame:
    """Power/energy available and generated as a function of exceedance."""
    power, _ = electrical_power_kw(plant, fdc["flow_m3s"].values)
    out = fdc.copy()
    out["plant_power_kw"] = power
    out["resource_power_kw"] = resource_power_kw(plant, fdc["flow_m3s"].values)
    out["plant_energy_kwh_day"] = out["plant_power_kw"] * 24
    out["resource_energy_kwh_day"] = out["resource_power_kw"] * 24
    return out


# --------------------------------------------------------------------------- #
# Penstock hydraulics (objective 3) – Darcy-Weisbach + Colebrook-White
# --------------------------------------------------------------------------- #
def colebrook_friction(reynolds: float, rel_roughness: float, n_iter: int = 50) -> float:
    if reynolds < 2300:
        return 64.0 / max(reynolds, 1.0)
    f = 0.02
    for _ in range(n_iter):
        f = 1.0 / (-2.0 * np.log10(rel_roughness / 3.7 + 2.51 / (reynolds * np.sqrt(f)))) ** 2
    return float(f)


def penstock_losses(flow_m3s: float, diameter_m: float, length_m: float, roughness_m: float = 1.5e-6,
                    sum_k: float = 1.15, kinematic_viscosity: float = 1.14e-6, g: float = 9.81) -> dict:
    """Friction and local head losses in the penstock for one flow."""
    area = np.pi * diameter_m**2 / 4
    v = flow_m3s / area
    re = v * diameter_m / kinematic_viscosity
    f = colebrook_friction(re, roughness_m / diameter_m)
    h_f = f * length_m / diameter_m * v**2 / (2 * g)
    h_local = sum_k * v**2 / (2 * g)
    return {"velocity_ms": v, "reynolds": re, "friction_factor": f, "friction_loss_m": h_f,
            "local_loss_m": h_local, "total_loss_m": h_f + h_local}
