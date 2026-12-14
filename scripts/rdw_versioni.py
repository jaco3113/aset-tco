"""Scarica da RDW Open Data le versioni di un modello e scrive un CSV nel formato del catalogo.

Uso:
    python scripts/rdw_versioni.py "FIAT" "PANDA"                     # versioni immatricolate dal 2024
    python scripts/rdw_versioni.py "FIAT" "PANDA" --dal 2025-01-01 --out panda.csv

Il CSV ha una riga per versione omologata, dalla più diffusa: il gruppo cancella le righe che non vuole, aggiunge
prezzo, segmento e carrozzeria, poi lo importa con scripts/importa_catalogo.py. I dati RDW sono di pubblico dominio.
I file scaricati non vanno nella repository: si tiene solo il catalogo che ne risulta.
"""
import argparse
import csv
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p5.catalog_import import COLUMNS  # noqa: E402
from p5.rdw import group_versions, to_catalog_rows  # noqa: E402

BASE = "https://opendata.rdw.nl/resource"
VEHICLES, FUELS = "m9d7-ebf2", "8ys7-d773"


def _get(dataset: str, params: dict, tries: int = 4) -> list:
    url = f"{BASE}/{dataset}.json?{urllib.parse.urlencode(params)}"
    for attempt in range(tries):           # collegamenti interrotti a metà: si ritenta con attesa crescente
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == tries - 1:
                raise
            time.sleep(2 ** attempt * 3)


def _quote(s: str) -> str:
    return s.replace("'", "''")


def fetch(brand: str, model: str, since: str, limit: int) -> tuple[list, list]:
    # RDW scrive marca e modello in maiuscolo: confronto diretto (upper() sul registro intero è lentissimo)
    where = (f"merk='{_quote(brand.upper())}' AND voertuigsoort='Personenauto' "
             f"AND handelsbenaming like '%{_quote(model.upper())}%' "
             f"AND datum_eerste_toelating >= '{since.replace('-', '')}'")
    fields = "kenteken,merk,handelsbenaming,typegoedkeuringsnummer,variant,uitvoering,massa_rijklaar,datum_eerste_toelating"
    vehicles = _get(VEHICLES, {"$select": fields, "$where": where, "$limit": limit})
    fuels = []
    plates = [v["kenteken"] for v in vehicles]
    for i in range(0, len(plates), 150):
        chunk = ",".join(f"'{p}'" for p in plates[i:i + 150])
        fuels += _get(FUELS, {"$where": f"kenteken in ({chunk})", "$limit": 5000})
    return vehicles, fuels


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("marca")
    ap.add_argument("modello")
    ap.add_argument("--dal", default="2024-01-01", help="prima immatricolazione da questa data (auto recenti)")
    ap.add_argument("--max", type=int, default=3000, help="numero massimo di auto immatricolate da leggere")
    ap.add_argument("--out", help="file CSV da scrivere (di base: <marca>_<modello>_rdw.csv)")
    a = ap.parse_args(argv)
    vehicles, fuels = fetch(a.marca, a.modello, a.dal, a.max)
    versions = group_versions(vehicles, fuels)
    if not versions:
        print("nessuna versione trovata: controllare marca e modello come li scrive RDW (es. «VOLKSWAGEN», «ID.3»)")
        return 1
    rows = to_catalog_rows(versions, dt.date.today().isoformat())
    out = Path(a.out or f"{a.marca}_{a.modello}_rdw.csv".lower().replace(" ", "_"))
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(vehicles)} auto immatricolate, {len(versions)} versioni → {out}")
    for v, r in zip(versions, rows):
        val = r["wltp.combined_wh_km"] + " Wh/km" if v["powertrain"] == "bev" else r["wltp_l_100km.combined"] + " l/100 km"
        print(f"  {v['plates']:>5}  {r['model']:<16} {r['version']:<34} {v['powertrain']:<16} {val}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
