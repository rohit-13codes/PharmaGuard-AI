"""Transparent PRR and ROR disproportionality signal calculations (PG-DOC-06)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

SAFETY_SIGNAL_CAVEAT = (
    "Disproportionality metrics detect statistical reporting associations in "
    "spontaneous reports; they do not establish causality, incidence, or "
    "comparative drug safety."
)


@dataclass(frozen=True)
class DisproportionalityResult:
    """Result of a PRR or ROR 2x2 contingency calculation."""

    metric_type: Literal["PRR", "ROR"]
    a_count: int
    b_count: int
    c_count: int
    d_count: int
    estimate: float | None
    ci_lower_95: float | None
    ci_upper_95: float | None
    threshold_met: bool
    limitations_note: str


def _validate_counts(a: int, b: int, c: int, d: int) -> None:
    if min(a, b, c, d) < 0:
        raise ValueError("Contingency counts (a, b, c, d) must be non-negative.")


def compute_prr(
    *,
    a: int,
    b: int,
    c: int,
    d: int,
    min_count: int = 3,
    min_prr: float = 2.0,
) -> DisproportionalityResult:
    """Compute Proportional Reporting Ratio (PRR) and 95% Wald confidence interval."""
    _validate_counts(a, b, c, d)

    if a == 0 or c == 0 or (a + b) == 0 or (c + d) == 0:
        return DisproportionalityResult(
            metric_type="PRR",
            a_count=a,
            b_count=b,
            c_count=c,
            d_count=d,
            estimate=None,
            ci_lower_95=None,
            ci_upper_95=None,
            threshold_met=False,
            limitations_note=(
                f"zero_cell_guard: PRR undefined when a=0 or c=0. {SAFETY_SIGNAL_CAVEAT}"
            ),
        )

    rate_exposed = a / (a + b)
    rate_unexposed = c / (c + d)
    prr = rate_exposed / rate_unexposed

    se_term = (1.0 / a) - (1.0 / (a + b)) + (1.0 / c) - (1.0 / (c + d))
    if se_term < 0:
        se_term = 0.0
    se_ln = math.sqrt(se_term)
    ln_prr = math.log(prr)
    ci_low = math.exp(ln_prr - 1.96 * se_ln)
    ci_high = math.exp(ln_prr + 1.96 * se_ln)

    threshold_met = a >= min_count and prr >= min_prr and ci_low > 1.0
    note = (
        f"low_count_guard: a={a} < min_count={min_count}. {SAFETY_SIGNAL_CAVEAT}"
        if a < min_count
        else SAFETY_SIGNAL_CAVEAT
    )
    return DisproportionalityResult(
        metric_type="PRR",
        a_count=a,
        b_count=b,
        c_count=c,
        d_count=d,
        estimate=prr,
        ci_lower_95=ci_low,
        ci_upper_95=ci_high,
        threshold_met=threshold_met,
        limitations_note=note,
    )


def compute_ror(
    *,
    a: int,
    b: int,
    c: int,
    d: int,
    min_count: int = 3,
    min_ror: float = 2.0,
) -> DisproportionalityResult:
    """Compute Reporting Odds Ratio (ROR) and 95% Wald confidence interval."""
    _validate_counts(a, b, c, d)

    if a == 0 or b == 0 or c == 0 or d == 0:
        return DisproportionalityResult(
            metric_type="ROR",
            a_count=a,
            b_count=b,
            c_count=c,
            d_count=d,
            estimate=None,
            ci_lower_95=None,
            ci_upper_95=None,
            threshold_met=False,
            limitations_note=(
                "zero_cell_guard: ROR undefined with zero cell in 2x2 table. "
                f"{SAFETY_SIGNAL_CAVEAT}"
            ),
        )

    ror = (a * d) / (b * c)
    se_ln = math.sqrt((1.0 / a) + (1.0 / b) + (1.0 / c) + (1.0 / d))
    ln_ror = math.log(ror)
    ci_low = math.exp(ln_ror - 1.96 * se_ln)
    ci_high = math.exp(ln_ror + 1.96 * se_ln)

    threshold_met = a >= min_count and ror >= min_ror and ci_low > 1.0
    note = (
        f"low_count_guard: a={a} < min_count={min_count}. {SAFETY_SIGNAL_CAVEAT}"
        if a < min_count
        else SAFETY_SIGNAL_CAVEAT
    )
    return DisproportionalityResult(
        metric_type="ROR",
        a_count=a,
        b_count=b,
        c_count=c,
        d_count=d,
        estimate=ror,
        ci_lower_95=ci_low,
        ci_upper_95=ci_high,
        threshold_met=threshold_met,
        limitations_note=note,
    )
