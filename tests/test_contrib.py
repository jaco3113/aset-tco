"""Contributo con consenso (13/12, §4): niente senza opt-in, cancellazione completa, nessun campo in più."""
import json

import pytest
from fastapi.testclient import TestClient

from web.app import app

BODY = {"thermal_id": "test_petrol_a", "electric_id": "test_bev_a",
        "answers": {"km": 15000, "roads": "mixed", "place": "Milano", "parking": "shared"},
        "bet": {"ev_wins": "si", "km": 15000}}
TOKEN = "t" * 32


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CONTRIB_SQLITE", str(tmp_path / "c.db"))
    return TestClient(app)


def _rows(tmp_path):
    import sqlite3
    con = sqlite3.connect(tmp_path / "c.db")
    try:
        return [json.loads(r[0]) for r in con.execute("SELECT data FROM contributions")]
    finally:
        con.close()


def test_inactive_without_storage(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("CONTRIB_SQLITE", raising=False)
    c = TestClient(app)
    assert c.get("/api/contrib/setup").json()["active"] is False
    assert c.post("/api/contrib", json={"token": TOKEN, "consent": True, "interview": BODY}).status_code == 503


def test_nothing_saved_without_consent(client, tmp_path):
    r = client.post("/api/contrib", json={"token": TOKEN, "consent": False, "interview": BODY})
    assert r.status_code == 422
    client.get("/api/contrib/setup")
    assert not (tmp_path / "c.db").exists() or _rows(tmp_path) == []


def test_save_minimal_and_delete(client, tmp_path):
    r = client.post("/api/contrib", json={"token": TOKEN, "consent": True, "interview": BODY,
                                          "arms": {"anchoring": "low", "framing": "year", "extra": "x"},
                                          "episodes": {"km": {"week_km": 300, "derived": 14400, "typical": "si"}},
                                          "extra": {"office_days": 3, "convince": 9, "nome": "Mario"},
                                          "duration_s": 120})
    assert r.status_code == 200 and r.json()["saved"]
    [rec] = _rows(tmp_path)
    text = json.dumps(rec)
    assert "Milano" not in text and rec["region"] == "Lombardia"            # comune ridotto a regione
    assert "Mario" not in text and "convince" not in rec["optional"]         # campi non previsti o fuori scala: via
    assert rec["optional"] == {"office_days": 3}
    assert rec["arms"] == {"anchoring": "low", "framing": "year"}
    assert rec["episodes"]["km"]["delta"] == 600 and rec["episodes"]["km"]["modified"] is True
    assert rec["episodes"]["km"]["provenance"] == "dichiarato"
    assert TOKEN not in text
    assert client.post("/api/contrib/delete", json={"token": TOKEN}).json()["deleted"] == 1
    assert _rows(tmp_path) == []                                              # dopo la cancellazione non resta nulla


def test_expired_rows_are_purged(client, tmp_path):
    from datetime import date, timedelta
    from web.contrib import get_store
    store = get_store()
    store.save("a" * 64, {"x": 1}, date.today() - timedelta(days=400), 365, "v")
    assert store.rows(date.today()) == []


def test_stats_hide_small_groups(client):
    for i in range(4):
        client.post("/api/contrib", json={"token": f"{i:032d}", "consent": True, "interview": BODY, "duration_s": 120})
    assert client.get("/api/contrib/stats").json()["bet_km"] is None          # 4 persone: non si mostra
    client.post("/api/contrib", json={"token": "9" * 32, "consent": True, "interview": BODY, "duration_s": 120})
    assert client.get("/api/contrib/stats").json()["bet_km"] == {"n": 5, "median": 15000}


def test_arms_endpoint(client):
    a = client.post("/api/contrib/arms", json={"session": "abc"}).json()
    assert a["anchoring"] in ("none", "low", "high") and a["framing"] in ("month", "year", "co2")
    assert a == client.post("/api/contrib/arms", json={"session": "abc"}).json()
