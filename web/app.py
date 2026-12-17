"""Sito «Termico vs Elettrico» – calcolatore TCO.

Avvio, dalla cartella p5_v2:
    python -m uvicorn web.app:app --reload
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Optional

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from p5.catalog import load_catalog, road_class_consumption  # noqa: E402
from p5.bias import real_range_km  # noqa: E402
from p5.configurator import POWERTRAIN_LABELS  # noqa: E402
from p5.model import MissingDataError  # noqa: E402
from p5.parameters import load_parameters  # noqa: E402
from p5.site_model import GROUPS, ITEMS, CarInputs, Loan, SiteInputs, WallboxInputs, compare  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
PRESETS_FILE = ROOT / "data" / "site_presets.yaml"
REQUESTS_DIR = ROOT / "data" / "richieste"

IMAGES = ROOT / "data" / "images"

from web.interview_api import router as interview_router  # noqa: E402
from web.contrib import router as contrib_router  # noqa: E402

app = FastAPI(title="Volta – termica o elettrica: il costo vero", version="1.1.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/images", StaticFiles(directory=IMAGES), name="images")
app.include_router(interview_router)
app.include_router(contrib_router)


@app.get("/intervista", include_in_schema=False)
def interview_page() -> FileResponse:
    return FileResponse(STATIC / "intervista.html")


@app.get("/metodologia", include_in_schema=False)
def methodology_page() -> FileResponse:
    return FileResponse(STATIC / "metodologia.html")


@app.get("/motore", include_in_schema=False)
def engine_page() -> FileResponse:
    return FileResponse(STATIC / "motore.html")


@app.get("/vista-aggregata", include_in_schema=False)
def pilot_view_page() -> FileResponse:
    """Fase 5 del 16/12: vista aggregata di dimostrazione (beta, mock-up)."""
    return FileResponse(STATIC / "vista-aggregata.html")


@app.get("/come-e-calcolato", include_in_schema=False)
def story_page() -> FileResponse:
    return FileResponse(STATIC / "come-e-calcolato.html")


def load_presets() -> dict:
    return yaml.safe_load(PRESETS_FILE.read_text(encoding="utf-8"))


# ── Modelli della richiesta ──────────────────────────────────────────────────

class LoanIn(BaseModel):
    capital: float = 0
    rate_pct: float = 0
    years: int = 0
    fees: float = 0


class CarIn(BaseModel):
    price: float
    consumption: float
    resale_net: float
    maintenance: float = 0
    insurance: float = 0
    discount: float = 0
    incentive_national: float = 0
    incentive_regional: float = 0
    incentive_municipal: float = 0
    initial_costs: float = 0
    parking: float = 0
    other: float = 0
    extraordinary: float = 0
    extraordinary_year: int = 1
    road_tax: list[float] = Field(default_factory=list)
    loan: Optional[LoanIn] = None
    catalog_id: Optional[str] = None     # auto scelta dal catalogo: consumo per percorso dal catalogo


class WallboxIn(BaseModel):
    cost: float = 0
    installation: float = 0
    contribution: float = 0
    share_pct: float = 100
    terminal_value: float = 0


class ComputeIn(BaseModel):
    years: int
    annual_km: float
    discount_rate_pct: float
    public_share_pct: float
    price_home: float
    price_public: float
    fuel_price: float
    charging_efficiency_pct: float
    route: str = "misto"
    season: str = "media"
    consumption_is_real: bool = False
    bev_measured_at_grid: bool = False
    financing_enabled: bool = False
    maintenance_km_share_pct: float = 0      # q in %: quota della manutenzione che dipende dai km
    maintenance_km_ref: Optional[float] = None
    ice: CarIn
    bev: CarIn
    wallbox: WallboxIn = Field(default_factory=WallboxIn)


class ReportIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., max_length=200)
    message: str = Field("", max_length=5000)
    snapshot: Optional[dict] = None


def _car(c: CarIn, financing: bool) -> CarInputs:
    loan = None
    if financing and c.loan and c.loan.capital > 0:
        loan = Loan(capital=c.loan.capital, rate=c.loan.rate_pct / 100, years=c.loan.years, fees=c.loan.fees)
    data = c.model_dump(exclude={"loan", "road_tax", "catalog_id"})
    return CarInputs(**data, road_tax=tuple(c.road_tax), loan=loan)


def build_inputs(body: ComputeIn, presets: dict) -> SiteInputs:
    routes, seasons = presets["routes"], presets["seasons"]
    if body.route not in routes:
        raise ValueError(f"percorso non previsto: {body.route}")
    if body.season not in seasons:
        raise ValueError(f"stagione non prevista: {body.season}")
    route, season = routes[body.route], seasons[body.season]
    ice_car, bev_car = body.ice, body.bev
    corrective = {"ice": route["ice"] * season["ice"], "bev": route["bev"] * season["bev"]}
    if body.ice.catalog_id or body.bev.catalog_id:
        catalog, _ = load_vehicle_catalog()
        for kind, car in (("ice", body.ice), ("bev", body.bev)):
            if not car.catalog_id:
                continue
            entry = catalog.by_id(car.catalog_id)
            if entry.is_electric != (kind == "bev"):
                raise ValueError(f"{entry.display_name} non è un'auto {'elettrica' if kind == 'bev' else 'termica'}")
            consumption = catalog_consumption(entry, route["alphas"])
            if kind == "ice":
                ice_car = car.model_copy(update={"consumption": consumption})
            else:
                bev_car = car.model_copy(update={"consumption": consumption})
            corrective[kind] = season[kind]   # il percorso è già nel consumo del catalogo
    return SiteInputs(
        years=body.years, annual_km=body.annual_km, discount_rate=body.discount_rate_pct / 100,
        public_share=body.public_share_pct / 100, price_home=body.price_home, price_public=body.price_public,
        fuel_price=body.fuel_price, charging_efficiency=body.charging_efficiency_pct / 100,
        ice=_car(ice_car, body.financing_enabled), bev=_car(bev_car, body.financing_enabled),
        wallbox=WallboxInputs(cost=body.wallbox.cost, installation=body.wallbox.installation,
                              contribution=body.wallbox.contribution, share=body.wallbox.share_pct / 100,
                              terminal_value=body.wallbox.terminal_value),
        ice_corrective=corrective["ice"], bev_corrective=corrective["bev"],
        consumption_is_real=body.consumption_is_real, bev_measured_at_grid=body.bev_measured_at_grid,
        maintenance_km_share=body.maintenance_km_share_pct / 100, maintenance_km_ref=body.maintenance_km_ref,
    )


# ── Catalogo ────────────────────────────────────────────────────────────────

def load_vehicle_catalog():
    """Catalogo vero se compilato, altrimenti quello di prova (segnalato)."""
    real = load_catalog(ROOT / "data" / "catalog.yaml")
    if len(real) and os.environ.get("P5_CATALOG_DEMO") != "1":
        return real, False
    return load_catalog(ROOT / "data" / "demo" / "catalog_demo.yaml"), True


def catalog_consumption(entry, alphas: dict) -> float:
    """Consumo del catalogo pesato sulle classi di strada del percorso (l/100 km o kWh/100 km)."""
    params = load_parameters(ROOT / "data" / "parameters.yaml")
    mild = road_class_consumption(entry, params).mild
    return sum(alphas[k] * mild[k] for k in alphas)


# ── Rotte ───────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Landing (16/12, fase 1): Volta e un solo pulsante «Inizia» verso l'intervista."""
    return FileResponse(STATIC / "landing.html")


HOME_IMAGE_DIR = IMAGES / "home"
HOME_IMAGE_NAMES = ("hero.webp", "hero.jpg", "hero.jpeg", "hero.png")


@app.get("/api/home-image", include_in_schema=False)
def home_image() -> dict:
    """Immagine della home (richiesta dell'8/12, punto 3): il primo file hero.* in data/images/home, se c'è.

    Il testo alternativo sta in data/images/home/alt.txt. Senza file la home mostra un segnaposto neutro.
    """
    for name in HOME_IMAGE_NAMES:
        if (HOME_IMAGE_DIR / name).is_file():
            alt_file = HOME_IMAGE_DIR / "alt.txt"
            alt = alt_file.read_text(encoding="utf-8").strip() if alt_file.is_file() else ""
            return {"src": f"/images/home/{name}", "alt": alt}
    return {"src": None, "alt": ""}


@app.get("/esperto", include_in_schema=False)
def expert_page() -> FileResponse:
    """Calcolatore con tutti i dati: modalità esperto, aperta solo su richiesta (richiesta del gruppo dell'8/12)."""
    return FileResponse(STATIC / "index.html")


@app.get("/api/presets")
def presets() -> dict:
    data = load_presets()
    data["items"] = [{"key": k, "label": label} for k, label in ITEMS]
    data["groups"] = [{"key": k, "label": label} for k, label, _ in GROUPS]
    # manutenzione (A1): q e km di riferimento da parameters.yaml, con fonte e tipo
    params = load_parameters(ROOT / "data" / "parameters.yaml")
    data["maintenance"] = {}
    for name in ("maintenance_km_share", "maintenance_km_ref"):
        sp = params.spec(f"category.{name}")
        data["maintenance"][name] = {"value": sp.base, "min": sp.min, "max": sp.max, "source": sp.source,
                                     "kind": sp.kind}
    return data


@app.post("/api/compute")
def compute(body: ComputeIn) -> dict:
    p = load_presets()
    try:
        inputs = build_inputs(body, p)
        be = p["breakeven"]
        result = compare(inputs, be["search_min_km"], be["search_max_km"], be["chart_max_km"])
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'")) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    for kind in ("ice", "bev"):
        result[kind].pop("rows")
    return result


@app.get("/api/catalog")
def catalog() -> dict:
    """Auto del catalogo con prezzo, consumo per percorso e dati mancanti."""
    entries, is_demo = load_vehicle_catalog()
    params = load_parameters(ROOT / "data" / "parameters.yaml")
    routes = load_presets()["routes"]
    vehicles = []
    for e in entries.entries:
        item = {
            "id": e.id, "brand": e.data["brand"], "model": e.data["model"], "version": e.data["version"],
            "powertrain": e.powertrain, "powertrain_label": POWERTRAIN_LABELS[e.powertrain],
            "kind": "bev" if e.is_electric else "ice", "segment": e.data["segment"],
            "body_type": e.data["body_type"], "price": e.get("price.list_eur"),
            "price_date": e.get("price.date"), "price_source": e.get("price.source"),
            "power_kw": e.get("power_kw"), "battery_kwh": e.get("battery_usable_kwh"),
            "missing": list(e.missing), "consumption": None, "range_real_km": None, "notes": [], "error": None,
            "image": f"/images/{e.get('image_file')}" if e.get("image_file") and (IMAGES / e.get("image_file")).exists() else None,
            "image_credit": e.get("image_credit"),
        }
        try:
            cons = road_class_consumption(e, params)
            item["consumption"] = {r: sum(v["alphas"][k] * cons.mild[k] for k in v["alphas"]) for r, v in routes.items()}
            item["notes"] = list(cons.notes)
            if e.is_electric:   # file del 16/12: autonomia reale per il gioco «Indovina», mai nel calcolo
                item["range_real_km"] = real_range_km(item["battery_kwh"], cons.mild["highway"])
        except MissingDataError as exc:
            item["error"] = str(exc)
        if item["price"] is None and not item["error"]:
            item["error"] = "prezzo di listino mancante"
        vehicles.append(item)
    return {"is_demo": is_demo, "vehicles": vehicles}


def _norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


# Nomi abbreviati usati nelle fonti del file dati → nomi delle Regioni.
_ALIASES = {"friulivg": "friuliveneziagiulia", "trentinoaa": "trentinoaltoadige"}


@app.get("/api/territory")
def territory() -> dict:
    """Regioni dei capoluoghi e regola del bollo per le elettriche (solo come indicazione, da verificare)."""
    data = yaml.safe_load((ROOT / "data" / "territory.yaml").read_text(encoding="utf-8"))
    regions = sorted({m["region"] for m in data["municipalities"]})
    by_norm = {_norm(r): r for r in regions}
    rules = {}
    for entry in data["road_tax_bev"]["regions"]:
        for raw in entry["regions"]:
            for part in raw.split("/"):
                key = _ALIASES.get(_norm(part), _norm(part))
                if key in by_norm:
                    rules[by_norm[key]] = {"rule": entry["rule"], "source": entry["source"],
                                           "verification": entry["verification"]}
    return {"regions": regions, "rules": rules}


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.post("/api/report")
def report(body: ReportIn) -> dict:
    """Registra la richiesta di report. L'invio per email non è configurato: la richiesta resta in data/richieste/."""
    if not EMAIL_RE.match(body.email.strip()):
        raise HTTPException(status_code=422, detail="indirizzo email non valido")
    REQUESTS_DIR.mkdir(parents=True, exist_ok=True)
    record = {"received_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              **body.model_dump()}
    with (REQUESTS_DIR / "richieste.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"status": "saved"}
