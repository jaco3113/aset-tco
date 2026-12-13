"""Analisi degli esperimenti comportamentali (richiesta del 13/12, §3.2).

Legge i contributi salvati con consenso (DATABASE_URL o CONTRIB_SQLITE) e stampa, per ogni esperimento, la mediana
per braccio e la differenza delle medie rispetto al primo braccio con intervallo di ricampionamento al 90%. I bracci
con meno di `min_group` persone non si mostrano. Con poche decine di persone i risultati sono solo indicativi.

    DATABASE_URL=... python scripts/analisi_esperimenti.py
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from p5.experiments import bootstrap_diff, by_arm, summary_if_enough  # noqa: E402
from web.contrib import get_store, privacy  # noqa: E402


def main() -> int:
    store = get_store()
    if store is None:
        print("nessun archivio: imposta DATABASE_URL oppure CONTRIB_SQLITE")
        return 1
    p = privacy()
    k = int(p["min_group"])
    rows = store.rows(date.today())
    good = [r for r in rows if not r.get("quality")]
    print(f"contributi: {len(rows)}, senza segnali di qualità: {len(good)}")
    for r in good:
        r["km_final"] = ((r.get("episodes") or {}).get("km") or {}).get("final") or (r.get("answers") or {}).get("km")
        r["convince"] = (r.get("optional") or {}).get("convince")
    gap = summary_if_enough([r.get("breakeven_gap") for r in good], k)
    print("scarto sul pareggio (stima − D*)/D*:", gap or f"meno di {k} persone")
    for name, cfg in p["experiments"].items():
        if not isinstance(cfg, dict):
            continue
        value = "km_final" if name == "anchoring" else "convince"
        print(f"\n{name} → {value}")
        groups = by_arm(good, name, value, k)
        print("  mediana per braccio:", groups or f"nessun braccio con almeno {k} persone")
        arms = cfg["arms"]
        ref = [r[value] for r in good if (r.get("arms") or {}).get(name) == arms[0] and r.get(value) is not None]
        for arm in arms[1:]:
            other = [r[value] for r in good if (r.get("arms") or {}).get(name) == arm and r.get(value) is not None]
            if len(ref) >= k and len(other) >= k:
                d = bootstrap_diff(ref, other, n=2000, seed=1)
                print(f"  {arm} − {arms[0]}: {d['diff']:.2f} (90%: {d['low']:.2f} … {d['high']:.2f}), n = {d['n_a']} e {d['n_b']}")
    print("\nCon poche decine di persone i risultati sono indicativi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
