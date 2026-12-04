"""Modello del sito «Termico vs Elettrico» (calcolatore TCO con tutte le voci).

Flussi di cassa anno per anno, t = 0…N, per ciascuna auto:

    t = 0      prezzo − sconto − incentivi certi (nazionale, regionale, comunale) + spese iniziali
               + wallbox netta allocata (solo BEV, se c'è ricarica a casa) + finanziamento (−capitale + spese)
    t = 1…N    energia + manutenzione + assicurazione + bollo dell'anno + parcheggi + altri costi
               + intervento straordinario (nell'anno indicato) + rata del prestito
    t = N      − ricavo netto di rivendita − valore terminale della wallbox allocato
               + debito residuo del prestito, se dura più di N anni

    TCO_nom = Σ flussi        TCO_PV = Σ flussi / (1+r)^t
    EAC = TCO_PV · CRF(r, N)  (r = 0: TCO_nom / N)        costo per km = TCO_nom / (N · km)

Manutenzione (A1): manutenzione(km) = (1 − q) · M + q · M / km_rif · km, con M la manutenzione annua
inserita, riferita a km_rif. Con q = 0 la manutenzione è fissa.

Il pareggio è la percorrenza annua in cui TCO_PV(BEV) = TCO_PV(ICEV). La differenza è una retta nei km,
quindi si calcola in forma chiusa D* = ΔF / Δc e si classifica con la stessa funzione del modello
dell'intervista (`classify_breakeven`, A2).
Funzioni pure: nessun numero reale è scritto qui, i valori arrivano dal chiamante.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Optional, Sequence

from .model import annuity_factor, classify_breakeven, maintenance_split

ITEMS = (
    ("purchase", "Prezzo d'acquisto"),
    ("discount", "Sconto"),
    ("incentive_national", "Incentivo nazionale certo"),
    ("incentive_regional", "Incentivo regionale certo"),
    ("incentive_municipal", "Incentivo comunale certo"),
    ("initial_costs", "Immatricolazione e spese iniziali"),
    ("wallbox", "Wallbox e installazione nette allocate"),
    ("energy", "Energia e carburante"),
    ("maintenance", "Manutenzione ordinaria"),
    ("insurance", "Assicurazione"),
    ("road_tax", "Bollo: calendario inserito"),
    ("parking", "Parcheggio e accessi"),
    ("other", "Altri costi ricorrenti"),
    ("extraordinary", "Intervento straordinario"),
    ("financing", "Finanziamento: flussi netti e spese"),
    ("resale", "Ricavo netto di rivendita auto"),
    ("wallbox_terminal", "Valore terminale wallbox allocato"),
)
ITEM_KEYS = tuple(k for k, _ in ITEMS)

GROUPS = (
    ("capital", "Capitale netto", ("purchase", "discount", "incentive_national", "incentive_regional",
                                   "incentive_municipal", "initial_costs", "wallbox", "financing",
                                   "resale", "wallbox_terminal")),
    ("energy", "Energia", ("energy",)),
    ("maintenance", "Manutenzione e riparazioni", ("maintenance", "extraordinary")),
    ("insurance_tax", "Assicurazione e bollo", ("insurance", "road_tax")),
    ("parking_other", "Parcheggi e altro", ("parking", "other")),
)


@dataclass(frozen=True)
class Loan:
    capital: float = 0.0          # capitale finanziato per il veicolo
    rate: float = 0.0             # tasso annuo effettivo (frazione)
    years: int = 0                # durata del prestito
    fees: float = 0.0             # spese a inizio periodo


@dataclass(frozen=True)
class CarInputs:
    price: float
    consumption: float                     # l/100 km (ICEV) o kWh/100 km al veicolo (BEV), di riferimento
    resale_net: float                      # ricavo netto a fine possesso
    maintenance: float = 0.0               # €/anno alla percorrenza di riferimento maintenance_km_ref
    insurance: float = 0.0                 # €/anno
    discount: float = 0.0
    incentive_national: float = 0.0
    incentive_regional: float = 0.0
    incentive_municipal: float = 0.0
    initial_costs: float = 0.0             # immatricolazione e altre spese iniziali
    parking: float = 0.0                   # €/anno
    other: float = 0.0                     # €/anno
    extraordinary: float = 0.0             # €
    extraordinary_year: int = 1
    road_tax: Sequence[float] = ()         # bollo per anno, 1…N (vuoto = zero, voce non valorizzata)
    loan: Optional[Loan] = None


@dataclass(frozen=True)
class WallboxInputs:
    cost: float = 0.0
    installation: float = 0.0
    contribution: float = 0.0
    share: float = 1.0                     # quota allocata a questa auto
    terminal_value: float = 0.0            # valore terminale della wallbox intera


@dataclass(frozen=True)
class SiteInputs:
    years: int
    annual_km: float
    discount_rate: float
    public_share: float                    # quota di ricarica pubblica (0–1)
    price_home: float
    price_public: float
    fuel_price: float
    charging_efficiency: float             # energia in batteria / energia pagata
    ice: CarInputs
    bev: CarInputs
    wallbox: WallboxInputs = field(default_factory=WallboxInputs)
    ice_corrective: float = 1.0            # correttivo percorso × stagione per la termica
    bev_corrective: float = 1.0            # correttivo percorso × stagione per l'elettrica
    consumption_is_real: bool = False      # consumi già reali: niente correttivi
    bev_measured_at_grid: bool = False     # consumo BEV già alla rete: niente perdite di ricarica
    maintenance_km_share: float = 0.0      # q: quota della manutenzione che dipende dai km (0 = tutta fissa)
    maintenance_km_ref: Optional[float] = None   # km/anno a cui si riferisce la manutenzione inserita

    def __post_init__(self) -> None:
        if not (isinstance(self.years, int) and 1 <= self.years <= 30):
            raise ValueError("gli anni di possesso devono essere un intero tra 1 e 30")
        if not self.annual_km > 0:
            raise ValueError("i chilometri annui devono essere positivi")
        if not self.discount_rate > -1:
            raise ValueError("il tasso di attualizzazione deve essere maggiore di −100%")
        if not 0 <= self.public_share <= 1:
            raise ValueError("la quota di ricarica pubblica deve essere tra 0% e 100%")
        if not 0 < self.charging_efficiency <= 1:
            raise ValueError("il rendimento di ricarica deve essere tra 0% (escluso) e 100%")
        for name in ("price_home", "price_public", "fuel_price", "ice_corrective", "bev_corrective"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} non può essere negativo")
        if not 0 <= self.maintenance_km_share <= 1:
            raise ValueError("la quota della manutenzione che dipende dai km deve essere tra 0 e 1")
        if self.maintenance_km_share > 0 and not (self.maintenance_km_ref or 0) > 0:
            raise ValueError("servono i km a cui si riferisce la manutenzione")
        if not 0 <= self.wallbox.share <= 1:
            raise ValueError("la quota di wallbox allocata deve essere tra 0% e 100%")
        for label, car in (("termica", self.ice), ("elettrica", self.bev)):
            _check_car(label, car, self.years)


def _check_car(label: str, car: CarInputs, years: int) -> None:
    for name in ("price", "consumption", "resale_net", "maintenance", "insurance", "discount",
                 "incentive_national", "incentive_regional", "incentive_municipal", "initial_costs",
                 "parking", "other", "extraordinary"):
        value = getattr(car, name)
        if value is None or (isinstance(value, float) and math.isnan(value)) or value < 0:
            raise ValueError(f"auto {label}: {name} deve essere un numero non negativo")
    if car.extraordinary and not 1 <= car.extraordinary_year <= years:
        raise ValueError(f"auto {label}: l'anno dell'intervento straordinario deve essere tra 1 e {years}")
    if car.road_tax and len(car.road_tax) != years:
        raise ValueError(f"auto {label}: il calendario del bollo deve avere {years} valori")
    if any(v < 0 for v in car.road_tax):
        raise ValueError(f"auto {label}: il bollo non può essere negativo")
    if car.loan:
        if car.loan.capital < 0 or car.loan.fees < 0 or car.loan.rate < 0:
            raise ValueError(f"auto {label}: capitale, tasso e spese del prestito non possono essere negativi")
        if car.loan.capital > 0 and car.loan.years < 1:
            raise ValueError(f"auto {label}: la durata del prestito deve essere almeno 1 anno")


# ---------------------------------------------------------------------------

def loan_payment(loan: Loan) -> float:
    """Rata annua costante posticipata."""
    if loan.capital == 0:
        return 0.0
    if loan.rate == 0:
        return loan.capital / loan.years
    return loan.capital * loan.rate / (1 - (1 + loan.rate) ** (-loan.years))


def loan_balance(loan: Loan, paid_years: int) -> float:
    """Debito residuo dopo `paid_years` rate."""
    if loan.capital == 0 or paid_years >= loan.years:
        return 0.0
    if loan.rate == 0:
        return loan.capital * (1 - paid_years / loan.years)
    a = loan_payment(loan)
    i = loan.rate
    return loan.capital * (1 + i) ** paid_years - a * ((1 + i) ** paid_years - 1) / i


def applied_consumption(inputs: SiteInputs) -> dict:
    """Consumi usati nel calcolo: l/100 km (termica) e kWh/100 km acquistati dalla rete (elettrica)."""
    ice_c = 1.0 if inputs.consumption_is_real else inputs.ice_corrective
    bev_c = 1.0 if inputs.consumption_is_real else inputs.bev_corrective
    eta = 1.0 if inputs.bev_measured_at_grid else inputs.charging_efficiency
    tariff = (1 - inputs.public_share) * inputs.price_home + inputs.public_share * inputs.price_public
    return {
        "ice_l_100km": inputs.ice.consumption * ice_c,
        "bev_kwh_100km_vehicle": inputs.bev.consumption * bev_c,
        "bev_kwh_100km_grid": inputs.bev.consumption * bev_c / eta,
        "electricity_tariff": tariff,
        "efficiency_used": eta,
    }


def cash_flows(inputs: SiteInputs, kind: str, km: Optional[float] = None) -> list[dict]:
    """Flussi anno per anno di un'auto ("ice" o "bev"). Uscite positive, entrate negative."""
    if kind not in ("ice", "bev"):
        raise ValueError("kind deve essere 'ice' o 'bev'")
    car = inputs.ice if kind == "ice" else inputs.bev
    km = inputs.annual_km if km is None else km
    n = inputs.years
    cons = applied_consumption(inputs)
    if kind == "ice":
        energy = km * cons["ice_l_100km"] / 100 * inputs.fuel_price
    else:
        energy = km * cons["bev_kwh_100km_grid"] / 100 * cons["electricity_tariff"]
    home_charging = kind == "bev" and inputs.public_share < 1
    wb = inputs.wallbox
    wallbox_net = (wb.cost + wb.installation - wb.contribution) * wb.share if home_charging else 0.0
    wallbox_terminal = wb.terminal_value * wb.share if home_charging else 0.0
    if inputs.maintenance_km_share > 0:
        m_fixed, m_km = maintenance_split(car.maintenance, inputs.maintenance_km_ref, inputs.maintenance_km_share)
        maintenance = m_fixed + m_km * km
    else:
        maintenance = car.maintenance
    loan = car.loan if car.loan and car.loan.capital > 0 else None
    payment = loan_payment(loan) if loan else 0.0

    rows = []
    for t in range(n + 1):
        row = dict.fromkeys(ITEM_KEYS, 0.0)
        if t == 0:
            row.update(purchase=car.price, discount=-car.discount,
                       incentive_national=-car.incentive_national, incentive_regional=-car.incentive_regional,
                       incentive_municipal=-car.incentive_municipal, initial_costs=car.initial_costs,
                       wallbox=wallbox_net)
            if loan:
                row["financing"] = -loan.capital + loan.fees
        else:
            row.update(energy=energy, maintenance=maintenance, insurance=car.insurance,
                       road_tax=car.road_tax[t - 1] if car.road_tax else 0.0,
                       parking=car.parking, other=car.other)
            if car.extraordinary and t == car.extraordinary_year:
                row["extraordinary"] = car.extraordinary
            if loan and t <= loan.years:
                row["financing"] += payment
        if t == n:
            row["resale"] = -car.resale_net
            row["wallbox_terminal"] = -wallbox_terminal
            if loan:
                row["financing"] += loan_balance(loan, n)
        total = sum(row[k] for k in ITEM_KEYS)
        df = (1 + inputs.discount_rate) ** (-t)
        row.update(t=t, total=total, discount_factor=df, discounted=total * df)
        rows.append(row)
    return rows


def summary(inputs: SiteInputs, kind: str, km: Optional[float] = None) -> dict:
    km = inputs.annual_km if km is None else km
    rows = cash_flows(inputs, kind, km)
    nominal = {k: sum(r[k] for r in rows) for k in ITEM_KEYS}
    pv = {k: sum(r[k] * r["discount_factor"] for r in rows) for k in ITEM_KEYS}
    tco_nom, tco_pv = sum(nominal.values()), sum(pv.values())
    eac = tco_pv * annuity_factor(inputs.discount_rate, inputs.years)
    return {
        "rows": rows,
        "items_nominal": nominal,
        "items_pv": pv,
        "groups_nominal": {g: sum(nominal[k] for k in keys) for g, _, keys in GROUPS},
        "groups_pv": {g: sum(pv[k] for k in keys) for g, _, keys in GROUPS},
        "tco_nominal": tco_nom,
        "tco_pv": tco_pv,
        "eac": eac,
        "cost_per_km": tco_nom / (inputs.years * km),
    }


def delta_pv(inputs: SiteInputs, km: float) -> float:
    """TCO_PV(BEV) − TCO_PV(ICEV) a una data percorrenza annua."""
    return summary(inputs, "bev", km)["tco_pv"] - summary(inputs, "ice", km)["tco_pv"]


def breakeven_km(inputs: SiteInputs, km_min: float, km_max: float, tol: float = 0.5,
                 max_iter: int = 200) -> dict:
    """Percorrenza annua di pareggio in forma chiusa, con gli stati del modello dell'intervista (A2).

    TCO_PV(BEV) − TCO_PV(ICEV) è una retta nei km: A + B · km. Moltiplicando per il fattore di annualità
    si ottengono ΔF = a · A e Δc = −a · B, come nel modello: D* = ΔF / Δc. `km` è il pareggio se cade in
    [km_min, km_max]; se cade fuori è in `root_outside_km` (D04). `tol` e `max_iter` restano per
    compatibilità e non sono più usati.
    """
    if not 0 < km_min < km_max:
        raise ValueError("intervallo di ricerca non valido")
    f_lo, f_hi = delta_pv(inputs, km_min), delta_pv(inputs, km_max)
    slope = (f_hi - f_lo) / (km_max - km_min)
    a = annuity_factor(inputs.discount_rate, inputs.years)
    delta_f = a * (f_lo - slope * km_min)
    delta_c = -a * slope
    # tolleranza relativa: Δc sotto un miliardesimo dei costi in gioco vale zero (rette parallele, D04)
    scale = max(abs(f_lo), abs(f_hi), 1.0) * a
    if abs(delta_c) * km_max <= 1e-9 * scale:
        delta_c = 0.0
    result = classify_breakeven(delta_f, delta_c)
    d_star = result.d_star if result.status in ("ev_cheaper_above", "ev_cheaper_below") else None
    inside = d_star is not None and km_min <= d_star <= km_max
    return {"km": d_star if inside else None, "total_km": d_star * inputs.years if inside else None,
            "d_star": d_star, "status": result.status, "delta_f": delta_f, "delta_c": delta_c,
            "range": (km_min, km_max), "parallel": delta_c == 0.0,
            "root_outside_km": d_star if (d_star is not None and not inside) else None}


def compare(inputs: SiteInputs, km_min: float, km_max: float, chart_max_km: float,
            chart_points: int = 25) -> dict:
    """Tutto ciò che mostra la sezione «Il confronto»."""
    ice, bev = summary(inputs, "ice"), summary(inputs, "bev")
    be = breakeven_km(inputs, km_min, km_max)
    top = max(chart_max_km, (be["km"] or 0) * 1.3)
    xs = [km_min + (top - km_min) * i / (chart_points - 1) for i in range(chart_points)]
    curve = [{"km": x, "ice": summary(inputs, "ice", x)["tco_pv"], "bev": summary(inputs, "bev", x)["tco_pv"]}
             for x in xs]
    return {
        "ice": ice,
        "bev": bev,
        "delta_pv": bev["tco_pv"] - ice["tco_pv"],
        "delta_nominal": bev["tco_nominal"] - ice["tco_nominal"],
        "breakeven": be,
        "curve": curve,
        "consumption": applied_consumption(inputs),
    }


def with_changes(inputs: SiteInputs, **changes) -> SiteInputs:
    return replace(inputs, **changes)
