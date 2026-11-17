"""Configuratore (M2): dalle risposte del form ai parametri. Dati di prova inventati."""
from pathlib import Path

import pytest

from p5 import MissingDataError, load_catalog, load_parameters
from p5.configurator import (
    Answers,
    build_common,
    compare,
    load_profiles,
    merge_parameters,
    option_effects,
    suggest_equivalent,
    summary_text,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def data():
    params, borrowed = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                        load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    return {
        "params": params,
        "borrowed": borrowed,
        "real": load_parameters(ROOT / "data" / "parameters.yaml"),
        "profiles": load_profiles(ROOT / "data" / "profiles.yaml"),
        "catalog": load_catalog(ROOT / "tests" / "fixtures" / "catalog_test.yaml"),
    }


def test_borrowed_values_are_tracked(data):
    assert "common.r" in data["borrowed"]
    assert "common.fuel_price_petrol" not in data["borrowed"]   # ora c'è il dato reale
    assert "model.extra_interp" not in data["borrowed"]


def test_real_parameters_block_without_demo(data):
    with pytest.raises(MissingDataError, match="da compilare"):
        build_common(Answers(), data["real"], data["profiles"])


def test_unknown_answers_use_default_profile(data):
    setup = build_common(Answers(), data["params"], data["profiles"])
    prof = data["profiles"]
    assert setup.common.adt_km == prof.option("km_bands", prof.default("km_bands"))["adt_km"]
    assert setup.common.T == prof.default("years")
    assert any("non so" in u.source for u in setup.used_values)


def test_long_trips_go_to_highway(data):
    setup = build_common(Answers(adt_km=10000, long_trips_per_year=4, long_trip_km=500, road_mix="city"),
                         data["params"], data["profiles"])
    c = setup.common
    assert c.alpha_highway == pytest.approx(0.2)
    assert c.alpha_urban + c.alpha_extra + c.alpha_highway == pytest.approx(1)


def test_street_parking_means_no_wallbox(data):
    setup = build_common(Answers(parking="street", wallbox=True), data["params"], data["profiles"])
    assert setup.common.beta == 0 and not setup.wallbox_installed


def test_compare_orders_thermal_and_electric(data):
    cat = data["catalog"]
    r = compare(cat.by_id("test_bev_a"), cat.by_id("test_petrol_a"), Answers(parking="private_box"),
                data["params"], data["profiles"])
    assert r["thermal"]["entry"].id == "test_petrol_a"
    assert r["electric"]["entry"].id == "test_bev_a"
    assert r["electric"]["params"].wallbox_cost > 0
    assert "Confronto TCO" in summary_text(r)


def test_compare_blocks_on_missing_consumption(data):
    cat = data["catalog"]
    with pytest.raises(MissingDataError, match="consumo WLTP mancante"):
        compare(cat.by_id("test_sandero"), cat.by_id("test_bev_a"), Answers(), data["params"], data["profiles"])


def test_compare_needs_one_of_each(data):
    cat = data["catalog"]
    with pytest.raises(ValueError):
        compare(cat.by_id("test_bev_a"), cat.by_id("test_bev_a_long"), Answers(), data["params"], data["profiles"])


def test_suggest_equivalent_is_opposite_powertrain(data):
    cat = data["catalog"]
    assert suggest_equivalent(cat, cat.by_id("test_petrol_a")).is_electric
    assert not suggest_equivalent(cat, cat.by_id("test_bev_a")).is_electric


def test_option_effects(data):
    ev = data["catalog"].by_id("test_bev_a")
    eff = option_effects(ev, Answers(parking="private_box", incentive=3000, pv_share=0.5),
                         data["params"], data["profiles"])
    assert eff["wallbox"] > 0          # la wallbox aumenta il costo annuo
    assert eff["incentive"] < 0        # l'incentivo lo riduce
    assert eff["pv_share"] < 0
    assert set(eff["years"]) == {3, 5, 8}
