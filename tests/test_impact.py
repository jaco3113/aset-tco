"""CO₂ in uso, soste di ricarica, generatore di anni (13/12, §1.4). Numeri INVENTATI dove non diversamente detto."""
from pathlib import Path

import pytest

from p5 import load_catalog, load_parameters
from p5.configurator import load_profiles, merge_parameters
from p5.impact import (_poisson, charging_stops_per_year, co2_annual, co2_electric_kg, co2_thermal_kg,
                       grid_kwh_per_battery_kwh, simulate_years, stops_per_leg, year_summary)
from p5.interview import build_interview_state
from p5.weekly import LongTrip, Trip, weekly_profile_to_params
import random

ROOT = Path(__file__).resolve().parents[1]


def test_co2_hand_case():
    # 10.000 km, 6 l/100 km, 0,75 kg/l, 3 t/t → 600 l · 0,75 · 3 = 1.350 kg
    assert co2_thermal_kg(10000, 6, 0.75, 3.0) == pytest.approx(1350)
    # 10.000 km, 16 kWh/100 km, metà a casa (η 0,9) e metà in colonnina (η 0,95), niente fotovoltaico, 0,2 kg/kWh
    g = grid_kwh_per_battery_kwh(0.5, 0.0, 0.9, 0.95)
    assert g == pytest.approx(0.5 / 0.9 + 0.5 / 0.95)
    assert co2_electric_kg(10000, 16, g, 0.2) == pytest.approx(1600 * g * 0.2)
    # tutto da fotovoltaico a casa: zero in uso
    assert co2_electric_kg(10000, 16, grid_kwh_per_battery_kwh(1.0, 1.0, 0.9, 0.95), 0.2) == 0
    with pytest.raises(ValueError):
        grid_kwh_per_battery_kwh(1.2, 0, 0.9, 0.95)


def test_stops_hand_case():
    """4 viaggi lunghi l'anno da 300 km a tratta, A/R, riserva · autonomia = 0,8 · 180 = 144 km:
    ⌈300/144⌉ − 1 = 2 soste per tratta, 16 all'anno."""
    usable = 0.8 * 180
    assert stops_per_leg(300, usable) == 2
    assert charging_stops_per_year([LongTrip(300, 4)], usable) == 16
    assert stops_per_leg(144, 144) == 0 and stops_per_leg(145, 144) == 1 and stops_per_leg(0, 144) == 0


def test_poisson_mean():
    rng = random.Random(5)
    xs = [_poisson(rng, 3.0) for _ in range(20000)]
    assert sum(xs) / len(xs) == pytest.approx(3.0, abs=0.05)
    assert _poisson(rng, 0) == 0


TRIPS = [Trip(15, {"urban": 0.6, "extra": 0.4}, days=("lun", "mar", "mer", "gio", "ven"))]
LONG = [LongTrip(300, 4)]


def test_generator_degenerate_matches_week():
    """Settimane fisse, nessun km in più e viaggi lunghi fissi: il generatore ridà i km della settimana tipo."""
    ys = simulate_years(TRIPS, [], weeks={"min": 48, "base": 48, "max": 48}, extra_max=0, n=50, seed=1)
    prof = weekly_profile_to_params(TRIPS, [], 48)
    assert all(y["km"] == pytest.approx(prof["adt_km"]) for y in ys)


def test_generator_reproducible_and_spread():
    kw = dict(weeks={"min": 44, "base": 48, "max": 52}, extra_max=0.2, n=2000, seed=1)
    a, b = simulate_years(TRIPS, LONG, **kw), simulate_years(TRIPS, LONG, **kw)
    assert a == b                                                     # seme fisso
    s = year_summary(a, LONG, 144)
    base = weekly_profile_to_params(TRIPS, LONG, 48)["adt_km"]
    assert s["p10"] < base < s["p90"]
    assert s["stops_mean"] == pytest.approx(16, rel=0.05)            # media Poisson 4 viaggi · 4 soste
    assert all(44 <= y["weeks"] <= 52 for y in a)


@pytest.fixture(scope="module")
def ctx():
    params, borrowed = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                        load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    cat = load_catalog(ROOT / "data" / "demo" / "catalog_demo.yaml")
    return params, borrowed, cat, load_profiles(ROOT / "data" / "profiles.yaml")


def test_co2_annual_on_state(ctx):
    params, borrowed, cat, profiles = ctx
    st = build_interview_state(cat.by_id("test_petrol_a"), cat.by_id("test_bev_a"), {"km": 10000}, params, profiles,
                               set(borrowed)).state
    out = co2_annual(st, "petrol", params)
    t, e, c = st.build()
    fe = sum(c.alphas[k] * t.fe[k] for k in c.alphas)
    assert out["thermal_kg"] == pytest.approx(10000 * fe / 100 * params.value("emissions.density_petrol")
                                              * params.value("emissions.ef_petrol"))
    assert 0 < out["electric_kg"] < out["thermal_kg"]
    with pytest.raises(ValueError):
        co2_annual(st, "gpl", params)


def test_generator_range_in_interview(ctx):
    """Con week_km_range = generator l'intervallo dei km viene dagli anni simulati e contiene la settimana tipo."""
    import copy
    params, borrowed, cat, profiles = ctx
    prof = copy.deepcopy(profiles)
    prof.data["week_km_range"] = "generator"
    week = {"trips": [{"name": "Casa-lavoro", "km": 15, "shares": {"urban": 1.0}, "days": ["lun", "mar", "mer"]}],
            "long_trips": [{"name": "Vacanze", "km": 300, "times_per_year": 2}]}
    st = build_interview_state(cat.by_id("test_petrol_a"), cat.by_id("test_bev_a"), {"week": week}, params, prof,
                               set(borrowed)).state
    r = st.ranges["common.adt_km"]
    assert r.min < st.values["common.adt_km"] < r.max and "simulati" in r.source
    st0 = build_interview_state(cat.by_id("test_petrol_a"), cat.by_id("test_bev_a"), {"week": week}, params, profiles,
                                set(borrowed)).state
    assert st0.values["common.adt_km"] == st.values["common.adt_km"]      # il valore base non cambia
