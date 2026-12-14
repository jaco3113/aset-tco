"""Proposte di catalogo da RDW Open Data (prompt del gruppo del 14/12, fase 2).

Uso:
    python scripts/import_catalogo.py              # scarica ciò che manca in data/raw/rdw/ e scrive le proposte
    python scripts/import_catalogo.py --offline    # usa solo i file già in data/raw/rdw/ (riproducibile)

Legge data/catalog_selezione.yaml, prende per ogni voce la versione RDW più immatricolata con l'alimentazione
voluta e scrive data/catalog_proposte.yaml. Non tocca data/catalog.yaml né data/parameters.yaml. I file grezzi
restano in data/raw/ (fuori dalla repository) e il loro sha256 è scritto nell'intestazione delle proposte, insieme
ai dataset e alla data di scaricamento: con gli stessi file grezzi il risultato è identico (nessuna estrazione
casuale, quindi nessun seme). Ogni voce ha verified_by: null: il catalogo definitivo lo approva il gruppo.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from p5.catalog_import import COLUMNS, read_csv_text, to_yaml  # noqa: E402
from p5.rdw import SOURCE, group_versions, model_name, pick_version, to_catalog_rows, _slug  # noqa: E402

SELECTION = ROOT / "data" / "catalog_selezione.yaml"
RAW = ROOT / "data" / "raw" / "rdw"
OUT = ROOT / "data" / "catalog_proposte.yaml"
SINCE, LIMIT = "2024-01-01", 1500
BEV_NOTE = "consumo WLTP alla presa (include le perdite di ricarica); il modello usa kWh alla batteria"


def raw_path(item) -> Path:
    return RAW / f"{_slug(item['brand'], item['search'])}.json"


def load_raw(item, offline: bool) -> tuple[dict, str]:
    path = raw_path(item)
    if not path.exists():
        if offline:
            raise FileNotFoundError(f"manca {path.relative_to(ROOT)}: rilanciare senza --offline")
        from rdw_versioni import fetch
        vehicles, fuels = fetch(item["brand"], item["search"], SINCE, LIMIT)
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"downloaded": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                    "since": SINCE, "limit": LIMIT, "vehicles": vehicles, "fuels": fuels}), encoding="utf-8")
    data = path.read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def proposal(item, raw: dict) -> tuple[dict | None, str]:
    versions = group_versions(raw["vehicles"], raw["fuels"])
    v = pick_version(versions, item["names"], item["powertrain"])
    if v is None:
        seen = sorted({f"{model_name(x['brand'], x['model'])} ({x['powertrain']})" for x in versions})
        return None, f"nessuna versione {item['powertrain']} tra: {', '.join(seen[:12]) or 'nessuna'}"
    row = to_catalog_rows([v], raw["downloaded"][:10])[0]
    row.update(id=_slug(item["brand"], item["names"][0], item["powertrain"]), powertrain=item["powertrain"],
               segment=item["segment"], body_type=item["body_type"])
    notes = [row["notes"]]
    if item["powertrain"] == "bev":
        notes.append(BEV_NOTE)
    if item["powertrain"] in ("ice_hybrid_mild", "ice_hybrid_full"):
        notes = [n.replace("ibrida: verificare se mild o full", "") for n in notes]
        notes.append(f"ibrida {item['powertrain'].split('_')[-1]}: classificazione dell'agente, da verificare")
    row["notes"] = "; ".join(n.strip("; ") for n in notes if n.strip("; "))
    return row, f"{v['plates']} auto, versione {v['variant']} {v['version']}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    items = yaml.safe_load(SELECTION.read_text(encoding="utf-8"))["vehicles"]
    rows, checks, report = [], [], []
    for item in items:
        raw, sha = load_raw(item, a.offline)
        checks.append((raw_path(item).name, sha, raw["downloaded"]))
        row, msg = proposal(item, raw)
        report.append(f"{'ok ' if row else 'NO '} {item['segment']} {item['brand']} {item['search']} ({item['powertrain']}): {msg}")
        if row:
            rows.append(row)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS)
    w.writeheader()
    w.writerows(rows)
    entries = read_csv_text(buf.getvalue())          # stesse regole di validazione del sito
    for e in entries:
        e["verified_by"] = None
    head = ["# PROPOSTE di catalogo, generate da scripts/import_catalogo.py: NON è il catalogo del sito.",
            "# Il gruppo le controlla e le approva a mano (verified_by) prima di copiarle in data/catalog.yaml.",
            f"# Fonte: {SOURCE}; dataset m9d7-ebf2 e 8ys7-d773; auto immatricolate dal {SINCE}, max {LIMIT} per modello.",
            "# File grezzi (data/raw/rdw/, fuori dalla repository) e sha256:"]
    head += [f"#   {name}  {sha}  scaricato {when}" for name, sha, when in checks]
    body = to_yaml(entries).split("\n", 2)[2]          # tolgo l'intestazione del catalogo vero
    OUT.write_text("\n".join(head) + "\n" + body, encoding="utf-8")
    print("\n".join(report))
    print(f"{len(entries)} proposte su {len(items)} → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
