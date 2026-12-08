"""Import del catalogo da CSV (richiesta del gruppo dell'8/12, punto 5).

Un file CSV con una riga per auto e colonne con gli stessi nomi del catalogo (i campi annidati con il punto:
`price.list_eur`, `wltp_l_100km.low`, …) diventa `data/catalog.yaml`, validato con le stesse regole del sito.
Una cella vuota resta `null`: il dato è «da verificare» e finisce in docs/dati_da_verificare.md.

Ogni gruppo di valori ha fonte, data e tipo:
- prezzo: `price.source`, `price.date`, `price.kind`;
- dati tecnici: `tech.source`, `tech.date`, `tech.kind`;
- consumi: `consumption.source`, `consumption.date`, `consumption.kind`.
Solo auto nuove: il catalogo non contiene l'usato.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Iterable, Mapping, Union

import yaml

from .catalog import (IDENTITY_FIELDS, IMAGE_FIELDS, PRICE_FIELDS, REAL_WORLD_FIELDS, TECH_FIELDS, WLTP_PHASES,
                      _validate)

NUMERIC = {"price.list_eur", "power_kw", "fuel_tank_l", "battery_usable_kwh", "mass_kg", "cd", "frontal_area_m2",
           *(f"wltp_l_100km.{p}" for p in WLTP_PHASES), *(f"real_world_wh_km.{f}" for f in REAL_WORLD_FIELDS),
           "wltp.combined_wh_km", "wltp.range_km"}
SOURCE_GROUPS = ("price", "tech", "consumption")

COLUMNS = (
    *IDENTITY_FIELDS,
    *(f"price.{f}" for f in PRICE_FIELDS), "price.kind",
    *TECH_FIELDS, "tech.source", "tech.date", "tech.kind",
    *(f"wltp_l_100km.{p}" for p in WLTP_PHASES), "wltp.combined_wh_km", "wltp.range_km",
    *(f"real_world_wh_km.{f}" for f in REAL_WORLD_FIELDS),
    "consumption.source", "consumption.date", "consumption.kind",
    "verified_by", *IMAGE_FIELDS, "notes",
)


def _number(value: str, where: str) -> float:
    try:
        x = float(value.replace(",", "."))
    except ValueError:
        raise ValueError(f"{where}: atteso un numero, trovato {value!r}") from None
    return int(x) if x.is_integer() else x


def row_to_entry(row: Mapping[str, str], line: int) -> dict:
    unknown = set(row) - set(COLUMNS)
    if unknown:
        raise ValueError(f"riga {line}: colonne sconosciute {sorted(unknown)}")
    cell = {k: (v or "").strip() for k, v in row.items()}
    entry: dict = {}
    for col in COLUMNS:
        raw = cell.get(col, "")
        if col.startswith(("tech.", "consumption.")) or col == "price.kind":
            continue
        value = None if raw == "" else (_number(raw, f"riga {line}, {col}") if col in NUMERIC else raw)
        if "." in col:
            group, key = col.split(".", 1)
            entry.setdefault(group, {})[key] = value
        else:
            entry[col] = value
    bev = entry.get("powertrain") == "bev"
    other = "wltp_l_100km" if bev else "real_world_wh_km"
    if not any(v is not None for v in (entry.get(other) or {}).values()):
        entry.pop(other, None)              # colonne dell'altra alimentazione vuote: non servono
    # se sono compilate restano e la validazione le rifiuta
    if bev:
        w = entry.get("wltp") or {}
        entry["wltp"] = w if any(v is not None for v in w.values()) else None
    else:
        entry.pop("wltp", None)
    entry["kinds"] = {g: cell.get(f"{g}.kind") or None for g in SOURCE_GROUPS}
    sources = []
    for g, label in (("price", "prezzo"), ("tech", "dati tecnici"), ("consumption", "consumi")):
        src = cell.get("price.source" if g == "price" else f"{g}.source", "")
        date = cell.get("price.date" if g == "price" else f"{g}.date", "")
        if src:
            sources.append(f"{label}: {src}" + (f" ({date})" if date else ""))
    entry["sources"] = sources
    kinds = {k for k in entry["kinds"].values() if k}
    entry["data_quality"] = ", ".join(sorted(kinds)) if kinds else None
    if entry.get("notes") is None:
        entry.pop("notes", None)
    return entry


def read_csv_text(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    entries, ids = [], set()
    for i, row in enumerate(reader, start=2):
        entry = row_to_entry(row, i)
        _validate(entry, i - 2)            # stesse regole del caricamento del sito
        if entry["id"] in ids:
            raise ValueError(f"riga {i}: id ripetuto '{entry['id']}'")
        ids.add(entry["id"])
        entries.append(entry)
    return entries


def missing_report(entries: Iterable[dict]) -> dict[str, tuple[str, ...]]:
    return {e["id"]: _validate(e, 0).missing for e in entries}


def to_yaml(entries: list[dict]) -> str:
    head = ("# Catalogo dei veicoli, generato da scripts/importa_catalogo.py: modificare il CSV e rilanciare lo script.\n"
            "# Un valore null è «da verificare». Solo auto nuove.\n")
    return head + yaml.safe_dump({"vehicles": entries}, allow_unicode=True, sort_keys=False, width=120)


def template_csv() -> str:
    return ",".join(COLUMNS) + "\n"


def read_csv_file(path: Union[str, Path]) -> list[dict]:
    return read_csv_text(Path(path).read_text(encoding="utf-8-sig"))
