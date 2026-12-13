"""Rischio in euro (richiesta del 13/12, §1.1). Numeri INVENTATI, come nei casi a mano della specifica."""
import pytest

from p5.experience import InterviewState, Range, confidence, delta, scenario_samples, winner
from p5.risk import (
    evppi_from_costs,
    percentile,
    regret_from_costs,
    regret_summary,
    risk_sentence,
    value_of_information,
)
from tests.test_experience import BASE


def test_hand_case_two_scenarios():
    """Due scenari equiprobabili: s1 A=5000, B=5100; s2 A=5300, B=5000."""
    out = regret_from_costs({"A": [5000, 5300], "B": [5100, 5000]}, 0.9)
    assert out["per_car"]["A"]["mean_cost"] == 5150 and out["per_car"]["B"]["mean_cost"] == 5050
    assert out["chosen"] == "B"
    assert out["expected_regret"] == pytest.approx(50)       # rimpianti: s1 = 100, s2 = 0
    assert out["p_chosen_best"] == pytest.approx(0.5)
    assert out["regret_p90"] == pytest.approx(90)            # tra 0 e 100, al 90%
    assert out["per_car"]["A"]["expected_regret"] == pytest.approx(150)   # A: s1 = 0, s2 = 300
    assert out["per_car"]["B"]["extra_when_not_best"] == pytest.approx(100)


def test_percentile_linear():
    assert percentile([0, 10, 20, 30, 40], 0.9) == pytest.approx(36)
    assert percentile([7], 0.9) == 7
    with pytest.raises(ValueError):
        percentile([], 0.5)


def test_evppi_hand_case():
    """Il parametro separa perfettamente i due scenari: saperlo vale tutto il rimpianto (EVPPI = EVPI = 50)."""
    costs = {"A": [5000, 5300], "B": [5100, 5000]}
    assert evppi_from_costs(costs, [1.0, 2.0], 2) == pytest.approx(50)
    assert evppi_from_costs(costs, [1.0, 2.0], 1) == pytest.approx(0)     # un solo gruppo: non si impara nulla


def test_evppi_bounds_and_uninformative_parameter():
    costs = {"A": [5000, 5300, 5100, 5250], "B": [5100, 5000, 5050, 5200]}
    evpi = regret_from_costs(costs, 0.9)["expected_regret"]
    for values in ([1, 2, 3, 4], [4, 3, 2, 1], [1, 1, 2, 2], [2, 1, 2, 1]):
        v = evppi_from_costs(costs, values, 2)
        assert -1e-9 <= v <= evpi + 1e-9
    # parametro che non distingue gli scenari (stessi costi medi in ogni gruppo): valore nullo
    same = {"A": [5000, 5300, 5000, 5300], "B": [5100, 5000, 5100, 5000]}
    assert evppi_from_costs(same, [1, 1, 2, 2], 2) == pytest.approx(0)


@pytest.fixture
def state():
    return InterviewState(values=dict(BASE), ranges={
        "common.fuel_price": Range(1.6, 1.8, 2.1, "inventato"),
        "electric.residual_value": Range(8000, 11000, 13000, "inventato"),
        "common.adt_km": Range(6000, 10250, 20000, "inventato"),
    })


def test_same_scenarios_as_confidence(state):
    """Stessi campioni della confidenza: la quota in cui vince l'auto del verdetto coincide."""
    out = regret_summary(state, 500, 7, 0.9)
    base = winner(delta(state))
    assert out["per_car"][base]["p_best"] == pytest.approx(confidence(state, 500, 7))
    assert len(scenario_samples(state, 500, 7)) == 500


def test_no_uncertainty_no_regret(state):
    fixed = InterviewState(values=state.values, ranges={k: Range(r.base, r.base, r.base) for k, r in state.ranges.items()})
    out = regret_summary(fixed, 50, 1, 0.9)
    assert out["expected_regret"] == 0 and out["regret_p90"] == 0 and out["p_chosen_best"] == 1
    assert all(r["evppi"] == 0 for r in value_of_information(fixed, 50, 1, 5))


def test_value_of_information_properties(state):
    rows = value_of_information(state, 400, 3, 20)
    evpi = regret_summary(state, 400, 3, 0.9)["expected_regret"]
    assert {r["key"] for r in rows} == set(state.ranges)
    assert all(0 <= r["evppi"] <= evpi + 1e-9 for r in rows)
    assert [r["evppi"] for r in rows] == sorted((r["evppi"] for r in rows), reverse=True)
    assert value_of_information(state, 400, 3, 20) == rows          # seme fisso: riproducibile


def test_risk_sentence():
    out = regret_from_costs({"thermal": [5000, 5300], "electric": [5100, 5000]}, 0.9)
    text = risk_sentence(out, "thermal")
    assert text.startswith("Se scegli la termica, nel 50% degli scenari spenderesti in media 300 €/anno in più dell'elettrica")
    assert "In media sugli scenari costa meno l'elettrica" in text
    sure = regret_from_costs({"thermal": [5000, 5000], "electric": [5100, 5200]}, 0.9)
    assert risk_sentence(sure, "thermal") == "Se scegli la termica, in nessuno scenario spenderesti più dell'elettrica."
    assert risk_sentence(None, "thermal") == ""


def test_article_before_percentages():
    from p5.experience import nel
    assert [nel(t) for t in ("16%", "84%", "8%", "11%", "1%", "18%", "100%", "8,5%")] == [
        "nel 16%", "nell'84%", "nell'8%", "nell'11%", "nell'1%", "nel 18%", "nel 100%", "nell'8,5%"]
