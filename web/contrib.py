"""Contributo volontario e anonimo (richiesta del 13/12, §3–§4): si salva solo con il consenso.

Dove: Postgres se c'è la variabile d'ambiente DATABASE_URL (sul sito pubblicato), oppure un file SQLite se c'è
CONTRIB_SQLITE (sviluppo e test). Senza nessuna delle due la raccolta è spenta e il sito funziona come prima.

Cosa: solo i campi elencati in `build_record`. Nessun IP, nessuna posizione, il comune ridotto a regione. Il
browser genera un codice casuale e lo tiene per sé; il server ne salva solo l'impronta (sha256), che serve a
cancellare. I dati scadono dopo `retention_days` e si cancellano a ogni scrittura e a ogni lettura.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from p5.pilot import clean_demo
from p5.experiments import assign_arm, breakeven_gap, episode_pair, quality_flags, summary_if_enough

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
router = APIRouter(prefix="/api/contrib")


def privacy() -> dict:
    return yaml.safe_load((DATA / "privacy.yaml").read_text(encoding="utf-8"))


# ── Archivio ────────────────────────────────────────────────────────────────

class Store:
    """Archivio minimo: una tabella, i dati in JSON. Postgres o SQLite con lo stesso codice."""

    def __init__(self, url: Optional[str] = None, sqlite_path: Optional[str] = None):
        if url:
            import psycopg
            self.kind, self.ph = "postgres", "%s"
            self._connect = lambda: psycopg.connect(url, autocommit=True)
        elif sqlite_path:
            self.kind, self.ph = "sqlite", "?"
            self._connect = lambda: sqlite3.connect(sqlite_path)
        else:
            raise ValueError("nessun archivio configurato")
        self._run("CREATE TABLE IF NOT EXISTS contributions (token_hash TEXT PRIMARY KEY, created TEXT NOT NULL, "
                  "expires TEXT NOT NULL, consent_version TEXT NOT NULL, data TEXT NOT NULL)")

    def _run(self, sql: str, args: tuple = (), fetch: bool = False):
        sql = sql.replace("?", self.ph)
        con = self._connect()
        try:
            cur = con.cursor()
            cur.execute(sql, args)
            rows = cur.fetchall() if fetch else None
            count = cur.rowcount
            if self.kind == "sqlite":
                con.commit()
            return rows if fetch else count
        finally:
            con.close()

    def purge(self, today: date) -> int:
        return self._run("DELETE FROM contributions WHERE expires < ?", (today.isoformat(),))

    def save(self, token_hash: str, record: dict, today: date, retention_days: int, version: str) -> str:
        self.purge(today)
        expires = (today + timedelta(days=retention_days)).isoformat()
        self._run("DELETE FROM contributions WHERE token_hash = ?", (token_hash,))
        self._run("INSERT INTO contributions (token_hash, created, expires, consent_version, data) VALUES (?, ?, ?, ?, ?)",
                  (token_hash, today.isoformat(), expires, version, json.dumps(record, ensure_ascii=False)))
        return expires

    def delete(self, token_hash: str) -> int:
        return self._run("DELETE FROM contributions WHERE token_hash = ?", (token_hash,))

    def rows(self, today: date) -> list[dict]:
        self.purge(today)
        return [json.loads(r[0]) for r in self._run("SELECT data FROM contributions", fetch=True)]

    def count_token(self, token_hash: str) -> int:
        return len(self._run("SELECT 1 FROM contributions WHERE token_hash = ?", (token_hash,), fetch=True))


def get_store() -> Optional[Store]:
    url, path = os.environ.get("DATABASE_URL"), os.environ.get("CONTRIB_SQLITE")
    if not (url or path):
        return None
    return Store(url=url, sqlite_path=None if url else path)


def token_hash(token: str) -> str:
    if not token or len(token) < 16:
        raise ValueError("codice non valido")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ── Record minimo ───────────────────────────────────────────────────────────

ANSWER_KEYS = ("km", "roads", "parking", "years", "wallbox", "incentive", "work", "pv")
OPTIONAL_KEYS = {"office_days": (0, 7), "trip_planning": ("pianifico", "strada_facendo", "non_so"),
                 "weighs_more": ("iniziale", "mensile", "uguale"), "payback_years": (0, 30),
                 "refuel_habit": ("spia", "prima", "non_so"), "convince": (1, 5)}


def _clean_optional(extra: dict) -> dict:
    out = {}
    for k, allowed in OPTIONAL_KEYS.items():
        v = extra.get(k)
        if v is None:
            continue
        if isinstance(allowed[0], (int, float)):
            if isinstance(v, (int, float)) and allowed[0] <= v <= allowed[1]:
                out[k] = v
        elif v in allowed:
            out[k] = v
    return out


def build_record(answers: dict, *, region: Optional[str], bet: dict, verdict: dict, arms: dict, episodes: dict,
                 extra: dict, duration_s: Optional[float], cars: dict, quality: dict,
                 pilot: Optional[dict] = None, demo: Optional[dict] = None) -> dict:
    """Solo i campi necessari. Il comune non entra: entra la regione. La settimana entra come riassunto."""
    rec_answers = {k: answers[k] for k in ANSWER_KEYS if k in answers and isinstance(answers[k], (int, float, str, bool))}
    trips = answers.get("trips")
    if isinstance(trips, dict):
        rec_answers["trips"] = {k: trips[k] for k in ("km", "per_year") if isinstance(trips.get(k), (int, float))}
    week = answers.get("week")
    week_summary = None
    if isinstance(week, dict) and week.get("trips") is not None:
        week_summary = {"n_trips": len(week.get("trips") or []), "n_long_trips": len(week.get("long_trips") or []),
                        "template": week.get("template") if isinstance(week.get("template"), str) else None}
    km_ep = episodes.get("km") or {}
    final_km = answers.get("km") if isinstance(answers.get("km"), (int, float)) else None
    ep_km = episode_pair(km_ep.get("derived"), final_km if km_ep.get("derived") is not None else None)
    ep_km.update({"week_km": km_ep.get("week_km"), "typical": km_ep.get("typical"),
                  "anchor_arm": arms.get("anchoring"), "provenance": "dichiarato"})
    annual = verdict.get("km")
    return {
        "answers": rec_answers, "week": week_summary, "region": region,
        "cars": {k: cars.get(k) for k in ("thermal", "electric")},
        "bet": {"ev_wins": bet.get("ev_wins"), "km": bet.get("km")},
        "verdict": {k: verdict.get(k) for k in ("winner", "delta", "d_star", "confidence", "km")},
        "breakeven_gap": breakeven_gap(bet.get("km"), verdict.get("d_star")),
        "arms": {k: arms.get(k) for k in ("anchoring", "framing")},
        "episodes": {"km": ep_km,
                     "years_last_car": episodes.get("years_last_car") if isinstance(episodes.get("years_last_car"), (int, float)) else None,
                     "last_long_trip": episodes.get("last_long_trip") if episodes.get("last_long_trip") in
                     ("questo_mese", "quest_anno", "oltre_un_anno", "mai") else None},
        "optional": _clean_optional(extra),
        "duration_s": duration_s,
        "quality": quality_flags(duration_s, annual, min_duration_s=quality["min_duration_s"],
                                 max_annual_km=quality["max_annual_km"]),
        "pilot": pilot,          # fase 5 del 16/12: solo i campi di p5.pilot.pilot_fields
        "demo": demo,            # due fasce larghe, facoltative
    }


# ── API ─────────────────────────────────────────────────────────────────────

class ArmsIn(BaseModel):
    session: str


class ContribIn(BaseModel):
    token: str
    consent: bool = False
    interview: dict[str, Any]                    # lo stesso corpo di /api/interview
    arms: dict[str, Any] = Field(default_factory=dict)
    episodes: dict[str, Any] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)
    duration_s: Optional[float] = None
    bias: dict[str, Any] = Field(default_factory=dict)   # giochi e stime della sessione (fase 5 del 16/12)
    demo: dict[str, Any] = Field(default_factory=dict)   # fascia d'età e tipo di zona


class TokenIn(BaseModel):
    token: str


@router.get("/setup")
def setup() -> dict:
    p = privacy()
    return {"active": get_store() is not None, "consent": p["consent"], "retention_days": p["retention_days"],
            "min_group": p["min_group"], "consent_version": p["consent_version"], "demographics": p["demographics"]}


def _demo_options(p: dict) -> dict:
    return {k: [o[0] for o in v["options"]] for k, v in p["demographics"].items()}


def _pilot(body: "ContribIn", req, winner: Optional[str]) -> dict:
    """Campi della prova pilota: stime prima e dopo, divari calcolati con la stessa funzione dei moduli."""
    from p5.bias import bill_bands
    from p5.pilot import clean_guesses, pilot_fields
    from web.interview_api import BiasIn, _data, bias as bias_report_api
    params = _data()[0]
    n_fuel, n_power = len(bill_bands(params, "fuel_bill")), len(bill_bands(params, "power_bill"))
    b = body.bias if isinstance(body.bias, dict) else {}
    tyre = b.get("tyre_self_efficacy")
    base = {k: b.get(k) for k in ("range_guess_km", "longest_km", "longest_times", "reserve")}

    def report(guesses: dict) -> Optional[dict]:
        if all(v is None for v in guesses.values()):
            return None
        try:
            return bias_report_api(BiasIn(thermal_id=req.thermal_id, electric_id=req.electric_id, answers=req.answers,
                                          bias={**base, **guesses}))
        except HTTPException:
            return None

    pre = clean_guesses(b.get("pre") or b, n_fuel, n_power)
    post = clean_guesses(b.get("post"), n_fuel, n_power)
    return pilot_fields(b, tyre, n_fuel=n_fuel, n_power=n_power, report_pre=report(pre),
                        report_post=report(post), winner=winner)


@router.post("/arms")
def arms(body: ArmsIn) -> dict:
    p = privacy()
    seed = p["experiments"]["seed"]
    try:
        return {name: assign_arm(body.session, name, cfg["arms"], seed) for name, cfg in p["experiments"].items()
                if isinstance(cfg, dict)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("")
def contribute(body: ContribIn) -> dict:
    if not body.consent:
        raise HTTPException(status_code=422, detail="senza consenso non si salva nulla")
    store = get_store()
    if store is None:
        raise HTTPException(status_code=503, detail="la raccolta dei dati non è attiva")
    from web.interview_api import InterviewIn, evaluate
    p = privacy()
    try:
        h = token_hash(body.token)
        req = InterviewIn(**{**body.interview, "level": 1, "story": False})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result = evaluate(req)
    s = result["summary"]
    terr = yaml.safe_load((DATA / "territory.yaml").read_text(encoding="utf-8"))
    place = req.answers.get("place")
    region = next((m.get("region") for m in terr.get("municipalities", []) if m.get("name") == place), None)
    record = build_record(req.answers, region=region, bet=req.bet.model_dump(), arms=body.arms, episodes=body.episodes,
                          verdict={"winner": s["winner"], "delta": s["delta"], "d_star": s["d_star"],
                                   "confidence": s["confidence"], "km": s["km"]},
                          extra=body.extra, duration_s=body.duration_s,
                          cars={"thermal": req.thermal_id, "electric": req.electric_id}, quality=p["quality"],
                          pilot=_pilot(body, req, s["winner"]), demo=clean_demo(body.demo, _demo_options(p)))
    expires = store.save(h, record, date.today(), int(p["retention_days"]), str(p["consent_version"]))
    return {"saved": True, "expires": expires}


@router.post("/delete")
def delete(body: TokenIn) -> dict:
    store = get_store()
    if store is None:
        raise HTTPException(status_code=503, detail="la raccolta dei dati non è attiva")
    try:
        return {"deleted": store.delete(token_hash(body.token))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/stats")
def stats() -> dict:
    """Confronto con gli altri: solo aggregati e solo con almeno `min_group` persone."""
    store = get_store()
    if store is None:
        return {"active": False}
    p = privacy()
    k = int(p["min_group"])
    rows = [r for r in store.rows(date.today()) if not r.get("quality")]
    return {"active": True, "bet_km": summary_if_enough([(r.get("bet") or {}).get("km") for r in rows], k),
            "breakeven_gap": summary_if_enough([r.get("breakeven_gap") for r in rows], k),
            "annual_km": summary_if_enough([(r.get("verdict") or {}).get("km") for r in rows], k)}


def pilot_rows(store: Optional[Store], p: dict) -> tuple[list[dict], bool]:
    """Righe della prova pilota senza segnali di qualità; se sono meno di `min_group`, le righe d'esempio inventate."""
    from p5.pilot import example_rows, flat_row
    rows = [flat_row(r) for r in store.rows(date.today()) if r.get("pilot") and not r.get("quality")] if store else []
    if len(rows) >= int(p["min_group"]):
        return rows, False
    from web.interview_api import _data
    params, ex = _data()[0], p["pilot_view"]["example"]
    opts = _demo_options(p)
    return example_rows(int(ex["n"]), int(ex["seed"]), ages=opts["age_band"], zones=opts["zone"], cars=ex["cars"],
                        range_threshold=params.value("bias.gap_range_threshold"),
                        saving_threshold=params.value("bias.gap_saving_threshold")), True


@router.get("/pilot-view")
def pilot_view_api() -> dict:
    """Vista aggregata di dimostrazione (fase 5): conteggi e medie, solo gruppi con almeno `min_group` persone."""
    from p5.pilot import pilot_view
    p = privacy()
    rows, example = pilot_rows(get_store(), p)
    view = pilot_view(rows, int(p["min_group"]))
    if view and not example:   # nomi delle auto dal catalogo
        from web.interview_api import _data
        catalog = _data()[2]
        for g in view["concessionario"]["per_auto"]:
            try:
                g["gruppo"] = catalog.by_id(g["gruppo"]).display_name
            except KeyError:
                pass
    labels = {k: dict((o[0], o[1]) for o in v["options"]) for k, v in p["demographics"].items()}
    return {"example": example, "min_group": int(p["min_group"]), "view": view, "labels": labels}
