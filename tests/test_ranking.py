"""«Migliore per te» (richiesta del 13/12, §1.2). Numeri INVENTATI: A e B dal caso 14.1, C inventata."""
import random
from pathlib import Path

import pytest

from p5 import load_catalog, load_parameters
from p5.configurator import load_profiles, merge_parameters
from p5.experience import confidence
from p5.interview import build_interview_state
from p5.ranking import Line, best_by_group, flip_to_next, lower_envelope, rank_catalog, triangular_from_u, winner_at

ROOT = Path(__file__).resolve().parents[1]
A, B, C = Line("A", 2950, 0.148), Line("B", 4361, 0.0678), Line("C", 3400, 0.105)


def test_hand_case_envelope():
    env = lower_envelope([A, B, C], 0, 60000)
    assert [s["id"] for s in env["segments"]] == ["A", "C", "B"]
    assert env["crossings"][0]["km"] == pytest.approx(450 / 0.043, rel=1e-9)       # ≈ 10.465 km
    assert env["crossings"][1]["km"] == pytest.approx(961 / 0.0372, rel=1e-9)      # ≈ 25.833 km
    assert env["crossings"][0]["km"] == pytest.approx(10465, abs=1)
    assert env["crossings"][1]["km"] == pytest.approx(25833, abs=1)
    assert env["dominated"] == []
    assert winner_at(env, 5000) == "A" and winner_at(env, 17579) == "C" and winner_at(env, 40000) == "B"


def test_pairwise_breakeven_hides_the_hybrid():
    """A 17.579 km (pareggio A–B) C costa meno di entrambe: il confronto a coppie non lo vedrebbe."""
    km = 17579
    assert C.cost(km) == pytest.approx(5246, rel=0.01)
    assert A.cost(km) == pytest.approx(5552, rel=0.01) and B.cost(km) == pytest.approx(5552, rel=0.01)
    assert winner_at(lower_envelope([A, B, C], 0, 60000), km) == "C"


def test_dominated_and_order_independent():
    D = Line("D", 3000, 0.15)                       # F e c più alti di A: dominata
    env = lower_envelope([A, B, C, D], 0, 60000)
    assert env["dominated"] == ["D"]
    for _ in range(5):
        lines = [A, B, C, D]
        random.shuffle(lines)
        assert lower_envelope(lines, 0, 60000) == env


def test_triangular_matches_python():
    rng_a, rng_b = random.Random(3), random.Random(3)
    for low, mode, high in ((1.6, 1.8, 2.1), (0, 0, 3000), (0, 0.6, 0.85), (5, 5, 5)):
        assert triangular_from_u(rng_a.random(), low, high, mode) == pytest.approx(rng_b.triangular(low, high, mode))


def test_flip_to_next():
    out = flip_to_next(C, A, 17579, 0.0, 5)         # r = 0: a = 1/5
    gap = A.cost(17579) - C.cost(17579)
    assert out["gap_eur_year"] == pytest.approx(gap)
    assert out["km_cross"] == pytest.approx(450 / 0.043)
    assert out["discount"] == pytest.approx(gap * 5)


def test_best_by_group():
    rows = [{"id": "x", "group": "electric", "annual": 5000}, {"id": "y", "group": "electric", "annual": 4900},
            {"id": "z", "group": "thermal", "annual": 5100}]
    assert best_by_group(rows) == {"electric": "y", "thermal": "z"}


@pytest.fixture(scope="module")
def ctx():
    params, borrowed = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                        load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    return {"params": params, "borrowed": set(borrowed), "profiles": load_profiles(ROOT / "data" / "profiles.yaml"),
            "catalog": load_catalog(ROOT / "data" / "demo" / "catalog_demo.yaml")}


def rank(ctx, answers, segment="B", **kw):
    return rank_catalog(ctx["catalog"].entries, answers, ctx["params"], ctx["profiles"], ctx["borrowed"],
                        segment=segment, n=400, seed=1, q=0.9, km_min=1000, km_max=60000, **kw)


def test_rank_catalog_on_demo(ctx):
    out = rank(ctx, {"km": 11500})
    ids = [r["id"] for r in out["cars"]]
    assert all(ctx["catalog"].by_id(i).get("segment") == "B" for i in ids)
    assert [r["annual"] for r in out["cars"]] == sorted(r["annual"] for r in out["cars"])
    # Sandero senza WLTP ed Elettrica B senza consumi completi: fuori, con il motivo
    excluded = {x["id"] for x in out["excluded"]}
    assert {"test_sandero", "test_bev_b"} <= excluded and all(x["reason"] for x in out["excluded"])
    assert sum(r["p_best"] for r in out["cars"]) == pytest.approx(1, abs=0.05)     # pareggi esatti rari
    assert out["winner_at_km"] == out["cars"][0]["id"]
    assert set(out["best_by_group"]) <= {"electric", "hybrid", "thermal"}
    assert out["declared"] and out["scenarios"] == 400
    with pytest.raises(ValueError):
        rank(ctx, {"km": 11500}, segment="")


def test_rank_single_car_segment(ctx):
    cat = ctx["catalog"]
    one = [cat.by_id("test_suv_petrol"), cat.by_id("test_bev_a")]
    out = rank_catalog(one, {"km": 11500}, ctx["params"], ctx["profiles"], ctx["borrowed"], segment="C",
                       n=400, seed=1, q=0.9, km_min=1000, km_max=60000)
    assert [r["id"] for r in out["cars"]] == ["test_suv_petrol"]          # l'elettrica A è del segmento B
    assert out["cars"][0]["p_best"] == 1.0 and out["flip_to_next"] is None


def test_rank_same_scenarios_as_confidence(ctx):
    cat = ctx["catalog"]
    t, e = cat.by_id("test_petrol_a"), cat.by_id("test_bev_a")             # entrambe segmento B
    answers = {"km": 11500}
    state = build_interview_state(t, e, answers, ctx["params"], ctx["profiles"], ctx["borrowed"]).state
    out = rank_catalog([t, e], answers, ctx["params"], ctx["profiles"], ctx["borrowed"], segment="B", n=400, seed=1,
                       q=0.9, km_min=1000, km_max=60000)
    winner = out["cars"][0]
    assert winner["p_best"] == pytest.approx(confidence(state, 400, 1))


def test_feasibility_note(ctx):
    out = rank(ctx, {"km": 11500}, longest_trip_km=400)
    bev = [r for r in out["cars"] if r["group"] == "electric"]
    assert bev and all(r["feasibility"] is not None for r in bev)
    assert all(r["feasibility"] is None for r in out["cars"] if r["group"] != "electric")
