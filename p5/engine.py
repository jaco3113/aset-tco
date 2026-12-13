"""Pannello «Motore» per la presentazione (richiesta del 13/12, §5): solo calcoli veri.

Funzioni pure. La traccia degli scenari è la stessa di `confidence` (stesse variabili, stesso ordine, stesso seme):
la curva di convergenza all'ultimo campione coincide con la confidenza mostrata nell'intervista.
"""
from __future__ import annotations

import random
from typing import Optional, Sequence

from .experience import InterviewState, delta, winner


def scenario_trace(state: InterviewState, n: int, seed: int) -> list[Optional[float]]:
    """Δ = TCO_E − TCO_T di ciascuno degli `n` scenari, nell'ordine di estrazione; None se lo scenario non è valido."""
    if n < 1:
        raise ValueError("servono almeno un campione")
    uncertain = sorted(k for k, r in state.ranges.items() if k not in state.answered and r.max > r.min)
    rng = random.Random(seed)
    out: list[Optional[float]] = []
    for _ in range(n):
        sample = {k: rng.triangular(state.ranges[k].min, state.ranges[k].max, state.ranges[k].base) for k in uncertain}
        try:
            out.append(delta(state, sample))
        except ValueError:
            out.append(None)
    return out


def convergence(trace: Sequence[Optional[float]], base_winner: str) -> list[float]:
    """Confidenza dopo 1, 2, …, n scenari: quota di scenari validi con lo stesso vincitore del caso base
    (gli scenari non validi contano come «il verdetto non regge», come in `confidence`)."""
    out, same = [], 0
    for i, d in enumerate(trace, start=1):
        same += d is not None and winner(d) == base_winner
        out.append(same / i)
    return out


def engine_summary(state: InterviewState, n: int, seed: int) -> dict:
    """Tutto ciò che il pannello disegna per la coppia: Δ base, traccia, curva, confidenza finale."""
    base = delta(state)
    uncertain = [k for k, r in state.ranges.items() if k not in state.answered and r.max > r.min]
    if not uncertain:
        return {"delta": base, "winner": winner(base), "trace": [], "curve": [], "confidence": 1.0, "n": 0,
                "seed": seed, "uncertain": []}
    trace = scenario_trace(state, n, seed)
    curve = convergence(trace, winner(base))
    return {"delta": base, "winner": winner(base), "trace": trace, "curve": curve, "confidence": curve[-1], "n": n,
            "seed": seed, "uncertain": sorted(uncertain)}
