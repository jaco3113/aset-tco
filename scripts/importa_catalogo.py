"""Importa il catalogo delle auto da un CSV (richiesta del gruppo dell'8/12, punto 5).

Uso:
    python scripts/importa_catalogo.py --modello              # scrive data/catalogo_modello.csv (solo intestazione)
    python scripts/importa_catalogo.py catalogo.csv            # controlla il CSV e scrive data/catalog.yaml
    python scripts/importa_catalogo.py catalogo.csv --prova    # controlla soltanto, non scrive nulla

Le colonne sono descritte in p5/catalog_import.py. Prima di copiare dati da un sito o da una banca dati verificare
che la licenza lo consenta e scrivere sempre la fonte e la data nelle colonne *.source e *.date.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p5.catalog_import import missing_report, read_csv_file, template_csv, to_yaml  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--modello", action="store_true", help="scrive il CSV modello con le colonne")
    ap.add_argument("--prova", action="store_true", help="controlla senza scrivere")
    ap.add_argument("--out", default=str(ROOT / "data" / "catalog.yaml"))
    a = ap.parse_args(argv)
    if a.modello:
        out = ROOT / "data" / "catalogo_modello.csv"
        out.write_text(template_csv(), encoding="utf-8")
        print(f"scritto {out.relative_to(ROOT)}")
        return 0
    if not a.csv:
        ap.error("indica il file CSV oppure --modello")
    try:
        entries = read_csv_file(a.csv)
    except ValueError as exc:
        print(f"errore: {exc}")
        return 1
    missing = missing_report(entries)
    print(f"{len(entries)} auto lette.")
    for vid, m in missing.items():
        print(f"  {vid}: {'completa' if not m else 'da verificare: ' + ', '.join(m)}")
    if not a.prova:
        Path(a.out).write_text(to_yaml(entries), encoding="utf-8")
        print(f"scritto {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
