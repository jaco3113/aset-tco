"""Versioni di un modello dai dati aperti RDW (Motorizzazione dei Paesi Bassi), per compilare il catalogo.

Due dataset di pubblico dominio collegati dalla targa (`kenteken`):
- «Gekentekende_voertuigen» (m9d7-ebf2): marca, nome commerciale, omologazione, variante, versione, massa;
- «Gekentekende_voertuigen_brandstof» (8ys7-d773): alimentazione, potenza, consumi e autonomia WLTP.

Le auto immatricolate sono raggruppate per versione omologata (omologazione + variante + versione). Per ogni
versione si riporta la mediana dei valori WLTP delle auto immatricolate e l'intervallo minimo–massimo, perché
auto della stessa versione con accessori diversi hanno valori WLTP individuali diversi. I valori sono
**dichiarati** (omologazione), non misurati su strada. Le versioni da tenere le sceglie il gruppo.
"""
from __future__ import annotations

import re
from statistics import median
from typing import Iterable, Mapping, Optional

SOURCE = "RDW Open Data, Gekentekende voertuigen e brandstof (pubblico dominio)"

# Alimentazioni RDW → alimentazioni del catalogo. Le ibride plug-in non sono nel modello: restano fuori.
_FUEL = {"Benzine": "petrol", "Diesel": "diesel", "Elektriciteit": "electric"}


def _num(value) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None


def powertrain(fuels: Iterable[Mapping]) -> Optional[str]:
    """Alimentazione del catalogo dalle righe carburante di un'auto; None se il modello non la tratta."""
    kinds = {_FUEL.get(f.get("brandstof_omschrijving")) for f in fuels}
    hybrid = {str(f.get("klasse_hybride_elektrisch_voertuig") or "").upper() for f in fuels} - {""}
    if kinds == {"electric"}:
        return "bev"
    if "OVC-HEV" in hybrid:
        return None                                    # ibrida plug-in: non prevista
    if kinds == {"petrol"}:
        return "ice_hybrid_full" if "NOVC-HEV" in hybrid else "ice_petrol"
    if kinds == {"diesel"}:
        return "ice_hybrid_full" if "NOVC-HEV" in hybrid else "ice_diesel"
    if kinds == {"petrol", "electric"} and "OVC-HEV" not in hybrid:
        return "ice_hybrid_full"
    return None


def _first(fuels: Iterable[Mapping], key: str) -> Optional[float]:
    for f in fuels:
        v = _num(f.get(key))
        if v is not None:
            return v
    return None


def _stats(values: list) -> tuple[Optional[float], Optional[float], Optional[float]]:
    xs = [v for v in values if v is not None]
    if not xs:
        return None, None, None
    return median(xs), min(xs), max(xs)


def group_versions(vehicles: Iterable[Mapping], fuels: Iterable[Mapping]) -> list[dict]:
    """Raggruppa le auto immatricolate per versione omologata; mediana e intervallo dei valori WLTP."""
    by_plate: dict[str, list] = {}
    for f in fuels:
        by_plate.setdefault(f["kenteken"], []).append(f)
    groups: dict[tuple, dict] = {}
    for v in vehicles:
        fs = by_plate.get(v["kenteken"], [])
        pt = powertrain(fs)
        if pt is None:
            continue
        # stessa variante e versione con omologazioni aggiornate: una sola voce, omologazioni elencate
        key = (v.get("merk"), v.get("handelsbenaming"), v.get("variant"), v.get("uitvoering"), pt)
        g = groups.setdefault(key, {"plates": 0, "fuel": [], "wh": [], "range": [], "kw": [], "mass": [], "dates": [],
                                    "approvals": set()})
        g["plates"] += 1
        g["approvals"].add(v.get("typegoedkeuringsnummer") or "")
        g["fuel"].append(_first(fs, "brandstof_verbruik_gecombineerd_wltp"))
        g["wh"].append(_first(fs, "elektrisch_verbruik_enkel_elektrisch_wltp"))
        g["range"].append(_first(fs, "actie_radius_enkel_elektrisch_wltp"))
        g["kw"].append(_first(fs, "netto_max_vermogen_elektrisch") if pt == "bev" else _first(fs, "nettomaximumvermogen"))
        g["mass"].append(_num(v.get("massa_rijklaar")))
        g["dates"].append(v.get("datum_eerste_toelating"))
    out = []
    for (brand, model, variant, version, pt), g in groups.items():
        fuel, wh, rng = _stats(g["fuel"]), _stats(g["wh"]), _stats(g["range"])
        dates = sorted(d for d in g["dates"] if d)
        out.append({
            "brand": brand, "model": model, "approval": ", ".join(sorted(a for a in g["approvals"] if a)), "variant": variant, "version": version,
            "powertrain": pt, "plates": g["plates"],
            "wltp_l_100km": fuel, "wltp_wh_km": wh, "wltp_range_km": rng,
            "power_kw": _stats(g["kw"])[0], "mass_kg": _stats(g["mass"])[0],
            "first_registration": (dates[0], dates[-1]) if dates else (None, None),
        })
    return sorted(out, key=lambda r: (-r["plates"], str(r["variant"]), str(r["version"])))


def _slug(*parts) -> str:
    return re.sub(r"[^a-z0-9]+", "_", " ".join(str(p) for p in parts if p).lower()).strip("_")


def _fmt(x: Optional[float], digits: int = 1) -> str:
    if x is None:
        return ""
    r = round(x, digits)
    return str(int(r)) if float(r).is_integer() else str(r)


def _spread(stats: tuple, unit: str) -> str:
    mid, lo, hi = stats
    if mid is None or lo == hi:
        return ""
    return f"{lo:g}–{hi:g} {unit}"


def model_name(brand: Optional[str], model: Optional[str]) -> str:
    """Nome del modello senza la marca davanti, come a volte lo scrive RDW («FIAT 500» → «500»)."""
    b, m = str(brand or "").strip(), str(model or "").strip()
    return m[len(b):].strip() if b and m.upper().startswith(b.upper() + " ") else m


def to_catalog_rows(versions: Iterable[Mapping], date: str) -> list[dict]:
    """Righe per il CSV del catalogo (scripts/importa_catalogo.py). Prezzo, segmento e carrozzeria restano vuoti."""
    rows = []
    for v in versions:
        bev = v["powertrain"] == "bev"
        spread = _spread(v["wltp_wh_km"], "Wh/km") if bev else _spread(v["wltp_l_100km"], "l/100 km")
        notes = [f"RDW: {v['plates']} auto immatricolate, omologazione {v['approval']}",
                 f"versione RDW {v['variant']} {v['version']}: indicare il nome commerciale italiano"]
        if spread:
            notes.append(f"valori WLTP individuali {spread}, qui la mediana")
        if v["powertrain"] == "ice_hybrid_full":
            notes.append("ibrida: verificare se mild o full")
        rows.append({
            "id": _slug(v["brand"], model_name(v["brand"], v["model"]), v["variant"], v["version"]),
            "brand": str(v["brand"] or "").title(), "model": model_name(v["brand"], v["model"]).title(),
            "version": f"{v['variant']} {v['version']}".strip(), "powertrain": v["powertrain"],
            "power_kw": _fmt(v["power_kw"], 0), "mass_kg": _fmt(v["mass_kg"], 0),
            "tech.source": SOURCE, "tech.date": date, "tech.kind": "dichiarato",
            "wltp_l_100km.combined": "" if bev else _fmt(v["wltp_l_100km"][0]),
            "wltp.combined_wh_km": _fmt(v["wltp_wh_km"][0], 0) if bev else "",
            "wltp.range_km": _fmt(v["wltp_range_km"][0], 0) if bev else "",
            "consumption.source": SOURCE, "consumption.date": date, "consumption.kind": "dichiarato",
            "notes": "; ".join(notes),
        })
    return rows


HYBRIDS = ("ice_hybrid_mild", "ice_hybrid_full")


def pick_version(versions: Iterable[Mapping], names: Iterable[str], powertrain: str) -> Optional[Mapping]:
    """La versione più immatricolata di un modello con l'alimentazione voluta; None se non c'è.

    RDW non distingue ibride mild e full (entrambe NOVC-HEV): per un'ibrida voluta si accetta l'ibrida RDW e la
    classificazione mild/full resta quella della selezione, da verificare.
    """
    wanted = {n.upper() for n in names}
    rdw_pt = "ice_hybrid_full" if powertrain in HYBRIDS else powertrain
    ok = [v for v in versions if v["powertrain"] == rdw_pt and model_name(v["brand"], v["model"]).upper() in wanted]
    return max(ok, key=lambda v: (v["plates"], str(v["variant"]), str(v["version"]))) if ok else None
