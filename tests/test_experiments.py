"""Esperimenti, coppie episodio → stima e contributo con consenso (13/12, §3–§4). Numeri INVENTATI."""
import pytest

from p5.experiments import (assign_arm, breakeven_gap, bootstrap_diff, by_arm, episode_pair, km_from_episode,
                            quality_flags, summary_if_enough)


def test_episode_pair_hand_case():
    """Episodio: 40 km in una settimana tipica, 48 settimane → 1.920 km ricavati.
    Se l'utente conferma, delta 0; se corregge a 15.000, delta 13.080 e modificato."""
    derived = km_from_episode(40, 48)
    assert derived == 1920
    assert episode_pair(derived, 1920) == {"derived": 1920, "final": 1920, "modified": False, "delta": 0}
    out = episode_pair(derived, 15000)
    assert out["delta"] == 13080 and out["modified"] is True and out["final"] == 15000
    assert episode_pair(None, 15000)["modified"] is None


def test_assign_arm_stable_and_balanced():
    arms = ("none", "low", "high")
    assert assign_arm("abc", "anchoring", arms, 13) == assign_arm("abc", "anchoring", arms, 13)
    counts = {a: 0 for a in arms}
    for i in range(3000):
        counts[assign_arm(f"s{i}", "anchoring", arms, 13)] += 1
    assert all(900 < c < 1100 for c in counts.values())
    with pytest.raises(ValueError):
        assign_arm("", "anchoring", arms, 13)


def test_breakeven_gap():
    assert breakeven_gap(15000, 12000) == pytest.approx(0.25)
    assert breakeven_gap(None, 12000) is None and breakeven_gap(15000, None) is None and breakeven_gap(1, 0) is None


def test_quality_flags():
    q = dict(min_duration_s=30, max_annual_km=150000)
    assert quality_flags(10, 12000, **q) == ["troppo_rapida"]
    assert quality_flags(100, 200000, **q) == ["km_impossibili"]
    assert quality_flags(100, 12000, **q) == []


def test_min_group_never_shows_small_groups():
    assert summary_if_enough([1, 2, 3, 4], 5) is None
    assert summary_if_enough([1, 2, 3, 4, 5], 5) == {"n": 5, "median": 3}
    rows = [{"arms": {"anchoring": "low"}, "x": i} for i in range(5)] + [{"arms": {"anchoring": "high"}, "x": 1}]
    assert by_arm(rows, "anchoring", "x", 5) == {"low": {"n": 5, "median": 2}}


def test_bootstrap_diff():
    a, b = [10, 11, 9, 10, 10, 12, 8], [15, 14, 16, 15, 15, 13, 17]
    out = bootstrap_diff(a, b, n=2000, seed=1)
    assert out["diff"] == pytest.approx(5)
    assert out["low"] < 5 < out["high"] and out["n_a"] == 7 and out["n_b"] == 7
