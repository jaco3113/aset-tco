"""F1 (lista del 4/12): km e quote di strada da una o più tracce GPX o CSV, per la validazione.

Uso:
    python scripts/km_da_traccia.py traccia1.gpx [traccia2.csv ...] [--giorni 7] [--dichiarati 12000]

--giorni      quanti giorni rappresentano le tracce (default: dal primo all'ultimo punto)
--dichiarati  km/anno dichiarati nell'intervista: stampa anche la sottostima

Le soglie di velocità sono in data/parameters.yaml, gruppo `validation`. Le tracce restano sul computer:
lo script non le copia e non le invia.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p5.parameters import load_parameters  # noqa: E402
from p5.tracks import read_track, summarize_many, underestimation  # noqa: E402


def it(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tracce", nargs="+")
    ap.add_argument("--giorni", type=float)
    ap.add_argument("--dichiarati", type=float)
    a = ap.parse_args(argv)
    p = load_parameters(ROOT / "data" / "parameters.yaml")
    s = summarize_many([read_track(t) for t in a.tracce], urban_max=p.value("validation.speed_urban_max"),
                       highway_min=p.value("validation.speed_highway_min"), max_gap_s=p.value("validation.max_gap_s"),
                       days=a.giorni, window_s=p.value("validation.speed_window_s"))
    print(f"| Grandezza | Valore |\n|---|---|")
    print(f"| km nelle tracce | {it(s['km'], 1)} |")
    print(f"| giorni rappresentati | {it(s['days'] or 0, 0)} |")
    print(f"| km/anno stimati | {it(s['km_per_year'] or 0)} |")
    for k, name in (("urban", "città"), ("extra", "extraurbano"), ("highway", "autostrada")):
        print(f"| quota {name} | {it(s['shares'][k] * 100, 0)}% |")
    print(f"| tratti esclusi (soste) | {s['skipped_segments']} |")
    if a.dichiarati is not None and s["km_per_year"]:
        print(f"| km/anno dichiarati | {it(a.dichiarati)} |")
        print(f"| sottostima | {it(underestimation(a.dichiarati, s['km_per_year']) * 100, 1)}% |")


if __name__ == "__main__":
    main()
