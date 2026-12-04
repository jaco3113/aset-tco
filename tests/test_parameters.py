from pathlib import Path

import pytest

from p5 import MissingDataError, load_parameters, parameters_from_mapping

ROOT = Path(__file__).resolve().parents[1]


def test_project_parameters_load():
    params = load_parameters(ROOT / "data" / "parameters.yaml")
    assert params.value("model.extra_interp") == 0.5
    assert params.spec("model.extra_interp").has_range
    assert params.unsourced() == []


def test_null_value_is_never_filled():
    params = load_parameters(ROOT / "data" / "parameters.yaml")
    assert "common.r" in params.missing()
    with pytest.raises(MissingDataError, match="parametro da compilare: common.r"):
        params.value("common.r")


@pytest.mark.parametrize("raw, message", [
    ({"g": {"x": {"base": 1}}}, "source"),
    ({"g": {"x": {"source": "s"}}}, "base"),
    ({"g": {"x": {"base": 1, "min": 2, "max": 3, "source": "s"}}}, "base minore"),
    ({"g": {"x": {"base": "uno", "source": "s"}}}, "numero"),
    ({"g": {"x": {"base": 1, "source": "s", "colore": "blu"}}}, "sconosciuti"),
    ({"g": 3}, "gruppo"),
])
def test_invalid_parameters(raw, message):
    with pytest.raises(ValueError, match=message):
        parameters_from_mapping(raw)


def test_unknown_parameter():
    params = parameters_from_mapping({"g": {"x": {"base": 1, "source": "s"}}})
    with pytest.raises(KeyError):
        params.value("g.y")


def test_needs_check_e4():
    """E4: fonti mancanti, ipotesi o «da verificare» vanno segnate nell'interfaccia."""
    from p5.parameters import needs_check
    assert needs_check("") and needs_check("  ")
    assert needs_check("ipotesi: quota della manutenzione")
    assert needs_check("Studio AAA 2026, da verificare")
    assert needs_check("Proposta dell'agente")
    assert not needs_check("IVASS IPER Q2 2026, media nazionale")
