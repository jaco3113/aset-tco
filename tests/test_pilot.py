"""Prova pilota (file del 16/12, fase 5): campi salvati solo con il consenso, cancellazione, gruppi sotto 5.

I numeri dei test sono inventati, dichiarati tali.
"""
import csv
import json

import pytest
from fastapi.testclient import TestClient

from p5.pilot import aggregate, clean_demo, flat_row, pilot_fields
from web.app import app

WEEK = {"template": "pendolare", "trips": [{"name": "Lavoro", "km": 20, "times_per_week": 5, "round_trip": True,
                                            "shares": {"urban": 0.5, "extra": 0.5}}], "long_trips": []}
BODY = {"thermal_id": "test_petrol_a", "electric_id": "test_bev_a",
        "answers": {"km": 15000, "roads": "mixed", "place": "Milano", "parking": "shared"},
        "bet": {"ev_wins": "si", "km": 15000}}
BIAS = {"range_guess": 6, "range_guess_km": 300, "bill_thermal": 1, "bill_electric": 0, "reserve": 0.2,
        "longest_km": 400, "longest_times": 2, "tyre_self_efficacy": "youtube"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CONTRIB_SQLITE", str(tmp_path / "c.db"))
    return TestClient(app)


def _rows(tmp_path):
    import sqlite3
    if not (tmp_path / "c.db").exists():
        return []
    con = sqlite3.connect(tmp_path / "c.db")
    try:
        return [json.loads(r[0]) for r in con.execute("SELECT data FROM contributions")]
    finally:
        con.close()


def _send(client, token, consent=True, bias=BIAS, demo=None, answers=None):
    body = {**BODY, "answers": {**BODY["answers"], **(answers or {})}}
    return client.post("/api/contrib", json={"token": token, "consent": consent, "interview": body, "duration_s": 120,
                                             "bias": bias, "demo": demo or {"age_band": "25-34", "zone": "citta"}})


def test_no_save_without_consent(client, tmp_path):
    r = _send(client, "a" * 32, consent=False)
    assert r.status_code == 422
    assert _rows(tmp_path) == []


def test_pilot_fields_saved_with_consent_and_nothing_else(client, tmp_path):
    assert _send(client, "b" * 32, demo={"age_band": "25-34", "zone": "citta", "nome": "Mario"},
                 answers={"week": WEEK}).status_code == 200
    [rec] = _rows(tmp_path)
    p = rec["pilot"]
    assert rec["demo"] == {"age_band": "25-34", "zone": "citta"}            # campi non previsti: via
    assert p["tyre_self_efficacy"] == "youtube" and p["reserve"] == 0.2
    assert p["longest_km"] == 400 and p["longest_times"] == 2
    assert p["pre"] == {"range_guess": 6, "bill_thermal": 1, "bill_electric": 0}
    assert p["post"] == {"range_guess": None, "bill_thermal": None, "bill_electric": None}
    assert p["gap_pre"]["range"] is not None and p["gap_pre"]["saving"] is not None
    assert p["verdict_winner"] in ("thermal", "electric")
    assert "Mario" not in json.dumps(rec) and "Milano" not in json.dumps(rec)


def test_second_estimate_replaces_same_record(client, tmp_path):
    _send(client, "c" * 32, answers={"week": WEEK})
    bias2 = {**BIAS, "pre": {"range_guess": 6, "bill_thermal": 1, "bill_electric": 0},
             "post": {"range_guess": 9, "bill_thermal": 2, "bill_electric": 0}}
    assert _send(client, "c" * 32, bias=bias2, answers={"week": WEEK}).status_code == 200
    [rec] = _rows(tmp_path)                                                  # stesso codice: una sola riga
    assert rec["pilot"]["post"]["range_guess"] == 9
    assert rec["pilot"]["gap_post"]["range"] == pytest.approx(rec["pilot"]["gap_pre"]["range"] + 0.3)


def test_nothing_left_after_delete(client, tmp_path):
    _send(client, "d" * 32)
    assert client.post("/api/contrib/delete", json={"token": "d" * 32}).json()["deleted"] == 1
    assert _rows(tmp_path) == []


def test_groups_under_five_never_in_public_aggregate(client, tmp_path):
    from scripts.export_pilota import export
    for i in range(5):
        _send(client, f"{i:032d}", demo={"age_band": "25-34", "zone": "citta"})
    for i in range(2):
        _send(client, f"{i + 10:032d}", demo={"age_band": "65+", "zone": "paese"})
    pub, priv = tmp_path / "aggregato.csv", tmp_path / "raw"
    out = export(_rows(tmp_path), 5, public=pub, private=priv)
    rows = list(csv.DictReader(pub.open(encoding="utf-8")))
    groups = {(r["variabile"], r["gruppo"]) for r in rows}
    assert ("age_band", "25-34") in groups and ("age_band", "65+") not in groups and ("zone", "paese") not in groups
    assert all(int(r["persone"]) >= 5 for r in rows)
    assert "age_band" not in rows[0]                                         # nessuna riga singola nel pubblico
    full = {(r["variabile"], r["gruppo"]) for r in csv.DictReader((priv / "gruppi_completi.csv").open(encoding="utf-8"))}
    assert ("age_band", "65+") in full                                       # l'export interno ha tutti i gruppi
    assert len(list(csv.DictReader((priv / "righe.csv").open(encoding="utf-8")))) == 7 == out["persone"]


def test_private_export_is_gitignored():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert "data/raw/" in (root / ".gitignore").read_text().splitlines()


# ── Funzioni pure, a mano ───────────────────────────────────────────────────

def test_pilot_fields_by_hand():
    # numeri inventati: stima 6 su 10, coperti 8 su 10 → divario −0,2
    rep = {"range": {"gap": -0.2, "coverage": 0.8}, "costs": {"gap": -150.0}, "profile": "freno_autonomia"}
    p = pilot_fields({"range_guess": 6, "bill_thermal": 9, "bill_electric": 0, "reserve": 0.25, "longest_km": "x"},
                     "boh", n_fuel=5, n_power=5, report_pre=rep, report_post=None, winner="electric")
    assert p["pre"] == {"range_guess": 6, "bill_thermal": None, "bill_electric": 0}   # fascia 9 non esiste
    assert p["reserve"] is None and p["longest_km"] is None and p["tyre_self_efficacy"] is None
    assert p["gap_pre"] == {"range": -0.2, "saving": -150.0} and p["coverage"] == 0.8
    assert p["gap_post"] == {"range": None, "saving": None} and p["profile"] == "freno_autonomia"


def test_clean_demo_only_allowed_values():
    assert clean_demo({"age_band": "30", "zone": "citta"}, {"age_band": ["25-34"], "zone": ["citta"]}) == \
        {"age_band": None, "zone": "citta"}


def test_aggregate_by_hand():
    rows = [flat_row({"pilot": {"profile": "x", "gap_pre": {"range": g}}}) for g in (-0.4, -0.2, 0.0)]
    [all_, x] = aggregate(rows, 3, group_by=("tutti", "profile"))
    assert all_["persone"] == 3 and all_["mediana_gap_range_pre"] == -0.2
    assert x["gruppo"] == "x"
    assert aggregate(rows, 4) == []
