"""Prova pilota (file del 16/12, fase 5): i campi che si salvano con il consenso e l'aggregato per gruppi.

Funzioni pure. Il salvataggio è in `web/contrib.py`, l'export in `scripts/export_pilota.py`.
I valori ammessi (fasce d'età, tipi di zona) sono in `data/privacy.yaml`, non qui.
"""
from __future__ import annotations

import statistics
from typing import Any, Iterable, Mapping, Optional, Sequence

TYRE = ("solo", "youtube", "aiuto")


def _num(v: Any, lo: float, hi: float) -> Optional[float]:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None


def _int(v: Any, lo: int, hi: int) -> Optional[int]:
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else None


def clean_guesses(d: Any, n_fuel: int, n_power: int) -> dict:
    """Le tre stime (viaggi su 10, fascia carburante, fascia elettricità), scartando valori fuori scala."""
    d = d if isinstance(d, Mapping) else {}
    return {"range_guess": _int(d.get("range_guess"), 0, 10),
            "bill_thermal": _int(d.get("bill_thermal"), 0, n_fuel - 1),
            "bill_electric": _int(d.get("bill_electric"), 0, n_power - 1)}


def clean_demo(demo: Any, options: Mapping[str, Sequence[str]]) -> dict:
    """Due fasce larghe, solo tra i valori ammessi."""
    demo = demo if isinstance(demo, Mapping) else {}
    return {k: demo.get(k) if demo.get(k) in allowed else None for k, allowed in options.items()}


def pilot_fields(bias: Any, tyre: Any, *, n_fuel: int, n_power: int, report_pre: Optional[dict],
                 report_post: Optional[dict], winner: Optional[str]) -> dict:
    """I soli campi della fase 5. `pre` = prima dei moduli, `post` = seconda stima (se fatta)."""
    b = bias if isinstance(bias, Mapping) else {}
    pre = clean_guesses(b.get("pre") or b, n_fuel, n_power)
    post = clean_guesses(b.get("post"), n_fuel, n_power)

    def gaps(rep: Optional[dict]) -> dict:
        rep = rep or {}
        return {"range": (rep.get("range") or {}).get("gap"), "saving": (rep.get("costs") or {}).get("gap")}

    rng = (report_pre or {}).get("range") or {}
    return {
        "tyre_self_efficacy": tyre if tyre in TYRE else None,
        "longest_km": _num(b.get("longest_km"), 0, 5000),
        "longest_times": _num(b.get("longest_times"), 0, 365),
        "reserve": b.get("reserve") if b.get("reserve") in (0.1, 0.2, 0.3, 0.4) else None,
        "range_km": _num(b.get("range_guess_km"), 0, 2000),
        "coverage": rng.get("coverage"),
        "pre": pre, "post": post,
        "gap_pre": gaps(report_pre), "gap_post": gaps(report_post) if report_post else {"range": None, "saving": None},
        "profile": (report_pre or {}).get("profile"),
        "verdict_winner": winner if winner in ("thermal", "electric") else None,
    }


# ── Righe piatte e aggregato ────────────────────────────────────────────────

def flat_row(rec: Mapping) -> dict:
    """Una riga per persona con i campi della prova pilota (per l'export completo, fuori dal repository)."""
    p, d = rec.get("pilot") or {}, rec.get("demo") or {}
    pre, post = p.get("pre") or {}, p.get("post") or {}
    gpre, gpost = p.get("gap_pre") or {}, p.get("gap_post") or {}
    return {
        "age_band": d.get("age_band"), "zone": d.get("zone"), "region": rec.get("region"),
        "tyre_self_efficacy": p.get("tyre_self_efficacy"), "reserve": p.get("reserve"),
        "longest_km": p.get("longest_km"), "longest_times": p.get("longest_times"),
        "range_km": p.get("range_km"), "coverage": p.get("coverage"),
        "range_guess_pre": pre.get("range_guess"), "range_guess_post": post.get("range_guess"),
        "bill_thermal_pre": pre.get("bill_thermal"), "bill_thermal_post": post.get("bill_thermal"),
        "bill_electric_pre": pre.get("bill_electric"), "bill_electric_post": post.get("bill_electric"),
        "gap_range_pre": gpre.get("range"), "gap_range_post": gpost.get("range"),
        "gap_saving_pre": gpre.get("saving"), "gap_saving_post": gpost.get("saving"),
        "electric": (rec.get("cars") or {}).get("electric"),
        "profile": p.get("profile"), "verdict_winner": p.get("verdict_winner") or (rec.get("verdict") or {}).get("winner"),
        "quality_flags": ";".join(rec.get("quality") or []),
    }


GROUP_BY = ("tutti", "profile", "age_band", "zone", "tyre_self_efficacy", "reserve", "verdict_winner")
MEASURES = ("gap_range_pre", "gap_range_post", "gap_saving_pre", "gap_saving_post")


def _median(vals: Iterable) -> Optional[float]:
    v = [float(x) for x in vals if x is not None]
    return statistics.median(v) if v else None


def aggregate(rows: Sequence[Mapping], min_group: int, group_by: Sequence[str] = GROUP_BY) -> list[dict]:
    """Per ogni variabile e ogni suo valore: persone e mediane dei divari. I gruppi con meno di `min_group`
    persone non compaiono (con `min_group` = 1 compaiono tutti, per l'export interno)."""
    out = []
    for dim in group_by:
        groups: dict = {}
        for r in rows:
            key = "tutti" if dim == "tutti" else r.get(dim)
            if key is not None:
                groups.setdefault(key, []).append(r)
        for key in sorted(groups, key=str):
            g = groups[key]
            if len(g) < min_group:
                continue
            row = {"variabile": dim, "gruppo": key, "persone": len(g),
                   "con_seconda_stima": sum(1 for r in g if r.get("range_guess_post") is not None
                                            or r.get("bill_thermal_post") is not None)}
            for m in MEASURES:
                row[f"mediana_{m}"] = _median(r.get(m) for r in g)
            out.append(row)
    return out


# ── Vista aggregata di dimostrazione (fase 5, ultimo punto) ─────────────────

PROFILE_ORDER = ("freno_doppio", "freno_autonomia", "freno_costi", "stime_realistiche", None)


def _mean(vals: Iterable) -> Optional[float]:
    v = [float(x) for x in vals if x is not None]
    return sum(v) / len(v) if v else None


def _moved(rows: Sequence[Mapping], key: str) -> dict:
    """Chi ha rifatto la stima: quanti l'hanno cambiata e quanti si sono avvicinati al valore calcolato."""
    both = [r for r in rows if r.get(f"{key}_pre") is not None and r.get(f"{key}_post") is not None]
    return {"rifatte": len(both),
            "cambiate": sum(1 for r in both if r[f"{key}_post"] != r[f"{key}_pre"]),
            "piu_vicine": sum(1 for r in both if abs(r[f"{key}_post"]) < abs(r[f"{key}_pre"]))}


def _summary(rows: Sequence[Mapping]) -> dict:
    return {"persone": len(rows),
            "profili": {str(k): sum(1 for r in rows if r.get("profile") == k) for k in PROFILE_ORDER},
            "media_gap_range": _mean(r.get("gap_range_pre") for r in rows),
            "media_gap_saving": _mean(r.get("gap_saving_pre") for r in rows),
            "sottostima_autonomia": sum(1 for r in rows if r.get("profile") in ("freno_doppio", "freno_autonomia")),
            "sottostima_costi": sum(1 for r in rows if r.get("profile") in ("freno_doppio", "freno_costi"))}


def _groups(rows: Sequence[Mapping], key: str, min_group: int) -> list[dict]:
    groups: dict = {}
    for r in rows:
        if r.get(key) is not None:
            groups.setdefault(r[key], []).append(r)
    return [{"gruppo": k, **_summary(g)} for k, g in sorted(groups.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))
            if len(g) >= min_group]


def pilot_view(rows: Sequence[Mapping], min_group: int) -> Optional[dict]:
    """Solo conteggi e medie di gruppo. Sotto `min_group` persone in totale non si mostra niente; negli incroci
    compaiono solo i gruppi con almeno `min_group` persone. Nessuna riga singola esce da qui."""
    if len(rows) < min_group:
        return None
    return {**_summary(rows),
            "spostate": {"autonomia": _moved(rows, "gap_range"), "costi": _moved(rows, "gap_saving")},
            "per_gomma": _groups(rows, "tyre_self_efficacy", min_group),
            "per_eta": _groups(rows, "age_band", min_group),
            "concessionario": {"per_zona": _groups(rows, "zone", min_group),
                               "per_auto": _groups(rows, "electric", min_group)}}


def example_rows(n: int, seed: int, *, ages: Sequence[str], zones: Sequence[str], cars: Sequence[str],
                 range_threshold: float, saving_threshold: float) -> list[dict]:
    """Righe INVENTATE per mostrare la vista prima che ci siano risposte vere. Non sono dati: la pagina lo dice."""
    import random
    from p5.bias import classify_profile
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        g_r = rng.choice([-6, -5, -4, -3, -3, -2, -1, 0, 0, 1]) / 10
        g_s = float(rng.choice([-600, -450, -300, -300, -150, 0, 0, 100, 250]))
        moved = rng.random() < 0.7
        out.append({**flat_row({}), "age_band": rng.choice(ages), "zone": rng.choice(zones), "electric": rng.choice(cars),
                    "tyre_self_efficacy": rng.choice(TYRE), "gap_range_pre": g_r, "gap_saving_pre": g_s,
                    "gap_range_post": round(g_r * rng.choice([0, 0.5, 1]), 1) if moved else None,
                    "gap_saving_post": g_s * rng.choice([0.5, 1]) if moved else None,
                    "profile": classify_profile(g_r, g_s, range_threshold, saving_threshold)["profile"]})
    return out
