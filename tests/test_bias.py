"""Fase 3 del file del 16/12: divari autonomia e costi, profili. Funzioni pure di p5/bias.py.

Tutti i numeri di questi test sono valori di prova, inventati e dichiarati tali.
"""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from p5 import load_parameters
from p5.bias import (annual_trips, band_value, bill_bands, classify_profile, coverage_share, gap_range, gap_saving,
                     usable_share)
from p5.weekly import LongTrip, Trip
from web.app import app

ROOT = Path(__file__).resolve().parents[1]
PARAMS = load_parameters(ROOT / "data" / "parameters.yaml")
TH_R = PARAMS.value("bias.gap_range_threshold")
TH_S = PARAMS.value("bias.gap_saving_threshold")


def test_hand_example_from_the_file():
    """Prova a mano del file del 16/12 (valori di prova): 10 viaggi, 8 entro l'autonomia utile e 2 oltre."""
    trips = [(50, 1)] * 8 + [(400, 1)] * 2
    cov = coverage_share(trips, usable_km=200)
    assert cov == pytest.approx(0.8)
    assert gap_range(5, cov) == pytest.approx(-0.3)                       # sottostima di 3 viaggi su 10
    assert gap_saving(800, 500, 900, 300) == pytest.approx(-300)          # percepito 300 €, modello 600 €


def test_annual_trips_and_coverage():
    """Viaggi annui (valori di prova): A/R di 30 km 5 volte a settimana, un viaggio lungo di 300 km 2 volte l'anno."""
    week = [Trip(km=15, shares={"urban": 1.0}, times_per_week=5, round_trip=True)]
    longs = [LongTrip(km=300, times_per_year=2)]
    trips = annual_trips(week, longs, weeks_per_year=48, longest_km=600, longest_times=1)
    assert trips == [(30, 240), (300, 4), (600.0, 2.0)]
    assert coverage_share(trips, 250) == pytest.approx(240 / 246)
    assert coverage_share(trips, 1000) == 1.0
    assert coverage_share([], 250) is None and coverage_share(trips, None) is None


def test_usable_share():
    assert usable_share(0.2, 0.8) == pytest.approx(0.8)
    assert usable_share(0.4, 0.8) == pytest.approx(0.6)
    assert usable_share("non_so", 0.8) == 0.8 and usable_share(None, 0.8) == 0.8


def test_bands_and_missing_answers():
    bands = bill_bands(PARAMS, "fuel_bill")
    assert band_value(bands, 1) == bands[1]["base"]
    assert band_value(bands, "non_so") is None and band_value(bands, 99) is None
    assert gap_range("non_so", 0.8) is None and gap_range(5, None) is None
    assert gap_saving(None, 500, 900, 300) is None


@pytest.mark.parametrize("g_range,g_saving,profile", [
    (-0.3, -300, "freno_doppio"),
    (-0.3, 0, "freno_autonomia"),
    (0.0, -300, "freno_costi"),
    (0.1, 50, "stime_realistiche"),
    (0.5, 0, None),            # sovrastima oltre soglia: la tabella non la prevede, il profilo non si mostra
    (None, -300, None),        # manca una risposta: il profilo non si calcola
])
def test_classify_profile(g_range, g_saving, profile):
    assert classify_profile(g_range, g_saving, TH_R, TH_S)["profile"] == profile


def test_thresholds_from_parameters():
    """Soglie e quota usabile vengono da parameters.yaml, con il tipo di dato dichiarato."""
    assert PARAMS.spec("bias.gap_range_threshold").kind == "ipotesi"
    assert PARAMS.spec("bias.gap_saving_threshold").kind == "ipotesi"
    assert PARAMS.spec("bias.usable_share").kind == "da fonte" and PARAMS.value("bias.usable_share") == 0.8


def test_verdict_never_depends_on_bias_answers():
    """Regressione: a parità di input il verdetto è identico qualunque siano le risposte sui divari."""
    client = TestClient(app)
    setup = client.get("/api/interview/setup").json()
    pair = setup["suggested_pair"]
    base = {"thermal_id": pair["thermal_id"], "electric_id": pair["electric_id"], "level": 3,
            "answers": {"km": 15000, "roads": "mixed", "parking": "private_box", "years": 5}}
    ref = client.post("/api/interview", json=base).json()
    assert "summary" in ref and "robust" in ref, ref
    variants = [
        {"range_guess": 0, "bill_thermal": 0, "bill_electric": 4, "reserve": 0.4, "longest_km": 900, "longest_times": 6},
        {"range_guess": 10, "bill_thermal": 4, "bill_electric": 0, "reserve": 0.1, "longest_km": 50, "longest_times": 1},
        {"range_guess": "non_so", "tyre_self_efficacy": "aiuto"},
    ]
    for bias in variants:
        with_bias = client.post("/api/interview", json={**base, "bias": bias, "answers": {**base["answers"], **bias}}).json()
        assert with_bias == ref


def test_model_code_never_imports_bias():
    """Il calcolo del verdetto non importa p5.bias: le risposte sui divari non possono entrarci."""
    for name in ("model.py", "interview.py", "configurator.py", "experience.py", "analysis.py"):
        text = (ROOT / "p5" / name).read_text(encoding="utf-8")
        assert not re.search(r"\bbias\b", text), name
