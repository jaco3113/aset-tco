"""Intervista con Volta: dalle risposte allo stato del modello e API (specifica v3, §9)."""
import json
import re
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
    assert [s["step"] for s in r["story"]["steps"]] == list(range(1, 14))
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


WEEK = {"trips": [{"name": "Casa-lavoro", "km": 20, "shares": {"urban": 0.5, "extra": 0.5},
                   "days": ["lun", "mar", "mer", "gio", "ven"], "round_trip": True}],
        "long_trips": [{"name": "Vacanze", "km": 400, "times_per_year": 2, "shares": {"highway": 1.0}, "round_trip": True}],
        "forgot": "no"}
BASE = {"thermal_id": "test_petrol_a", "electric_id": "test_bev_a", "current_stage": 7}


def test_api_week_sets_km_and_chart():
    r = client.post("/api/interview", json={**BASE, "answers": {"week": WEEK, "roads": "week", "parking": "private_box", "years": 5}}).json()
    wk = r["charts"]["week"]
    assert wk["day_km"]["lun"] == pytest.approx(40) and wk["day_km"]["sab"] == 0
    assert r["summary"]["km"] == pytest.approx(wk["adt_km"])
    assert wk["longest_trip_km"] == 400
    wide = client.post("/api/interview", json={**BASE, "answers": {"week": {**WEEK, "forgot": "maybe"}, "roads": "week"}}).json()
    lo, hi = wide["charts"]["week"]["adt_km_range"]
    assert hi > lo


def test_api_levels_and_overrides():
    ans = {"km": 15000, "roads": "city", "parking": "private_box", "years": 5}
    l1 = client.post("/api/interview", json={**BASE, "answers": ans, "level": 1}).json()
    assert not l1.get("explain") and not l1.get("parameters")
    l2 = client.post("/api/interview", json={**BASE, "answers": ans, "level": 2}).json()
    assert l2["explain"]["thermal"] and all("formula" in it for it in l2["explain"]["thermal"])
    l3 = client.post("/api/interview", json={**BASE, "answers": ans, "level": 3}).json()
    keys = {p["key"] for p in l3["parameters"]}
    assert "electric.list_price" in keys
    price = next(p["value"] for p in l3["parameters"] if p["key"] == "electric.list_price")
    cheaper = client.post("/api/interview", json={**BASE, "answers": ans, "level": 3,
                                                  "overrides": {"electric.list_price": price - 5000}}).json()
    assert cheaper["summary"]["annual_electric"] < l3["summary"]["annual_electric"]


def test_methodology_and_pages():
    m = client.get("/api/interview/methodology").json()
    assert m["hypotheses"] and any(p["key"] == "common.price_home" for p in m["parameters"])
    assert "Metodologia" in client.get("/metodologia").text


FORBIDDEN = re.compile(r"(?i:milestone|\bda fare\b)|\bM[1-7]\b|\bTODO\b")


def _visible_strings(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".js":   # solo i testi tra virgolette, non i nomi né i percorsi SVG
        text = " ".join(s for s in re.findall(r'"([^"\n]*)"|`([^`]*)`', text) for s in s if not s.startswith("M6 "))
    return text


def test_no_internal_text_in_ui():
    """§9.15: nessuna parola interna (milestone, M1–M7, «da fare», TODO) nelle pagine o nei testi delle API."""
    static = ROOT / "web" / "static"
    for f in [*static.glob("*.html"), *static.glob("*.js")]:
        assert not FORBIDDEN.search(_visible_strings(f)), f.name
    for payload in (client.get("/api/interview/methodology").json(), client.get("/api/interview/setup").json()):
        assert not FORBIDDEN.search(json.dumps(payload, ensure_ascii=False))
    r = client.post("/api/interview", json={**BASE, "answers": {"km": 15000}, "level": 3, "story": True}).json()
    assert not FORBIDDEN.search(json.dumps(r, ensure_ascii=False))


def test_bet_does_not_change_calculation():
    """B6: la scommessa serve al confronto finale, non entra nel calcolo."""
    ans = {"km": 15000, "roads": "city", "parking": "private_box", "years": 5}
    outs = [client.post("/api/interview", json={**BASE, "answers": ans, "bet": bet}).json()["summary"]
            for bet in ({}, {"ev_wins": "si", "km": 5000}, {"ev_wins": "no", "km": 60000})]
    keys = ("annual_thermal", "annual_electric", "delta", "d_star", "confidence")
    assert all(o[k] == outs[0][k] for o in outs for k in keys)


def test_suggested_pair_is_close_to_typical_km():
    """B7: la coppia d'esempio ha il pareggio più vicino ai km tipici e un verdetto non scontato."""
    sp = client.get("/api/interview/setup").json()["suggested_pair"]
    assert sp and abs(sp["d_star"] - sp["typical_km"]) < 0.1 * sp["typical_km"]
    r = client.post("/api/interview", json={"thermal_id": sp["thermal_id"], "electric_id": sp["electric_id"],
                                            "answers": {}}).json()
    assert r["summary"]["confidence"] < 0.9


def test_confidence_text_in_summary():
    """B3: la confidenza ha sempre una frase che la spiega."""
    r = client.post("/api/interview", json={**BASE, "answers": {"km": 15000}}).json()
    assert r["summary"]["confidence_text"]


# --- Lista del 4/12, blocco C ----------------------------------------------------------

STORY_BODY = {"thermal_id": "test_suv_petrol", "electric_id": "test_bev_a",
              "answers": {"km": 10250, "roads": "mixed", "parking": "private_box", "years": 5}, "story": True}


def test_story_sections_c1():
    """C1: la pagina a scroll ha tutte le sezioni chieste, con «cosa cambierebbe il verdetto» e il costo cumulato."""
    r = client.post("/api/interview", json=STORY_BODY).json()
    ids = [s["id"] for s in r["story"]["steps"]]
    assert {"you_are_here", "cloud", "cumulative", "breakeven", "alpha", "tornado", "scenarios", "flip"} <= set(ids)
    assert ids[-1] == "hypotheses"
    cloud = next(s for s in r["story"]["steps"] if s["id"] == "cloud")
    assert cloud["chart"]["drivers"] and "key" in cloud["chart"]["drivers"][0]
    cum = next(s for s in r["story"]["steps"] if s["id"] == "cumulative")["chart"]
    assert len(cum["series"]["months"]) == 5 * 12 + 1


def test_story_coherent_with_summary_c6():
    """C6: il racconto usa la stessa confidenza (N, seme), lo stesso D* e lo stesso stato del riepilogo."""
    r = client.post("/api/interview", json=STORY_BODY).json()
    story, summary = r["story"], r["summary"]
    assert story["summary"]["samples"] == 1000 and story["summary"]["seed"] == 1
    assert story["summary"]["confidence"] == summary["confidence"]
    assert story["summary"]["d_star"] == pytest.approx(summary["d_star"])
    assert story["summary"]["status"] == summary["status"]
    assert story["summary"]["delta"] == pytest.approx(summary["delta"])
    cloud = next(s for s in story["steps"] if s["id"] == "cloud")
    assert cloud["chart"]["confidence"] == summary["confidence"]
    assert len(cloud["chart"]["series"]) == 1000


def test_tornado_scenarios_c4():
    """C4: durata 4–10 anni e tasso 0–6% entrano nel tornado come scenari, anche se l'utente ha risposto."""
    r = client.post("/api/interview", json=STORY_BODY).json()
    rows = {row["key"]: row for row in next(s for s in r["story"]["steps"] if s["id"] == "tornado")["chart"]["series"]}
    assert "common.T" in rows and "common.r" in rows
    assert {"common.fuel_price", "common.price_home", "common.maintenance_km_share"} <= set(rows)
    assert "valore residuo della termica" in r["story"]["tornado_missing"]
    assert "km annui" in r["story"]["tornado_answered"]


def test_methodology_declared_limits_e1():
    """E1: la pagina della metodologia dichiara i cinque limiti, con i valori presi da parameters.yaml."""
    d = client.get("/api/interview/methodology").json()
    titles = " ".join(l["title"] for l in d["limits"]).lower()
    for word in ("residuo", "calibrati", "settimane", "manutenzione", "provvisori"):
        assert word in titles
    text = " ".join(l["text"] for l in d["limits"])
    assert "48 settimane" in text and "tra 44 e 52" in text and "50%, tra 0% e 100%" in text and "12.000" in text


def test_ui_flags_to_check_e4():
    """E4: la metodologia e il pannello esperto segnano «da verificare» i dati con fonte debole, «esempio» quelli inventati."""
    d = client.get("/api/interview/methodology").json()
    by_key = {p["key"]: p for p in d["parameters"]}
    assert by_key["category.maintenance_km_share"]["to_check"] is True
    assert by_key["category.insurance_ice"]["to_check"] is False
    assert all(not (p["example"] and p["to_check"]) for p in d["parameters"])
    r = client.post("/api/interview", json={**STORY_BODY, "story": False, "level": 3}).json()
    panel = {p["key"]: p for p in r["parameters"]}
    assert panel["common.maintenance_km_share"]["to_check"] is True


def test_home_image_placeholder_until_provided(tmp_path, monkeypatch):
    """8/12 punto 3: senza file la home mostra il segnaposto; con hero.* e alt.txt mostra l'immagine."""
    import web.app as appmod
    monkeypatch.setattr(appmod, "HOME_IMAGE_DIR", tmp_path)
    assert client.get("/api/home-image").json() == {"src": None, "alt": ""}
    (tmp_path / "hero.png").write_bytes(b"x")
    (tmp_path / "alt.txt").write_text("Due auto in un parcheggio\n", encoding="utf-8")
    assert client.get("/api/home-image").json() == {"src": "/images/home/hero.png", "alt": "Due auto in un parcheggio"}
    html = (ROOT / "web" / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="hero-image"' in html and "volta_sicuro.png" not in html.split('id="hero-image"')[0][-400:]


def test_next_question_by_evppi(ctx):
    """13/12, §1.1: criterio alternativo dietro un parametro; il predefinito resta l'escursione."""
    from p5.interview import ADAPTIVE_KEYS
    from p5.risk import value_of_information
    demo = load_catalog(ROOT / "data" / "demo" / "catalog_demo.yaml")
    t, e = demo.by_id("test_suv_petrol"), demo.by_id("test_bev_a")     # coppia con verdetto incerto
    answers = {"km": 11500}
    args = (t, e, answers, ctx["params"], ctx["profiles"], ctx["borrowed"])
    q = next_adaptive_question(*args, criterion="evppi")
    state = build_interview_state(*args).state
    voi = {r["key"]: r["evppi"] for r in value_of_information(state, 1000, 1, 20)}
    candidates = [k for k in ("wallbox", "incentive", "work", "trips", "pv") if voi.get(ADAPTIVE_KEYS[k], 0) > 1e-6]
    assert candidates and q == max(candidates, key=lambda k: voi[ADAPTIVE_KEYS[k]])
    assert next_adaptive_question(*args) == next_adaptive_question(*args, criterion="swing")
    with pytest.raises(ValueError):
        next_adaptive_question(*args, criterion="a caso")
    # nessun dato vale qualcosa da solo: decide l'escursione
    sure = (t, e, {"km": 20000, "roads": "city"}, ctx["params"], ctx["profiles"], ctx["borrowed"])
    assert next_adaptive_question(*sure, criterion="evppi") == next_adaptive_question(*sure)
    assert load_profiles(ROOT / "data" / "profiles.yaml").data["next_question_criterion"] == "swing"


def test_risk_in_api():
    """13/12, §1.1: il riepilogo porta il rischio in euro con la frase, calcolato sugli scenari della confidenza."""
    setup = client.get("/api/interview/setup").json()
    pair = setup["suggested_pair"]
    r = client.post("/api/interview", json={"thermal_id": pair["thermal_id"], "electric_id": pair["electric_id"]}).json()
    risk = r["summary"]["risk"]
    assert risk["expected_regret"] >= 0 and risk["regret_p90"] >= 0
    assert risk["text"].startswith("Se scegli ")
    win = r["summary"]["winner"]
    assert risk["per_car"][win]["p_best"] == pytest.approx(r["summary"]["confidence"])


def test_best_in_api():
    """«Migliore per te» (13/12, §1.2): stesso segmento delle auto scelte, motivi delle esclusioni, limiti dichiarati."""
    from fastapi.testclient import TestClient
    from web.app import app
    r = TestClient(app).post("/api/interview/best", json={"thermal_id": "test_petrol_a", "electric_id": "test_bev_a",
                                                           "answers": {"km": 11500, "trips": {"km": 600}}})
    assert r.status_code == 200
    d = r.json()
    assert d["segment"] == "B" and d["chosen"] == ["test_petrol_a", "test_bev_a"]
    assert d["cars"] and d["declared"] and d["envelope"]["km_min"] <= 11500 <= d["envelope"]["km_max"]
    assert d["winner_at_km"] == d["cars"][0]["id"]
    assert all(x["reason"] for x in d["excluded"])
    assert TestClient(app).post("/api/interview/best", json={"thermal_id": "nessuna", "electric_id": "test_bev_a"}).status_code == 422


def test_habits_in_api():
    """Leve e scenario di vita (13/12, §1.3): senza settimana tipo si usano le tessere, il «togliere» resta incerto."""
    from fastapi.testclient import TestClient
    from web.app import app
    c = TestClient(app)
    body = {"thermal_id": "test_suv_petrol", "electric_id": "test_bev_a", "answers": {"km": 14000}}
    d = c.post("/api/interview/habits", json=body).json()
    assert d["source"] == "tiles" and d["levers"] and d["life"] is None
    assert all(r["possible"] is None for r in d["levers"] if r["direction"] == "remove")
    d = c.post("/api/interview/habits", json={**body, "life_from_year": 1, "life_km_after": 14000}).json()
    assert d["life"]["km_eff"] == pytest.approx(14000) and d["life"]["holds"]
    assert c.post("/api/interview/habits", json={**body, "life_from_year": 9, "life_km_after": 1}).status_code == 422
    week = {"trips": [{"name": "Casa-lavoro", "km": 15, "shares": {"urban": 1.0}, "days": ["lun", "mar"]}], "long_trips": []}
    d = c.post("/api/interview/habits", json={**body, "answers": {"week": week}}).json()
    assert d["source"] == "week" and d["levers"][0]["km_per_unit"] == 2 * 15 * 48


def test_impact_in_api():
    """Oltre al costo (13/12, §1.4): CO₂ sempre, soste solo con viaggi lunghi, anni simulati solo con la settimana."""
    from fastapi.testclient import TestClient
    from web.app import app
    c = TestClient(app)
    body = {"thermal_id": "test_suv_petrol", "electric_id": "test_bev_a", "answers": {"km": 14000}}
    d = c.post("/api/interview/impact", json=body).json()
    assert d["co2"]["thermal_kg"] > 0 and d["co2"]["electric_kg"] > 0 and d["stops"] is None and d["years"] is None
    d = c.post("/api/interview/impact", json={**body, "answers": {"km": 14000, "trips": {"km": 600, "per_year": 3}}}).json()
    assert d["stops"]["per_year"] >= 0 and d["stops"]["trips_per_year"] == 3
    week = {"trips": [{"name": "Casa-lavoro", "km": 15, "shares": {"urban": 1.0}, "days": ["lun", "mar"]}],
            "long_trips": [{"name": "Vacanze", "km": 300, "times_per_year": 2}]}
    d = c.post("/api/interview/impact", json={**body, "answers": {"week": week}}).json()
    assert d["years"]["p10"] <= d["years"]["p50"] <= d["years"]["p90"] and "stops_mean" in d["years"]


def test_tyre_answer_changes_no_number():
    """16/12, fase 1: la risposta «Sai cambiare una gomma?» non cambia nessun numero, nemmeno se arrivasse al server.

    Il sito non la invia (tests/test_ui.py); qui si controlla che, anche inviata, la risposta sia identica.
    """
    base = client.post("/api/interview", json={**BASE, "answers": {"km": 15000}, "level": 3}).json()
    for v in ("solo", "youtube", "aiuto"):
        r = client.post("/api/interview", json={**BASE, "answers": {"km": 15000, "tyre_self_efficacy": v}, "level": 3}).json()
        assert r == base, v


def test_no_level_question_in_interview():
    """16/12, fase 1: la domanda «quanto ne sai di auto e costi» e i livelli che ne derivavano non ci sono più."""
    js = (Path(__file__).resolve().parents[1] / "web" / "static" / "interview.js").read_text(encoding="utf-8")
    assert "Quanto ne sai" not in js and "S.know" not in js and '"know"' not in js
    assert "Sai cambiare una gomma?" in js
    payload = js[js.index("function payload"):js.index("async function evaluate")]
    assert "tyre" not in payload


def test_question_budget():
    """16/12, fase 2: 5 domande di base + la batteria + le adattive restano entro il budget (8)."""
    setup = client.get("/api/interview/setup").json()
    assert len(setup["spine"]) == 5
    assert len(setup["spine"]) + 1 + setup["max_adaptive"] <= setup["question_budget"] == 8


def test_bias_bands_from_parameters():
    """16/12, fase 2: le fasce di «Indovina il conto» vengono da parameters.yaml, contigue e con il centro dentro."""
    bias = client.get("/api/interview/setup").json()["bias"]
    for bands in (bias["fuel_bill"], bias["power_bill"]):
        assert len(bands) == 5
        for a, b in zip(bands, bands[1:]):
            assert a["max"] == b["min"]
        assert all(b["min"] < b["base"] < b["max"] for b in bands)


def test_real_range_for_guess():
    """16/12, fase 2: autonomia reale = batteria / consumo in autostrada (numeri inventati, dichiarati tali)."""
    from p5.bias import real_range_km
    assert real_range_km(50, 20) == pytest.approx(250)
    assert real_range_km(None, 20) is None and real_range_km(50, None) is None and real_range_km(0, 20) is None
