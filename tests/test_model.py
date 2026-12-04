"""Specifica v2, §14.1 (M1). I numeri sono INVENTATI: servono solo a verificare il codice."""
from dataclasses import replace

import pytest

from p5 import (
    CommonParams,
    MissingDataError,
    VehicleParams,
    annuity_factor,
    breakdown,
    breakeven,
    capital_cost,
    classify_breakeven,
    energy_per_km,
    fixed_costs,
    purchase_price,
    road_tax_average,
    road_tax_equivalent,
    sweep_alpha,
    tco_per_km,
    variable_cost,
)

REL = 0.01  # tolleranza 1%


@pytest.fixture
def common():
    return CommonParams(
        r=0.01, T=6, adt_km=10250,
        alpha_urban=0.5, alpha_extra=0.5, alpha_highway=0.0,
        beta=0.9, pv_share=0.0, fuel_price=1.80, price_home=0.22, price_public=0.45,
        eta_home=1 / 1.1, eta_public=1 / 1.1,
        monthly_temps=[23.0] * 12,
    )


@pytest.fixture
def thermal():
    return VehicleParams(
        kind="thermal", list_price=20000, registration_cost=0, residual_value=8000,
        insurance=600, road_tax_schedule=200, maintenance_per_km=0.040,
        fe={"urban": 7, "extra": 5, "highway": 5},
    )


@pytest.fixture
def electric():
    return VehicleParams(
        kind="electric", list_price=30000, registration_cost=0, wallbox_cost=1000,
        residual_value=11000, insurance=650, road_tax_schedule=150, maintenance_per_km=0.025,
        fe={"urban": 14, "extra": 18, "highway": 18},
    )


def _alphas(urban):
    return {"urban": urban, "extra": 1 - urban, "highway": 0.0}


def test_annuity_factor(common):
    assert annuity_factor(common.r, common.T) == pytest.approx(0.172548, rel=1e-5)


def test_annuity_factor_zero_rate():
    assert annuity_factor(0, 6) == pytest.approx(1 / 6)


def test_depreciation_and_fixed_costs(thermal, electric, common):
    assert capital_cost(thermal, common).depreciation_annual == pytest.approx(2150.6, rel=REL)
    assert capital_cost(electric, common).depreciation_annual == pytest.approx(3561.0, rel=REL)
    assert fixed_costs(thermal, common) == pytest.approx(2950.6, rel=REL)
    assert fixed_costs(electric, common) == pytest.approx(4361.0, rel=REL)


def test_variable_cost(thermal, electric, common):
    assert variable_cost(thermal, common) == pytest.approx(0.1480, rel=REL)
    assert variable_cost(electric, common) == pytest.approx(0.06777, rel=REL)


def test_tco_per_km(thermal, electric, common):
    assert tco_per_km(thermal, common) == pytest.approx(0.4359, rel=REL)
    assert tco_per_km(electric, common) == pytest.approx(0.4932, rel=REL)


def test_breakeven_base(thermal, electric, common):
    result = breakeven(thermal, electric, common)
    assert result.status == "ev_cheaper_above"
    assert result.d_star == pytest.approx(17579, rel=REL)
    assert tco_per_km(thermal, common) < tco_per_km(electric, common)


def test_breakeven_alpha_extremes(thermal, electric, common):
    assert breakeven(thermal, electric, common, _alphas(0.0)).d_star == pytest.approx(24790, rel=REL)
    assert breakeven(thermal, electric, common, _alphas(1.0)).d_star == pytest.approx(13620, rel=REL)


def test_incentive(thermal, electric, common):
    with_incentive = replace(electric, incentive=3000)
    assert capital_cost(with_incentive, common).incentive_annual == pytest.approx(517.6, rel=REL)
    assert breakeven(thermal, with_incentive, common).d_star == pytest.approx(11127, rel=REL)


def test_zero_rate(common):
    assert annuity_factor(replace(common, r=0).r, 6) == pytest.approx(1 / 6)


def test_wallbox_only_with_home_charging(electric, common):
    assert purchase_price(electric, common) == 31000
    assert purchase_price(electric, replace(common, beta=0)) == 30000


def test_sweep_alpha(thermal, electric, common):
    rows = sweep_alpha(thermal, electric, common, n_points=11)
    assert rows[0]["alpha_urban"] == 0 and rows[-1]["alpha_urban"] == 1
    assert rows[0]["d_star"] == pytest.approx(24790, rel=REL)
    assert rows[-1]["d_star"] == pytest.approx(13620, rel=REL)


def test_breakdown_sums_to_total(thermal, electric, common):
    for v in (thermal, electric):
        b = breakdown(v, common)
        parts = ("depreciation", "incentive", "insurance", "road_tax", "energy", "maintenance")
        assert sum(b[p] for p in parts) == pytest.approx(b["total"])
        assert b["per_km"] == pytest.approx(b["total"] / common.adt_km)
    assert breakdown(replace(electric, incentive=3000), common)["incentive"] < 0


# --- Classi di strada, fotovoltaico, temperatura, bollo ----------------------

def test_highway_share_uses_highway_consumption(thermal, common):
    c = replace(common, alpha_urban=0.0, alpha_extra=0.0, alpha_highway=1.0)
    t = replace(thermal, fe={"urban": 7, "extra": 5, "highway": 6})
    assert energy_per_km(t, c) == pytest.approx(6 / 100 * 1.80)


def test_pv_share_reduces_home_energy_cost(electric, common):
    base = energy_per_km(electric, common)
    solar = energy_per_km(electric, replace(common, pv_share=1.0))
    # con tutta l'energia di casa da fotovoltaico resta solo la quota pubblica
    assert solar == pytest.approx(16 / 100 * 0.1 * 0.45 * 1.1)
    assert solar < base


def test_temperature_factor_hook(electric, common):
    base = energy_per_km(electric, common)
    assert energy_per_km(electric, common, temperature_factors={"urban": 1, "extra": 1, "highway": 1}) == pytest.approx(base)
    assert energy_per_km(electric, common, temperature_factors={"urban": 1.5, "extra": 1.5, "highway": 1.5}) == pytest.approx(1.5 * base)


def test_road_tax_schedule(thermal, common):
    yearly = replace(thermal, road_tax_schedule=[0, 0, 0, 0, 0, 30])
    assert road_tax_average(yearly.road_tax_schedule, 6) == pytest.approx(5.0)
    # D03: in F entra il bollo attualizzato, non la media semplice
    eq = road_tax_equivalent(yearly.road_tax_schedule, common.r, 6)
    assert fixed_costs(yearly, common) == pytest.approx(fixed_costs(thermal, common) - 200 + eq)
    with pytest.raises(ValueError):
        road_tax_average([10, 20], 6)


@pytest.mark.parametrize("r, expected", [(0.0, 5.0), (0.01, 4.88), (0.03, 4.64)])
def test_road_tax_equivalent(r, expected):
    """Esenzione 5 anni, poi 25% di 120 €/anno, T = 6 (piano di lavoro, caso 6)."""
    schedule = [0, 0, 0, 0, 0, 0.25 * 120]
    assert road_tax_equivalent(schedule, r, 6) == pytest.approx(expected, abs=0.005)
    assert road_tax_equivalent(150, r, 6) == 150   # bollo costante: invariato


@pytest.mark.parametrize("status, included", [("to_buy", True), ("owned", False), ("shared", False), ("none", False)])
def test_wallbox_status(electric, common, status, included):
    """D09: il costo della wallbox entra nel prezzo solo se va comprata."""
    ev = replace(electric, wallbox_status=status)
    assert purchase_price(ev, common) == 30000 + (1000 if included else 0)


def test_wallbox_status_invalid(electric):
    with pytest.raises(ValueError):
        replace(electric, wallbox_status="forse")


def test_maintenance_per_km_moves_breakeven(thermal, electric, common):
    """D06: la manutenzione è per km, quindi cambia c e D*."""
    base = breakeven(thermal, electric, common).d_star
    cheaper = breakeven(thermal, replace(electric, maintenance_per_km=0.015), common).d_star
    assert cheaper < base
    assert cheaper == pytest.approx((4361.0 - 2950.6) / (0.1480 - 0.05777), rel=REL)


def test_energy_conversion_case_7(electric, common):
    """D02: 10 000 km, 18 kWh/100 km, rendimento 90%, 0,30 €/kWh → 600 €."""
    ev = replace(electric, fe={"urban": 18, "extra": 18, "highway": 18})
    home = replace(common, beta=1.0, price_home=0.30, eta_home=0.9)
    assert energy_per_km(ev, home) * 10000 == pytest.approx(600)


# --- Un esempio per ogni stato (§5.3) -----------------------------------------

def test_status_ev_cheaper_below(thermal, electric, common):
    cheap_ev = replace(electric, list_price=10000, wallbox_cost=0, residual_value=0, maintenance_per_km=0.2)
    result = breakeven(thermal, cheap_ev, common)
    assert result.status == "ev_cheaper_below"
    assert result.d_star == pytest.approx(result.delta_f / result.delta_c)


def test_status_ev_always_cheaper(thermal, electric, common):
    cheap_ev = replace(electric, list_price=10000, wallbox_cost=0, residual_value=0)
    result = breakeven(thermal, cheap_ev, common)
    assert result.status == "ev_always_cheaper" and result.d_star == 0


def test_status_ev_never_cheaper(thermal, electric, common):
    result = breakeven(thermal, replace(electric, maintenance_per_km=0.5), common)
    assert result.status == "ev_never_cheaper" and result.d_star is None


def test_status_equal(thermal, common):
    twin = replace(thermal, kind="electric")
    twin_common = replace(common, price_home=1.80 * 0.909090909, price_public=1.80 * 0.909090909,
                          eta_home=0.909090909, eta_public=0.909090909, beta=0.0)
    result = breakeven(thermal, twin, twin_common)
    assert result.status == "equal" and result.d_star is None


@pytest.mark.parametrize("delta_f, delta_c, status", [
    (100, 0.01, "ev_cheaper_above"), (-100, -0.01, "ev_cheaper_below"),
    (-100, 0.01, "ev_always_cheaper"), (0, 0.01, "ev_always_cheaper"), (-100, 0, "ev_always_cheaper"),
    (100, -0.01, "ev_never_cheaper"), (0, -0.01, "ev_never_cheaper"), (100, 0, "ev_never_cheaper"),
    (0, 0, "equal"),
])
def test_status_table(delta_f, delta_c, status):
    assert classify_breakeven(delta_f, delta_c).status == status


# --- Validazione -------------------------------------------------------------

@pytest.mark.parametrize("field, value", [
    ("beta", 1.5), ("pv_share", -0.1), ("eta_home", 0), ("eta_public", 1.2),
    ("T", 0), ("adt_km", 0), ("fuel_price", -1),
])
def test_common_validation(common, field, value):
    with pytest.raises(ValueError):
        replace(common, **{field: value})


def test_alphas_must_sum_to_one(common):
    with pytest.raises(ValueError, match="sommare a 1"):
        replace(common, alpha_urban=0.5, alpha_extra=0.4, alpha_highway=0.0)


def test_missing_consumption_is_not_filled(thermal):
    with pytest.raises(MissingDataError):
        replace(thermal, fe={"urban": 7, "extra": None, "highway": 5})


def test_thermal_cannot_have_wallbox_or_incentive(thermal):
    with pytest.raises(ValueError):
        replace(thermal, wallbox_cost=1000)
    with pytest.raises(ValueError):
        replace(thermal, incentive=1000)


# --- Flussi di cassa (vista di dettaglio) --------------------------------------

def test_cashflow_eac_matches_annual_tco(thermal, electric, common):
    from p5 import annual_tco, tco_summary
    for v in (thermal, electric):
        assert tco_summary(v, common)["eac"] == pytest.approx(annual_tco(v, common))


def test_cashflow_nominal_by_hand(thermal, common):
    from p5 import tco_summary
    s = tco_summary(thermal, common)
    expected = 20000 + 6 * (600 + 200 + 0.148 * 10250) - 8000
    assert s["tco_nominal"] == pytest.approx(expected)
    assert s["cost_per_km_nominal"] == pytest.approx(expected / (6 * 10250))
    assert sum(s["phases_pv"].values()) == pytest.approx(s["tco_pv"])
    assert s["rows"][-1]["cumulative_pv"] == pytest.approx(s["tco_pv"])


def test_cashflow_yearly_road_tax(thermal, common):
    from p5 import cash_flows, tco_summary, annual_tco
    yearly = replace(thermal, road_tax_schedule=[0, 0, 0, 0, 0, 30])
    rows = cash_flows(yearly, common)
    assert [r["road_tax"] for r in rows] == [0, 0, 0, 0, 0, 0, 30]
    zero_rate = replace(common, r=0)
    assert tco_summary(yearly, zero_rate)["eac"] == pytest.approx(annual_tco(yearly, zero_rate))
    # con il bollo attualizzato (D03) l'EAC dei flussi coincide con F + c·km anche con r > 0
    assert tco_summary(yearly, common)["eac"] == pytest.approx(annual_tco(yearly, common))


# --- A1: manutenzione con quota q che dipende dai km ---------------------------

def test_maintenance_split_formula():
    from p5 import maintenance_split
    fixed, per_km = maintenance_split(314, 12000, 0.5)
    assert fixed == pytest.approx(157) and per_km == pytest.approx(157 / 12000)
    assert maintenance_split(314, 12000, 0) == (314, 0)
    with pytest.raises(ValueError):
        maintenance_split(314, 0, 0.5)
    with pytest.raises(ValueError):
        maintenance_split(314, 12000, 1.5)


def _with_maintenance(vehicle, annual_ref, km_ref, q):
    from p5 import maintenance_split
    fixed, per_km = maintenance_split(annual_ref, km_ref, q)
    return replace(vehicle, maintenance_fixed=fixed, maintenance_per_km=per_km)


def test_maintenance_q1_gives_base_breakeven(thermal, electric, common):
    """q = 1 e m_km = 0,040 / 0,025 €/km: il pareggio torna a 17.579 km/anno."""
    t = _with_maintenance(thermal, 0.040 * 10250, 10250, 1.0)
    e = _with_maintenance(electric, 0.025 * 10250, 10250, 1.0)
    assert breakeven(t, e, common).d_star == pytest.approx(17579, rel=REL)


def test_maintenance_q0_gives_fixed_breakeven(thermal, electric, common):
    """q = 0 e manutenzione fissa a 410 e 256,25 €/anno: il pareggio è 19.264 km/anno."""
    t = _with_maintenance(thermal, 410, 10250, 0.0)
    e = _with_maintenance(electric, 256.25, 10250, 0.0)
    assert breakeven(t, e, common).d_star == pytest.approx(19264, rel=REL)


def test_maintenance_q_moves_breakeven(thermal, electric, common):
    values = [breakeven(_with_maintenance(thermal, 410, 10250, q), _with_maintenance(electric, 256.25, 10250, q),
                        common).d_star for q in (0.0, 0.5, 1.0)]
    assert values[0] > values[1] > values[2]
    # a 10 250 km la manutenzione annua non dipende da q
    for q in (0.0, 0.5, 1.0):
        t = _with_maintenance(thermal, 410, 10250, q)
        assert breakdown(t, common)["maintenance"] == pytest.approx(410)
