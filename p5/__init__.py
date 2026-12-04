"""P5 – Termico o elettrico: modello di costo e catalogo (specifica v2)."""
from .cashflow import CASHFLOW_ITEMS, PHASES, cash_flows, tco_summary
from .catalog import (
    NOTE_COMBINED_ONLY,
    POWERTRAINS,
    Catalog,
    CatalogEntry,
    RoadClassConsumption,
    catalog_from_mapping,
    load_catalog,
    road_class_consumption,
)
from .model import (
    BREAKEVEN_STATUSES,
    ROAD_CLASSES,
    BreakevenResult,
    CapitalCost,
    CommonParams,
    MissingDataError,
    VehicleParams,
    annual_tco,
    annuity_factor,
    breakdown,
    breakeven,
    capital_cost,
    classify_breakeven,
    effective_electricity_price,
    energy_per_km,
    fixed_costs,
    purchase_price,
    road_tax_average,
    road_tax_equivalent,
    maintenance_split,
    sweep_alpha,
    tco_per_km,
    variable_cost,
)
from .parameters import Parameters, ParamSpec, load_parameters, parameters_from_mapping

__all__ = [name for name in dir() if not name.startswith("_")]
