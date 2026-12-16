"""I due divari del file del 16/12/2026 (autonomia e costi). Funzioni pure.

Le risposte sui divari non entrano mai nel verdetto: servono solo a fare le domande e a mostrare i divari.
"""
from __future__ import annotations

from typing import Optional


def real_range_km(battery_kwh: Optional[float], kwh_per_100km: Optional[float]) -> Optional[float]:
    """Autonomia reale con la batteria piena: capacità utile divisa per il consumo alla batteria.

    Si usa il consumo in autostrada con clima mite, perché il viaggio più lungo è di solito in autostrada.
    Senza uno dei due dati restituisce None: il sito non mostra un numero inventato.
    """
    if battery_kwh is None or kwh_per_100km is None or battery_kwh <= 0 or kwh_per_100km <= 0:
        return None
    return battery_kwh / kwh_per_100km * 100.0


def bill_bands(params, prefix: str) -> list[dict]:
    """Fasce suggerite per «Indovina il conto», lette da parameters.yaml (`bias.<prefix>_1`, `_2`, ...)."""
    out, i = [], 1
    while True:
        key = f"bias.{prefix}_{i}"
        try:
            spec = params.spec(key)
        except KeyError:
            return out
        out.append({"key": key, "min": spec.min, "base": spec.base, "max": spec.max})
        i += 1
