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


# ── Fase 3 (file del 16/12): copertura, divari e profili ─────────────────────
# Approssimazioni dichiarate (il gruppo può cambiarle):
# - un viaggio della settimana tipo è il giro completo: andata e ritorno insieme se è A/R, senza ricaricare a
#   destinazione (chi va al lavoro di solito non ricarica lì); si ripete `volte a settimana · settimane dell'anno`;
# - un viaggio lungo (della settimana guidata o il «viaggio più lungo» della domanda) conta come due viaggi,
#   andata e ritorno, ciascuno della sua lunghezza: si suppone di ricaricare alla meta;
# - il «viaggio più lungo» si aggiunge ai viaggi lunghi della settimana anche se è già tra quelli (possibile doppio conto);
# - senza settimana tipo (modalità veloce) i viaggi di tutti i giorni non si conoscono: la copertura non si calcola.

def annual_trips(week_trips, long_trips, weeks_per_year: float, longest_km=None, longest_times=None) -> list[tuple]:
    """Viaggi annui come coppie (km senza ricaricare, volte l'anno)."""
    out = []
    for t in week_trips:
        dist = t.km * (2 if t.round_trip else 1)
        n = t.weekly_times * weeks_per_year
        if dist > 0 and n > 0:
            out.append((dist, n))
    for t in long_trips:
        legs = 2 if t.round_trip else 1
        if t.km > 0 and t.times_per_year > 0:
            out.append((t.km, t.times_per_year * legs))
    if longest_km and longest_times:
        out.append((float(longest_km), float(longest_times) * 2))
    return out


def usable_share(reserve, default_share: float) -> float:
    """Quota della batteria usata prima di cercare una colonnina: 1 − riserva dichiarata, o il valore del parametro."""
    if isinstance(reserve, (int, float)) and not isinstance(reserve, bool) and 0 <= reserve < 1:
        return 1.0 - float(reserve)
    return default_share


def coverage_share(trips, usable_km: Optional[float]) -> Optional[float]:
    """Quota dei viaggi annui che l'elettrica fa senza ricaricare: Σ volte con km ≤ autonomia utile / Σ volte."""
    if not usable_km or usable_km <= 0:
        return None
    total = sum(n for _, n in trips)
    if total <= 0:
        return None
    return sum(n for km, n in trips if km <= usable_km) / total


def gap_range(guess_out_of_10, coverage: Optional[float]) -> Optional[float]:
    """Divario autonomia = stima dell'utente − copertura calcolata, come quota (−0,3 = 3 viaggi su 10 in meno)."""
    if coverage is None or not isinstance(guess_out_of_10, (int, float)) or isinstance(guess_out_of_10, bool):
        return None
    return guess_out_of_10 / 10.0 - coverage


def gap_saving(guess_thermal, guess_electric, model_thermal, model_electric) -> Optional[float]:
    """Divario costi = risparmio percepito − risparmio del modello (energia annua, €/anno)."""
    vals = (guess_thermal, guess_electric, model_thermal, model_electric)
    if any(v is None or isinstance(v, bool) or not isinstance(v, (int, float)) for v in vals):
        return None
    return (guess_thermal - guess_electric) - (model_thermal - model_electric)


def band_value(bands: list[dict], index):
    """Valore di una fascia scelta (il centro, `base`); None per «Non so» o indice fuori elenco."""
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(bands):
        return None
    return bands[index]["base"]


def _state(gap: Optional[float], threshold: float) -> Optional[str]:
    if gap is None:
        return None
    if gap < -threshold:
        return "sottostima"
    if gap > threshold:
        return "sovrastima"
    return "entro"


PROFILES = {
    ("sottostima", "sottostima"): "freno_doppio",
    ("sottostima", "entro"): "freno_autonomia",
    ("entro", "sottostima"): "freno_costi",
    ("entro", "entro"): "stime_realistiche",
}


# Decisione del gruppo del 17/12: per ora solo il divario sull'autonomia; il divario sui costi è uno sviluppo
# futuro (con prezzi realistici della ricarica pubblica il risparmio sull'energia è spesso piccolo o negativo).
RANGE_PROFILES = {"sottostima": "freno_autonomia", "entro": "stime_realistiche"}


def classify_range_profile(g_range: Optional[float], range_threshold: float) -> dict:
    """Profilo dal solo divario sull'autonomia. Sovrastima oltre soglia o divario mancante: None (non si mostra)."""
    sr = _state(g_range, range_threshold)
    return {"profile": RANGE_PROFILES.get(sr), "range_state": sr, "saving_state": None}


def classify_profile(g_range: Optional[float], g_saving: Optional[float], range_threshold: float,
                     saving_threshold: float) -> dict:
    """Profilo dalla tabella del 16/12. Senza uno dei due divari, o con una sovrastima oltre soglia (non prevista
    dalla tabella), il profilo è None e il sito non lo mostra."""
    sr, ss = _state(g_range, range_threshold), _state(g_saving, saving_threshold)
    return {"profile": PROFILES.get((sr, ss)), "range_state": sr, "saving_state": ss}


# ── Fase 4: rapporto per la pagina «Come è stato calcolato» ──────────────────

def trip_groups(trips, usable_km: Optional[float]) -> list[dict]:
    """Tipi di viaggio (km e volte l'anno) ordinati dal più corto, con «fatto senza ricaricare» sì/no."""
    merged: dict[float, float] = {}
    for km, n in trips:
        merged[round(km, 1)] = merged.get(round(km, 1), 0.0) + n
    return [{"km": km, "times": n, "covered": bool(usable_km) and km <= usable_km} for km, n in sorted(merged.items())]


def bias_report(*, trips, range_km, reserve, default_share, range_guess, bill_thermal, bill_electric,
                fuel_bands, power_bands, model_thermal, model_electric, range_threshold, saving_threshold) -> dict:
    """Divari, profilo e dati per i due moduli. Ogni parte manca (None) se manca una risposta o un dato."""
    share = usable_share(reserve, default_share)
    usable = range_km * share if range_km else None
    cov = coverage_share(trips, usable) if trips else None
    g_range = gap_range(range_guess, cov)
    guess_t, guess_e = band_value(fuel_bands, bill_thermal), band_value(power_bands, bill_electric)
    g_saving = gap_saving(guess_t, guess_e, model_thermal, model_electric)
    # senza le risposte sul conto (oggi il sito non le chiede) il profilo viene dal solo divario sull'autonomia
    prof = (classify_range_profile(g_range, range_threshold) if g_saving is None
            else classify_profile(g_range, g_saving, range_threshold, saving_threshold))
    return {
        "range": None if g_range is None else {
            "guess": range_guess, "covered_of_10": round(cov * 10), "coverage": cov, "gap": g_range,
            "state": prof["range_state"], "range_km": range_km, "usable_km": usable, "usable_share": share,
            "trips": trip_groups(trips, usable)},
        "costs": None if g_saving is None else {
            "guess": {"thermal": guess_t, "electric": guess_e,
                      "thermal_band": fuel_bands[bill_thermal], "electric_band": power_bands[bill_electric]},
            "model": {"thermal": model_thermal, "electric": model_electric},
            "gap": g_saving, "state": prof["saving_state"]},
        "profile": prof["profile"],
    }
