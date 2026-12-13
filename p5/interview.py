"""Dall'intervista allo stato del modello (specifica v3, §9.3 e §9.9).

Ogni domanda corrisponde a una o più variabili di `InterviewState`. Una risposta data le fissa
(variabile «risposta»); una domanda non ancora fatta o con risposta «non so» lascia la variabile
incerta, con il profilo tipo come valore base e l'intervallo di `profiles.yaml` (che riduce la
confidenza). I parametri di contesto e di categoria portano il loro intervallo da `parameters.yaml`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Optional

from .catalog import CatalogEntry, road_class_consumption
from .configurator import Profiles
from .experience import InterviewState, Range
from .model import WALLBOX_STATUSES, MissingDataError
from .parameters import Parameters
from .weekly import long_trips_from_dicts, trips_from_dicts, weekly_profile_to_params

SPINE = ("km", "roads", "parking", "place", "years")
ADAPTIVE = ("wallbox", "incentive", "work", "trips", "pv")

# Variabile del modello che ogni domanda adattiva fissa (per `next_question`).
ADAPTIVE_KEYS = {
    "wallbox": "electric.wallbox_cost",
    "incentive": "electric.incentive",
    "work": "common.beta",
    "trips": "common.alpha_highway",
    "pv": "common.pv_share",
}

UNKNOWN = "non_so"


@dataclass
class BuiltState:
    state: InterviewState
    weekly: Optional[dict] = None                     # risultato del simulatore della settimana, se usato
    sources: dict = field(default_factory=dict)       # variabile → fonte
    example_keys: set = field(default_factory=set)    # variabili con valori di prova o proposte
    notes: list = field(default_factory=list)


def _answered(answers: Mapping, key: str) -> bool:
    return key in answers and answers[key] is not None and answers[key] != UNKNOWN


def _range_from_spec(spec, scale: float = 1.0) -> Optional[Range]:
    if spec.base is None:
        return None
    lo = spec.min if spec.min is not None else spec.base
    hi = spec.max if spec.max is not None else spec.base
    return Range(lo * scale, spec.base * scale, hi * scale, spec.source)


def build_interview_state(thermal_entry: CatalogEntry, electric_entry: CatalogEntry, answers: Mapping,
                          params: Parameters, profiles: Profiles, borrowed: set) -> BuiltState:
    """Stato dell'intervista per una termica e un'elettrica del catalogo e le risposte date finora.

    `borrowed` sono le chiavi dei parametri presi dai dati di prova: le variabili che ne dipendono
    sono marcate come «esempio».
    """
    if thermal_entry.is_electric or not electric_entry.is_electric:
        raise ValueError("serve un'auto termica (o ibrida) e un'auto elettrica")
    unc = profiles.data["uncertainty"]
    prof_src = profiles.source
    values: dict = {}
    ranges: dict = {}
    answered: set = set()
    sources: dict = {}
    example: set = set()

    def put(key, value, rng=None, src="", is_answer=False, is_example=False):
        values[key] = value
        if rng is not None and rng.max > rng.min:
            ranges[key] = rng
        if is_answer:
            answered.add(key)
        sources[key] = src
        if is_example:
            example.add(key)

    def from_param(key, param_key, scale=1.0):
        spec = params.spec(param_key)
        value = params.value(param_key) * scale
        put(key, value, _range_from_spec(spec, scale), spec.source, is_example=param_key in borrowed)

    def usage(key, name, answer_key, answer_value=None):
        u = unc[name]
        if _answered(answers, answer_key):
            put(key, float(answer_value), src="risposta dell'utente", is_answer=True)
        else:
            put(key, float(u["base"]), Range(u["min"], u["base"], u["max"], prof_src), prof_src, is_example=True)

    # Settimana tipo (modalità Guidata, §9.12): sostituisce km, strade e viaggi lunghi
    week = answers.get("week")
    if isinstance(week, Mapping) and week.get("trips") is not None:
        weeks = params.value("experience.weeks_per_year")
        under_spec = params.spec("experience.km_underestimation")
        under = (under_spec.max if week.get("forgot") == "maybe" else under_spec.base) or 0.0
        prof = weekly_profile_to_params(trips_from_dicts(week.get("trips") or []),
                                        long_trips_from_dicts(week.get("long_trips") or []), weeks, under)
        lo, hi = prof["adt_km_range"]
        src = "settimana tipo descritta dall'utente"
        if profiles.data.get("week_km_range", "underestimation") == "generator":
            from .impact import simulate_years, year_summary
            ws = params.spec("experience.weeks_per_year")
            years = simulate_years(trips_from_dicts(week.get("trips") or []),
                                   long_trips_from_dicts(week.get("long_trips") or []),
                                   weeks={"min": ws.min, "base": ws.base, "max": ws.max}, extra_max=under,
                                   n=int(params.value("experience.mc_samples")), seed=int(params.value("experience.mc_seed")))
            s = year_summary(years)
            lo, hi = min(s["p10"], prof["adt_km"]), max(s["p90"], prof["adt_km"])
            gen_src = "anni simulati dalla settimana tipo (percentili 10 e 90)"
            put("common.adt_km", prof["adt_km"], Range(lo, prof["adt_km"], hi, gen_src) if hi > lo else None, src,
                is_answer=hi <= lo)
        else:
            put("common.adt_km", prof["adt_km"], Range(lo, lo, hi, under_spec.source) if hi > lo else None, src,
                is_answer=hi <= lo)
        put("common.alpha_highway", prof["alpha_highway"], src=src, is_answer=True)
        put("common.alpha_urban", prof["alpha_urban"], src=src, is_answer=True)
        weekly = prof
    else:
        weekly = None
        # Km annui
        km = answers.get("km")
        usage("common.adt_km", "adt_km", "km", km)

    # Strade e viaggi lunghi
    highway = None
    if weekly is not None:
        pass
    elif _answered(answers, "trips"):
        trips = answers["trips"]
        long_km = float(trips.get("per_year", 0)) * float(trips.get("km", 0))
        base_km = values["common.adt_km"]
        highway = min(long_km / base_km, profiles.data["max_highway_share"]) if base_km > 0 else 0.0
    if weekly is None:
        usage("common.alpha_highway", "alpha_highway", "trips", highway)
    h = values["common.alpha_highway"]
    if weekly is not None:
        pass
    elif _answered(answers, "roads"):
        mix = profiles.option("road_mix", answers["roads"])
        put("common.alpha_urban", mix["urban"] * (1 - h), src="risposta dell'utente", is_answer=True)
    else:
        u = unc["alpha_urban"]
        put("common.alpha_urban", u["base"] * (1 - h), Range(u["min"] * (1 - h), u["base"] * (1 - h), u["max"] * (1 - h), prof_src),
            prof_src, is_example=True)

    # Ricarica a casa (parcheggio), al lavoro, wallbox
    wallbox_possible = True
    if _answered(answers, "parking"):
        parking = profiles.option("parking", answers["parking"])
        beta = float(parking["beta"])
        wallbox_possible = bool(parking["wallbox_possible"])
        if _answered(answers, "work") and answers["work"]:
            beta = min(1.0, beta + float(profiles.data["work_charging_beta"]))
        put("common.beta", beta, src="risposta dell'utente", is_answer=True)
    else:
        u = unc["beta"]
        put("common.beta", float(u["base"]), Range(u["min"], u["base"], u["max"], prof_src), prof_src, is_example=True)

    wb_spec = params.spec("category.wallbox_cost")
    if _answered(answers, "wallbox"):
        status = wallbox_status(answers["wallbox"])
        cost = params.value("category.wallbox_cost") if (status == "to_buy" and wallbox_possible) else 0.0
        src = {"to_buy": "risposta dell'utente; costo: " + wb_spec.source,
               "owned": "risposta dell'utente: la wallbox c'è già, non si paga",
               "shared": "risposta dell'utente: wallbox condivisa già installata, non si paga",
               "none": "risposta dell'utente: niente wallbox"}[status]
        put("electric.wallbox_cost", cost, src=src, is_answer=True,
            is_example="category.wallbox_cost" in borrowed and cost > 0)
    elif wallbox_possible:
        from_param("electric.wallbox_cost", "category.wallbox_cost")
    else:
        put("electric.wallbox_cost", 0.0, src="parcheggio in strada: niente wallbox", is_answer=True)

    usage("electric.incentive", "incentive", "incentive", answers.get("incentive"))
    usage("common.pv_share", "pv_share", "pv", answers.get("pv"))

    # Anni di possesso: intero, non campionato
    years = int(answers["years"]) if _answered(answers, "years") else int(profiles.default("years"))
    if years not in profiles.data["years"]["options"]:
        raise ValueError(f"anni di possesso non previsti: {years}")
    put("common.T", float(years), src="risposta dell'utente" if _answered(answers, "years") else prof_src,
        is_answer=_answered(answers, "years"), is_example=not _answered(answers, "years"))

    # Contesto
    fuel = "diesel" if thermal_entry.powertrain == "ice_diesel" else "petrol"
    from_param("common.fuel_price", f"common.fuel_price_{fuel}")
    for name in ("r", "price_home", "price_public", "eta_home", "eta_public"):
        from_param(f"common.{name}", f"common.{name}")
    # manutenzione (A1): km di riferimento e quota q che dipende dai km, comuni alle due auto
    from_param("common.maintenance_km_ref", "category.maintenance_km_ref")
    from_param("common.maintenance_km_share", "category.maintenance_km_share")

    # Auto
    for prefix, entry, tag in (("thermal", thermal_entry, "ice"), ("electric", electric_entry, "bev")):
        price = entry.get("price.list_eur")
        if price is None:
            raise MissingDataError(f"prezzo di listino mancante per {entry.display_name}")
        put(f"{prefix}.list_price", float(price), src=f"catalogo: {entry.get('price.source') or 'fonte non indicata'}")
        from_param(f"{prefix}.registration_cost", "category.registration_cost")
        from_param(f"{prefix}.insurance", f"category.insurance_{tag}")
        from_param(f"{prefix}.road_tax", f"category.road_tax_{tag}")
        from_param(f"{prefix}.maintenance_annual_ref", f"category.maintenance_annual_ref_{tag}")
        from_param(f"{prefix}.residual_value", f"category.residual_share_{tag}_{years}y", scale=float(price))
        put(f"{prefix}.discount", 0.0, src="nessuno sconto")
        cons = road_class_consumption(entry, params)
        for c, v in cons.mild.items():
            put(f"{prefix}.fe_{c}", float(v), src="catalogo")
        if entry.is_electric:
            # l'interpolazione extraurbana è incerta (§5.4): il suo intervallo diventa quello di fe_extra
            spec = params.spec("model.extra_interp")
            city, hw = cons.mild["urban"], cons.mild["highway"]
            ranges["electric.fe_extra"] = Range(city + spec.min * (hw - city), city + spec.base * (hw - city),
                                                city + spec.max * (hw - city), spec.source)
    notes = []
    for entry in (thermal_entry, electric_entry):
        notes += [f"{entry.display_name}: {n}" for n in road_class_consumption(entry, params).notes]
    if not _answered(answers, "place"):
        notes.append("Comune non indicato.")
    notes.append("Per ora il comune non cambia il risultato: clima, bollo e assicurazione sono quelli medi.")
    state = InterviewState(values=values, ranges=ranges, answered=frozenset(answered))
    return BuiltState(state=state, weekly=weekly, sources=sources, example_keys=example, notes=notes)


def wallbox_status(answer) -> str:
    """Stato della wallbox (D09) dalla risposta: to_buy, owned, shared, none. Accetta anche sì/no."""
    if answer is True:
        return "to_buy"
    if answer is False:
        return "none"
    if answer in WALLBOX_STATUSES:
        return answer
    raise ValueError(f"risposta sulla wallbox non valida: {answer!r}")


def adaptive_candidates(answers: Mapping, profiles: Profiles) -> list[str]:
    """Domande adattive ancora da fare, nell'ordine dichiarato, escluse quelle che non hanno senso."""
    order = profiles.data.get("adaptive_order", list(ADAPTIVE))
    out = []
    parking = answers.get("parking")
    for q in order:
        if q in answers:
            continue
        if q == "trips" and isinstance(answers.get("week"), Mapping):
            continue
        if q == "wallbox" and parking not in (None, UNKNOWN) and not profiles.option("parking", parking)["wallbox_possible"]:
            continue
        out.append(q)
    return out


# Risposte estreme di ogni domanda adattiva: la loro differenza di Δ misura quanto la domanda conta.
def _extremes(q: str, profiles: Profiles) -> tuple:
    unc = profiles.data["uncertainty"]
    if q == "wallbox":
        return "none", "to_buy"
    if q == "incentive":
        return unc["incentive"]["min"], unc["incentive"]["max"]
    if q == "work":
        return False, True
    if q == "trips":
        share = unc["alpha_highway"]["max"]
        return {"per_year": 0, "km": 0}, {"per_year": 1, "km": share * unc["adt_km"]["base"]}
    if q == "pv":
        return unc["pv_share"]["min"], unc["pv_share"]["max"]
    raise ValueError(f"domanda adattiva sconosciuta: {q}")


NEXT_QUESTION_CRITERIA = ("swing", "evppi")


def next_adaptive_question(thermal_entry, electric_entry, answers: Mapping, params, profiles, borrowed,
                           criterion: str = "swing") -> Optional[str]:
    """`next_question` (§9.7) sulle domande adattive.

    criterion "swing" (predefinito): la domanda con l'escursione di Δ maggiore; per ciascuna si calcola Δ con
    la risposta al suo estremo basso e alto, le altre risposte invariate.
    criterion "evppi" (richiesta del 13/12, §1.1): la domanda il cui dato ha il valore dell'informazione più
    alto sugli scenari della confidenza. Limite: vede solo il dato che la domanda fissa (`ADAPTIVE_KEYS`) e
    solo se è ancora incerto; per esempio la ricarica al lavoro non conta se il parcheggio ha già fissato β.
    Il valore dell'informazione di un singolo dato è spesso nullo anche quando più dati insieme cambierebbero
    la scelta: se è nullo per tutte le domande, decide l'escursione.
    A parità vince l'ordine di `adaptive_order`. None se non resta nulla da chiedere o nulla conta.
    """
    if criterion not in NEXT_QUESTION_CRITERIA:
        raise ValueError(f"criterio della domanda successiva non previsto: {criterion!r}")
    if criterion == "evppi":
        # se nessun dato, da solo, cambia la scelta migliore (valore nullo per tutte), decide l'escursione
        best = _next_by_evppi(thermal_entry, electric_entry, answers, params, profiles, borrowed)
        if best is not None:
            return best
    from .experience import delta
    best, best_swing = None, 1e-6
    for q in adaptive_candidates(answers, profiles):
        lo, hi = _extremes(q, profiles)
        try:
            d_lo = delta(build_interview_state(thermal_entry, electric_entry, {**answers, q: lo}, params, profiles, borrowed).state)
            d_hi = delta(build_interview_state(thermal_entry, electric_entry, {**answers, q: hi}, params, profiles, borrowed).state)
        except (ValueError, MissingDataError):
            continue
        swing = abs(d_hi - d_lo)
        if swing > best_swing + 1e-9:
            best, best_swing = q, swing
    return best


def _next_by_evppi(thermal_entry, electric_entry, answers: Mapping, params, profiles, borrowed) -> Optional[str]:
    from .risk import value_of_information
    state = build_interview_state(thermal_entry, electric_entry, answers, params, profiles, borrowed).state
    voi = {r["key"]: r["evppi"] for r in value_of_information(
        state, int(params.value("experience.mc_samples")), int(params.value("experience.mc_seed")),
        int(params.value("experience.evppi_bins")))}
    best, best_value = None, 1e-6
    for q in adaptive_candidates(answers, profiles):
        value = voi.get(ADAPTIVE_KEYS[q], 0.0)
        if value > best_value + 1e-9:
            best, best_value = q, value
    return best
