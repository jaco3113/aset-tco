"""Stima dei consumi reali città/autostrada delle elettriche proposte (richiesta del 15/12/2026).

Nessuna fonte aperta dà il consumo reale per strada delle nostre elettriche: lo stimiamo, dichiarandolo
(`kinds.consumption: stimato`, intervallo nelle note e in docs/stima_consumi_ev.md).

Metodo, tutto da dati aperti:
  1. abbiniamo le elettriche presenti sia nel file UK VCA (WLTP combinato, Wh/km alla presa) sia nel file
     NRCan (ciclo canadese a 5 prove: città, autostrada, combinato, kWh/100 km alla presa);
  2. per ogni coppia calcoliamo
         k      = combinato NRCan / combinato WLTP     (quanto il ciclo a 5 prove supera il WLTP)
         r_città = città NRCan / combinato NRCan
         r_aut   = autostrada NRCan / combinato NRCan
     e ne prendiamo mediana (base), 10° e 90° percentile (min e max);
  3. per ogni elettrica, dal combinato WLTP RDW (alla presa) e dal rendimento di ricarica η_home
     (data/parameters.yaml, rete → batteria):
         città_batteria      = WLTP × k × r_città × η_home
         autostrada_batteria = WLTP × k × r_aut   × η_home
     Il min usa k e r al 10° percentile ed η_home min; il max il 90° percentile ed η_home max.

Limiti dichiarati: il ciclo a 5 prove include una prova a −7 °C e una con aria condizionata, quindi il valore
«mite» è un po' pessimista; il consumo col freddo resta null. Non tocca data/catalog.yaml né data/parameters.yaml.

Uso (dopo scripts/arricchisci_catalogo.py):
    python scripts/stima_consumi_ev.py
"""
from __future__ import annotations

import re
import statistics
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from arricchisci_catalogo import (NRCAN_FILES, PROPOSTE, VCA_FILE, _num, add_unique,  # noqa: E402
                                  read_csv)
from p5.parameters import load_parameters  # noqa: E402

OUT_DOC = ROOT / "docs" / "stima_consumi_ev.md"
DATE = "2026-12-15"
ANNO_MIN = 2024          # modelli NRCan recenti
TOLL_KW = 5              # kW: stessa potenza tra VCA e NRCan
SRC_STIMA = (f"consumo reale città/autostrada: STIMA del gruppo dal WLTP RDW con i rapporti tra ciclo canadese NRCan "
             f"e WLTP UK VCA e con η_home di data/parameters.yaml; metodo in docs/stima_consumi_ev.md ({DATE})")
TAG = "consumo reale stimato"


# ---------------------------------------------------------------- funzioni pure

def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def match_pairs(vca_bev: list[dict], nrcan_bev: list[dict], year_min: int, tol_kw: float) -> list[dict]:
    """Coppie VCA–NRCan della stessa auto: marca (prime 5 lettere), modello VCA come prefisso del modello NRCan
    (prime 6 lettere, senza «MY..»), potenza entro tol_kw. Una coppia per marca e modello NRCan (l'anno più recente)."""
    latest: dict[tuple, dict] = {}
    for c in nrcan_bev:
        try:
            year = int(c["Model year"])
        except (KeyError, ValueError):
            continue
        if year < year_min:
            continue
        key = (norm(c["Make"]), norm(c["Model"]))
        if key not in latest or year > int(latest[key]["Model year"]):
            latest[key] = c
    pairs = []
    for (make, model), c in sorted(latest.items()):
        kw = _num(c.get("Motor (kW)"))
        comb, city, hwy = (_num(c.get(f"{k} (kWh/100 km)")) for k in ("Combined", "City", "Highway"))
        if None in (kw, comb, city, hwy):
            continue
        hits = [v for v in vca_bev
                if norm(v["Manufacturer"]).startswith(make[:5])
                and model.startswith(norm(v["Model"].split(" MY")[0])[:6])
                and _num(v.get("wh/km")) is not None
                and abs((_num(v.get("Engine Power (Kw)")) or -1e9) - kw) <= tol_kw]
        if not hits:
            continue
        wltp = statistics.median(_num(v["wh/km"]) for v in hits)
        pairs.append({"make": c["Make"], "model": c["Model"], "year": int(c["Model year"]), "vca_model": hits[0]["Model"],
                      "n_vca": len(hits), "wltp_wh_km": wltp,
                      "k": comb * 10 / wltp, "r_city": city / comb, "r_hwy": hwy / comb})
    return pairs


def spread(values: list[float]) -> dict:
    """min (10° percentile), base (mediana), max (90° percentile)."""
    if len(values) < 10:
        raise ValueError("servono almeno 10 coppie per i percentili")
    q = statistics.quantiles(values, n=10, method="inclusive")
    return {"min": q[0], "base": statistics.median(values), "max": q[8]}


def estimate(wltp_plug_wh_km: float, k: dict, r: dict, eta: dict) -> dict:
    """Consumo alla batteria (Wh/km) con intervallo: base, min (tutto basso), max (tutto alto)."""
    return {lvl: wltp_plug_wh_km * k[lvl] * r[lvl] * eta[lvl] for lvl in ("min", "base", "max")}


# ---------------------------------------------------------------- lettura e scrittura

def _f(x, d=3):
    return f"{x:.{d}f}".replace(".", ",")


def main() -> int:
    vca = [r for r in read_csv(VCA_FILE) if r.get("Powertrain", "").startswith("Battery Electric")]
    nrcan = read_csv(NRCAN_FILES[0])
    pairs = match_pairs(vca, nrcan, ANNO_MIN, TOLL_KW)
    k = spread([p["k"] for p in pairs])
    rc = spread([p["r_city"] for p in pairs])
    rh = spread([p["r_hwy"] for p in pairs])
    eta_spec = load_parameters(ROOT / "data" / "parameters.yaml").specs["common.eta_home"]
    eta = {"min": eta_spec.min, "base": eta_spec.base, "max": eta_spec.max}

    text = PROPOSTE.read_text(encoding="utf-8")
    head = [line for line in text.splitlines() if line.startswith("#") and "stima_consumi_ev" not in line]
    data = yaml.safe_load(text)
    rows = []
    for e in data["vehicles"]:
        if e["powertrain"] != "bev":
            continue
        w = e["wltp"]["combined_wh_km"]
        city, hwy = estimate(w, k, rc, eta), estimate(w, k, rh, eta)
        rw = e["real_world_wh_km"]
        rw["city_mild"], rw["highway_mild"] = round(city["base"]), round(hwy["base"])
        rw["combined_mild"] = None
        e["kinds"]["consumption"] = "stimato"
        e["sources"] = add_unique(list(e.get("sources") or []), SRC_STIMA)
        notes = [n for n in (e.get("notes") or "").split(" || ") if not n.startswith(TAG)]
        notes.append(f"{TAG} (alla batteria, clima mite): città {round(city['base'])} "
                     f"({round(city['min'])}–{round(city['max'])}), autostrada {round(hwy['base'])} "
                     f"({round(hwy['min'])}–{round(hwy['max'])}) Wh/km; col freddo non stimato")
        e["notes"] = " || ".join(notes)
        rows.append((e["id"], w, city, hwy))
    head.append("# Consumi reali delle elettriche: STIMATI da scripts/stima_consumi_ev.py (metodo in docs/stima_consumi_ev.md)")
    body = yaml.safe_dump({"vehicles": data["vehicles"]}, allow_unicode=True, sort_keys=False, width=120)
    PROPOSTE.write_text("\n".join(head) + "\n" + body, encoding="utf-8")

    doc = ["# Stima dei consumi reali delle elettriche", "",
           f"Generato da `scripts/stima_consumi_ev.py` il {DATE}. **Sono dati stimati** (`kind: stimato`), non misurati:",
           "nessuna fonte aperta dà il consumo reale città/autostrada delle elettriche proposte.", "",
           "## Formule", "",
           "$$c_{città} = W \\cdot k \\cdot r_{città} \\cdot \\eta_{home} \\qquad c_{aut} = W \\cdot k \\cdot r_{aut} \\cdot \\eta_{home}$$", "",
           "- $W$: consumo WLTP combinato RDW, Wh/km **alla presa** (dichiarato);",
           "- $k$ = combinato NRCan / combinato WLTP UK VCA, sulla stessa auto: quanto il ciclo canadese a 5 prove supera il WLTP;",
           "- $r_{città}$, $r_{aut}$ = città (autostrada) NRCan / combinato NRCan;",
           "- $\\eta_{home}$: rendimento di ricarica rete → batteria (`common.eta_home` in `data/parameters.yaml`, TCS/Green NCAP).",
           "  Moltiplicare per $\\eta$ porta il consumo dalla presa alla batteria, come vuole il modello: così le perdite di ricarica",
           "  non si contano due volte (il modello poi divide per $\\eta$ nel prezzo dell'energia).", "",
           "Il valore base usa le mediane; il minimo usa i 10° percentili e $\\eta$ minimo, il massimo i 90° percentili e $\\eta$ massimo.", "",
           "## Fattori ricavati dai dati", "",
           f"{len(pairs)} elettriche presenti in entrambe le fonti (NRCan dal {ANNO_MIN}, potenza uguale entro {TOLL_KW} kW).", "",
           "| Fattore | min (10°) | base (mediana) | max (90°) |", "|---|---|---|---|",
           f"| $k$ | {_f(k['min'])} | {_f(k['base'])} | {_f(k['max'])} |",
           f"| $r_{{città}}$ | {_f(rc['min'])} | {_f(rc['base'])} | {_f(rc['max'])} |",
           f"| $r_{{aut}}$ | {_f(rh['min'])} | {_f(rh['base'])} | {_f(rh['max'])} |",
           f"| $\\eta_{{home}}$ | {_f(eta['min'], 2)} | {_f(eta['base'], 2)} | {_f(eta['max'], 2)} |", "",
           "## Risultato (Wh/km alla batteria, clima mite)", "",
           "| Auto | WLTP alla presa | Città base (min–max) | Autostrada base (min–max) |", "|---|---|---|---|"]
    for i, w, c, h in rows:
        doc.append(f"| `{i}` | {w:g} | {c['base']:.0f} ({c['min']:.0f}–{c['max']:.0f}) | {h['base']:.0f} ({h['min']:.0f}–{h['max']:.0f}) |")
    doc += ["", "## Limiti", "",
            "- Il ciclo canadese a 5 prove include una prova a −7 °C e una con aria condizionata: il valore «mite» è un po' pessimista.",
            "- Il consumo col freddo (`city_cold`, `highway_cold`) non è stimato e resta null: il sito non mostra il caso freddo per queste auto.",
            "- I fattori sono medi sul parco abbinato (soprattutto SUV e berline medio-grandi), non specifici della singola auto.",
            "- Gli abbinamenti VCA–NRCan sono automatici (marca, inizio del nome del modello, potenza): l'elenco è sotto, da controllare.", "",
            "## Coppie usate", "",
            "| NRCan (anno, marca, modello) | Modello VCA (righe) | WLTP Wh/km | k | r_città | r_aut |", "|---|---|---|---|---|---|"]
    for p in pairs:
        doc.append(f"| {p['year']} {p['make']} {p['model']} | {p['vca_model']} ({p['n_vca']}) | {p['wltp_wh_km']:g} | "
                   f"{_f(p['k'])} | {_f(p['r_city'])} | {_f(p['r_hwy'])} |")
    OUT_DOC.write_text("\n".join(doc) + "\n", encoding="utf-8")
    print(f"{len(pairs)} coppie; k {k}; r_città {rc}; r_aut {rh}")
    for i, w, c, h in rows:
        print(i, w, round(c["base"]), round(h["base"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
