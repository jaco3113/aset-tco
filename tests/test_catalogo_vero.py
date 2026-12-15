"""Il sito con il catalogo vero (data/catalog.yaml): auto senza prezzo non selezionabili, le altre calcolabili."""
from fastapi.testclient import TestClient

from web import app as site

client = TestClient(site.app)


def test_catalogo_vero_api(monkeypatch):
    monkeypatch.delenv("P5_CATALOG_DEMO", raising=False)
    c = client.get("/api/catalog").json()
    if c["is_demo"]:
        return                                   # catalogo vero ancora vuoto
    no_price = [v for v in c["vehicles"] if v["price"] is None]
    assert all(v["error"] for v in no_price)     # il pulsante «Scegli» è disattivato
    ok = [v for v in c["vehicles"] if not v["error"]]
    assert {v["kind"] for v in ok} == {"ice", "bev"}
    setup = client.get("/api/interview/setup").json()
    assert setup["is_demo_catalog"] is False
    pair = setup["suggested_pair"]
    ids = {v["id"] for v in ok}
    assert pair["thermal_id"] in ids and pair["electric_id"] in ids
    r = client.post("/api/interview", json={"thermal_id": pair["thermal_id"], "electric_id": pair["electric_id"],
                                            "answers": {}})
    assert r.status_code == 200, r.text
