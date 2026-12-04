"""Specifica v3, §14.5 (e §14.2 per la temperatura). Numeri INVENTATI del caso base 14.1."""
import pytest

from p5.experience import (
    STAGES,
    InterviewState,
    Range,
    bet_gap,
    confidence,
    cumulative_cost,
    delta,
    export_story_json,
    flip_requirement,
    next_question,
    progress,
    residual_sensitivity,
    temperature_factor,
    volta_mood,
)

REL = 0.01
BASE = {
    "common.r": 0.01, "common.T": 6, "common.adt_km": 10250, "common.alpha_urban": 0.5, "common.alpha_highway": 0.0,
    "common.beta": 0.9, "common.pv_share": 0.0, "common.fuel_price": 1.80, "common.price_home": 0.22,
    "common.price_public": 0.45, "common.eta_home": 1 / 1.1, "common.eta_public": 1 / 1.1,
    "thermal.list_price": 20000, "thermal.registration_cost": 0, "thermal.residual_value": 8000,
    "thermal.insurance": 600, "thermal.road_tax": 200, "thermal.maintenance_per_km": 0.040,
    "thermal.fe_urban": 7, "thermal.fe_extra": 5, "thermal.fe_highway": 5,
    "electric.list_price": 30000, "electric.registration_cost": 0, "electric.wallbox_cost": 1000,
    "electric.residual_value": 11000, "electric.insurance": 650, "electric.road_tax": 150,
    "electric.maintenance_per_km": 0.025, "electric.fe_urban": 14, "electric.fe_extra": 18, "electric.fe_highway": 18,
    "electric.incentive": 0, "electric.discount": 0,
}
THRESHOLDS = {"volta_low": 0.35, "volta_high": 0.60, "gap_surprise": 0.5}


@pytest.fixture
def state():
    return InterviewState(values=dict(BASE), ranges={
        "common.fuel_price": Range(1.6, 1.8, 2.1, "inventato"),
        "common.price_home": Range(0.18, 0.22, 0.30, "inventato"),
        "electric.residual_value": Range(8000, 11000, 13000, "inventato"),
        "electric.incentive": Range(0, 0, 3000, "inventato"),
        "common.alpha_urban": Range(0.2, 0.5, 0.8, "inventato"),
    })


def test_base_verdict(state):
    assert delta(state) == pytest.approx(588, rel=REL)      # la termica costa meno a 10250 km/anno


# --- flip_requirement ---------------------------------------------------------

def test_flip_fuel_price(state):
    assert flip_requirement(state, "common.fuel_price") == pytest.approx(2.756, rel=REL)


def test_flip_incentive_and_discount(state):
    assert flip_requirement(state, "electric.incentive") == pytest.approx(3408, rel=REL)
    assert flip_requirement(state, "electric.discount") == pytest.approx(3408, rel=REL)


def test_flip_km_is_breakeven(state):
    assert flip_requirement(state, "common.adt_km") == pytest.approx(17579, rel=REL)


def test_flip_impossible(state):
    cheap_ev = state.with_values(electric__list_price=15000, electric__wallbox_cost=0)
    assert delta(cheap_ev) < 0
    assert flip_requirement(cheap_ev, "electric.incentive") is None    # servirebbe un incentivo negativo
    with pytest.raises(ValueError):
        flip_requirement(state, "common.r")


# --- cumulative_cost ----------------------------------------------------------

def test_cumulative_cost(state):
    out = cumulative_cost(state, 72)
    assert out["initial"] == {"thermal": 20000, "electric": 31000}
    assert out["annual_running"]["thermal"] == pytest.approx(2317, rel=REL)
    assert out["annual_running"]["electric"] == pytest.approx(1494.6, rel=REL)
    saving = out["annual_running"]["thermal"] - out["annual_running"]["electric"]
    assert saving == pytest.approx(822.4, rel=REL)
    assert out["crossover_month"] == pytest.approx(161, abs=1)
    assert out["crossover_within_horizon"] is False
    assert out["net_at_horizon"]["thermal"] == pytest.approx(25902, rel=REL)
    assert out["net_at_horizon"]["electric"] == pytest.approx(28968, rel=REL)
    assert len(out["thermal"]) == 73


# --- confidence ---------------------------------------------------------------

def test_confidence_bounds_and_reproducible(state):
    c1 = confidence(state, 400, seed=3)
    assert 0 <= c1 <= 1
    assert confidence(state, 400, seed=3) == c1


def test_confidence_is_one_without_uncertainty(state):
    fixed = InterviewState(values=dict(BASE), ranges={k: Range(BASE[k], BASE[k], BASE[k]) for k in state.ranges})
    assert confidence(fixed, 200, seed=1) == 1.0
    answered = InterviewState(values=dict(BASE), ranges=state.ranges, answered=frozenset(state.ranges))
    assert confidence(answered, 200, seed=1) == 1.0


def test_confidence_independent_of_order(state):
    reordered = InterviewState(values=dict(BASE), ranges=dict(reversed(list(state.ranges.items()))))
    assert confidence(reordered, 300, seed=9) == confidence(state, 300, seed=9)


def test_answering_raises_confidence(state):
    open_ = confidence(state, 500, seed=2)
    closed = confidence(state.answer("electric.residual_value", 11000).answer("common.fuel_price", 1.8), 500, seed=2)
    assert closed >= open_


# --- next_question --------------------------------------------------------------

def test_next_question_single(state):
    assert next_question(state, ["electric.incentive"]) == "electric.incentive"


def test_next_question_picks_largest_swing(state):
    # incentivo 0..3000 → circa 518 €/anno; prezzo casa 0,18..0,30 → circa 0,12·16/100·0,9·1,1·10250 ≈ 195 €/anno
    assert next_question(state, ["common.price_home", "electric.incentive"]) == "electric.incentive"
    assert next_question(state.answer("electric.incentive", 0), ["common.price_home", "electric.incentive"]) == "common.price_home"
    assert next_question(state, []) is None


def test_next_question_tie_follows_declared_order():
    s = InterviewState(values=dict(BASE), ranges={"electric.incentive": Range(0, 0, 1000),
                                                    "electric.discount": Range(0, 0, 1000)})
    assert next_question(s, ["electric.discount", "electric.incentive"]) == "electric.discount"
    assert next_question(s, ["electric.incentive", "electric.discount"]) == "electric.incentive"


# --- Volta e avanzamento ------------------------------------------------------------

def test_volta_moods():
    assert volta_mood(0.2, THRESHOLDS) == "incerto"
    assert volta_mood(0.5, THRESHOLDS) == "pensa"
    assert volta_mood(0.9, THRESHOLDS) == "sicuro"
    assert volta_mood(0.9, THRESHOLDS, bet_gap=0.8) == "sorpreso"
    assert volta_mood(0.9, THRESHOLDS, final=True) == "festa"
    assert bet_gap(20000, 14800) == pytest.approx(5200 / 14800)


def test_progress_never_goes_back_and_jumps():
    p = progress(previous_max=4, current=2, conf=0.5, robust_threshold=0.9)
    assert p["index"] == 4
    p = progress(previous_max=3, current=3, conf=0.95, robust_threshold=0.9)
    assert p["stage"] == STAGES[-1] and p["jumped"] is True


# --- Temperatura (§14.2) --------------------------------------------------------------

def test_temperature_factor_spec_cases():
    ratio = 172 / 114
    assert ratio == pytest.approx(1.5088, abs=1e-4)
    assert temperature_factor(ratio, [23] * 12, 1.12) == pytest.approx(1)
    assert temperature_factor(ratio, [-10] * 12, 1.12) == pytest.approx(1.5088, abs=1e-4)
    assert temperature_factor(ratio, [-10] * 6 + [23] * 6, 1.12) == pytest.approx(1.2544, abs=1e-4)
    assert temperature_factor(ratio, [35] * 12, 1.12) == pytest.approx(1.12)


# --- Racconto ------------------------------------------------------------------------

def test_story_json(state):
    story = export_story_json(state, seed=1, samples=100, monthly_temps=[5, 6, 10, 14, 18, 23, 26, 25, 21, 15, 10, 6],
                              cold_ratio=172 / 114, hot_factor=1.12)
    steps = story["steps"]
    assert [s["step"] for s in steps] == list(range(1, 14))
    assert all({"id", "text", "chart", "data_quality"} <= set(s) for s in steps)
    assert steps[2]["chart"]["d_star"] == pytest.approx(17579, rel=REL)
    assert story["summary"]["delta"] == pytest.approx(delta(state))
    assert steps[3]["chart"]["user_km"] == 10250
    assert all(s["data_quality"] == "esempio" for s in steps)     # nessun valore verificato nel caso di prova
    assert story["summary"]["confidence"] == steps[9]["chart"]["confidence"]


def test_residual_sensitivity(state):
    """A4, calcolo a mano sul caso base: Δ a 10 250 km = 1410,4 − 0,08023 · 10 250 ≈ 588 €/anno.

    Il residuo pesa a / (1+r)^T = 0,172548 / 1,06152 ≈ 0,16255 per euro: serve un residuo dell'elettrica
    più alto di 588 / 0,16255 ≈ 3618 €, cioè 14 618 € (+32,9%).
    """
    out = residual_sensitivity(state, 0.25)
    assert out["electric"]["flip"] == pytest.approx(14618, rel=REL)
    assert out["electric"]["change"] == pytest.approx(0.329, abs=0.01)
    assert out["sensitive"] is False
    assert residual_sensitivity(state, 0.40)["sensitive"] is True
    assert delta(state, {"electric.residual_value": out["electric"]["flip"]}) == pytest.approx(0, abs=1e-6)


def test_confidence_explanation(state):
    from p5.experience import confidence_drivers, confidence_explanation
    th = {"volta_high": 0.6}
    fixed = InterviewState(values=state.values)
    assert confidence_explanation(fixed, None, th).startswith("Ancora nessuna incertezza dichiarata")
    wide = state.with_values()
    from dataclasses import replace as _r
    wide = _r(wide, ranges={"common.adt_km": Range(5000, 10250, 30000), "common.r": Range(0.0, 0.01, 0.011)})
    drivers = confidence_drivers(wide)
    assert drivers[0]["key"] == "common.adt_km" and drivers[0]["flips"] is True
    low = confidence_explanation(wide, 0.4, th, next_label="la wallbox")
    assert low.startswith("Manca soprattutto km annui") and "la wallbox" in low
    high = confidence_explanation(wide, 0.95, th)
    assert high.startswith("È alta") and "km annui" in high


def test_breakeven_sentence_five_states():
    """C2: una frase per ognuno dei cinque stati del pareggio."""
    from p5.experience import breakeven_sentence
    assert "sopra conviene l'elettrica" in breakeven_sentence("ev_cheaper_above", 12000)
    assert "12.000" in breakeven_sentence("ev_cheaper_above", 12000)
    assert "sotto conviene l'elettrica" in breakeven_sentence("ev_cheaper_below", 8000)
    assert "l'elettrica costa meno a ogni percorrenza" in breakeven_sentence("ev_always_cheaper", None)
    assert "la termica costa meno a ogni percorrenza" in breakeven_sentence("ev_never_cheaper", None)
    assert "coincidono" in breakeven_sentence("equal", None)
    with pytest.raises(ValueError):
        breakeven_sentence("boh", None)


def test_cumulative_sentence_cases():
    from p5.experience import cumulative_sentence
    up = {"thermal": [100, 200, 300], "electric": [150, 220, 290], "crossover_month": 2, "crossover_within_horizon": True}
    assert "la recupera al mese 2" in cumulative_sentence(up, 2)
    never = {"thermal": [100, 200], "electric": [150, 260], "crossover_month": None, "crossover_within_horizon": False}
    assert "non la recupera" in cumulative_sentence(never, 1)
    below = {"thermal": [100, 200], "electric": [90, 180], "crossover_month": 0, "crossover_within_horizon": True}
    assert "resta sotto" in cumulative_sentence(below, 1)
    later = {"thermal": [100, 200, 300], "electric": [90, 210, 330], "crossover_month": 0, "crossover_within_horizon": True}
    assert "dal mese 1 la termica" in cumulative_sentence(later, 2)
