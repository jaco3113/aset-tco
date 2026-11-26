"""Intervista con Volta: dalle risposte allo stato del modello e API (specifica v3, §9)."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from p5 import load_catalog, load_parameters
from p5.configurator import load_profiles, merge_parameters
from p5.experience import confidence, delta
from p5.interview import build_interview_state, next_adaptive_question
from web.app import app

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


@pytest.fixture(scope="module")
def ctx():
    params, borrowed = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                        load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    cat = load_catalog(ROOT / "tests" / "fixtures" / "catalog_test.yaml")
    return {"params": params, "borrowed": set(borrowed), "profiles": load_profiles(ROOT / "data" / "profiles.yaml"),
            "t": cat.by_id("test_petrol_a"), "e": cat.by_id("test_bev_a")}


def build(ctx, answers):
    return build_interview_state(ctx["t"], ctx["e"], answers, ctx["params"], ctx["profiles"], ctx["borrowed"])


def test_answers_fix_variables(ctx):
    open_ = build(ctx, {})
    assert "common.adt_km" in open_.state.ranges and "common.adt_km" not in open_.state.answered
    fixed = build(ctx, {"km": 20000})
    assert fixed.state.values["common.adt_km"] == 20000
    assert "common.adt_km" in fixed.state.answered


def test_unknown_widens_like_unanswered(ctx):
    a = build(ctx, {"km": "non_so"}).state
    b = build(ctx, {}).state
    assert a.values["common.adt_km"] == b.values["common.adt_km"]
    assert "common.adt_km" not in a.answered


def test_street_parking_removes_wallbox(ctx):
    s = build(ctx, {"parking": "street"}).state
    assert s.values["common.beta"] == 0 and s.values["electric.wallbox_cost"] == 0


def test_trips_set_highway_share(ctx):
    s = build(ctx, {"km": 10000, "trips": {"per_year": 4, "km": 500}}).state
    assert s.values["common.alpha_highway"] == pytest.approx(0.2)


def test_answering_spine_changes_confidence(ctx):
    full = build(ctx, {"km": 20000, "roads": "city", "parking": "private_box", "years": 5}).state
    assert 0 <= confidence(full, 300, 1) <= 1
    assert delta(full) == pytest.approx(delta(full))


def test_next_adaptive_skips_answered_and_impossible(ctx):
    answers = {"km": 20000, "roads": "city", "parking": "street", "years": 5}
    q = next_adaptive_question(ctx["t"], ctx["e"], answers, ctx["params"], ctx["profiles"], ctx["borrowed"])
    assert q != "wallbox"          # in strada la wallbox non si installa
    answers[q] = 0 if q in ("incentive", "pv") else False
    q2 = next_adaptive_question(ctx["t"], ctx["e"], answers, ctx["params"], ctx["profiles"], ctx["borrowed"])
    assert q2 != q


def test_api_interview_flow():
    setup = client.get("/api/interview/setup").json()
    assert setup["stages"][-1] == "Verdetto" and setup["municipalities"]
    body = {"thermal_id": "test_petrol_a", "electric_id": "test_bev_a",
            "answers": {"km": 20000, "roads": "city", "parking": "private_box", "years": 5},
            "bet": {"ev_wins": "si", "km": 15000}, "current_stage": 7, "story": True}
    r = client.post("/api/interview", json=body).json()
    assert r["mood"] in ("incerto", "pensa", "sicuro", "sorpreso", "festa")
    assert 0 <= r["summary"]["confidence"] <= 1
    assert set(r["charts"]) >= {"auto", "km", "roads", "charging", "place", "years", "verdict"}
    assert [s["step"] for s in r["story"]["steps"]] == list(range(1, 12))
    assert r["charts"]["verdict"]["flips"]["common.adt_km"]["flip"] == pytest.approx(r["summary"]["d_star"])
    final = client.post("/api/interview", json={**body, "final": True}).json()
    assert final["mood"] == "festa"


def test_api_interview_errors():
    bad = {"thermal_id": "test_bev_a", "electric_id": "test_bev_a_long"}
    assert client.post("/api/interview", json=bad).status_code == 422
    assert client.post("/api/interview", json={"thermal_id": "nope", "electric_id": "test_bev_a"}).status_code == 422
    blocked = {"thermal_id": "test_sandero", "electric_id": "test_bev_a"}
    assert client.post("/api/interview", json=blocked).status_code == 422


def test_pages_served():
    assert "Volta" in client.get("/intervista").text
    assert "Come è stato calcolato" in client.get("/come-e-calcolato").text
    assert client.get("/images/volta/volta_festa.png").status_code == 200
