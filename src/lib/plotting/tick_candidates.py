"""Candidate tick sets for the tick planner: the menu of major/minor choices an axis could use at one scale and view.

This only generates candidates; picking among them (by label fit and coverage) is the planner's job."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from lib.plotting.tick_format import decimals, linear_labels, log_labels
from lib.scale import LinearScale, LogScale, Scale, SymLogScale

MIN_MINOR_SPACING = 4.0
"""Points. Linear minors are dropped to a coarser count (see `_MINOR_COUNTS`, then none) until they're at least this far apart on screen."""
MAX_MAJORS = 40
_LINEAR_MANTISSAS = (1, 2, 5)
_MINOR_COUNTS = {1: (9, 3, 1), 2: (9, 3, 1), 5: (4,)}
"""Minors per major interval to try, densest first, by the major step's mantissa. A 5 × 10ᵏ step splits only into 1 × 10ᵏ steps: halves and tenths of it would fall between round numbers."""
_LOG_STRIDES = (2, 3, 5, 10)
_REL_TOL = 1e-9
_SIG_DIGITS = 12
_MAX_LOG_DECADES = 30
"""A log view reaching down to 0 or below is cut to this many decades under its top, to keep the menu finite."""

type MinorRule = Callable[[Callable[[float], float]], tuple[float, ...]]
"""Given the data→points map, the minor locations in view (they depend on on-screen spacing)."""


@dataclass(frozen=True)
class Candidate:
    majors: tuple[float, ...]
    minor_rule: MinorRule
    texts: tuple[str, ...]
    mantissas: tuple[str, ...]
    decimals: int
    log_form: Literal["plain", "power"] | None
    offset: float = 0.0
    exponent: int = 0
    offset_text: str = ""


def _clean(value: float) -> float:
    """Rounds away float noise like 0.30000000000000004."""
    return float(f"{value:.{_SIG_DIGITS}g}")


def _step_multiple(n: int, step: float) -> float:
    """n × step, with float noise rounded away at the step's own decimal place: rounding to absolute significant digits
    would merge neighbors on a view much narrower than its magnitude."""
    return round(n * step, -math.floor(math.log10(step)) + 2)  # +2: a minor step can be a quarter of a major one


def _increasing(values: Sequence[float]) -> bool:
    return all(a < b for a, b in zip(values, values[1:]))


def _max_decimals(mantissas: Sequence[str]) -> int:
    return max((decimals(m) for m in mantissas), default=0)


def _log_candidate(majors: Sequence[float], minor_rule: MinorRule) -> Candidate:
    texts, mantissas = log_labels(majors)
    # log_labels decides the axis form over all values; it shows in the texts (only the power form is math text).
    log_form = "power" if any(t.startswith("$") for t in texts) else "plain"
    return Candidate(tuple(majors), minor_rule, tuple(texts), tuple(mantissas), _max_decimals(mantissas), log_form)


def _linear_candidate(majors: Sequence[float], minor_rule: MinorRule, lower: float, upper: float, pinned_exponent: int | None) -> Candidate:
    labels = linear_labels(majors, lower, upper, pinned_exponent)
    return Candidate(tuple(majors), minor_rule, tuple(labels.texts), tuple(labels.mantissas), _max_decimals(labels.mantissas), None, labels.offset, labels.exponent, labels.offset_text)


def _in_view(value: float, lower: float, upper: float) -> bool:
    tol = _REL_TOL * (upper - lower)
    return lower - tol <= value <= upper + tol


def _linear_steps(lower: float, upper: float) -> list[float]:
    """1, 2, 5 × 10ᵏ steps, from the coarsest with two majors in view down to just before there'd be more than MAX_MAJORS."""
    span = upper - lower
    steps: list[float] = []
    k = math.floor(math.log10(span)) + 1
    while True:
        done = False
        for m in _LINEAR_MANTISSAS:
            step = m * 10.0**k if k >= 0 else m / 10.0**-k
            n = _multiples(step, lower, upper)
            if len(n) > MAX_MAJORS:
                done = True
            elif len(n) >= 2:
                steps.append(step)
        if done:
            return steps
        k -= 1


def _multiples(step: float, lower: float, upper: float) -> list[float]:
    tol = _REL_TOL * (upper - lower)
    first = math.ceil((lower - tol) / step)
    last = math.floor((upper + tol) / step)
    if last - first > 10 * MAX_MAJORS:
        return [0.0] * (10 * MAX_MAJORS)  # only its length matters: far too many
    return [_step_multiple(n, step) for n in range(first, last + 1)]


def _step_mantissa(step: float) -> int:
    return round(step / 10.0 ** math.floor(math.log10(step)))


def _linear_minor_rule(step: float, lower: float, upper: float, probes: Sequence[tuple[float, float]]) -> MinorRule:
    """Minors at one of the step's `_MINOR_COUNTS` per major interval, the most that stay ≥ MIN_MINOR_SPACING apart on screen, extended to the view's edges.

    `probes` are intervals of one step to measure on screen; the tightest decides, since the scale may not be linear (log rung 1)."""

    def rule(pos: Callable[[float], float]) -> tuple[float, ...]:
        widths = []
        for a, b in probes:
            try:
                width = abs(pos(b) - pos(a))
            except ValueError:
                continue
            if math.isfinite(width):
                widths.append(width)
        if not widths:
            return ()
        for n in _MINOR_COUNTS[_step_mantissa(step)]:
            if min(widths) / (n + 1) >= MIN_MINOR_SPACING:
                h = step / (n + 1)
                tol = _REL_TOL * (upper - lower)
                first = math.ceil((lower - tol) / h)
                last = math.floor((upper + tol) / h)
                return tuple(_step_multiple(k, h) for k in range(first, last + 1) if k % (n + 1) != 0)
        return ()

    return rule


def _linear_menu(lower: float, upper: float, label: Callable[[list[float], MinorRule], Candidate]) -> list[Candidate]:
    out = []
    for step in _linear_steps(lower, upper):
        majors = _multiples(step, lower, upper)
        if not _increasing(majors):
            continue  # the step is below the float resolution at this magnitude
        probes = [(majors[-1], majors[-1] + step), (majors[0] - step, majors[0])]
        out.append(label(majors, _linear_minor_rule(step, lower, upper, probes)))
    return out


@dataclass(frozen=True)
class _Rung:
    is_major: Callable[[int, int], bool]
    """(mantissa digit, decade) → is a major."""
    is_minor: Callable[[int, int], bool]


def _log_rungs() -> list[_Rung]:
    rungs = [
        _Rung(lambda m, k: m in (1, 3), lambda m, k: m in (2, 4, 5, 6, 7, 8, 9)),
        _Rung(lambda m, k: m == 1, lambda m, k: m != 1),
    ]
    for s in _LOG_STRIDES:
        rungs.append(_Rung(lambda m, k, s=s: m == 1 and k % s == 0, lambda m, k, s=s: m == 1 and k % s != 0))
    return rungs


def _sided_values(rung: _Rung, sides: Sequence[int], lower: float, upper: float, threshold: float) -> tuple[list[float], list[float]]:
    """(majors, minors) of a log rung in view, with magnitudes above `threshold`."""
    majors: list[float] = []
    minors: list[float] = []
    for sign in sides:
        a_hi = upper if sign > 0 else -lower
        if a_hi <= 0:
            continue
        a_lo = max(lower if sign > 0 else -upper, threshold, a_hi * 10.0**-_MAX_LOG_DECADES)
        for k in range(math.floor(math.log10(a_lo)) - 1, math.ceil(math.log10(a_hi)) + 2):
            for m in range(1, 10):
                magnitude = _clean(m * 10.0**k)
                if magnitude <= threshold * (1 + _REL_TOL) and threshold > 0:
                    continue
                value = sign * magnitude
                if not _in_view(value, lower, upper):
                    continue
                if rung.is_major(m, k):
                    majors.append(value)
                elif rung.is_minor(m, k):
                    minors.append(value)
    return sorted(majors), sorted(minors)


def _log_region_candidates(scale: LogScale | SymLogScale, lower: float, upper: float) -> list[Candidate]:
    symlog = isinstance(scale, SymLogScale)
    threshold = scale.linear_threshold if symlog else 0.0
    assert threshold is not None, "the scale must be resolved"
    sides = (-1, 1) if symlog else (1,)
    out: list[Candidate] = []
    for rung in _log_rungs():
        base, log_minors = _sided_values(rung, sides, lower, upper, threshold)
        if symlog and _in_view(0.0, lower, upper):
            base = sorted([*base, 0.0])
        threshold_values = [v for v in (-threshold, threshold) if symlog and _in_view(v, lower, upper)]
        for majors in (base, sorted([*base, *threshold_values])) if threshold_values else (base,):
            if len(majors) >= 2:
                out.append(_log_candidate(majors, _symlog_minor_rule(log_minors, threshold, lower, upper) if symlog else _fixed_rule(log_minors)))
    return out


def _fixed_rule(minors: Sequence[float]) -> MinorRule:
    return lambda pos: tuple(minors)


def _symlog_minor_rule(log_minors: Sequence[float], threshold: float, lower: float, upper: float) -> MinorRule:
    """The log region's minors, plus the 1/3/9 rule over (-t, t), the linear region."""

    def rule(pos: Callable[[float], float]) -> tuple[float, ...]:
        region = [*log_minors]
        for n in (9, 3, 1):
            if abs(pos(threshold / (n + 1)) - pos(0.0)) >= MIN_MINOR_SPACING:
                h = threshold / (n + 1)
                region += [v for j in range(-n, n + 1) if j != 0 and _in_view(v := _clean(j * h), lower, upper)]
                break
        return tuple(sorted(region))

    return rule


def candidates(scale: Scale, lower: float, upper: float, pinned_exponent: int | None) -> list[Candidate]:
    """Every tick set worth considering for `scale` over [lower, upper], each with at least two majors in view. `scale` must be resolved."""
    if not upper > lower:
        return []
    if isinstance(scale, LinearScale):
        return _linear_menu(lower, upper, lambda majors, rule: _linear_candidate(majors, rule, lower, upper, pinned_exponent))
    if isinstance(scale, (LogScale, SymLogScale)):
        native = _log_region_candidates(scale, lower, upper)
        if native:
            return native
        # Rung 1: the log menu has nothing here, so fall back to linear steps in data space, labeled in the axis's form.
        return _linear_menu(lower, upper, lambda majors, rule: _log_candidate(majors, rule))
    raise TypeError(f"no tick candidates for {type(scale).__name__}")
