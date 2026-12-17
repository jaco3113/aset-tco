"""Export della prova pilota (file del 16/12, fase 5).

Legge i contributi salvati con consenso (DATABASE_URL o CONTRIB_SQLITE) e scrive due cose:

1. `docs/pilot/aggregato.csv` (nel repository): mediane dei divari per gruppo, SOLO gruppi con almeno `min_group`
   persone (data/privacy.yaml). Nessuna riga singola.
2. `data/raw/pilot/` (fuori dal repository, cartella ignorata da git): tutte le righe, una per persona
   (`righe.csv`), e l'aggregato con tutti i gruppi, anche sotto le 5 persone (`gruppi_completi.csv`).
   Sono per l'analisi interna del gruppo e non si pubblicano.

Le righe con segnali di qualità (durata troppo breve, km implausibili) restano nell'export completo con la colonna
`quality_flags`; l'aggregato pubblico le esclude.

    DATABASE_URL=... python scripts/export_pilota.py
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p5.pilot import aggregate, flat_row  # noqa: E402
from web.contrib import get_store, privacy  # noqa: E402

PUBLIC = ROOT / "docs" / "pilot" / "aggregato.csv"
PRIVATE = ROOT / "data" / "raw" / "pilot"


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def export(records: list[dict], min_group: int, public: Path = PUBLIC, private: Path = PRIVATE) -> dict:
    flat = [flat_row(r) for r in records if r.get("pilot")]
    good = [r for r in flat if not r["quality_flags"]]
    agg_fields = ["variabile", "gruppo", "persone", "con_seconda_stima", "mediana_gap_range_pre",
                  "mediana_gap_range_post", "mediana_gap_saving_pre", "mediana_gap_saving_post"]
    pub = aggregate(good, min_group)
    write_csv(public, pub, agg_fields)
    write_csv(private / "gruppi_completi.csv", aggregate(flat, 1), agg_fields)
    write_csv(private / "righe.csv", flat, list(flat_row({}).keys()))
    return {"persone": len(flat), "senza_segnali": len(good), "gruppi_pubblici": len(pub)}


def main() -> int:
    store = get_store()
    if store is None:
        print("nessun archivio: imposta DATABASE_URL oppure CONTRIB_SQLITE")
        return 1
    out = export(store.rows(date.today()), int(privacy()["min_group"]))
    print(f"persone: {out['persone']}, senza segnali di qualità: {out['senza_segnali']}, "
          f"gruppi nell'aggregato pubblico: {out['gruppi_pubblici']}")
    print(f"pubblico: {PUBLIC.relative_to(ROOT)}  ·  interno (non nel repository): {PRIVATE.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
