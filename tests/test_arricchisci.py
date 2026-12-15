"""Arricchimento delle proposte con VCA, OpenEV e NRCan. Righe e numeri inventati per il test, dichiarati tali."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from arricchisci_catalogo import (deep_merge, median_phases, nrcan_note, nrcan_rows,  # noqa: E402
                                  openev_variants, phases_decision, pick_variant, vca_rows)


def _vca(model, kw, fuel, pt, phases, comb, desc="Base"):
    keys = ("WLTP Metric Low", "WLTP Metric Medium", "WLTP Metric High", "WLTP Metric Extra High")
    row = {"Manufacturer": "PROVA ", "Model": model, "Description": desc, "Engine Power (Kw)": str(kw),
           "Fuel Type": fuel, "Powertrain": pt, "WLTP Metric Combined": str(comb)}
    row.update(dict(zip(keys, map(str, phases))))
    return row


ICE = "Internal Combustion Engine (ICE)"
HEV = "Hybrid Electric Vehicle (HEV)"
PHEV = "Plug-in Hybrid Electric Vehicle (PHEV)"
ROWS = [
    _vca("City", 50, "Petrol", ICE, (6, 5, 4, 6), 5.0),
    _vca("City", 50, "Petrol", ICE, (7, 5, 5, 6), 5.4),
    _vca("City", 50, "Petrol", ICE, (0, 0, 0, 0), 5.2),           # solo combinato: scartata
    _vca("City", 60, "Petrol", ICE, (9, 9, 9, 9), 9.0),           # altra potenza
    _vca("City Cross", 50, "Petrol", ICE, (9, 9, 9, 9), 9.0),     # altro modello
    _vca("City", 50, "Petrol Electric", HEV, (3, 3, 3, 3), 3.0),
    _vca("City", 50, "Electricity / Petrol", PHEV, (2, 2, 2, 2), 2.0),
]


def test_vca_rows_filtra_modello_potenza_e_alimentazione():
    got = vca_rows(ROWS, "prova", r"^City$", [50], r"^Petrol \| Internal Combustion", "")
    assert [r["combined"] for r in got] == [5.0, 5.4]
    hev = vca_rows(ROWS, "PROVA", r"^City$", None, r"\(HEV\)$", "")
    assert [r["combined"] for r in hev] == [3.0]                  # la plug-in non entra


def test_median_phases_e_decisione():
    match = median_phases(vca_rows(ROWS, "PROVA", r"^City$", [50], r"^Petrol \| Internal", ""))
    assert match == ({"low": 6.5, "medium": 5.0, "high": 4.5, "extra_high": 6.0}, 5.2)
    phases, why = phases_decision(match, 5.0, 0.6)
    assert phases["low"] == 6.5 and "5.2" in why
    assert phases_decision(match, 4.0, 0.6)[0] is None             # 1.2 l/100 km di scarto: altra versione
    assert phases_decision(None, 5.0, 0.6) == (None, "nessuna versione con le fasi WLTP nel file VCA")
    assert median_phases([]) is None


def test_deep_merge():
    assert deep_merge({"a": {"x": 1, "y": 2}, "l": [1]}, {"a": {"y": 3}, "l": [2]}) == {"a": {"x": 1, "y": 3}, "l": [2]}


FILES = {
    "m/e/base.json": {"battery": {"chemistry": "li-ion"}},
    "m/e/2024/e.json": {"powertrain": {"system_power_kw": 80}, "battery": {"pack_capacity_kwh_net": 40},
                        "range": {"rated": [{"cycle": "wltp", "range_km": 300}]}},
    "m/e/2024/e_long.json": {"powertrain": {"system_power_kw": 100}, "battery": {"pack_capacity_kwh_net": 60},
                             "range": {"rated": [{"cycle": "epa", "range_km": 380}, {"cycle": "wltp", "range_km": 420}]}},
}


def test_openev_variants_e_scelta():
    vs = openev_variants(FILES, "m/e")
    assert [(v["power_kw"], v["net_kwh"], v["range_km"], v["chemistry"]) for v in vs] == \
        [(80, 40, 300, "li-ion"), (100, 60, 420, "li-ion")]
    best, _ = pick_variant(vs, 100, 410, 0.10)
    assert best["net_kwh"] == 60
    best, _ = pick_variant(vs, None, 310, 0.10)
    assert best["net_kwh"] == 40
    none, why = pick_variant(vs, 80, 360, 0.10)                    # 60 km su 360: oltre il 10 %
    assert none is None and "non usata" in why


def test_nrcan():
    rows = [{"Model year": "2025", "Make": "PROVA", "Model": "City", "City (L/100 km)": "6.0", "Highway (L/100 km)": "5.0"},
            {"Model year": "2026", "Make": "PROVA", "Model": "City", "City (L/100 km)": "5.8", "Highway (L/100 km)": "4.9"},
            {"Model year": "2026", "Make": "PROVA", "Model": "City AWD", "City (L/100 km)": "9", "Highway (L/100 km)": "9"}]
    got = nrcan_rows(rows, "prova", r"^City$", (2025, 2026))
    assert len(got) == 2
    note = nrcan_note(got)
    assert "2026" in note and "città 5.8" in note and "non usato nel calcolo" in note
    assert nrcan_note([]) is None


# ---- stima dei consumi reali delle elettriche (numeri inventati per il test, dichiarati tali)
from stima_consumi_ev import estimate, match_pairs, spread  # noqa: E402


def test_match_pairs_e_rapporti():
    vca = [{"Manufacturer": "PROVA AUTO", "Model": "Volt MY25", "Engine Power (Kw)": "100", "wh/km": "150"},
           {"Manufacturer": "PROVA AUTO", "Model": "Volt MY25", "Engine Power (Kw)": "200", "wh/km": "999"}]
    ca = [{"Model year": "2025", "Make": "Prova", "Model": "Volt Long Range", "Motor (kW)": "102",
           "City (kWh/100 km)": "16.0", "Highway (kWh/100 km)": "20.0", "Combined (kWh/100 km)": "18.0"},
          {"Model year": "2024", "Make": "Prova", "Model": "Volt Long Range", "Motor (kW)": "102",
           "City (kWh/100 km)": "1", "Highway (kWh/100 km)": "1", "Combined (kWh/100 km)": "1"},
          {"Model year": "2020", "Make": "Prova", "Model": "Volt Old", "Motor (kW)": "100",
           "City (kWh/100 km)": "1", "Highway (kWh/100 km)": "1", "Combined (kWh/100 km)": "1"}]
    (p,) = match_pairs(vca, ca, 2024, 5)
    assert p["year"] == 2025 and p["wltp_wh_km"] == 150          # solo la riga VCA da 100 kW, solo l'anno più recente
    assert abs(p["k"] - 1.2) < 1e-9 and abs(p["r_city"] - 16 / 18) < 1e-9 and abs(p["r_hwy"] - 20 / 18) < 1e-9


def test_spread_e_estimate():
    s = spread([float(x) for x in range(1, 12)])                 # 1..11
    assert s["base"] == 6 and s["min"] == 2 and s["max"] == 10
    try:
        spread([1.0, 2.0])
        assert False
    except ValueError:
        pass
    one = {"min": 1.0, "base": 1.0, "max": 1.0}
    e = estimate(150, {"min": 1.1, "base": 1.2, "max": 1.3}, {"min": 0.9, "base": 1.0, "max": 1.1}, {"min": 0.8, "base": 0.9, "max": 1.0})
    assert abs(e["base"] - 150 * 1.2 * 1.0 * 0.9) < 1e-9
    assert e["min"] < e["base"] < e["max"]
    assert estimate(100, one, one, one) == {"min": 100, "base": 100, "max": 100}


# ---- prezzi di listino (numeri inventati per il test, dichiarati tali)
from prezzi_listino import apply, price_block  # noqa: E402

ROW = (20000, "2026-01-01", "x.pdf", "https://esempio.invalid/listino.pdf", "Prova 1.0 (50 kW)", "versione diversa", 40)


def test_price_block():
    p = price_block(ROW)
    assert p["list_eur"] == 20000 and p["date"] == "2026-01-01"
    assert "esempio.invalid" in p["source"] and "Prova 1.0" in p["caveat"] and "versione diversa" in p["caveat"]
    assert "IPT esclusa" in p["caveat"]


def test_apply_prezzo_batteria_e_mancante():
    e = {"id": "a", "kinds": {"price": None}, "sources": [], "battery_usable_kwh": None,
         "notes": "x || batteria non trovata nelle fonti aperte (y)"}
    apply(e, {"a": ROW}, {})
    assert e["price"]["list_eur"] == 20000 and e["kinds"]["price"] == "dichiarato"
    assert e["battery_usable_kwh"] == 40 and "batteria non trovata" not in e["notes"]
    apply(e, {"a": ROW}, {})                                      # idempotente
    assert e["notes"].count("batteria netta 40") == 1 and len(e["sources"]) == 1
    m = {"id": "b", "kinds": {"price": "dichiarato"}, "sources": []}
    apply(m, {}, {"b": "nessun listino"})
    assert m["price"]["list_eur"] is None and m["kinds"]["price"] is None and "nessun listino" in m["price"]["caveat"]


# ---- pubblicazione nel catalogo del sito (dati inventati per il test, dichiarati tali)
from pubblica_catalogo import publish  # noqa: E402


def test_publish_versione_e_firma():
    e = {"id": "a", "version": "XYZ123", "power_kw": 50, "notes": "versione RDW XYZ123: indicare il nome commerciale italiano",
         "verified_by": None}
    out = publish(e, {"a": ROW}, "firma di prova")
    assert out["version"] == "Prova 1.0 (50 kW)" and out["verified_by"] == "firma di prova"
    assert "codice di versione RDW XYZ123" in out["notes"]
    assert e["version"] == "XYZ123" and e["verified_by"] is None          # l'originale non cambia
    senza = publish({"id": "b", "version": "Q1", "power_kw": 46.0, "notes": "", "verified_by": None}, {}, "f")
    assert senza["version"] == "46 kW"
