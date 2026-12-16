"""Parametri da YAML con min / base / max / source (specifica v2, principio 1).

Formato di `data/parameters.yaml`:

    model:                       # parametri del modello (ipotesi dichiarate)
      extra_interp: {min: 0.3, base: 0.5, max: 0.7, unit: "-", source: "..."}
    common:                      # valori di contesto, da compilare dal gruppo
      fuel_price: {min: null, base: null, max: null, unit: "€/l", source: "da compilare"}

Un `base` a `null` è ammesso nel file ma non viene mai sostituito: chi lo chiede riceve
`MissingDataError` con il nome del parametro (principio 2).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional, Union

import yaml

from .model import MissingDataError

_ALLOWED_KEYS = {"min", "base", "max", "unit", "source", "date", "note", "kind", "territory"}

# Tipo del dato (D14): misurato (prova o rilevazione), dichiarato (listino, tariffa, norma,
# dato del costruttore), stimato (ipotesi o stima del gruppo o di terzi).
DATA_KINDS = ("misurato", "dichiarato", "stimato", "esempio", "ipotesi", "da fonte")   # ipotesi: file del 16/12, valore senza fonte

# E4: una fonte che è un'ipotesi, una proposta o un valore da compilare, validare o verificare.
_TO_CHECK = re.compile(r"da compilare|da verificare|da validare|da decidere|ipotesi|proposta|provvisori", re.I)


def needs_check(source: str) -> bool:
    """Vero se la fonte non basta: manca, oppure dice che il valore è un'ipotesi o va verificato."""
    return not (source or "").strip() or bool(_TO_CHECK.search(source))


@dataclass(frozen=True)
class ParamSpec:
    group: str
    name: str
    base: Optional[float]
    min: Optional[float]
    max: Optional[float]
    unit: str
    source: str
    note: str = ""
    date: str = ""
    kind: str = ""          # misurato, dichiarato, stimato, esempio (vuoto = da classificare)
    territory: str = ""     # dove vale il dato, per esempio "Italia" o "Svizzera"

    @property
    def key(self) -> str:
        return f"{self.group}.{self.name}"

    @property
    def is_missing(self) -> bool:
        return self.base is None

    @property
    def has_range(self) -> bool:
        return self.min is not None and self.max is not None and self.min != self.max


class Parameters:
    """Insieme di ParamSpec indicizzati per "gruppo.nome"."""

    def __init__(self, specs: list[ParamSpec]):
        self.specs = {s.key: s for s in specs}

    def spec(self, key: str) -> ParamSpec:
        try:
            return self.specs[key]
        except KeyError:
            raise KeyError(f"parametro sconosciuto: {key}") from None

    def value(self, key: str) -> float:
        """Valore base; `MissingDataError` se il parametro è `null`."""
        spec = self.spec(key)
        if spec.base is None:
            raise MissingDataError(f"parametro da compilare: {key} ({spec.source or 'senza fonte'})")
        return spec.base

    def missing(self) -> list[str]:
        return [k for k, s in self.specs.items() if s.is_missing]

    def unsourced(self) -> list[str]:
        return [k for k, s in self.specs.items() if not s.source.strip()]

    def with_base(self, key: str, value: float) -> "Parameters":
        """Copia con il valore base di un parametro cambiato (per sensibilità e scenari)."""
        from dataclasses import replace as _replace
        self.spec(key)   # errore chiaro se il parametro non esiste
        return Parameters([_replace(s, base=float(value)) if s.key == key else s for s in self.specs.values()])

    def ranged(self) -> list[ParamSpec]:
        """Parametri con valore base e intervallo min/max diverso da zero."""
        return [s for s in self.specs.values() if s.base is not None and s.has_range]


def load_parameters(path: Union[str, Path]) -> Parameters:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return parameters_from_mapping(data)


def parameters_from_mapping(data) -> Parameters:
    if not isinstance(data, Mapping):
        raise ValueError("il file dei parametri deve contenere gruppi di parametri")
    specs = []
    for group, entries in data.items():
        if not isinstance(entries, Mapping):
            raise ValueError(f"il gruppo '{group}' deve contenere parametri")
        for name, raw in entries.items():
            specs.append(_parse(group, name, raw))
    return Parameters(specs)


def _parse(group: str, name: str, raw) -> ParamSpec:
    key = f"{group}.{name}"
    if not isinstance(raw, Mapping):
        raise ValueError(f"{key}: atteso un elenco con min, base, max, source")
    unknown = set(raw) - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"{key}: campi sconosciuti {sorted(unknown)}")
    for required in ("base", "source"):
        if required not in raw:
            raise ValueError(f"{key}: manca '{required}'")
    values = {k: _number_or_none(f"{key}.{k}", raw.get(k)) for k in ("min", "base", "max")}
    if values["min"] is not None and values["max"] is not None and values["min"] > values["max"]:
        raise ValueError(f"{key}: min maggiore di max")
    if values["base"] is not None:
        if values["min"] is not None and values["base"] < values["min"]:
            raise ValueError(f"{key}: base minore di min")
        if values["max"] is not None and values["base"] > values["max"]:
            raise ValueError(f"{key}: base maggiore di max")
    kind = str(raw.get("kind") or "")
    if kind and kind not in DATA_KINDS:
        raise ValueError(f"{key}: tipo di dato {kind!r} non valido (atteso uno di {DATA_KINDS})")
    return ParamSpec(group=group, name=name, unit=str(raw.get("unit") or ""),
                     source=str(raw.get("source") or ""), note=str(raw.get("note") or ""),
                     date=str(raw.get("date") or ""), kind=kind, territory=str(raw.get("territory") or ""),
                     **values)


def _number_or_none(key: str, value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value) or math.isinf(value):
        raise ValueError(f"{key}: atteso un numero o null, ricevuto {value!r}")
    return float(value)
