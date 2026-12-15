"""Completa data/catalog_proposte.yaml con altre fonti aperte (richiesta del 15/12: «utilizza tutte le fonti possibili»).

Fonti lette (file grezzi in data/raw/, fuori dalla repository; licenze in docs/fonti.md):
  - UK VCA Car Fuel Data, file «Euro_6_latest.csv» (data/raw/vca/): fasi WLTP Low/Medium/High/Extra High
    delle termiche, dichiarate dal costruttore per l'omologazione UK;
  - OpenEV Data, cartella src/ (data/raw/openev/src.tar.gz): capacità netta della batteria delle elettriche;
  - NRCan Fuel consumption ratings (data/raw/nrcan/): consumi città/autostrada canadesi. Ciclo diverso dal
    WLTP: solo riferimento nelle note, mai nei campi di consumo.

Regole:
  - ogni abbinamento auto → righe della fonte è scritto a mano in MAPPA ed è una proposta dell'agente, da verificare;
  - il combinato resta quello RDW; le fasi VCA si scrivono solo se il combinato UK dista al più SCARTO_MAX
    dal combinato RDW, altrimenti restano null con la ragione nelle note;
  - nessun valore inventato: se la fonte non ha il dato il campo resta null.
Non tocca data/catalog.yaml né data/parameters.yaml. Lo script è idempotente: rilanciato, riscrive gli stessi valori.

Uso:
    python scripts/arricchisci_catalogo.py
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import statistics
import sys
import tarfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROPOSTE = ROOT / "data" / "catalog_proposte.yaml"
RAW = ROOT / "data" / "raw"
VCA_FILE = RAW / "vca" / "Euro_6_latest.csv"
OPENEV_FILE = RAW / "openev" / "src.tar.gz"
NRCAN_FILES = [RAW / "nrcan" / "bev.csv", RAW / "nrcan" / "fc2026.csv", RAW / "nrcan" / "fc2025.csv"]
DATE = "2026-12-15"
OPENEV_COMMIT = "8edb266da3b2c4424dd031e248468ba5d445da5d"

SRC_VCA = f"fasi WLTP: UK Vehicle Certification Agency, Car Fuel Data (Crown copyright, Open Government Licence) ({DATE})"
SRC_OPENEV = (f"batteria: OpenEV Data, open-ev-data-dataset commit {OPENEV_COMMIT[:7]} "
              f"(CDLA-Permissive-2.0; dati presi dai costruttori) ({DATE})")
SRC_NRCAN = f"riferimento: Natural Resources Canada, Fuel consumption ratings (Open Government Licence – Canada) ({DATE})"

SCARTO_MAX = 0.6        # l/100 km: oltre, la versione UK non è la stessa auto della versione RDW
SCARTO_AUTONOMIA = 0.10  # quota: oltre, la variante OpenEV ha un'altra batteria rispetto alla versione RDW
PHASES = ("low", "medium", "high", "extra_high")
VCA_PHASE_COLS = ("WLTP Metric Low", "WLTP Metric Medium", "WLTP Metric High", "WLTP Metric Extra High")

# Abbinamenti scritti a mano (proposta dell'agente, da verificare dal gruppo).
# vca: produttore, modello (regex), potenze kW ammesse (None = tutte), «carburante | powertrain» VCA (regex), descrizione (regex).
# openev: cartella del modello, potenza kW del sistema. nrcan: marca, modello (regex), anni.
ICE, HEV, MHEV = r"^Petrol \| Internal Combustion", r"\(HEV\)$", r"\(MHEV\)$"
MAPPA = {
    "kia_picanto_ice_petrol": {"vca": ("Kia", r"^Picanto", [46], ICE, r"1\.0")},
    "hyundai_i10_ice_petrol": {"vca": ("Hyundai", r"^i10", [46], ICE, r"")},
    "fiat_panda_ice_hybrid_mild": {"vca": ("Fiat", r"^Grande Panda", [74], MHEV, r""),
                                   "nota": "la versione RDW da 74 kW è la Grande Panda Hybrid"},
    "toyota_aygo_x_ice_hybrid_full": {"vca": ("Toyota", r"^Aygo X", None, HEV, r""),
                                      "nota": "VCA indica 59 kW, RDW 68 kW (potenze misurate in modo diverso)"},
    "dacia_sandero_ice_petrol": {"vca": ("Dacia", r"^Sandero$", [67], ICE, r"TCe 90(?! Auto)")},
    "volkswagen_polo_ice_petrol": {"vca": ("Volkswagen", r"^Polo$", [70], ICE, r"95 ?PS")},
    "toyota_yaris_ice_hybrid_full": {"vca": ("Toyota", r"^Yaris (Hybrid|MY)", [68], HEV, r"")},
    "renault_clio_ice_hybrid_full": {"vca": ("Renault", r"^Clio", [69], HEV, r"")},
    "volkswagen_golf_ice_petrol": {"vca": ("Volkswagen", r"^Golf", [85], ICE, r"")},
    "peugeot_308_ice_petrol": {"vca": ("Peugeot", r"^308", [96], ICE, r"")},
    "toyota_corolla_ice_hybrid_full": {"vca": ("Toyota", r"^Corolla", None, HEV, r"1\.8"),
                                       "nrcan": ("Toyota", r"^Corolla Hybrid$", (2026,)),
                                       "nota": "VCA indica la potenza di sistema (103 kW), RDW quella del motore termico (72 kW)"},
    "kia_niro_ice_hybrid_full": {"vca": ("Kia", r"^Niro HEV", None, HEV, r""),
                                 "nrcan": ("Kia", r"^Niro$", (2026,)),
                                 "nota": "VCA indica 95–101 kW di sistema, RDW 68 kW"},
    "skoda_superb_ice_petrol": {"vca": ("Skoda", r"^Superb", [110], ICE, r"")},
    "volkswagen_passat_ice_diesel": {"vca": ("Volkswagen", r"^Passat", [110], r"^Diesel \| Internal", r"")},
    "toyota_camry_ice_hybrid_full": {"vca": ("Toyota", r"^Camry", None, HEV, r""),
                                     "nrcan": ("Toyota", r"^Camry$", (2026,))},
    "toyota_rav4_ice_hybrid_full": {"vca": ("Toyota", r"^RAV4", None, HEV, r""),
                                    "nrcan": ("Toyota", r"^RAV4 AWD LE$", (2026,))},
    "fiat_500_bev": {"openev": ("fiat/500e", 87), "nrcan": ("Fiat", r"^500e", (2025, 2026))},
    "dacia_spring_bev": {"openev": ("dacia/spring", 48)},
    "renault_5_e_tech_electric_bev": {"openev": ("renault/5_e_tech", 110)},
    "peugeot_208_bev": {"openev": ("peugeot/e_208", 115)},
    "volkswagen_id_3_bev": {"openev": ("volkswagen/id_3", 125)},
    "mg_mg4_bev": {"openev": ("mg/mg4", 125)},
    "tesla_model_3_bev": {"openev": ("tesla/model_3", 208), "nrcan": ("Tesla", r"^Model 3 Premium-I$", (2026,))},
    "volkswagen_id_7_bev": {"openev": ("volkswagen/id_7", 210)},
}


# ---------------------------------------------------------------- funzioni pure

def _num(x) -> float | None:
    try:
        v = float(str(x).strip())
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def vca_rows(rows, manufacturer, model_re, kws, powertrain_re, desc_re):
    """Righe VCA dell'auto, con tutte e quattro le fasi WLTP e il combinato maggiori di zero."""
    out = []
    for r in rows:
        if r.get("Manufacturer", "").strip().lower() != manufacturer.lower():
            continue
        if not re.search(model_re, r.get("Model", "").strip()):
            continue
        if kws is not None and _num(r.get("Engine Power (Kw)")) not in kws:
            continue
        if not re.search(powertrain_re, f"{r.get('Fuel Type', '').strip()} | {r.get('Powertrain', '').strip()}"):
            continue
        if desc_re and not re.search(desc_re, r.get("Description", "")):
            continue
        phases = [_num(r.get(c)) for c in VCA_PHASE_COLS]
        comb = _num(r.get("WLTP Metric Combined"))
        if None in phases or comb is None:
            continue
        out.append({"phases": phases, "combined": comb})
    return out


def median_phases(rows) -> tuple[dict, float] | None:
    """Mediana per fase e mediana del combinato; None se non ci sono righe."""
    if not rows:
        return None
    ph = {p: round(statistics.median(r["phases"][i] for r in rows), 2) for i, p in enumerate(PHASES)}
    return ph, round(statistics.median(r["combined"] for r in rows), 2)


def phases_decision(match, rdw_combined, max_gap):
    """(fasi o None, motivo). Le fasi si usano solo se il combinato UK è vicino a quello RDW."""
    if match is None:
        return None, "nessuna versione con le fasi WLTP nel file VCA"
    phases, uk_comb = match
    if rdw_combined is None:
        return None, "manca il combinato RDW per il confronto"
    gap = abs(uk_comb - rdw_combined)
    if gap > max_gap + 1e-9:
        return None, f"combinato UK {uk_comb:g} contro RDW {rdw_combined:g} l/100 km: versione diversa, fasi non usate"
    return phases, f"combinato UK {uk_comb:g} contro RDW {rdw_combined:g} l/100 km"


def deep_merge(base: dict, over: dict) -> dict:
    """Unione ricorsiva: i valori di `over` vincono; le liste si sostituiscono."""
    out = dict(base)
    for k, v in over.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def openev_variants(files: dict[str, dict], folder: str) -> list[dict]:
    """Varianti di un modello OpenEV: base.json + <anno>/<modello>.json + file della variante."""
    base = files.get(f"{folder}/base.json", {})
    model = folder.rsplit("/", 1)[1]
    out = []
    for path in sorted(files):
        m = re.fullmatch(re.escape(folder) + r"/(\d{4})/([^/]+)\.json", path)
        if not m:
            continue
        year_base = files.get(f"{folder}/{m.group(1)}/{model}.json", {})
        merged = deep_merge(deep_merge(base, year_base), files[path])
        wltp = [r.get("range_km") for r in merged.get("range", {}).get("rated", []) if r.get("cycle") == "wltp"]
        out.append({"file": path, "year": int(m.group(1)),
                    "power_kw": merged.get("powertrain", {}).get("system_power_kw"),
                    "net_kwh": merged.get("battery", {}).get("pack_capacity_kwh_net"),
                    "chemistry": merged.get("battery", {}).get("chemistry"),
                    "range_km": wltp[0] if wltp else None})
    return out


def pick_variant(variants, power_kw, range_km, max_rel_gap):
    """(variante o None, motivo). Variante con batteria netta nota, potenza uguale (se c'è) e autonomia WLTP
    più vicina a quella RDW, a parità l'anno più recente; scartata se l'autonomia dista più di max_rel_gap."""
    ok = [v for v in variants if v["net_kwh"] and v["range_km"]]
    if power_kw is not None:
        ok = [v for v in ok if v["power_kw"] == power_kw] or ok
    if not ok:
        return None, "nessuna variante OpenEV con batteria e autonomia"
    if range_km is None:
        return None, "manca l'autonomia RDW per il confronto"
    best = min(ok, key=lambda v: (abs(v["range_km"] - range_km), -v["year"]))
    if abs(best["range_km"] - range_km) > max_rel_gap * range_km + 1e-9:
        return None, (f"la variante più vicina ({best['file']}, {best['range_km']} km WLTP) è lontana dai "
                      f"{range_km} km RDW: batteria diversa, non usata")
    return best, ""


def nrcan_rows(rows, make, model_re, years):
    return [r for r in rows if r.get("Make", "").strip().lower() == make.lower()
            and re.search(model_re, r.get("Model", "").strip())
            and int(r.get("Model year", 0) or 0) in years]


def nrcan_note(rows) -> str | None:
    if not rows:
        return None
    r = max(rows, key=lambda x: int(x["Model year"]))
    if "City (kWh/100 km)" in r:
        c, h, u = r["City (kWh/100 km)"], r["Highway (kWh/100 km)"], "kWh/100 km alla presa"
    else:
        c, h, u = r["City (L/100 km)"], r["Highway (L/100 km)"], "l/100 km"
    return (f"riferimento NRCan {r['Model year']} {r['Make']} {r['Model']}: città {c}, autostrada {h} {u} "
            "(ciclo canadese a 5 prove, non WLTP: non usato nel calcolo)")


def add_unique(items: list, value: str) -> list:
    return items if value in items else items + [value]


# ---------------------------------------------------------------- lettura e scrittura

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path) -> list[dict]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return list(csv.DictReader(io.StringIO(text)))


def read_openev(path: Path) -> dict[str, dict]:
    out = {}
    with tarfile.open(path) as tar:
        for m in tar.getmembers():
            if m.isfile() and m.name.startswith("src/") and m.name.endswith(".json"):
                out[m.name[4:]] = json.load(tar.extractfile(m))
    return out


def enrich(entry: dict, rule: dict, vca: list, openev: dict, nrcan: list) -> list[str]:
    """Modifica `entry` e restituisce le righe del resoconto."""
    log, notes = [], []
    sources = list(entry.get("sources") or [])
    if "vca" in rule:
        match = median_phases(vca_rows(vca, *rule["vca"]))
        wltp = entry["wltp_l_100km"]
        phases, why = phases_decision(match, wltp.get("combined"), SCARTO_MAX)
        if phases:
            wltp.update(phases)
            sources = add_unique(sources, SRC_VCA)
            notes.append(f"fasi WLTP dal file UK VCA, mediana delle versioni abbinate; {why}")
            log.append(f"fasi VCA {phases} ({why})")
        else:
            notes.append(f"fasi WLTP non trovate nelle fonti aperte ({why})")
            log.append(f"fasi null: {why}")
    if "openev" in rule:
        folder, kw = rule["openev"]
        v, why = pick_variant(openev_variants(openev, folder), kw, entry.get("wltp", {}).get("range_km"),
                              SCARTO_AUTONOMIA)
        if v:
            entry["battery_usable_kwh"] = v["net_kwh"]
            if v["chemistry"]:
                entry["battery_chemistry"] = v["chemistry"]
            sources = add_unique(sources, SRC_OPENEV)
            notes.append(f"batteria netta da OpenEV ({v['file']}, WLTP {v['range_km']} km contro RDW "
                         f"{entry['wltp']['range_km']} km)")
            log.append(f"batteria {v['net_kwh']} kWh da {v['file']}")
        else:
            notes.append(f"batteria non trovata nelle fonti aperte ({why})")
            log.append(f"batteria null: {why}")
    if "nrcan" in rule:
        n = nrcan_note(nrcan_rows(nrcan, *rule["nrcan"]))
        if n:
            sources = add_unique(sources, SRC_NRCAN)
            notes.append(n)
            log.append(n)
    if rule.get("nota"):
        notes.append(rule["nota"])
    base_notes = (entry.get("notes") or "").split(" || ")[0]
    entry["notes"] = " || ".join([base_notes] + notes) if notes else base_notes
    entry["sources"] = sources
    return log


def main() -> int:
    for p in [VCA_FILE, OPENEV_FILE, *NRCAN_FILES]:
        if not p.exists():
            print(f"manca {p.relative_to(ROOT)}: vedi docs/fonti.md per lo scaricamento")
            return 1
    text = PROPOSTE.read_text(encoding="utf-8")
    head = [line for line in text.splitlines() if line.startswith("#")]
    head = [line for line in head if not line.startswith("# Altre fonti") and not line.startswith("#   [altre]")]
    data = yaml.safe_load(text)
    vca, openev = read_csv(VCA_FILE), read_openev(OPENEV_FILE)
    nrcan = [r for p in NRCAN_FILES for r in read_csv(p)]
    for e in data["vehicles"]:
        rule = MAPPA.get(e["id"])
        if not rule:
            print(f"{e['id']}: nessun abbinamento")
            continue
        for line in enrich(e, rule, vca, openev, nrcan):
            print(f"{e['id']}: {line}")
    head += ["# Altre fonti aperte, aggiunte da scripts/arricchisci_catalogo.py (abbinamenti da verificare):"]
    head += [f"#   [altre] {p.relative_to(ROOT)}  {sha256(p)}" for p in [VCA_FILE, OPENEV_FILE, *NRCAN_FILES]]
    body = yaml.safe_dump({"vehicles": data["vehicles"]}, allow_unicode=True, sort_keys=False, width=120)
    PROPOSTE.write_text("\n".join(head) + "\n" + body, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
