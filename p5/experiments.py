"""Esperimenti comportamentali e domande a coppie (richiesta del 13/12, §3.2 e §3.2bis).

Funzioni pure. Nessuna di queste cambia il verdetto: servono a misurare, solo con il consenso dell'utente.

- Assegnazione ai bracci: hash dell'identificativo di sessione con un seme fisso; si registra solo il braccio.
- Coppia episodio → stima: valore ricavato dall'episodio, valore finale scelto dall'utente, se l'ha modificato e di
  quanto (delta = finale − ricavato). Il valore usato dal modello è sempre quello dell'utente.
- Scarto sul pareggio: (stima dell'utente − D*) / D*.
- Analisi: differenza delle medie tra due bracci con intervallo per ricampionamento (bootstrap), sempre con il numero
  di partecipanti; i gruppi con meno di `min_group` persone non si mostrano.
- Controlli di qualità: sessioni troppo rapide, km impossibili.
"""
from __future__ import annotations

import hashlib
import random
import statistics
from typing import Mapping, Optional, Sequence


def assign_arm(session_id: str, experiment: str, arms: Sequence[str], seed: int) -> str:
    """Braccio dell'esperimento per una sessione: sha256(seme | esperimento | sessione) modulo il numero di bracci."""
    if not arms:
        raise ValueError("servono bracci")
    if not session_id:
        raise ValueError("serve un identificativo di sessione")
    digest = hashlib.sha256(f"{seed}|{experiment}|{session_id}".encode("utf-8")).digest()
    return arms[int.from_bytes(digest[:8], "big") % len(arms)]


def episode_pair(derived: Optional[float], final: Optional[float]) -> dict:
    """Coppia episodio → stima: ricavato, finale, modificato, delta (finale − ricavato)."""
    if derived is None or final is None:
        return {"derived": derived, "final": final, "modified": None, "delta": None}
    delta = float(final) - float(derived)
    return {"derived": float(derived), "final": float(final), "modified": abs(delta) > 1e-9, "delta": delta}


def km_from_episode(week_km: float, weeks_per_year: float) -> float:
    """km annui ricavati dall'ultima settimana: km della settimana · settimane utili."""
    if week_km < 0 or weeks_per_year <= 0:
        raise ValueError("km della settimana non negativi e settimane positive")
    return week_km * weeks_per_year


def breakeven_gap(guess_km: Optional[float], d_star: Optional[float]) -> Optional[float]:
    """Scarto relativo della scommessa: (stima − D*) / D*; None se manca uno dei due o D* non è positivo."""
    if guess_km is None or d_star is None or d_star <= 0:
        return None
    return (float(guess_km) - float(d_star)) / float(d_star)


def quality_flags(duration_s: Optional[float], annual_km: Optional[float], *, min_duration_s: float,
                  max_annual_km: float) -> list[str]:
    """Segnali di qualità di una risposta: troppo rapida, km impossibili."""
    flags = []
    if duration_s is not None and duration_s < min_duration_s:
        flags.append("troppo_rapida")
    if annual_km is not None and (annual_km < 0 or annual_km > max_annual_km):
        flags.append("km_impossibili")
    return flags


def bootstrap_diff(a: Sequence[float], b: Sequence[float], *, n: int, seed: int, level: float = 0.90) -> dict:
    """Differenza delle medie (b − a) con intervallo di ricampionamento al livello dato."""
    from .risk import percentile
    if not a or not b:
        raise ValueError("servono valori in entrambi i gruppi")
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        sa = [a[rng.randrange(len(a))] for _ in a]
        sb = [b[rng.randrange(len(b))] for _ in b]
        diffs.append(statistics.fmean(sb) - statistics.fmean(sa))
    tail = (1.0 - level) / 2.0
    return {"diff": statistics.fmean(b) - statistics.fmean(a), "low": percentile(diffs, tail),
            "high": percentile(diffs, 1.0 - tail), "n_a": len(a), "n_b": len(b), "level": level}


def summary_if_enough(values: Sequence[float], min_group: int) -> Optional[dict]:
    """Mediana e numero di persone, solo se le persone sono almeno `min_group`; altrimenti niente."""
    vals = [float(v) for v in values if v is not None]
    if len(vals) < min_group:
        return None
    return {"n": len(vals), "median": statistics.median(vals)}


def by_arm(rows: Sequence[Mapping], arm_key: str, value_key: str, min_group: int) -> dict:
    """Mediana per braccio, mostrando solo i bracci con almeno `min_group` persone."""
    groups: dict = {}
    for r in rows:
        arm, v = (r.get("arms") or {}).get(arm_key), r.get(value_key)
        if arm is not None and v is not None:
            groups.setdefault(arm, []).append(v)
    out = {}
    for arm, vals in sorted(groups.items()):
        s = summary_if_enough(vals, min_group)
        if s:
            out[arm] = s
    return out
