"""Sito «Termico vs Elettrico» – calcolatore TCO.

Avvio, dalla cartella p5_v2:
    python -m uvicorn web.app:app --reload
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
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

from p5.site_model import GROUPS, ITEMS, CarInputs, Loan, SiteInputs, WallboxInputs, compare  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
PRESETS_FILE = ROOT / "data" / "site_presets.yaml"
REQUESTS_DIR = ROOT / "data" / "richieste"

app = FastAPI(title="Termico vs Elettrico – calcolatore TCO", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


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
    data = c.model_dump(exclude={"loan", "road_tax"})
    return CarInputs(**data, road_tax=tuple(c.road_tax), loan=loan)


def build_inputs(body: ComputeIn, presets: dict) -> SiteInputs:
    routes, seasons = presets["routes"], presets["seasons"]
    if body.route not in routes:
        raise ValueError(f"percorso non previsto: {body.route}")
    if body.season not in seasons:
        raise ValueError(f"stagione non prevista: {body.season}")
    route, season = routes[body.route], seasons[body.season]
    return SiteInputs(
        years=body.years, annual_km=body.annual_km, discount_rate=body.discount_rate_pct / 100,
        public_share=body.public_share_pct / 100, price_home=body.price_home, price_public=body.price_public,
        fuel_price=body.fuel_price, charging_efficiency=body.charging_efficiency_pct / 100,
        ice=_car(body.ice, body.financing_enabled), bev=_car(body.bev, body.financing_enabled),
        wallbox=WallboxInputs(cost=body.wallbox.cost, installation=body.wallbox.installation,
                              contribution=body.wallbox.contribution, share=body.wallbox.share_pct / 100,
                              terminal_value=body.wallbox.terminal_value),
        ice_corrective=route["ice"] * season["ice"], bev_corrective=route["bev"] * season["bev"],
        consumption_is_real=body.consumption_is_real, bev_measured_at_grid=body.bev_measured_at_grid,
    )


# ── Rotte ───────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/presets")
def presets() -> dict:
    data = load_presets()
    data["items"] = [{"key": k, "label": label} for k, label in ITEMS]
    data["groups"] = [{"key": k, "label": label} for k, label, _ in GROUPS]
    return data


@app.post("/api/compute")
def compute(body: ComputeIn) -> dict:
    p = load_presets()
    try:
        inputs = build_inputs(body, p)
        be = p["breakeven"]
        result = compare(inputs, be["search_min_km"], be["search_max_km"], be["chart_max_km"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    for kind in ("ice", "bev"):
        result[kind].pop("rows")
    return result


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
