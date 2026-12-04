"""Dal form del configuratore ai parametri del modello (specifica v2, §9, modalità Veloce).

Funzioni pure: l'interfaccia Streamlit raccoglie le risposte in `Answers` e chiama queste
funzioni. Ogni valore usato è registrato in `used_values` con la sua fonte, così l'interfaccia
può mostrare le ipotesi (principio 3). Un dato mancante lancia `MissingDataError`.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Mapping, Optional, Union

import yaml

from .catalog import Catalog, CatalogEntry, road_class_consumption
from .cashflow import tco_summary
from .model import (
    CommonParams,
    MissingDataError,
    VehicleParams,
    maintenance_split,
    breakdown,
    breakeven,
    fixed_costs,
    annual_tco,
    sweep_alpha,
    variable_cost,
)
from .parameters import Parameters, ParamSpec

POWERTRAIN_LABELS = {
    "ice_petrol": "Benzina",
    "ice_diesel": "Diesel",
    "ice_hybrid_mild": "Ibrida mild",
    "ice_hybrid_full": "Ibrida full",
    "bev": "Elettrica",
}


# ---------------------------------------------------------------------------
# Profili tipo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Profiles:
    data: Mapping

    @property
    def source(self) -> str:
        return str(self.data.get("source", ""))

    def options(self, group: str) -> Mapping[str, Mapping]:
        return self.data[group]["options"]

    def default(self, group: str):
        return self.data[group]["default"]

    def option(self, group: str, key: str) -> Mapping:
        try:
            return self.options(group)[key]
        except KeyError:
            raise ValueError(f"scelta non valida per {group}: {key!r}") from None


def load_profiles(path: Union[str, Path]) -> Profiles:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    required = ("km_bands", "road_mix", "parking", "years", "work_charging_beta", "max_highway_share")
    if not isinstance(data, Mapping) or any(k not in data for k in required):
        raise ValueError(f"profiles.yaml deve contenere: {', '.join(required)}")
    for group in ("km_bands", "road_mix", "parking"):
        if data[group]["default"] not in data[group]["options"]:
            raise ValueError(f"profiles.yaml: il default di {group} non è tra le opzioni")
    for key, mix in data["road_mix"]["options"].items():
        if abs(mix["urban"] + mix["extra"] - 1) > 1e-9:
            raise ValueError(f"profiles.yaml: le quote di road_mix.{key} devono sommare a 1")
    return Profiles(data)


# ---------------------------------------------------------------------------
# Unione dati reali + dati di prova
# ---------------------------------------------------------------------------

def merge_parameters(primary: Parameters, fallback: Optional[Parameters]) -> tuple[Parameters, set[str]]:
    """Completa i valori `null` di `primary` con quelli di `fallback` (dati di prova).

    Restituisce i parametri uniti e l'insieme delle chiavi prese dal fallback, che
    l'interfaccia deve segnalare.
    """
    if fallback is None:
        return primary, set()
    specs, borrowed = [], set()
    for key, spec in primary.specs.items():
        alt = fallback.specs.get(key)
        if spec.is_missing and alt is not None and not alt.is_missing:
            specs.append(alt)
            borrowed.add(key)
        else:
            specs.append(spec)
    for key, alt in fallback.specs.items():
        if key not in primary.specs:
            specs.append(alt)
            borrowed.add(key)
    return Parameters(specs), borrowed


# ---------------------------------------------------------------------------
# Risposte del form
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Answers:
    """Risposte del form veloce e delle opzioni (§9)."""

    km_band: Optional[str] = None          # None = «non so» → profilo di default
    adt_km: Optional[float] = None         # valore esatto, se l'utente lo conosce (vince sulla fascia)
    road_mix: Optional[str] = None
    parking: Optional[str] = None
    work_charging: bool = False
    long_trips_per_year: int = 0
    long_trip_km: float = 0.0              # km di un viaggio lungo, andata e ritorno
    years: Optional[int] = None
    wallbox: bool = True                   # vale solo se il parcheggio la permette
    incentive: float = 0.0                 # € per l'elettrica
    pv_share: float = 0.0


@dataclass
class UsedValue:
    label: str
    value: float
    unit: str
    source: str


@dataclass
class Setup:
    """Parametri pronti per il modello, con le ipotesi usate."""

    common: CommonParams
    beta_label: str
    wallbox_installed: bool
    used_values: list[UsedValue] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def fuel_for(entry: Optional[CatalogEntry]) -> str:
    """Carburante dell'auto termica: diesel per le diesel, benzina per benzina e ibride."""
    return "diesel" if entry is not None and entry.powertrain == "ice_diesel" else "petrol"


def build_common(answers: Answers, params: Parameters, profiles: Profiles, fuel: str = "petrol") -> Setup:
    used: list[UsedValue] = []
    notes: list[str] = []
    src = profiles.source

    if answers.adt_km is not None:
        adt_km = float(answers.adt_km)
        used.append(UsedValue("Km annui", adt_km, "km/anno", "indicato dall'utente"))
    else:
        band_key = answers.km_band or profiles.default("km_bands")
        band = profiles.option("km_bands", band_key)
        adt_km = float(band["adt_km"])
        used.append(UsedValue(f"Km annui ({band['label']})", adt_km, "km/anno",
                              src if answers.km_band else f"«non so» → profilo tipo. {src}"))

    mix_key = answers.road_mix or profiles.default("road_mix")
    mix = profiles.option("road_mix", mix_key)
    long_km = max(0, answers.long_trips_per_year) * max(0.0, answers.long_trip_km)
    highway = min(long_km / adt_km, profiles.data["max_highway_share"]) if adt_km > 0 else 0.0
    if long_km / adt_km > profiles.data["max_highway_share"]:
        notes.append("I viaggi lunghi superano quasi tutta la percorrenza annua: controlla km annui e viaggi.")
    urban = mix["urban"] * (1 - highway)
    extra = 1 - highway - urban
    used.append(UsedValue(f"Quota in città ({mix['label']})", urban, "-", src))
    used.append(UsedValue("Quota extraurbana", extra, "-", src))
    used.append(UsedValue("Quota in autostrada (viaggi lunghi)", highway, "-", "calcolata dai viaggi lunghi"))

    parking_key = answers.parking or profiles.default("parking")
    parking = profiles.option("parking", parking_key)
    beta = float(parking["beta"])
    if answers.work_charging:
        beta = min(1.0, beta + float(profiles.data["work_charging_beta"]))
    wallbox_installed = bool(answers.wallbox and parking["wallbox_possible"] and beta > 0)
    used.append(UsedValue("Quota di ricarica a casa (e al lavoro)", beta, "-", src))

    years = answers.years or profiles.default("years")
    if years not in profiles.data["years"]["options"]:
        raise ValueError(f"anni di possesso non previsti: {years}")

    if fuel not in ("petrol", "diesel"):
        raise ValueError(f"carburante non previsto: {fuel}")
    values = {}
    names = {"r": "r", "fuel_price": f"fuel_price_{fuel}", "price_home": "price_home",
             "price_public": "price_public", "eta_home": "eta_home", "eta_public": "eta_public"}
    for field_name, param in names.items():
        values[field_name] = params.value(f"common.{param}")
        used.append(_used(params.spec(f"common.{param}")))

    common = CommonParams(
        T=years, adt_km=adt_km,
        alpha_urban=urban, alpha_extra=extra, alpha_highway=highway,
        beta=beta, pv_share=answers.pv_share, **values,
    )
    if answers.pv_share:
        used.append(UsedValue("Quota dell'energia di casa da fotovoltaico", answers.pv_share, "-", "indicato dall'utente"))
    return Setup(common=common, beta_label=parking["label"], wallbox_installed=wallbox_installed,
                 used_values=used, notes=notes)


def build_vehicle(entry: CatalogEntry, setup: Setup, answers: Answers, params: Parameters) -> tuple[VehicleParams, list[UsedValue], list[str]]:
    """VehicleParams per una voce del catalogo, con i valori di categoria usati."""
    kind = "electric" if entry.is_electric else "thermal"
    tag = "bev" if entry.is_electric else "ice"
    years = int(setup.common.T)
    used: list[UsedValue] = []

    list_price = entry.get("price.list_eur")
    if list_price is None:
        raise MissingDataError(f"prezzo di listino mancante per {entry.display_name}")
    used.append(UsedValue("Prezzo di listino", list_price, "€",
                          f"catalogo: {entry.get('price.source') or 'fonte non indicata'} ({entry.get('price.date') or 'data non indicata'})"))

    consumption = road_class_consumption(entry, params)

    def cat(name: str) -> float:
        key = f"category.{name}"
        used.append(_used(params.spec(key)))
        return params.value(key)

    maint = maintenance_split(cat(f"maintenance_annual_ref_{tag}"), cat("maintenance_km_ref"), cat("maintenance_km_share"))
    residual = list_price * cat(f"residual_share_{tag}_{years}y")
    used.append(UsedValue(f"Valore residuo dopo {years} anni", residual, "€", "listino × quota residua"))
    vehicle = VehicleParams(
        kind=kind,
        name=entry.display_name,
        list_price=list_price,
        registration_cost=cat("registration_cost"),
        residual_value=residual,
        insurance=cat(f"insurance_{tag}"),
        road_tax_schedule=cat(f"road_tax_{tag}"),
        maintenance_fixed=maint[0],
        maintenance_per_km=maint[1],
        fe=consumption.mild,
        wallbox_cost=cat("wallbox_cost") if entry.is_electric and setup.wallbox_installed else 0.0,
        incentive=answers.incentive if entry.is_electric else 0.0,
    )
    return vehicle, used, list(consumption.notes)


# ---------------------------------------------------------------------------
# Catalogo: filtri e auto equivalente
# ---------------------------------------------------------------------------

def filter_catalog(catalog: Catalog, segments=None, powertrains=None,
                   price_range: Optional[tuple[float, float]] = None) -> list[CatalogEntry]:
    out = []
    for e in catalog.entries:
        if segments and e.data["segment"] not in segments:
            continue
        if powertrains and e.powertrain not in powertrains:
            continue
        price = e.get("price.list_eur")
        if price_range and (price is None or not price_range[0] <= price <= price_range[1]):
            continue
        out.append(e)
    return out


def suggest_equivalent(catalog: Catalog, entry: CatalogEntry) -> Optional[CatalogEntry]:
    """Auto di alimentazione opposta: stesso segmento, poi stessa carrozzeria, poi prezzo più vicino."""
    candidates = [e for e in catalog.entries if e.is_electric != entry.is_electric]
    if not candidates:
        return None
    price = entry.get("price.list_eur")

    def score(e: CatalogEntry):
        other = e.get("price.list_eur")
        gap = abs(other - price) if other is not None and price is not None else float("inf")
        return (e.data["segment"] != entry.data["segment"], e.data["body_type"] != entry.data["body_type"], gap)

    return min(candidates, key=score)


# ---------------------------------------------------------------------------
# Confronto
# ---------------------------------------------------------------------------

def compare(entry_a: CatalogEntry, entry_b: CatalogEntry, answers: Answers,
            params: Parameters, profiles: Profiles, alpha_points: int = 21) -> dict:
    """Confronto completo di una termica e un'elettrica (in qualsiasi ordine)."""
    if entry_a.is_electric == entry_b.is_electric:
        raise ValueError("serve un'auto termica (o ibrida) e un'auto elettrica")
    thermal_entry, electric_entry = (entry_b, entry_a) if entry_a.is_electric else (entry_a, entry_b)
    setup = build_common(answers, params, profiles, fuel_for(thermal_entry))
    thermal, used_t, notes_t = build_vehicle(thermal_entry, setup, answers, params)
    electric, used_e, notes_e = build_vehicle(electric_entry, setup, answers, params)
    common = setup.common
    be = breakeven(thermal, electric, common)
    bd_t, bd_e = breakdown(thermal, common), breakdown(electric, common)
    out = {
        "setup": setup,
        "thermal": {"entry": thermal_entry, "params": thermal, "breakdown": bd_t, "used": used_t,
                    "notes": notes_t, "F": fixed_costs(thermal, common), "c": variable_cost(thermal, common)},
        "electric": {"entry": electric_entry, "params": electric, "breakdown": bd_e, "used": used_e,
                     "notes": notes_e, "F": fixed_costs(electric, common), "c": variable_cost(electric, common)},
        "breakeven": be,
        "alpha_curve": sweep_alpha(thermal, electric, common, alpha_points),
        "annual_saving_ev": bd_t["total"] - bd_e["total"],
    }
    out["thermal"]["tco"] = tco_summary(thermal, common)
    out["electric"]["tco"] = tco_summary(electric, common)
    out["delta_tco_pv"] = out["electric"]["tco"]["tco_pv"] - out["thermal"]["tco"]["tco_pv"]
    out["delta_tco_nominal"] = out["electric"]["tco"]["tco_nominal"] - out["thermal"]["tco"]["tco_nominal"]
    return out


def option_effects(electric_entry: CatalogEntry, answers: Answers, params: Parameters,
                   profiles: Profiles) -> dict[str, Optional[float]]:
    """Effetto di ogni opzione sul costo annuo dell'elettrica: Δ€/anno rispetto all'opzione spenta."""
    def cost(a: Answers) -> float:
        setup = build_common(a, params, profiles)
        vehicle, _, _ = build_vehicle(electric_entry, setup, a, params)
        return annual_tco(vehicle, setup.common)

    base = cost(answers)
    effects: dict[str, Optional[float]] = {}
    effects["wallbox"] = base - cost(_replace(answers, wallbox=False)) if answers.wallbox else None
    effects["incentive"] = base - cost(_replace(answers, incentive=0.0)) if answers.incentive else None
    effects["pv_share"] = base - cost(_replace(answers, pv_share=0.0)) if answers.pv_share else None
    effects["years"] = {y: cost(_replace(answers, years=y)) for y in profiles.data["years"]["options"]}
    return effects


def summary_text(result: dict) -> str:
    """Testo semplice del risultato, per il pulsante «condividi» (§10.8)."""
    t, e, be = result["thermal"], result["electric"], result["breakeven"]
    c = result["setup"].common
    lines = [
        "Confronto TCO – termico o elettrico",
        f"{t['entry'].display_name}  vs  {e['entry'].display_name}",
        f"Uso: {c.adt_km:,.0f} km/anno per {int(c.T)} anni".replace(",", "."),
        f"Costo annuo termica:  {t['breakdown']['total']:,.0f} €  ({t['breakdown']['per_km']:.3f} €/km)".replace(",", "."),
        f"Costo annuo elettrica: {e['breakdown']['total']:,.0f} €  ({e['breakdown']['per_km']:.3f} €/km)".replace(",", "."),
        verdict_sentence(result),
        f"Stato del pareggio: {be.status}",
        "Ipotesi principali: prezzi costanti, valore residuo indipendente dai km, consumi del catalogo.",
    ]
    return "\n".join(lines)


def verdict_sentence(result: dict) -> str:
    be = result["breakeven"]
    saving = result["annual_saving_ev"]
    head = (f"Con il tuo uso l'elettrica costa {abs(saving):,.0f} €/anno in meno." if saving > 0
            else f"Con il tuo uso la termica costa {abs(saving):,.0f} €/anno in meno." if saving < 0
            else "Con il tuo uso le due auto costano uguale.").replace(",", ".")
    tail = {
        "ev_cheaper_above": f"L'elettrica conviene sopra {be.d_star:,.0f} km/anno.",
        "ev_cheaper_below": f"L'elettrica conviene sotto {be.d_star:,.0f} km/anno.",
        "ev_always_cheaper": "L'elettrica conviene a qualsiasi percorrenza.",
        "ev_never_cheaper": "L'elettrica non conviene a nessuna percorrenza.",
        "equal": "Le due auto costano uguale a ogni percorrenza.",
    }[be.status]
    return f"{head} {tail.replace(',', '.')}"


def _used(spec: ParamSpec) -> UsedValue:
    source = spec.source + (f" ({spec.date})" if spec.date else "")
    return UsedValue(spec.key, spec.base, spec.unit, source)


def _replace(answers: Answers, **changes) -> Answers:
    return replace(answers, **changes)
