"""Catalogo dei veicoli (specifica v2, §7) e consumi per classe di strada (§5.4).

Il caricatore valida lo schema, elenca i campi `null` di ogni voce e non li sostituisce mai.
Distingue il **modello** (marca + modello: nome, foto) dalla **versione** (prezzo, consumi):
uno stesso modello può avere più versioni.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional, Union

import yaml

from .model import ROAD_CLASSES, MissingDataError
from .parameters import Parameters

POWERTRAINS = ("ice_petrol", "ice_diesel", "ice_hybrid_mild", "ice_hybrid_full", "bev")

IDENTITY_FIELDS = ("id", "brand", "model", "version", "powertrain", "segment", "body_type")
PRICE_FIELDS = ("list_eur", "date", "source", "caveat")
TECH_FIELDS = ("power_kw", "fuel_tank_l", "battery_usable_kwh", "battery_chemistry",
               "mass_kg", "cd", "frontal_area_m2")
WLTP_PHASES = ("low", "medium", "high", "extra_high", "combined")
REAL_WORLD_FIELDS = ("city_mild", "highway_mild", "combined_mild",
                     "city_cold", "highway_cold", "combined_cold")
QUALITY_FIELDS = ("data_quality", "sources", "verified_by")
IMAGE_FIELDS = ("image_file", "image_credit", "image_license")

_NUMERIC_TECH = ("power_kw", "fuel_tank_l", "battery_usable_kwh", "mass_kg", "cd", "frontal_area_m2")
_TOP_LEVEL = set(IDENTITY_FIELDS) | set(TECH_FIELDS) | set(QUALITY_FIELDS) | set(IMAGE_FIELDS) | {
    "price", "wltp_l_100km", "wltp", "real_world_wh_km", "notes", "kinds",
}
# Tipo del dato per gruppo di campi (richiesta dell'8/12, punto 5): misurato, dichiarato, stimato.
KIND_GROUPS = ("price", "tech", "consumption")

# Avvisi mostrati nell'interfaccia (§5.4).
NOTE_COMBINED_ONLY = "consumo non distinto per tipo di strada"


@dataclass(frozen=True)
class CatalogEntry:
    """Una versione di un'auto, con i dati così come sono nel catalogo."""

    data: Mapping[str, Any]
    missing: tuple[str, ...]       # percorsi dei campi null, es. "wltp_l_100km.combined"

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def powertrain(self) -> str:
        return self.data["powertrain"]

    @property
    def is_electric(self) -> bool:
        return self.powertrain == "bev"

    @property
    def model_key(self) -> tuple[str, str]:
        return (self.data["brand"], self.data["model"])

    @property
    def display_name(self) -> str:
        return f"{self.data['brand']} {self.data['model']} {self.data['version']}".strip()

    def get(self, path: str, default=None):
        node: Any = self.data
        for part in path.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node


@dataclass
class Catalog:
    entries: list[CatalogEntry] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.entries)

    def by_id(self, vehicle_id: str) -> CatalogEntry:
        for e in self.entries:
            if e.id == vehicle_id:
                return e
        raise KeyError(f"veicolo non in catalogo: {vehicle_id}")

    @property
    def electric(self) -> list[CatalogEntry]:
        return [e for e in self.entries if e.is_electric]

    @property
    def thermal(self) -> list[CatalogEntry]:
        return [e for e in self.entries if not e.is_electric]

    def models(self) -> dict[tuple[str, str], list[CatalogEntry]]:
        """Versioni raggruppate per (marca, modello), nell'ordine del file."""
        out: dict[tuple[str, str], list[CatalogEntry]] = {}
        for e in self.entries:
            out.setdefault(e.model_key, []).append(e)
        return out


@dataclass(frozen=True)
class RoadClassConsumption:
    """Consumi per classe di strada: l/100 km (termica) o kWh/100 km alla batteria (elettrica)."""

    mild: Mapping[str, float]
    cold: Optional[Mapping[str, float]] = None   # solo elettrica; serve da M3 (§5.6)
    notes: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# Caricamento
# ---------------------------------------------------------------------------

def load_catalog(path: Union[str, Path]) -> Catalog:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return catalog_from_mapping(data)


def catalog_from_mapping(data) -> Catalog:
    if not isinstance(data, Mapping) or "vehicles" not in data:
        raise ValueError("il catalogo deve avere una chiave 'vehicles' con l'elenco delle auto")
    vehicles = data["vehicles"] or []
    if not isinstance(vehicles, list):
        raise ValueError("'vehicles' deve essere un elenco")
    entries, seen = [], set()
    for i, raw in enumerate(vehicles):
        entry = _validate(raw, i)
        if entry.id in seen:
            raise ValueError(f"id ripetuto nel catalogo: {entry.id}")
        seen.add(entry.id)
        entries.append(entry)
    return Catalog(entries)


def _validate(raw, index: int) -> CatalogEntry:
    where = f"veicolo n. {index + 1}"
    if not isinstance(raw, Mapping):
        raise ValueError(f"{where}: atteso un elenco di campi")
    for f in IDENTITY_FIELDS:
        if raw.get(f) in (None, ""):
            raise ValueError(f"{where}: manca il campo obbligatorio '{f}'")
    where = f"veicolo '{raw['id']}'"
    unknown = set(raw) - _TOP_LEVEL
    if unknown:
        raise ValueError(f"{where}: campi sconosciuti {sorted(unknown)}")
    if raw["powertrain"] not in POWERTRAINS:
        raise ValueError(f"{where}: alimentazione '{raw['powertrain']}' non valida (ammesse: {', '.join(POWERTRAINS)})")

    missing: list[str] = []

    price = _section(raw, "price", PRICE_FIELDS, where)
    _check_number(price.get("list_eur"), f"{where}: price.list_eur")
    for f in PRICE_FIELDS:
        if price.get(f) is None:
            missing.append(f"price.{f}")

    not_applicable = ("fuel_tank_l",) if raw["powertrain"] == "bev" else ("battery_usable_kwh", "battery_chemistry")
    for f in TECH_FIELDS:
        if raw.get(f) is None:
            if f not in not_applicable:
                missing.append(f)
        elif f in _NUMERIC_TECH:
            _check_number(raw[f], f"{where}: {f}")

    if raw["powertrain"] == "bev":
        rw = _section(raw, "real_world_wh_km", REAL_WORLD_FIELDS, where)
        for f in REAL_WORLD_FIELDS:
            _check_number(rw.get(f), f"{where}: real_world_wh_km.{f}")
            if rw.get(f) is None:
                missing.append(f"real_world_wh_km.{f}")
        if raw.get("wltp") is None:
            missing.append("wltp")
        if raw.get("wltp_l_100km") is not None:
            raise ValueError(f"{where}: un'elettrica non ha consumi in l/100 km")
    else:
        wltp = _section(raw, "wltp_l_100km", WLTP_PHASES, where)
        for f in WLTP_PHASES:
            _check_number(wltp.get(f), f"{where}: wltp_l_100km.{f}")
            if wltp.get(f) is None:
                missing.append(f"wltp_l_100km.{f}")
        if raw.get("real_world_wh_km") is not None:
            raise ValueError(f"{where}: i consumi in Wh/km valgono solo per le elettriche")

    kinds = _section(raw, "kinds", KIND_GROUPS, where)
    for g, k in kinds.items():
        if k is not None and k not in ("misurato", "dichiarato", "stimato"):
            raise ValueError(f"{where}: kinds.{g} '{k}' non valido (misurato, dichiarato, stimato)")

    for f in QUALITY_FIELDS + IMAGE_FIELDS:
        if raw.get(f) in (None, "", []):
            missing.append(f)
    return CatalogEntry(data=raw, missing=tuple(missing))


def _section(raw, name: str, allowed: tuple[str, ...], where: str) -> Mapping:
    value = raw.get(name)
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{where}: '{name}' deve essere un elenco di campi")
    unknown = set(value) - set(allowed)
    if unknown:
        raise ValueError(f"{where}: campi sconosciuti in {name}: {sorted(unknown)}")
    return value


def _check_number(value, where: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value) or value < 0:
        raise ValueError(f"{where}: atteso un numero non negativo, ricevuto {value!r}")


# ---------------------------------------------------------------------------
# Consumi per classe di strada (§5.4)
# ---------------------------------------------------------------------------

def road_class_consumption(entry: CatalogEntry, params: Parameters) -> RoadClassConsumption:
    """Consumi del catalogo riportati alle tre classi di strada.

    Elettrica (Wh/km alla batteria → kWh/100 km):
        urbano = city, autostrada = highway, extraurbano = city + e · (highway − city)
    Termica (fasi WLTP):
        urbano = media delle fasi low e medium pesata sulle loro distanze,
        extraurbano = high, autostrada = extra_high;
        con il solo combinato, lo stesso valore per le tre classi (con avviso).
    """
    if entry.is_electric:
        rw = entry.get("real_world_wh_km") or {}
        e = params.value("model.extra_interp")
        mild = _ev_classes(rw.get("city_mild"), rw.get("highway_mild"), e, entry, "mite")
        cold = None
        if rw.get("city_cold") is not None and rw.get("highway_cold") is not None:
            cold = _ev_classes(rw["city_cold"], rw["highway_cold"], e, entry, "freddo")
        return RoadClassConsumption(mild=mild, cold=cold)

    wltp = entry.get("wltp_l_100km") or {}
    phases = [wltp.get(p) for p in ("low", "medium", "high", "extra_high")]
    if all(v is not None for v in phases):
        low, medium, high, extra_high = phases
        d_low = params.value("model.wltc_low_distance_km")
        d_medium = params.value("model.wltc_medium_distance_km")
        urban = (d_low * low + d_medium * medium) / (d_low + d_medium)
        return RoadClassConsumption(mild={"urban": urban, "extra": high, "highway": extra_high})
    combined = wltp.get("combined")
    if combined is not None:
        return RoadClassConsumption(mild={k: combined for k in ROAD_CLASSES}, notes=(NOTE_COMBINED_ONLY,))
    raise MissingDataError(f"consumo WLTP mancante per {entry.display_name}")


def _ev_classes(city, highway, e: float, entry: CatalogEntry, label: str) -> dict[str, float]:
    if city is None or highway is None:
        raise MissingDataError(f"consumo reale ({label}) mancante per {entry.display_name}")
    city_kwh, highway_kwh = city / 10.0, highway / 10.0      # Wh/km → kWh/100 km
    return {"urban": city_kwh, "extra": city_kwh + e * (highway_kwh - city_kwh), "highway": highway_kwh}
