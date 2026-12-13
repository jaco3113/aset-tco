"""Pannello «Motore» (13/12, §5): i numeri del pannello sono quelli delle funzioni del modello."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from p5 import load_catalog, load_parameters
from p5.configurator import load_profiles, merge_parameters
from p5.engine import convergence, engine_summary, scenario_trace
from p5.experience import confidence, delta
from p5.interview import build_interview_state

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def state():
    params, borrowed = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                        load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    cat = load_catalog(ROOT / "data" / "demo" / "catalog_demo.yaml")
    return build_interview_state(cat.by_id("test_suv_petrol"), cat.by_id("test_bev_a"), {"km": 11500}, params,
                                 load_profiles(ROOT / "data" / "profiles.yaml"), set(borrowed)).state


def test_convergence_hand_case():
    # numeri inventati: vince la termica (Δ > 0) nel caso base
    assert convergence([10, -5, None, 20], "thermal") == [1.0, 0.5, 1 / 3, 0.5]


def test_curve_ends_at_confidence(state):
    s = engine_summary(state, 1000, 1)
    assert s["confidence"] == pytest.approx(confidence(state, 1000, 1))
    assert s["delta"] == pytest.approx(delta(state)) and len(s["trace"]) == len(s["curve"]) == 1000
    assert scenario_trace(state, 50, 1) == s["trace"][:50]                 # stessa estrazione, stesso seme


def test_engine_api_matches_functions(state):
    from web.app import app
    c = TestClient(app)
    d = c.post("/api/interview/engine", json={"thermal_id": "test_suv_petrol", "electric_id": "test_bev_a",
                                               "answers": {"km": 11500}}).json()
    assert d["engine"]["confidence"] == pytest.approx(confidence(state, 1000, 1))
    assert d["engine"]["curve"][-1] == pytest.approx(d["engine"]["confidence"])
    assert d["ranking"]["cars"] and d["risk"]["text"]
    assert d["replay"] is False                                           # tutto calcolato ora, niente replay
    assert c.get("/motore").status_code == 200


def test_engine_api_other_seed(state):
    # «Nuovo seme»: un'estrazione diversa ma vera; il seme dell'intervista resta dichiarato
    from web.app import app
    c = TestClient(app)
    body = {"thermal_id": "test_suv_petrol", "electric_id": "test_bev_a", "answers": {"km": 11500}, "seed": 7}
    d = c.post("/api/interview/engine", json=body).json()
    assert d["engine"]["seed"] == 7 and d["interview_seed"] == 1
    assert d["engine"]["confidence"] == pytest.approx(confidence(state, 1000, 7))
    assert c.post("/api/interview/engine", json={**body, "seed": 0}).status_code == 422
