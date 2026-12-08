"""Tracce GPS per la validazione (lista del 4/12, F1).

Legge una traccia GPX o CSV, calcola i km percorsi e li divide per tipo di strada in base alla velocità
media di ogni tratto. Le soglie stanno in data/parameters.yaml (gruppo `validation`), non qui.
Serve al gruppo per confrontare i km dichiarati nell'intervista con quelli misurati (docs/validazione/).

Formato CSV: intestazione con almeno `time`, `lat`, `lon` (tempo ISO 8601 o secondi).
"""
from __future__ import annotations

import csv
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Sequence, Union

EARTH_RADIUS_KM = 6371.0088   # raggio medio IUGG


@dataclass(frozen=True)
class Point:
    t: float        # secondi
    lat: float
    lon: float


def haversine_km(a: Point, b: Point) -> float:
    """Distanza sul cerchio massimo tra due punti, in km."""
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def _time(value: str) -> float:
    value = value.strip()
    try:
        return float(value)
    except ValueError:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def read_gpx(path: Union[str, Path]) -> list[Point]:
    root = ET.parse(path).getroot()
    out = []
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] != "trkpt":
            continue
        t = next((c.text for c in el if c.tag.rsplit("}", 1)[-1] == "time"), None)
        if t is None:
            raise ValueError("punto GPX senza tempo: servono i tempi per la velocità")
        out.append(Point(_time(t), float(el.get("lat")), float(el.get("lon"))))
    return out


def read_csv(path: Union[str, Path]) -> list[Point]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or not {"time", "lat", "lon"} <= set(rows[0]):
        raise ValueError("il CSV deve avere le colonne time, lat, lon")
    return [Point(_time(r["time"]), float(r["lat"]), float(r["lon"])) for r in rows]


def read_track(path: Union[str, Path]) -> list[Point]:
    suffix = Path(path).suffix.lower()
    if suffix == ".gpx":
        return read_gpx(path)
    if suffix == ".csv":
        return read_csv(path)
    raise ValueError(f"formato non riconosciuto: {suffix} (attesi .gpx o .csv)")


def road_class(speed_kmh: float, urban_max: float, highway_min: float) -> str:
    if speed_kmh <= urban_max:
        return "urban"
    if speed_kmh > highway_min:
        return "highway"
    return "extra"


def summarize(points: Sequence[Point], urban_max: float, highway_min: float, max_gap_s: float,
              days: Optional[float] = None, window_s: float = 0.0) -> dict:
    """km totali e per tipo di strada; i tratti con una pausa più lunga di `max_gap_s` non si contano.

    La velocità per decidere il tipo di strada è la media su finestre di almeno `window_s` secondi
    (validazione del 5–6/12: il singolo punto ha picchi fino a 270 km/h dovuti ai tempi registrati).
    Con `window_s` = 0 si usa ogni tratto tra due punti.
    `days` è il numero di giorni che la traccia rappresenta (per l'estensione all'anno); se manca si usa
    l'intervallo tra il primo e l'ultimo punto, arrotondato per eccesso al giorno.
    """
    pts = sorted(points, key=lambda p: p.t)
    km = {"urban": 0.0, "extra": 0.0, "highway": 0.0}
    skipped = 0
    acc_d = acc_t = 0.0

    def flush():
        nonlocal acc_d, acc_t
        if acc_t > 0:
            km[road_class(acc_d / (acc_t / 3600), urban_max, highway_min)] += acc_d
        acc_d = acc_t = 0.0

    for a, b in zip(pts, pts[1:]):
        dt = b.t - a.t
        if dt <= 0 or dt > max_gap_s:
            skipped += 1
            flush()                       # una sosta chiude la finestra
            continue
        acc_d += haversine_km(a, b)
        acc_t += dt
        if acc_t >= window_s:
            flush()
    flush()
    total = sum(km.values())
    if days is None and len(pts) >= 2:
        days = max(1.0, math.ceil((pts[-1].t - pts[0].t) / 86400))
    shares = {k: (v / total if total else 0.0) for k, v in km.items()}
    return {"km": total, "km_by_road": km, "shares": shares, "points": len(pts), "skipped_segments": skipped,
            "days": days, "km_per_year": total / days * 365 if days else None}


def underestimation(declared_km: float, measured_km: float) -> float:
    """Quota di km non dichiarati: (misurati − dichiarati) / misurati. Positiva se l'utente sottostima."""
    if measured_km <= 0:
        raise ValueError("km misurati nulli")
    return (measured_km - declared_km) / measured_km


def summarize_many(tracks: Iterable[Sequence[Point]], **kw) -> dict:
    pts = [p for tr in tracks for p in tr]
    return summarize(pts, **kw)
