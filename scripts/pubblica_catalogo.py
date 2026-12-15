"""Copia le proposte (data/catalog_proposte.yaml) nel catalogo del sito (data/catalog.yaml). Richiesta del 15/12/2026.

- `verified_by`: firma dell'agente su incarico del gruppo, dichiarata come controllo automatico e non umano;
- `version`: il nome della versione italiana del listino al posto del codice RDW (testo interno), che resta nelle note;
  senza listino, la sola potenza;
- le auto senza prezzo restano nel catalogo: il sito le mostra con «dato mancante» e non le rende selezionabili.

Uso (dopo arricchisci_catalogo.py, stima_consumi_ev.py e prezzi_listino.py):
    python scripts/pubblica_catalogo.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from prezzi_listino import PREZZI  # noqa: E402

PROPOSTE = ROOT / "data" / "catalog_proposte.yaml"
OUT = ROOT / "data" / "catalog.yaml"
FIRMA = ("agente Claude Code su incarico del gruppo, 15/12/2026 "
         "(controllo automatico di coerenza con le fonti, non controllo umano)")
HEAD = ("# Catalogo dei veicoli del sito, generato da scripts/pubblica_catalogo.py a partire da data/catalog_proposte.yaml.\n"
        "# Fonti per auto in `sources`, tipo del dato in `kinds`, versione e avvertenze del prezzo in `price.caveat`.\n"
        "# Le auto con un dato mancante (prezzo null) restano nel catalogo ma il sito non le rende selezionabili.\n"
        "# verified_by: firma dell'agente su incarico del gruppo; non sostituisce il controllo di una persona.\n")


def publish(entry: dict, prezzi: dict, firma: str) -> dict:
    """Voce del catalogo del sito da una proposta (funzione pura: non modifica `entry`)."""
    e = yaml.safe_load(yaml.safe_dump(entry))          # copia profonda
    rdw = e.get("version")
    row = prezzi.get(e["id"])
    e["version"] = row[4] if row else f"{e['power_kw']:g} kW" if e.get("power_kw") else None
    if rdw and rdw != e["version"]:
        e["notes"] = (e.get("notes") or "").replace(f"versione RDW {rdw}: indicare il nome commerciale italiano",
                                                    f"codice di versione RDW {rdw}")
    e["verified_by"] = firma
    return e


def main() -> int:
    src = yaml.safe_load(PROPOSTE.read_text(encoding="utf-8"))["vehicles"]
    out = [publish(e, PREZZI, FIRMA) for e in src]
    OUT.write_text(HEAD + yaml.safe_dump({"vehicles": out}, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    for e in out:
        print(f"{e['id']}: {e['version']} — {e['price']['list_eur'] or 'non selezionabile (prezzo mancante)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
