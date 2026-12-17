"""Vista aggregata di dimostrazione (file del 16/12, fase 5): la stessa tabella della pagina /vista-aggregata,
scritta in `docs/pilot/vista_aggregata.md`. Solo conteggi e medie, solo gruppi con almeno `min_group` persone.

Con meno di `min_group` risposte vere usa le righe d'esempio INVENTATE e lo scrive in testa al file.

    DATABASE_URL=... python scripts/pilot_aggregato.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p5.pilot import PROFILE_ORDER, pilot_view  # noqa: E402
from web.contrib import get_store, pilot_rows, privacy  # noqa: E402

OUT = ROOT / "docs" / "pilot" / "vista_aggregata.md"
NAMES = {"freno_doppio": "Meno viaggi e meno risparmio del calcolo", "freno_autonomia": "Meno viaggi del calcolo",
         "freno_costi": "Meno risparmio del calcolo", "stime_realistiche": "Stime vicine al calcolo",
         "None": "Profilo non calcolato"}


def _range(g):
    return "—" if g is None else f"{round(abs(g) * 10)} su 10 {'in meno' if g < 0 else 'in più'}"


def _saving(g):
    return "—" if g is None else f"{round(abs(g) / 50) * 50} € {'in meno' if g < 0 else 'in più'}"


def _table(groups: list[dict]) -> list[str]:
    if not groups:
        return ["Nessun gruppo con almeno 5 persone.", ""]
    out = ["| Gruppo | Persone | Meno viaggi | Meno risparmio | Media viaggi | Media risparmio |", "|---|---|---|---|---|---|"]
    out += [f"| {g['gruppo']} | {g['persone']} | {g['sottostima_autonomia']} su {g['persone']} | "
            f"{g['sottostima_costi']} su {g['persone']} | {_range(g['media_gap_range'])} | {_saving(g['media_gap_saving'])} |"
            for g in groups]
    return out + [""]


def render(view: dict, example: bool, min_group: int) -> str:
    n = view["persone"]
    lines = ["# Vista aggregata (beta, mock-up)", ""]
    if example:
        lines += ["> **Dati di esempio, inventati.** Le risposte vere sono meno di 5: la tabella mostra solo la forma.", ""]
    lines += [f"Prova pilota su {n} persone: pochi casi, non rappresentativo. Nessun test statistico, nessuna "
              f"conclusione generale. Gruppi con meno di {min_group} persone: non compaiono.", "",
              "## Stime", "", "| Stime | Persone |", "|---|---|"]
    lines += [f"| {NAMES[str(k)]} | {view['profili'][str(k)]} su {n} |" for k in PROFILE_ORDER]
    m = view["spostate"]
    lines += ["", f"Media: viaggi {_range(view['media_gap_range'])}; risparmio {_saving(view['media_gap_saving'])} "
              "rispetto al calcolo.", "", "## Dopo i conti", "",
              f"- Viaggi: {m['autonomia']['cambiate']} su {m['autonomia']['rifatte']} hanno cambiato la stima, "
              f"{m['autonomia']['piu_vicine']} si sono avvicinati al calcolo.",
              f"- Costi: {m['costi']['cambiate']} su {m['costi']['rifatte']} hanno cambiato la stima, "
              f"{m['costi']['piu_vicine']} si sono avvicinati al calcolo.", "",
              "## Per «Sai cambiare una gomma?»", ""] + _table(view["per_gomma"])
    lines += ["## Per fascia d'età", ""] + _table(view["per_eta"])
    lines += ["## Esempio di vista per un concessionario (mock-up, non un prodotto)", "", "### Per zona", ""]
    lines += _table(view["concessionario"]["per_zona"]) + ["### Per auto elettrica", ""]
    lines += _table(view["concessionario"]["per_auto"])
    return "\n".join(lines)


def main() -> int:
    p = privacy()
    k = int(p["min_group"])
    rows, example = pilot_rows(get_store(), p)
    view = pilot_view(rows, k)
    if view is None:
        print("troppo poche risposte")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(view, example, k), encoding="utf-8")
    print(f"scritto {OUT.relative_to(ROOT)} ({'esempio' if example else 'risposte vere'}, {view['persone']} persone)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
