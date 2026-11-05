"""Specifica v2, §14.3 (M1): caricamento del catalogo e consumi per classe di strada."""
from pathlib import Path

import pytest

from p5 import (
    NOTE_COMBINED_ONLY,
    MissingDataError,
    catalog_from_mapping,
    load_catalog,
    load_parameters,
    road_class_consumption,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "catalog_test.yaml"


@pytest.fixture(scope="module")
def params():
    return load_parameters(ROOT / "data" / "parameters.yaml")


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(FIXTURE)


def test_loads_seven_vehicles_three_electric(catalog):
    assert len(catalog) == 7
    assert len(catalog.electric) == 3


def test_sandero_without_wltp_blocks(catalog, params):
    with pytest.raises(MissingDataError, match="consumo WLTP mancante"):
        road_class_consumption(catalog.by_id("test_sandero"), params)
    assert "wltp_l_100km.combined" in catalog.by_id("test_sandero").missing


def test_yaris_combined_only_is_flagged(catalog, params):
    cons = road_class_consumption(catalog.by_id("test_yaris"), params)
    assert cons.mild == {"urban": 4.0, "extra": 4.0, "highway": 4.0}
    assert NOTE_COMBINED_ONLY in cons.notes


def test_thermal_wltp_phase_mapping(catalog, params):
    cons = road_class_consumption(catalog.by_id("test_petrol_a"), params)
    assert cons.mild["urban"] == pytest.approx((3.095 * 7.0 + 4.756 * 5.6) / 7.851)
    assert cons.mild["extra"] == 4.9
    assert cons.mild["highway"] == 6.1
    assert cons.notes == ()


def test_electric_interpolation(catalog, params):
    cons = road_class_consumption(catalog.by_id("test_bev_a"), params)
    assert cons.mild == pytest.approx({"urban": 11.0, "extra": 11.0 + 0.5 * 6.0, "highway": 17.0})
    assert cons.cold == pytest.approx({"urban": 16.5, "extra": 16.5 + 0.5 * 7.0, "highway": 23.5})


def test_electric_missing_real_world_blocks(catalog, params):
    with pytest.raises(MissingDataError, match="consumo reale"):
        road_class_consumption(catalog.by_id("test_bev_b"), params)


def test_models_group_versions(catalog):
    models = catalog.models()
    assert len(models[("Prova", "Benzina A")]) == 2
    assert len(models[("Prova", "Elettrica A")]) == 2
    assert len(models) == 5


def test_missing_fields_are_listed(catalog):
    entry = catalog.by_id("test_bev_a")
    assert "mass_kg" in entry.missing and "image_file" in entry.missing
    assert "fuel_tank_l" not in entry.missing          # non si applica alle elettriche


@pytest.mark.parametrize("bad, message", [
    ({"vehicles": [{"id": "x"}]}, "manca il campo obbligatorio"),
    ({"vehicles": [{"id": "x", "brand": "b", "model": "m", "version": "v", "powertrain": "steam",
                    "segment": "B", "body_type": "berlina"}]}, "non valida"),
    ({"cars": []}, "vehicles"),
])
def test_schema_errors(bad, message):
    with pytest.raises(ValueError, match=message):
        catalog_from_mapping(bad)


def test_duplicate_ids_rejected():
    entry = {"id": "x", "brand": "b", "model": "m", "version": "v", "powertrain": "bev",
             "segment": "B", "body_type": "berlina"}
    with pytest.raises(ValueError, match="ripetuto"):
        catalog_from_mapping({"vehicles": [entry, dict(entry)]})


# --- Il catalogo vero del progetto ------------------------------------------

def test_project_catalog_is_valid(params):
    catalog = load_catalog(ROOT / "data" / "catalog.yaml")
    if not len(catalog):
        pytest.skip("data/catalog.yaml è ancora vuoto: copiare le voci di P5_catalogo_veicoli_v0.2.yaml")
    for entry in catalog.entries:
        try:
            road_class_consumption(entry, params)
        except MissingDataError:
            pass   # ammesso: l'interfaccia mostrerà «dato mancante»
    models = {e.data["model"].lower(): e for e in catalog.entries}
    if "sandero" in models:
        with pytest.raises(MissingDataError, match="consumo WLTP mancante"):
            road_class_consumption(models["sandero"], params)
    if "yaris" in models:
        assert NOTE_COMBINED_ONLY in road_class_consumption(models["yaris"], params).notes
