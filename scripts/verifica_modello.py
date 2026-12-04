"""Verifica dei numeri del sito (piano di lavoro del 2 dicembre 2026, sezioni 2 e 3, punto D13).

Per ogni caso confronta tre valori:
- atteso: il valore della specifica v4 (§14.1, §14.2) o del piano di lavoro;
- ricalcolo: aritmetica scritta qui per esteso, SENZA importare il pacchetto p5;
- sito: il valore restituito dal codice del sito, cioè dal modello dell'intervista (p5.model)
  e, dove si può, dal calcolatore dettagliato tramite la sua API /api/compute.

Uso, dalla radice del progetto:
    python scripts/verifica_modello.py            # scrive docs/verifica/ e stampa la tabella
    python scripts/verifica_modello.py --check    # confronta con il riferimento di regressione salvato

I numeri sono INVENTATI (specifica §14.1): servono solo alla verifica.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "verifica"
REFERENCE = OUT / "riferimento_regressione.json"
TOL = 0.01   # 1%

# ── Input del caso base (§14.1) ──────────────────────────────────────────────
R, T, KM = 0.01, 6, 10250
ALPHA_U, ALPHA_E = 0.5, 0.5
BETA, FUEL, P_HOME, P_PUB, ETA = 0.9, 1.80, 0.22, 0.45, 1 / 1.1
TH = dict(price=20000, residual=8000, insurance=600, tax=200, maint=0.040, fe_u=7, fe_e=5)
EV = dict(price=30000, wallbox=1000, residual=11000, insurance=650, tax=150, maint=0.025, fe_u=14, fe_e=18)


# ── Ricalcolo indipendente (niente import di p5) ─────────────────────────────

def hand_a(r, n):
    return 1 / n if r == 0 else r / (1 - (1 + r) ** -n)


def hand_case(alpha_u=ALPHA_U, incentive=0.0, r=R, beta=BETA):
    a = hand_a(r, T)
    disc = (1 + r) ** T
    p_e = EV["price"] + (EV["wallbox"] if beta > 0 else 0)
    f_t = (TH["price"] - TH["residual"] / disc) * a + TH["insurance"] + TH["tax"]
    f_e = (p_e - EV["residual"] / disc) * a - incentive * a + EV["insurance"] + EV["tax"]
    alpha_e = 1 - alpha_u
    litres = (alpha_u * TH["fe_u"] + alpha_e * TH["fe_e"]) / 100
    c_t = litres * FUEL + TH["maint"]
    kwh = (alpha_u * EV["fe_u"] + alpha_e * EV["fe_e"]) / 100
    price_eff = beta * P_HOME / ETA + (1 - beta) * P_PUB / ETA
    c_e = kwh * price_eff + EV["maint"]
    return {"a": a, "F_T": f_t, "F_E": f_e, "c_T": c_t, "c_E": c_e, "D": (f_e - f_t) / (c_t - c_e),
            "P_E": p_e, "inc_annual": incentive * a}


def hand_case_fixed_maintenance():
    """q = 0: la manutenzione a 10 250 km (410 e 256,25 €/anno) passa nei costi fissi."""
    h = hand_case()
    f_t = h["F_T"] + TH["maint"] * KM
    f_e = h["F_E"] + EV["maint"] * KM
    return (f_e - f_t) / ((h["c_T"] - TH["maint"]) - (h["c_E"] - EV["maint"]))


def hand_road_tax(r):
    schedule = [0, 0, 0, 0, 0, 0.25 * 120]
    simple = sum(schedule) / T
    pv = sum(v / (1 + r) ** (y + 1) for y, v in enumerate(schedule))
    return simple, pv * hand_a(r, T)


def hand_energy():
    return 10000 * 18 / 100 / 0.90 * 0.30


# ── Valori del sito ──────────────────────────────────────────────────────────

def site_values():
    sys.path.insert(0, str(ROOT))
    from p5 import (CommonParams, VehicleParams, annuity_factor, breakeven, energy_per_km, fixed_costs,
                    purchase_price, road_tax_average, road_tax_equivalent, capital_cost, variable_cost)
    common = CommonParams(r=R, T=T, adt_km=KM, alpha_urban=ALPHA_U, alpha_extra=ALPHA_E, alpha_highway=0.0,
                          beta=BETA, fuel_price=FUEL, price_home=P_HOME, price_public=P_PUB,
                          eta_home=ETA, eta_public=ETA, monthly_temps=[23.0] * 12)
    th = VehicleParams(kind="thermal", list_price=TH["price"], registration_cost=0, residual_value=TH["residual"],
                       insurance=TH["insurance"], road_tax_schedule=TH["tax"], maintenance_per_km=TH["maint"],
                       fe={"urban": TH["fe_u"], "extra": TH["fe_e"], "highway": TH["fe_e"]})
    ev = VehicleParams(kind="electric", list_price=EV["price"], registration_cost=0, wallbox_cost=EV["wallbox"],
                       residual_value=EV["residual"], insurance=EV["insurance"], road_tax_schedule=EV["tax"],
                       maintenance_per_km=EV["maint"], fe={"urban": EV["fe_u"], "extra": EV["fe_e"], "highway": EV["fe_e"]})

    def d(alpha_u, ev_=ev, common_=common):
        alphas = {"urban": alpha_u, "extra": 1 - alpha_u, "highway": 0.0}
        return breakeven(th, ev_, common_, alphas)

    base = d(0.5)
    from p5 import maintenance_split
    def q0(v, per_km):
        fixed, m_km = maintenance_split(per_km * KM, KM, 0.0)
        return replace(v, maintenance_fixed=fixed, maintenance_per_km=m_km)
    inc = replace(ev, incentive=3000)
    out = {
        "a": annuity_factor(R, T), "F_T": fixed_costs(th, common), "F_E": fixed_costs(ev, common),
        "c_T": variable_cost(th, common), "c_E": variable_cost(ev, common), "D": base.d_star, "status": base.status,
        "D0": d(0.0).d_star, "D1": d(1.0).d_star,
        "inc_annual": capital_cost(inc, common).incentive_annual, "D_inc": d(0.5, inc).d_star,
        "a0": annuity_factor(0, T), "P_E_beta0": purchase_price(ev, replace(common, beta=0.0)),
        "D_q0": breakeven(q0(th, TH["maint"]), q0(ev, EV["maint"]), common).d_star,
    }
    schedule = [0, 0, 0, 0, 0, 30]
    out["tax_simple"] = road_tax_average(schedule, T)
    out["tax_eq_1"] = road_tax_equivalent(schedule, 0.01, T)
    out["tax_eq_3"] = road_tax_equivalent(schedule, 0.03, T)
    ev18 = replace(ev, fe={"urban": 18, "extra": 18, "highway": 18})
    out["energy7"] = energy_per_km(ev18, replace(common, beta=1.0, price_home=0.30, eta_home=0.9)) * 10000
    # r = 0: TCO nominale = attualizzato (flussi anno per anno)
    from p5 import tco_summary
    s0 = tco_summary(th, replace(common, r=0.0))
    out["r0_nom"], out["r0_pv"] = s0["tco_nominal"], s0["tco_pv"]
    return out


def detailed_calculator(q=1.0):
    """Calcolatore dettagliato (pagina principale) tramite la sua API, con gli stessi input.

    La manutenzione si inserisce in €/anno ai km di riferimento (10 250) con la quota q che dipende dai km:
    q = 1 riproduce il caso base, q = 0 la manutenzione tutta fissa (A1).
    """
    sys.path.insert(0, str(ROOT))
    from fastapi.testclient import TestClient
    from web.app import app
    cons_t = ALPHA_U * TH["fe_u"] + ALPHA_E * TH["fe_e"]
    cons_e = ALPHA_U * EV["fe_u"] + ALPHA_E * EV["fe_e"]
    body = {
        "years": T, "annual_km": KM, "discount_rate_pct": R * 100, "public_share_pct": (1 - BETA) * 100,
        "price_home": P_HOME, "price_public": P_PUB, "fuel_price": FUEL, "charging_efficiency_pct": ETA * 100,
        "consumption_is_real": True, "maintenance_km_share_pct": q * 100, "maintenance_km_ref": KM,
        # il calcolatore dettagliato vuole la manutenzione in €/anno: qui quella per km a 10 250 km
        "ice": {"price": TH["price"], "consumption": cons_t, "resale_net": TH["residual"], "insurance": TH["insurance"],
                "maintenance": TH["maint"] * KM, "road_tax": [TH["tax"]] * T},
        "bev": {"price": EV["price"], "consumption": cons_e, "resale_net": EV["residual"], "insurance": EV["insurance"],
                "maintenance": EV["maint"] * KM, "road_tax": [EV["tax"]] * T},
        "wallbox": {"cost": EV["wallbox"], "share_pct": 100},
    }
    r = TestClient(app).post("/api/compute", json=body).json()
    return {"eac_T": r["ice"]["eac"], "eac_E": r["bev"]["eac"], "D": r["breakeven"]["km"]}


# ── Tabella ──────────────────────────────────────────────────────────────────

def rows():
    h, s = hand_case(), site_values()
    h0, h1 = hand_case(0.0), hand_case(1.0)
    hi = hand_case(incentive=3000)
    hr0 = hand_case(r=0.0)
    hb0 = hand_case(beta=0.0)
    ts, te1 = hand_road_tax(0.01)
    _, te3 = hand_road_tax(0.03)
    dc = detailed_calculator()
    dc0 = detailed_calculator(q=0.0)
    hq0 = hand_case_fixed_maintenance()
    tco_t, tco_e = h["F_T"] + h["c_T"] * KM, h["F_E"] + h["c_E"] * KM
    R_ = []

    def add(case, what, expected, hand, site, note=""):
        R_.append({"case": case, "what": what, "expected": expected, "hand": hand, "site": site, "note": note})

    add("1", "fattore di annualità a", 0.172548, h["a"], s["a"])
    add("1", "F termica (€/anno)", 2950.6, h["F_T"], s["F_T"])
    add("1", "F elettrica (€/anno)", 4361.0, h["F_E"], s["F_E"])
    add("1", "c termica (€/km)", 0.1480, h["c_T"], s["c_T"])
    add("1", "c elettrica (€/km)", 0.06777, h["c_E"], s["c_E"])
    add("1", "D* (km/anno)", 17579, h["D"], s["D"], f"stato {s['status']}: a 10 250 km vince la termica")
    add("1", "TCO annuo termica a 10 250 km, calcolatore dettagliato", 2950.6 + 0.1480 * KM, tco_t, dc["eac_T"],
        "costo annuo equivalente dalla API /api/compute")
    add("1", "TCO annuo elettrica a 10 250 km, calcolatore dettagliato", 4361.0 + 0.06777 * KM, tco_e, dc["eac_E"],
        "costo annuo equivalente dalla API /api/compute")
    add("1", "D* nel calcolatore dettagliato, q = 1", 17579, h["D"], dc["D"],
        "stessa formula del modello dell'intervista (A2)")
    add("A1", "D* con manutenzione tutta fissa, q = 0: modello", 19264, hq0, s["D_q0"])
    add("A1", "D* con manutenzione tutta fissa, q = 0: calcolatore dettagliato", 19264, hq0, dc0["D"])
    add("2", "D* con α urbano = 0", 24790, h0["D"], s["D0"])
    add("2", "D* con α urbano = 1", 13620, h1["D"], s["D1"])
    add("3", "incentivo 3000 €: quota annua", 517.6, hi["inc_annual"], s["inc_annual"])
    add("3", "incentivo 3000 €: D*", 11127, hi["D"], s["D_inc"])
    add("4", "r = 0: a", 1 / 6, hr0["a"], s["a0"])
    add("4", "r = 0: TCO nominale − attualizzato (termica)", 0.0, 0.0, s["r0_nom"] - s["r0_pv"])
    add("5", "β = 0: prezzo dell'elettrica senza wallbox (€)", 30000, hb0["P_E"], s["P_E_beta0"])
    add("6", "bollo, media semplice (€/anno)", 5.0, ts, s["tax_simple"], "solo confronto: non entra più in F")
    add("6", "bollo attualizzato, r = 1% (€/anno)", 4.88, te1, s["tax_eq_1"], "entra in F")
    add("6", "bollo attualizzato, r = 3% (€/anno)", 4.64, te3, s["tax_eq_3"], "entra in F")
    add("7", "energia: 10 000 km, 18 kWh/100 km, η 90%, 0,30 €/kWh (€)", 600, hand_energy(), s["energy7"])
    for row in R_:
        row["dev_hand"] = _dev(row["hand"], row["expected"])
        row["dev_site"] = _dev(row["site"], row["expected"])
        row["dev_hand_site"] = _dev(row["site"], row["hand"])
        row["ok"] = row["dev_site"] <= TOL and row["dev_hand_site"] <= 1e-6 + TOL * 0
    return R_


def _dev(value, ref):
    if value is None:
        return float("inf")
    if ref == 0:
        return abs(value)
    return abs(value - ref) / abs(ref)


def pytest_report():
    """Esegue pytest e riassume l'esito di ogni test (punto D13)."""
    xml = OUT / "pytest.xml"
    subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={xml}"], cwd=ROOT,
                   capture_output=True, text=True)
    tree = ET.parse(xml).getroot()
    suite = tree if tree.tag == "testsuite" else tree.find("testsuite")
    tests = []
    for tc in suite.iter("testcase"):
        outcome = "passato"
        if tc.find("failure") is not None or tc.find("error") is not None:
            outcome = "FALLITO"
        elif tc.find("skipped") is not None:
            outcome = "saltato"
        tests.append({"file": tc.get("classname", "").replace(".", "/") + ".py", "name": tc.get("name"), "outcome": outcome})
    xml.unlink()
    return tests


# ── Uscite ───────────────────────────────────────────────────────────────────

def fmt(v):
    if v is None:
        return "—"
    if abs(v) >= 100:
        return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{v:.6g}".replace(".", ",")


def pct(v):
    return "—" if v == float("inf") else f"{v * 100:.2f}%".replace(".", ",")


def write_markdown(table, tests):
    by_file = {}
    for t in tests:
        by_file.setdefault(t["file"], {"passato": 0, "FALLITO": 0, "saltato": 0})[t["outcome"]] += 1
    lines = [
        "# Verifica dei numeri del sito",
        "",
        f"Generato da `scripts/verifica_modello.py` il {date.today().isoformat()}. Tolleranza 1%. I numeri sono inventati "
        "(specifica v4, §14.1) e servono solo alla verifica.",
        "",
        "Colonne: **atteso** è il valore della specifica o del piano di lavoro; **ricalcolo** è l'aritmetica scritta per "
        "esteso nello script, senza usare il codice del sito; **sito** è il valore del codice del sito. Lo scostamento è "
        "quello del sito rispetto all'atteso. Il ricalcolo non sostituisce il calcolo a mano del gruppo: serve a vedere "
        "se il codice e le formule scritte coincidono.",
        "",
        "| Caso | Grandezza | Atteso | Ricalcolo | Sito | Scost. sito/atteso | Scost. sito/ricalcolo | Esito |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in table:
        esito = "OK" if r["ok"] else "**DIVERSO**"
        lines.append(f"| {r['case']} | {r['what']} | {fmt(r['expected'])} | {fmt(r['hand'])} | {fmt(r['site'])} | "
                     f"{pct(r['dev_site'])} | {pct(r['dev_hand_site'])} | {esito} |")
    notes = [r for r in table if r["note"]]
    if notes:
        lines += ["", "Note:", ""]
        lines += [f"- caso {r['case']}, {r['what']}: {r['note']}." for r in notes]
    total = {k: sum(v[k] for v in by_file.values()) for k in ("passato", "FALLITO", "saltato")}
    lines += ["", "## Test automatici", "",
              f"{len(tests)} test: {total['passato']} passati, {total['FALLITO']} falliti, {total['saltato']} saltati.", "",
              "| File | Passati | Falliti | Saltati |", "|---|---|---|---|"]
    lines += [f"| `{f}` | {v['passato']} | {v['FALLITO']} | {v['saltato']} |" for f, v in sorted(by_file.items())]
    failed = [t for t in tests if t["outcome"] == "FALLITO"]
    if failed:
        lines += ["", "Test falliti:", ""] + [f"- `{t['file']}::{t['name']}`" for t in failed]
    lines += ["", "Il valore atteso, osservato e lo scostamento dei test numerici sono nella tabella sopra; il "
              "riferimento di regressione è `docs/verifica/riferimento_regressione.json`, controllato da "
              "`tests/test_verifica.py`.", ""]
    (OUT / "verifica_modello.md").write_text("\n".join(lines), encoding="utf-8")


def check(table) -> list[str]:
    """A3: ogni valore del sito contro il valore atteso indipendente salvato (specifica o ricalcolo).

    Il riferimento contiene solo valori indipendenti dal codice del sito: l'atteso della specifica e il
    ricalcolo scritto per esteso. Il sito deve stare entro l'1% dall'atteso e entro 1e-6 dal ricalcolo.
    """
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))["rows"]
    if [r["what"] for r in table] != [r["what"] for r in ref]:
        return ["l'elenco dei casi è cambiato: rigenerare il riferimento"]
    bad = []
    for now, old in zip(table, ref):
        if _dev(now["site"], old["expected"]) > TOL or _dev(now["site"], old["hand"]) > 1e-6:
            bad.append(now["what"])
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="confronta con il riferimento di regressione")
    args = ap.parse_args()
    table = rows()
    if args.check:
        bad = check(table)
        print("regressione: nessuna differenza" if not bad else f"regressione: diversi {bad}")
        sys.exit(1 if bad else 0)
    OUT.mkdir(parents=True, exist_ok=True)
    tests = pytest_report()
    write_markdown(table, tests)
    # solo valori indipendenti dal codice del sito: atteso e ricalcolo (A3)
    REFERENCE.write_text(json.dumps({"rows": [{k: r[k] for k in ("case", "what", "expected", "hand")} for r in table]},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
    for r in table:
        print(f"{r['case']:>2} {r['what'][:60]:<60} atteso {fmt(r['expected']):>12} sito {fmt(r['site']):>12} "
              f"{pct(r['dev_site']):>8} {'OK' if r['ok'] else 'DIVERSO'}")
    print(f"test: {len(tests)}, falliti {sum(t['outcome'] == 'FALLITO' for t in tests)}")


if __name__ == "__main__":
    main()
