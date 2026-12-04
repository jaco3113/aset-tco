"""Modello di costo P5 (specifica v2, §5): F, c, TCO annuo e punto di pareggio D*.

Funzioni pure e senza stato: nessun numero reale è scritto qui, tutti i valori arrivano
dai file in `data/` o da chi chiama.

Punti di aggancio per i milestone successivi:
- `temperature_factors` (g_k, §5.6) entra in `energy_per_km`; a M1 vale 1 per ogni classe;
- `road_tax_schedule` accetta già un valore per anno (§5.5); le regole regionali arrivano a M3.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Literal, Mapping, Optional, Sequence, Union

ROAD_CLASSES = ("urban", "extra", "highway")
VehicleKind = Literal["thermal", "electric"]

# Stato della wallbox (D09): il costo entra nel prezzo solo se va comprata.
WALLBOX_STATUSES = ("to_buy", "owned", "shared", "none")

BREAKEVEN_STATUSES = (
    "ev_cheaper_above",
    "ev_cheaper_below",
    "ev_always_cheaper",
    "ev_never_cheaper",
    "equal",
)

# Tolleranza numerica per considerare nulli ΔF, Δc o la somma delle quote: non è un dato.
_TOL = 1e-9


class MissingDataError(ValueError):
    """Un dato necessario al calcolo manca (campo `null` nel catalogo o nei parametri)."""


# ---------------------------------------------------------------------------
# Parametri
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class VehicleParams:
    """Parametri di un'auto (T = termica o ibrida, E = elettrica)."""

    kind: VehicleKind
    list_price: float
    registration_cost: float
    residual_value: float
    insurance: float
    road_tax_schedule: Union[float, Sequence[float]]   # €/anno: un valore costante o uno per anno
    maintenance_per_km: float                           # m_km: quota della manutenzione che cresce con i km
    fe: Mapping[str, float]                             # consumo per classe di strada: l/100 km (T), kWh/100 km alla batteria (E)
    discount: float = 0.0
    wallbox_cost: float = 0.0                           # solo E
    incentive: float = 0.0                              # solo E
    name: str = ""
    wallbox_status: str = "to_buy"                      # solo E: to_buy, owned, shared, none
    maintenance_fixed: float = 0.0                      # M_fissa: quota della manutenzione fissa, €/anno (A1)

    def __post_init__(self) -> None:
        if self.kind not in ("thermal", "electric"):
            raise ValueError(f"tipo di auto non valido: {self.kind!r} (atteso 'thermal' o 'electric')")
        for attr in ("list_price", "registration_cost", "residual_value", "insurance",
                     "maintenance_per_km", "maintenance_fixed", "discount", "wallbox_cost", "incentive"):
            _non_negative(attr, getattr(self, attr))
        if self.discount > self.list_price:
            raise ValueError("lo sconto non può superare il prezzo di listino")
        if self.kind == "thermal" and (self.wallbox_cost or self.incentive):
            raise ValueError("wallbox e incentivo valgono solo per l'auto elettrica")
        if self.wallbox_status not in WALLBOX_STATUSES:
            raise ValueError(f"stato della wallbox non valido: {self.wallbox_status!r} (atteso uno di {WALLBOX_STATUSES})")
        schedule = self.road_tax_schedule
        values = [schedule] if isinstance(schedule, (int, float)) else list(schedule)
        if not values:
            raise ValueError("il bollo deve avere almeno un valore")
        for v in values:
            _non_negative("road_tax", v)
        missing = [k for k in ROAD_CLASSES if k not in self.fe or self.fe[k] is None]
        if missing:
            raise MissingDataError(f"consumo mancante per: {', '.join(missing)}")
        for k in ROAD_CLASSES:
            _non_negative(f"fe_{k}", self.fe[k])

    @property
    def is_electric(self) -> bool:
        return self.kind == "electric"


@dataclass(frozen=True)
class CommonParams:
    """Parametri comuni alle due auto e all'utente."""

    r: float
    T: float
    adt_km: float
    alpha_urban: float
    alpha_extra: float
    alpha_highway: float
    beta: float
    fuel_price: float
    price_home: float
    price_public: float
    eta_home: float
    eta_public: float
    pv_share: float = 0.0
    monthly_temps: Optional[Sequence[float]] = None   # usate da M3 (§5.6)
    month_weights: Optional[Sequence[float]] = None

    def __post_init__(self) -> None:
        if not self.r > -1:
            raise ValueError(f"il tasso di sconto r deve essere maggiore di −1 (ricevuto {self.r})")
        if not self.T > 0:
            raise ValueError(f"l'orizzonte T deve essere positivo (ricevuto {self.T})")
        if not self.adt_km > 0:
            raise ValueError(f"i km annui devono essere positivi (ricevuto {self.adt_km})")
        for attr in ("alpha_urban", "alpha_extra", "alpha_highway", "beta", "pv_share"):
            _unit(attr, getattr(self, attr))
        for attr in ("eta_home", "eta_public"):
            value = getattr(self, attr)
            if not 0 < value <= 1:
                raise ValueError(f"{attr} deve essere tra 0 (escluso) e 1 (ricevuto {value})")
        total = self.alpha_urban + self.alpha_extra + self.alpha_highway
        if abs(total - 1) > _TOL:
            raise ValueError(f"le quote di strada devono sommare a 1 (ora sommano a {total:.4f})")
        for attr in ("fuel_price", "price_home", "price_public"):
            _non_negative(attr, getattr(self, attr))
        if self.monthly_temps is not None and len(self.monthly_temps) != 12:
            raise ValueError("servono 12 temperature mensili")
        if self.month_weights is not None:
            if len(self.month_weights) != 12:
                raise ValueError("servono 12 pesi mensili")
            if any(w < 0 for w in self.month_weights) or abs(sum(self.month_weights) - 1) > _TOL:
                raise ValueError("i pesi mensili devono essere non negativi e sommare a 1")

    @property
    def alphas(self) -> dict[str, float]:
        return {"urban": self.alpha_urban, "extra": self.alpha_extra, "highway": self.alpha_highway}


@dataclass(frozen=True)
class CapitalCost:
    purchase_price: float          # P
    depreciation_annual: float
    incentive_annual: float
    capital_annual: float


@dataclass(frozen=True)
class BreakevenResult:
    status: str
    d_star: Optional[float]        # km/anno; None se non definito
    delta_f: float                 # F_E − F_T
    delta_c: float                 # c_T − c_E


# ---------------------------------------------------------------------------
# Formule (§5.3)
# ---------------------------------------------------------------------------

def maintenance_split(annual_ref: float, km_ref: float, km_share: float) -> tuple[float, float]:
    """Manutenzione (A1): manutenzione(km) = M_fissa + m_km · km.

    M_fissa = (1 − q) · M_annua_rif   [€/anno]
    m_km    = q · M_annua_rif / km_rif [€/km]
    q è la quota che dipende dai km; M_annua_rif e km_rif vengono dalla fonte.
    """
    _non_negative("maintenance_annual_ref", annual_ref)
    _unit("maintenance_km_share", km_share)
    if km_ref is None or not km_ref > 0:
        raise ValueError(f"i km di riferimento della manutenzione devono essere positivi (ricevuto {km_ref})")
    return (1.0 - km_share) * annual_ref, km_share * annual_ref / km_ref


def annuity_factor(r: float, T: float) -> float:
    """a = r / (1 − (1+r)^(−T)); con r = 0, a = 1/T."""
    if not T > 0:
        raise ValueError(f"l'orizzonte T deve essere positivo (ricevuto {T})")
    if r == 0:
        return 1.0 / T
    return r / (1.0 - (1.0 + r) ** (-T))


def purchase_price(vehicle: VehicleParams, common: CommonParams) -> float:
    """P = listino − sconto + immatricolazione (+ wallbox se E, da comprare e beta > 0)."""
    price = vehicle.list_price - vehicle.discount + vehicle.registration_cost
    if vehicle.is_electric and common.beta > 0 and vehicle.wallbox_status == "to_buy":
        price += vehicle.wallbox_cost
    return price


def capital_cost(vehicle: VehicleParams, common: CommonParams) -> CapitalCost:
    a = annuity_factor(common.r, common.T)
    price = purchase_price(vehicle, common)
    depreciation = (price - vehicle.residual_value / (1.0 + common.r) ** common.T) * a
    incentive = vehicle.incentive * a
    return CapitalCost(price, depreciation, incentive, depreciation - incentive)


def road_tax_average(schedule: Union[float, Sequence[float]], T: float) -> float:
    """Media semplice (1/T) · Σ_{y=1..T} road_tax_y: solo per confronto, non entra in F.

    Un valore singolo è un bollo costante. Una lista deve avere un valore per ciascuno
    dei T anni (T intero).
    """
    if isinstance(schedule, (int, float)):
        return float(schedule)
    values = _road_tax_values(schedule, T)
    return sum(values) / T


def road_tax_equivalent(schedule: Union[float, Sequence[float]], r: float, T: float) -> float:
    """Bollo annuo equivalente (D03): a(r, T) · Σ_{y=1..T} road_tax_y / (1+r)^y.

    Ogni pagamento è attualizzato all'anno in cui si paga (fine anno y) e poi ripartito con il
    fattore di annualità, come il capitale. Con un bollo costante vale il bollo stesso;
    con r = 0 coincide con la media semplice.
    """
    if isinstance(schedule, (int, float)):
        return float(schedule)
    values = _road_tax_values(schedule, T)
    pv = sum(v / (1.0 + r) ** y for y, v in enumerate(values, start=1))
    return pv * annuity_factor(r, T)


def _road_tax_values(schedule: Sequence[float], T: float) -> list[float]:
    values = list(schedule)
    if not float(T).is_integer() or len(values) != int(T):
        raise ValueError(f"il bollo per anno deve avere {T} valori (ne ha {len(values)})")
    return values


def effective_electricity_price(common: CommonParams) -> float:
    """price_eff = beta · (1 − pv_share) · price_home / eta_home + (1 − beta) · price_public / eta_public.

    beta è la quota dell'energia che entra nella batteria ricaricata a casa, non la quota dei km (D08):
    il prezzo vale per kWh in batteria, i rendimenti riportano ai kWh pagati alla rete.
    """
    home = (1.0 - common.pv_share) * common.price_home
    return common.beta * home / common.eta_home + (1.0 - common.beta) * common.price_public / common.eta_public


def energy_per_km(
    vehicle: VehicleParams,
    common: CommonParams,
    alphas: Optional[Mapping[str, float]] = None,
    temperature_factors: Optional[Mapping[str, float]] = None,
) -> float:
    """Costo dell'energia per km [€/km], sommato sulle classi di strada.

    termica:   Σ_k alpha_k · fe_k / 100 · fuel_price
    elettrica: Σ_k alpha_k · fe_k · g_k / 100 · price_eff
    `temperature_factors` (g_k) vale 1 se omesso; non si applica alla termica (§5.6).
    """
    alphas = _check_alphas(alphas or common.alphas)
    if vehicle.is_electric:
        g = {k: 1.0 for k in ROAD_CLASSES}
        if temperature_factors:
            g.update(temperature_factors)
        kwh_per_km = sum(alphas[k] * vehicle.fe[k] * g[k] for k in ROAD_CLASSES) / 100.0
        return kwh_per_km * effective_electricity_price(common)
    litres_per_km = sum(alphas[k] * vehicle.fe[k] for k in ROAD_CLASSES) / 100.0
    return litres_per_km * common.fuel_price


def fixed_costs(vehicle: VehicleParams, common: CommonParams) -> float:
    """F = capital_annual + insurance + road_tax_eq + M_fissa  [€/anno], bollo attualizzato (D03)."""
    return (capital_cost(vehicle, common).capital_annual + vehicle.insurance
            + road_tax_equivalent(vehicle.road_tax_schedule, common.r, common.T) + vehicle.maintenance_fixed)


def variable_cost(vehicle: VehicleParams, common: CommonParams,
                  alphas: Optional[Mapping[str, float]] = None,
                  temperature_factors: Optional[Mapping[str, float]] = None) -> float:
    """c = energy_per_km + m_km  [€/km]: la parte della manutenzione che cresce con i km."""
    return energy_per_km(vehicle, common, alphas, temperature_factors) + vehicle.maintenance_per_km


def annual_tco(vehicle: VehicleParams, common: CommonParams, km: Optional[float] = None,
               alphas: Optional[Mapping[str, float]] = None,
               temperature_factors: Optional[Mapping[str, float]] = None) -> float:
    """TCO_annuo(km) = F + c · km  [€/anno]; di default km = adt_km."""
    km = _km(common, km)
    return fixed_costs(vehicle, common) + variable_cost(vehicle, common, alphas, temperature_factors) * km


def tco_per_km(vehicle: VehicleParams, common: CommonParams, km: Optional[float] = None,
               alphas: Optional[Mapping[str, float]] = None,
               temperature_factors: Optional[Mapping[str, float]] = None) -> float:
    km = _km(common, km)
    return annual_tco(vehicle, common, km, alphas, temperature_factors) / km


def classify_breakeven(delta_f: float, delta_c: float) -> BreakevenResult:
    """Tabella degli stati di §5.3."""
    f_zero, c_zero = abs(delta_f) <= _TOL, abs(delta_c) <= _TOL
    if f_zero and c_zero:
        return BreakevenResult("equal", None, delta_f, delta_c)
    if delta_f > 0 and delta_c > 0 and not f_zero and not c_zero:
        return BreakevenResult("ev_cheaper_above", delta_f / delta_c, delta_f, delta_c)
    if delta_f < 0 and delta_c < 0 and not f_zero and not c_zero:
        return BreakevenResult("ev_cheaper_below", delta_f / delta_c, delta_f, delta_c)
    if (delta_f < 0 or f_zero) and (delta_c > 0 or c_zero):
        return BreakevenResult("ev_always_cheaper", 0.0, delta_f, delta_c)
    return BreakevenResult("ev_never_cheaper", None, delta_f, delta_c)


def breakeven(thermal: VehicleParams, electric: VehicleParams, common: CommonParams,
              alphas: Optional[Mapping[str, float]] = None,
              temperature_factors: Optional[Mapping[str, float]] = None) -> BreakevenResult:
    """D* = ΔF / Δc con ΔF = F_E − F_T e Δc = c_T − c_E, più il suo stato."""
    if thermal.kind != "thermal" or electric.kind != "electric":
        raise ValueError("breakeven si aspetta (termica, elettrica) in questo ordine")
    delta_f = fixed_costs(electric, common) - fixed_costs(thermal, common)
    delta_c = (variable_cost(thermal, common, alphas)
               - variable_cost(electric, common, alphas, temperature_factors))
    return classify_breakeven(delta_f, delta_c)


def breakdown(vehicle: VehicleParams, common: CommonParams, km: Optional[float] = None,
              alphas: Optional[Mapping[str, float]] = None,
              temperature_factors: Optional[Mapping[str, float]] = None) -> dict:
    """Scomposizione per voce in €/anno a un dato chilometraggio (§10.1)."""
    km = _km(common, km)
    cap = capital_cost(vehicle, common)
    road_tax = road_tax_equivalent(vehicle.road_tax_schedule, common.r, common.T)
    energy = energy_per_km(vehicle, common, alphas, temperature_factors) * km
    maintenance = vehicle.maintenance_fixed + vehicle.maintenance_per_km * km
    total = cap.capital_annual + vehicle.insurance + road_tax + energy + maintenance
    return {
        "depreciation": cap.depreciation_annual,
        "incentive": -cap.incentive_annual if cap.incentive_annual else 0.0,
        "insurance": vehicle.insurance,
        "road_tax": road_tax,
        "energy": energy,
        "maintenance": maintenance,
        "total": total,
        "per_km": total / km,
        "km": km,
        "purchase_price": cap.purchase_price,
    }


def sweep_alpha(thermal: VehicleParams, electric: VehicleParams, common: CommonParams,
                n_points: int = 21,
                temperature_factors: Optional[Mapping[str, float]] = None) -> list[dict]:
    """Curva D*(alpha_urban), con alpha_highway fisso e alpha_extra = 1 − urban − highway."""
    if n_points < 2:
        raise ValueError("servono almeno 2 punti")
    highway = common.alpha_highway
    span = 1.0 - highway
    rows = []
    for i in range(n_points):
        urban = span * i / (n_points - 1)
        alphas = {"urban": urban, "extra": max(0.0, span - urban), "highway": highway}
        result = breakeven(thermal, electric, common, alphas, temperature_factors)
        rows.append({"alpha_urban": urban, "d_star": result.d_star, "status": result.status})
    return rows


def with_values(obj, **changes):
    """Copia di un dataclass con alcuni campi cambiati (rivalida gli input)."""
    return replace(obj, **changes)


# ---------------------------------------------------------------------------

def _non_negative(name: str, value) -> None:
    if value is None:
        raise MissingDataError(f"dato mancante: {name}")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value) or value < 0:
        raise ValueError(f"{name} deve essere un numero non negativo (ricevuto {value!r})")


def _unit(name: str, value) -> None:
    if value is None:
        raise MissingDataError(f"dato mancante: {name}")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError(f"{name} deve essere tra 0 e 1 (ricevuto {value!r})")


def _check_alphas(alphas: Mapping[str, float]) -> dict[str, float]:
    out = {k: alphas.get(k, 0.0) for k in ROAD_CLASSES}
    for k, v in out.items():
        _unit(f"alpha_{k}", v)
    if abs(sum(out.values()) - 1) > _TOL:
        raise ValueError(f"le quote di strada devono sommare a 1 (ora sommano a {sum(out.values()):.4f})")
    return out


def _km(common: CommonParams, km: Optional[float]) -> float:
    if km is None:
        return common.adt_km
    if not km > 0:
        raise ValueError(f"i km devono essere positivi (ricevuto {km})")
    return km
