"""Specifica v4, §14.6: settimana tipo, confidenza mostrata, pubblico. Numeri inventati."""
import pytest

from p5.experience import InterviewState, Range, confidence_display
from p5.weekly import LongTrip, Trip, audience_aggregate, weekly_profile_to_params
from tests.test_experience import BASE

WEEK = [
    Trip(km=15, shares={"urban": 0.8, "extra": 0.2}, times_per_week=5, round_trip=True, name="casa-lavoro"),
    Trip(km=40, shares={"extra": 1.0}, times_per_week=1, round_trip=True, name="weekend"),
]
LONG = [LongTrip(km=300, times_per_year=4, shares={"highway": 1.0}, round_trip=True)]


def test_weekly_profile_spec_case():
    out = weekly_profile_to_params(WEEK, LONG, weeks_per_year=48)
    assert out["week_km"]["urban"] == pytest.approx(120)
    assert out["week_km"]["extra"] == pytest.approx(110)
    assert out["annual_km"] == pytest.approx({"urban": 5760, "extra": 5280, "highway": 2400})
    assert out["adt_km"] == pytest.approx(13440)
    assert out["alpha_urban"] == pytest.approx(0.4286, abs=1e-4)
    assert out["alpha_extra"] == pytest.approx(0.3929, abs=1e-4)
    assert out["alpha_highway"] == pytest.approx(0.1786, abs=1e-4)
    assert out["alpha_urban"] + out["alpha_extra"] + out["alpha_highway"] == pytest.approx(1)
    assert out["longest_trip_km"] == 300


def test_km_underestimation_widens_only_km():
    wide = weekly_profile_to_params(WEEK, LONG, 48, km_underestimation=0.10)
    assert wide["adt_km_range"] == pytest.approx((13440, 14784))
    narrow = weekly_profile_to_params(WEEK, LONG, 48, km_underestimation=0)
    assert narrow["adt_km_range"] == pytest.approx((13440, 13440))
    assert wide["alpha_urban"] == narrow["alpha_urban"]


def test_days_grid_counts_as_times_per_week():
    by_days = weekly_profile_to_params([Trip(km=15, shares={"urban": 0.8, "extra": 0.2}, days=("lun", "mar", "mer", "gio", "ven"))], [], 48)
    by_count = weekly_profile_to_params([Trip(km=15, shares={"urban": 0.8, "extra": 0.2}, times_per_week=5)], [], 48)
    assert by_days["adt_km"] == by_count["adt_km"]
    assert by_days["day_km"]["lun"] == 30 and by_days["day_km"]["sab"] == 0


@pytest.mark.parametrize("trips, message", [
    ([Trip(km=10, shares={"urban": 0.5}, times_per_week=1)], "sommare a 1"),
    ([Trip(km=10, shares={"mare": 1.0}, times_per_week=1)], "sconosciuti"),
    ([], "non ha chilometri"),
])
def test_weekly_validation(trips, message):
    with pytest.raises(ValueError, match=message):
        weekly_profile_to_params(trips, [], 48)


def test_confidence_display():
    fixed = InterviewState(values=dict(BASE), ranges={"common.fuel_price": Range(1.8, 1.8, 1.8)})
    assert confidence_display(fixed, 100, 1) is None
    ranged = InterviewState(values=dict(BASE), ranges={"common.fuel_price": Range(1.6, 1.8, 2.1)})
    out = confidence_display(ranged, 100, 1)
    assert 0 <= out["value"] <= 1 and out["example"] is False
    assert confidence_display(ranged, 100, 1, example_keys={"common.fuel_price"})["example"] is True


def test_audience_aggregate():
    guesses = [{"opinion": o, "km": k} for o, k in zip(["si", "si", "no", "si", "no"], [10000, 15000, 18000, 25000, 12000])]
    out = audience_aggregate(guesses, 17579)
    assert out["median_km"] == 15000
    assert out["closest"] == {"km": 18000, "gap": pytest.approx(421)}
    assert out["counts"] == {"si": 3, "no": 2, "non_so": 0}


def test_all_urban_week_builds():
    """Una settimana tutta in città non deve dare una quota extraurbana negativa per arrotondamento."""
    from pathlib import Path
    from p5 import load_catalog, load_parameters
    from p5.configurator import load_profiles, merge_parameters
    from p5.interview import build_interview_state
    root = Path(__file__).resolve().parents[1]
    params, borrowed = merge_parameters(load_parameters(root / "data" / "parameters.yaml"),
                                        load_parameters(root / "data" / "demo" / "parameters_demo.yaml"))
    cat = load_catalog(root / "data" / "demo" / "catalog_demo.yaml")
    week = {"trips": [{"name": "Casa-lavoro", "km": 15, "shares": {"urban": 1.0}, "days": ["lun", "mar"]}],
            "long_trips": []}
    st = build_interview_state(cat.by_id("test_petrol_a"), cat.by_id("test_bev_a"), {"week": week}, params,
                               load_profiles(root / "data" / "profiles.yaml"), set(borrowed)).state
    _, _, common = st.build()
    assert common.alpha_extra == 0.0
