"""D1 (lista del 4/12): elenco dei dati da verificare, ordinato per effetto sul pareggio D*.

Un dato è «da verificare» se manca il valore base, se manca la fonte o se la fonte dice che è
un'ipotesi, una proposta o un valore da compilare, validare o verificare. L'effetto è lo
spostamento massimo di D* portando il solo parametro al suo min e al suo max (come nel tornado),
sulla coppia d'esempio dell'intervista con risposte tipiche. Senza intervallo l'effetto non si calcola.

Uso:
    python scripts/dati_da_verificare.py          # riscrive docs/dati_da_verificare.md
    python scripts/dati_da_verificare.py --check  # esce con 1 se il file non è aggiornato
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("P5_CATALOG_DEMO", "1")   # coppia d'esempio sulle auto di prova

from p5.experience import breakeven  # noqa: E402
from p5.interview import build_interview_state  # noqa: E402
from p5.parameters import needs_check  # noqa: E402
from web.interview_api import _data  # noqa: E402

OUT = ROOT / "docs" / "dati_da_verificare.md"
ANSWERS = {"km": 10250, "roads": "mixed", "parking": "private_box", "years": 5}
PAIR = ("test_suv_petrol", "test_bev_a")


def d_star(params, catalog, profiles, borrowed):
    built = build_interview_state(catalog.by_id(PAIR[0]), catalog.by_id(PAIR[1]), ANSWERS, params, profiles, borrowed)
    t, e, c = built.state.build()
    return breakeven(t, e, c).d_star


def reason(spec, borrowed):
    if spec.key in borrowed:
        return "valore d'esempio (manca il dato reale)"
    if spec.base is None and spec.min is None:
        return "manca il valore"
    if not spec.source.strip():
        return "manca la fonte"
    if needs_check(spec.source):
        return "fonte da verificare o ipotesi"
    if spec.kind == "esempio":
        return "valore d'esempio"
    return ""


def rows():
    params, borrowed, catalog, _, profiles = _data()
    borrowed = set(borrowed)
    base = d_star(params, catalog, profiles, borrowed)
    out = []
    for key, spec in sorted(params.specs.items()):
        why = reason(spec, borrowed)
        if not why:
            continue
        effect = None
        if spec.base is not None and spec.has_range:
            shifts = []
            for v in (spec.min, spec.max):
                try:
                    d = d_star(params.with_base(key, v), catalog, profiles, borrowed)
                except (ValueError, KeyError):
                    d = None
                if d is not None and base is not None:
                    shifts.append(abs(d - base))
            effect = max(shifts) if shifts else None
        out.append({"key": key, "why": why, "effect": effect, "spec": spec})
    out.sort(key=lambda r: (r["effect"] is None, -(r["effect"] or 0), r["key"]))
    return base, out


def catalog_section():
    """Richiesta dell'8/12, punto 5: cosa manca nel catalogo delle auto (solo auto nuove)."""
    from p5.catalog import load_catalog
    cat = load_catalog(ROOT / "data" / "catalog.yaml")
    lines = ["## Catalogo delle auto", ""]
    if len(cat) == 0:
        return lines + ["Il catalogo è vuoto: il sito usa auto di prova. Si compila con `scripts/importa_catalogo.py`",
                        "a partire da un CSV (modello: `data/catalogo_modello.csv`), con fonte, data e tipo per ogni gruppo di valori.", ""]
    lines += ["| Auto | Da verificare |", "|---|---|"]
    for e in cat.entries:
        lines.append(f"| `{e.id}` | {', '.join(e.missing) if e.missing else 'completa'} |")
    return lines + [""]


def proposals_section():
    """Prompt del 14/12: campi null delle proposte di catalogo (data/catalog_proposte.yaml), da completare."""
    import yaml
    from p5.catalog import _validate
    path = ROOT / "data" / "catalog_proposte.yaml"
    if not path.exists():
        return []
    entries = yaml.safe_load(path.read_text(encoding="utf-8"))["vehicles"]
    lines = ["## Proposte di catalogo (da approvare)", "",
             "Da `data/catalog_proposte.yaml` (RDW Open Data). Prezzo, batteria e consumi per strada non vengono da RDW.", "",
             "| Auto | Segmento | Alimentazione | Da verificare |", "|---|---|---|---|"]
    for i, e in enumerate(entries):
        missing = _validate(e, i).missing
        lines.append(f"| `{e['id']}` | {e['segment']} | {e['powertrain']} | {', '.join(missing)} |")
    return lines + [""]


def fmt(v):
    if v is None:
        return "—"
    return f"{v:,.0f}".replace(",", ".") if abs(v) >= 10 else f"{v:.3g}".replace(".", ",")


def render():
    base, table = rows()
    lines = [
        "# Dati da verificare",
        "",
        "Generato da `scripts/dati_da_verificare.py`: non modificare a mano, rilancia lo script.",
        "",
        f"Ordine: effetto sul pareggio D* (coppia d'esempio {PAIR[0]} / {PAIR[1]}, 10.250 km, strade miste, box, 5 anni;",
        f"D* di partenza {fmt(base)} km/anno). L'effetto è lo spostamento massimo di D* portando il solo parametro",
        "al min e al max. «—» vuol dire che manca l'intervallo, quindi l'effetto non si calcola: sono in fondo,",
        "ma non sono meno importanti. Effetto 0 vuol dire che il parametro non entra in questo caso (per esempio il",
        "valore residuo a 3 o 8 anni con un possesso di 5, o le settimane l'anno quando i km sono dati come numero).",
        "",
        "| # | Parametro | Perché | Effetto su D* (km/anno) | min | base | max | Tipo | Fonte |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(table, 1):
        s = r["spec"]
        src = (s.source or "—").replace("|", "/")
        lines.append(f"| {i} | `{r['key']}` | {r['why']} | {fmt(r['effect'])} | {fmt(s.min)} | {fmt(s.base)} | {fmt(s.max)} "
                     f"| {s.kind or '—'} | {src} |")
    lines += ["", f"Totale: {len(table)} parametri.", ""]
    lines += catalog_section()
    lines += proposals_section()
    return "\n".join(lines)


def main():
    text = render()
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print("docs/dati_da_verificare.md non è aggiornato: rilancia lo script")
            sys.exit(1)
        print("dati da verificare: aggiornato")
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"scritto {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
