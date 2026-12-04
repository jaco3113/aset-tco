"""D4 (lista del 4/12): bibliografia generata dalle fonti dei dati, senza aggiungere nulla a mano.

Raccoglie le fonti di data/parameters.yaml e data/territory.yaml e, per ognuna, i parametri che la usano.
Le fonti che sono ipotesi, proposte o valori da compilare vanno in una sezione separata.

Uso:
    python scripts/bibliografia.py          # riscrive docs/bibliografia.md
    python scripts/bibliografia.py --check  # esce con 1 se il file non è aggiornato
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p5.parameters import load_parameters  # noqa: E402

OUT = ROOT / "docs" / "bibliografia.md"
NOT_A_SOURCE = re.compile(r"^(da compilare|ipotesi|proposta|specifica|lista del)", re.I)


def territory_sources(node, path, out):
    if isinstance(node, dict):
        src = node.get("source")
        if isinstance(src, str) and src.strip():
            out[src.strip()].add(f"territorio: {path}")
        for k, v in node.items():
            if k != "source":
                territory_sources(v, f"{path}.{k}" if path else k, out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            territory_sources(v, f"{path}[{i}]", out)


def collect():
    sources = defaultdict(set)
    dates = defaultdict(set)
    for key, spec in load_parameters(ROOT / "data" / "parameters.yaml").specs.items():
        if spec.source.strip():
            sources[spec.source.strip()].add(key)
            if spec.date:
                dates[spec.source.strip()].add(str(spec.date))
    territory_sources(yaml.safe_load((ROOT / "data" / "territory.yaml").read_text(encoding="utf-8")), "", sources)
    return sources, dates


def render():
    sources, dates = collect()
    external = sorted(s for s in sources if not NOT_A_SOURCE.search(s))
    internal = sorted(s for s in sources if NOT_A_SOURCE.search(s))

    def item(s):
        used = sorted(sources[s])
        shown = ", ".join(f"`{u}`" for u in used[:6]) + (f" e altri {len(used) - 6}" if len(used) > 6 else "")
        when = f" (consultata: {', '.join(sorted(dates[s]))})" if dates[s] else ""
        return f"- {s}{when}. Usata per: {shown}."

    lines = ["# Bibliografia", "", "Generata da `scripts/bibliografia.py` a partire dalle fonti scritte nei file dei dati:",
             "non modificare a mano, rilancia lo script. Le fonti sono riportate come sono scritte nei file; dove",
             "manca l'indirizzo o la data, il dato va completato nei file dei dati, non qui.", "",
             f"## Fonti esterne ({len(external)})", ""]
    lines += [item(s) for s in external]
    lines += ["", f"## Scelte di modello, ipotesi e dati da compilare ({len(internal)})", "",
              "Non sono fonti bibliografiche: sono scritte qui perché si veda quali valori non hanno ancora una fonte.", ""]
    lines += [item(s) for s in internal]
    lines.append("")
    return "\n".join(lines)


def main():
    text = render()
    if "--check" in sys.argv:
        if (OUT.read_text(encoding="utf-8") if OUT.exists() else "") != text:
            print("docs/bibliografia.md non è aggiornato: rilancia lo script")
            sys.exit(1)
        print("bibliografia: aggiornata")
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"scritto {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
