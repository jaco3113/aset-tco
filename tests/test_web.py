"""API del sito «Termico vs Elettrico»."""
import json

import pytest
from fastapi.testclient import TestClient

import web.app as site

client = TestClient(site.app)


def body(**changes):
    car = {"price": 18000, "consumption": 5.2, "resale_net": 9000, "maintenance": 450, "insurance": 480}
    ev = {"price": 27000, "consumption": 15, "resale_net": 13500, "maintenance": 250, "insurance": 560}
    out = {"years": 5, "annual_km": 15000, "discount_rate_pct": 3, "public_share_pct": 30, "price_home": 0.25,
           "price_public": 0.55, "fuel_price": 1.8, "charging_efficiency_pct": 90, "route": "misto",
           "season": "media", "ice": car, "bev": ev}
    out.update(changes)
    return out


def test_index_and_presets():
    assert "Termico vs Elettrico" in client.get("/").text
    p = client.get("/api/presets").json()
    assert len(p["car_types"]) == 5 and len(p["routes"]) == 4
    assert {i["key"] for i in p["items"]} >= {"energy", "resale", "financing"}


def test_compute_mockup_values():
    r = client.post("/api/compute", json=body()).json()
    assert r["bev"]["tco_pv"] == pytest.approx(23502.08, abs=0.01)
    assert r["breakeven"]["status"] == "ev_cheaper_above"
    assert len(r["curve"]) == 25
    assert "rows" not in r["ice"]


def test_compute_with_loan_and_tax():
    b = body(financing_enabled=True)
    b["ice"]["loan"] = {"capital": 10000, "rate_pct": 6, "years": 5, "fees": 200}
    b["bev"]["road_tax"] = [0, 0, 0, 0, 40]
    r = client.post("/api/compute", json=b).json()
    assert r["ice"]["items_nominal"]["financing"] > 200
    assert r["bev"]["items_nominal"]["road_tax"] == 40


def test_loan_ignored_when_financing_off():
    b = body()
    b["ice"]["loan"] = {"capital": 10000, "rate_pct": 6, "years": 5, "fees": 200}
    r = client.post("/api/compute", json=b).json()
    assert r["ice"]["items_nominal"]["financing"] == 0


@pytest.mark.parametrize("change", [{"route": "luna"}, {"years": 0}, {"public_share_pct": 150}])
def test_invalid_input(change):
    assert client.post("/api/compute", json=body(**change)).status_code == 422


def test_report_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(site, "REQUESTS_DIR", tmp_path)
    ok = client.post("/api/report", json={"name": "Ada", "email": "ada@esempio.it", "message": "ciao"})
    assert ok.json() == {"status": "saved"}
    lines = (tmp_path / "richieste.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["email"] == "ada@esempio.it"
    assert client.post("/api/report", json={"name": "Ada", "email": "non-email"}).status_code == 422


def test_territory():
    t = client.get("/api/territory").json()
    assert "Lombardia" in t["regions"]
    assert t["rules"]["Lombardia"]["rule"].startswith("Esenzione permanente")


def test_catalog_endpoint():
    c = client.get("/api/catalog").json()
    by_id = {v["id"]: v for v in c["vehicles"]}
    if c["is_demo"]:
        assert by_id["test_sandero"]["error"].startswith("consumo WLTP mancante")
        assert "consumo non distinto per tipo di strada" in by_id["test_yaris"]["notes"]
        assert by_id["test_bev_a"]["consumption"]["urbano"] == pytest.approx(11.0)
        assert by_id["test_bev_a"]["consumption"]["misto"] == pytest.approx(12.5)


def test_catalog_car_uses_route_consumption_and_season_only():
    c = client.get("/api/catalog").json()
    if not c["is_demo"]:
        pytest.skip("test sul catalogo di prova")
    b = body(route="urbano")
    b["bev"]["catalog_id"] = "test_bev_a"
    b["bev"]["consumption"] = 999          # ignorato: vale il catalogo
    r = client.post("/api/compute", json=b).json()
    # 11 kWh/100 km in città, correttivo di stagione 1, rendimento 90%
    assert r["consumption"]["bev_kwh_100km_grid"] == pytest.approx(11.0 / 0.9)
    wrong = body()
    wrong["ice"]["catalog_id"] = "test_bev_a"
    assert client.post("/api/compute", json=wrong).status_code == 422
