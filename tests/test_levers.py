"""Leve di comportamento e scenari di vita (13/12, §1.3). Numeri INVENTATI dove non diversamente detto."""
from pathlib import Path

import pytest

from p5 import load_catalog, load_parameters
from p5.configurator import load_profiles, merge_parameters
from p5.experience import delta, winner
from p5.interview import build_interview_state
from p5.levers import _with_units, behavioural_levers, flip_in_habits, life_scenario, life_series, scenario_km_eff
from p5.weekly import LongTrip, Trip

ROOT = Path(__file__).resolve().parents[1]


def test_hand_case_office_day():
    """Casa-lavoro 15 km a tratta, A/R, 48 settimane: un giorno di ufficio vale 2 · 15 · 48 = 1.440 km/anno."""
    lv = behavioural_levers([Trip(15, {"urban": 1.0}, days=("lun", "mar", "mer"), name="Casa-lavoro")],
                            [LongTrip(300, 4, name="Vacanze")], 48, max_long_trips_added=6)
    assert lv[0]["km_per_unit"] == 1440
    assert lv[0]["max_remove"] == 3 and lv[0]["max_add"] == 4
    assert lv[1]["km_per_unit"] == 600 and lv[1]["max_remove"] == 4 and lv[1]["max_add"] == 6


def test_km_eff_hand_case():
    assert scenario_km_eff([10000, 10000, 6000, 6000, 6000], 0.0) == pytest.approx(7600)
    # con r > 0 i primi anni pesano di più: per km che calano, km_eff sale sopra 7.600
    assert scenario_km_eff([10000, 10000, 6000, 6000, 6000], 0.05) > 7600
    assert scenario_km_eff([8000] * 5, 0.05) == pytest.approx(8000)
    assert life_series(10000, 6000, 3, 5) == [10000, 10000, 6000, 6000, 6000]
    with pytest.raises(ValueError):
        life_series(10000, 6000, 6, 5)


@pytest.fixture(scope="module")
def state():
    params, borrowed = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                        load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    profiles = load_profiles(ROOT / "data" / "profiles.yaml")
    cat = load_catalog(ROOT / "data" / "demo" / "catalog_demo.yaml")
    week = {"trips": [{"name": "Casa-lavoro", "km": 15, "shares": {"urban": 0.6, "extra": 0.4},
                       "days": ["lun", "mar", "mer", "gio", "ven"]}],
            "long_trips": [{"name": "Vacanze", "km": 300, "times_per_year": 2}]}
    return build_interview_state(cat.by_id("test_petrol_a"), cat.by_id("test_bev_a"), {"week": week}, params,
                                 profiles, set(borrowed)).state


def test_with_units_keeps_km_by_road(state):
    lv = {"km_per_unit": 1440, "shares": {"urban": 1.0, "extra": 0.0, "highway": 0.0}}
    v = _with_units(state, lv, 1)
    assert v["common.adt_km"] == pytest.approx(state.values["common.adt_km"] + 1440)
    urban_before = state.values["common.adt_km"] * state.values["common.alpha_urban"]
    assert v["common.adt_km"] * v["common.alpha_urban"] == pytest.approx(urban_before + 1440)


def test_flip_in_habits_flips_exactly(state):
    levers = behavioural_levers([Trip(15, {"urban": 0.6, "extra": 0.4}, days=("lun", "mar", "mer", "gio", "ven"),
                                      name="Casa-lavoro")], [LongTrip(300, 2, name="Vacanze")], 48, 100)
    d0 = delta(state)
    for row, lv in zip(flip_in_habits(state, levers), levers):
        assert row["direction"] in ("add", "remove")
        sign = 1 if row["direction"] == "add" else -1
        after = delta(state, _with_units(state, lv, sign * row["units"]))
        assert winner(after) != winner(d0) or after == 0          # con ⌈u*⌉ unità il verdetto cambia
        if row["units"] > 1:
            before = delta(state, _with_units(state, lv, sign * (row["units"] - 1)))
            assert winner(before) == winner(d0)                   # con una in meno no
        assert row["possible"] == (row["units"] <= (lv["max_add"] if sign > 0 else lv["max_remove"]))


def test_no_lever_is_enough(state):
    levers = behavioural_levers([Trip(1, {"urban": 1.0}, days=("lun",), name="Breve")], [], 48, 0)
    row = flip_in_habits(state, levers)[0]
    assert row["possible"] is False                               # 96 km/anno a unità: servono troppi giorni


def test_life_scenario(state):
    km = state.values["common.adt_km"]
    same = life_scenario(state, km, 2)
    assert same["km_eff"] == pytest.approx(km) and same["holds"]
    T = int(state.values["common.T"])
    out = life_scenario(state, km * 4, 1)
    assert out["km_eff"] == pytest.approx(km * 4) and out["series"] == [km * 4] * T
