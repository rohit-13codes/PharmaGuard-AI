"""Hand-calculated statistical verification tests for PRR and ROR."""

from __future__ import annotations

import math

import pytest

from machine_learning.pharmacovigilance.disproportionality import (
    SAFETY_SIGNAL_CAVEAT,
    compute_prr,
    compute_ror,
)


def test_prr_matches_hand_calculated_reference() -> None:
    # a=10, b=90 (10/100=0.1), c=20, d=980 (20/1000=0.02) -> PRR = 5.0
    res = compute_prr(a=10, b=90, c=20, d=980, min_count=3)
    expected_se = math.sqrt((1 / 10) - (1 / 100) + (1 / 20) - (1 / 1000))
    expected_low = math.exp(math.log(5.0) - 1.96 * expected_se)
    expected_high = math.exp(math.log(5.0) + 1.96 * expected_se)

    assert res.estimate == pytest.approx(5.0, abs=1e-6)
    assert res.ci_lower_95 == pytest.approx(expected_low, abs=1e-6)
    assert res.ci_upper_95 == pytest.approx(expected_high, abs=1e-6)
    assert res.threshold_met is True
    assert SAFETY_SIGNAL_CAVEAT in res.limitations_note


def test_ror_matches_hand_calculated_reference() -> None:
    # a=12, b=88, c=24, d=976 -> ROR = (12*976)/(88*24) = 11712 / 2112 = 5.5454545...
    res = compute_ror(a=12, b=88, c=24, d=976, min_count=3)
    expected_ror = (12 * 976) / (88 * 24)
    expected_se = math.sqrt((1 / 12) + (1 / 88) + (1 / 24) + (1 / 976))
    expected_low = math.exp(math.log(expected_ror) - 1.96 * expected_se)
    expected_high = math.exp(math.log(expected_ror) + 1.96 * expected_se)

    assert res.estimate == pytest.approx(expected_ror, abs=1e-6)
    assert res.ci_lower_95 == pytest.approx(expected_low, abs=1e-6)
    assert res.ci_upper_95 == pytest.approx(expected_high, abs=1e-6)
    assert res.threshold_met is True


def test_zero_cell_guards_return_null_estimates() -> None:
    prr_zero = compute_prr(a=5, b=10, c=0, d=100)
    assert prr_zero.estimate is None
    assert prr_zero.threshold_met is False
    assert "zero_cell_guard" in prr_zero.limitations_note

    ror_zero = compute_ror(a=5, b=0, c=10, d=100)
    assert ror_zero.estimate is None
    assert ror_zero.threshold_met is False
    assert "zero_cell_guard" in ror_zero.limitations_note


def test_low_count_guard_prevents_threshold_met() -> None:
    res = compute_prr(a=2, b=8, c=5, d=985, min_count=3)
    assert res.estimate is not None
    assert res.threshold_met is False
    assert "low_count_guard" in res.limitations_note


def test_negative_counts_raise_value_error() -> None:
    with pytest.raises(ValueError):
        compute_prr(a=-1, b=10, c=5, d=100)
