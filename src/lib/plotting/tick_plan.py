"""The tick planner: picks an axis's majors from the candidate menu, places and tucks their labels, adds boundary ticks, and reports the length it needs.

Pure: every position is in points along the axis, and label sizes come from the spec's `measure`, so nothing here makes artists."""

import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from lib.plotting.tick_candidates import Candidate, candidates
from lib.plotting.tick_format import boundary_text, label_place, log_boundary_text, significant_figures
from lib.scale import LogScale, Scale, SymLogScale

TICK_LABEL_MIN_GAP = 2.0
"""Points between neighboring labels on a row."""
MIN_LABEL_COVERAGE = 1 / 8
"""The fraction of the axis length the major labels' widths should cover; the planner takes the fewest majors that do.
Widths even on a vertical axis, where labels stack by their heights, so an axis gets the same spacing either way."""
_BISECT_STEPS = 50
_MAX_DOUBLINGS = 20
"""Labels that don't fit at 2²⁰ times their own total size never will (they share a position)."""


@dataclass(frozen=True)
class AxisSpec:
    scale: Scale
    """Resolved."""
    lower: float
    upper: float
    length: float
    """Points."""
    horizontal: bool
    measure: Callable[[str], tuple[float, float]]
    """Label text → (width, height) in points."""
    pinned_exponent: int | None = None
    measure_boundary: Callable[[str], tuple[float, float]] | None = None
    """`measure` for boundary labels, which may be styled apart; `None` measures them like the majors."""


@dataclass(frozen=True)
class PlannedLabel:
    value: float
    text: str
    kind: Literal["major", "boundary"]
    center: float
    """Points along the axis, after tucking."""
    row: int
    """0 is the main row; row 1, below it, exists only on horizontal axes and only for boundary labels."""


@dataclass(frozen=True)
class TickPlan:
    majors: tuple[float, ...]
    minors: tuple[float, ...]
    boundaries: tuple[float, ...]
    labels: tuple[PlannedLabel, ...]
    offset: float
    exponent: int
    offset_text: str
    needed_length: float
    """The least length at which the chosen majors' labels fit; at most `length` whenever they fit."""
    end_majors: tuple[float, ...] = ()
    """The majors marking an axis end themselves, in place of a boundary."""


def axis_position(spec: AxisSpec, value: float) -> float:
    """Points from the axis' lower end to `value`."""
    transform = spec.scale.transform()
    lo, hi = float(transform.transform(spec.lower)), float(transform.transform(spec.upper))
    return (float(transform.transform(value)) - lo) / (hi - lo) * spec.length


def _insets(spec: AxisSpec) -> tuple[float, float]:
    # Text keeps the gap from either end, as from a neighbor: a line may run out from the edge there (a junction's separator, or a boundary's tick).
    return (TICK_LABEL_MIN_GAP, TICK_LABEL_MIN_GAP)


def _tucked(center: float, extent: float, length: float, insets: tuple[float, float]) -> float:
    """`center` slid so the label's box lies inside the axis' ends (clamped to the box edge, not to the tick)."""
    return max(insets[0] + extent / 2, min(center, length - insets[1] - extent / 2))


def _extent(spec: AxisSpec, text: str, kind: Literal["major", "boundary"] = "major") -> float:
    measure = spec.measure_boundary if kind == "boundary" and spec.measure_boundary is not None else spec.measure
    width, height = measure(text)
    return width if spec.horizontal else height


def _apart(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Whether two (center, extent) boxes keep the minimum gap."""
    return abs(a[0] - b[0]) - (a[1] + b[1]) / 2 >= TICK_LABEL_MIN_GAP - 1e-9


def _major_boxes(spec: AxisSpec, fractions: Sequence[float], extents: Sequence[float], length: float) -> list[tuple[float, float]]:
    insets = _insets(spec)
    return [(_tucked(f * length, e, length, insets), e) for f, e in zip(fractions, extents)]


def _fits(boxes: Sequence[tuple[float, float]]) -> bool:
    ordered = sorted(boxes)
    return all(_apart(a, b) for a, b in zip(ordered, ordered[1:]))


def _needed_length(spec: AxisSpec, fractions: Sequence[float], extents: Sequence[float]) -> float:
    """The least length at which the labels fit. Positions scale with length and tucking only clamps them, so each
    neighbor gap only grows with length, and bisection finds the threshold."""
    lower = 0.0
    estimate = upper = sum(extents) + len(extents) * TICK_LABEL_MIN_GAP + sum(_insets(spec))
    for _ in range(_MAX_DOUBLINGS):
        if _fits(_major_boxes(spec, fractions, extents, upper)):
            break
        lower, upper = upper, 2 * upper
    else:
        # More room can't help, so ask for no more than the labels' own size.
        warnings.warn(f"tick labels {[round(f, 6) for f in fractions]} (as fractions of the axis) never fit", stacklevel=2)
        return estimate
    for _ in range(_BISECT_STEPS):
        middle = (lower + upper) / 2
        lower, upper = (lower, middle) if _fits(_major_boxes(spec, fractions, extents, middle)) else (middle, upper)
    return upper


@dataclass(frozen=True)
class _Scored:
    candidate: Candidate
    fractions: list[float]
    extents: list[float]
    fits: bool
    coverage: float


def _score(spec: AxisSpec, candidate: Candidate) -> _Scored:
    unit = replace(spec, length=1.0)  # fractions don't depend on the length, which may not be known yet (zero)
    fractions = [axis_position(unit, v) for v in candidate.majors]
    extents = [_extent(spec, t) for t in candidate.texts]
    fits = _fits(_major_boxes(spec, fractions, extents, spec.length))
    widths = sum(spec.measure(t)[0] for t in candidate.texts)
    return _Scored(candidate, fractions, extents, fits, widths / spec.length if spec.length > 0 else float("inf"))


def _choose(scored: Sequence[_Scored]) -> _Scored:
    def sparsest(options):
        return min(options, key=lambda s: (len(s.candidate.majors), s.candidate.decimals))

    fitting = [s for s in scored if s.fits]
    covering = [s for s in fitting if s.coverage >= MIN_LABEL_COVERAGE]
    if covering:
        return sparsest(covering)
    if fitting:
        return max(fitting, key=lambda s: s.coverage)
    return sparsest(scored)


def _on_log_side(scale: Scale, value: float) -> bool:
    """Whether `value` lies where the scale is logarithmic: everywhere on a log scale, beyond the threshold on symlog.
    A boundary there gets one more significant figure than its nearest major, rather than one more decimal place."""
    if isinstance(scale, LogScale):
        return True
    return isinstance(scale, SymLogScale) and abs(value) > scale.linear_threshold


def plan_ticks(spec: AxisSpec) -> TickPlan:
    scored = [_score(spec, c) for c in candidates(spec.scale, spec.lower, spec.upper, spec.pinned_exponent)]
    if not scored:
        return TickPlan((), (), (), (), 0.0, 0, "", 0.0)
    chosen = _choose(scored)
    candidate = chosen.candidate
    boxes = _major_boxes(spec, chosen.fractions, chosen.extents, spec.length)
    labels = [PlannedLabel(v, t, "major", center, 0) for v, t, (center, _) in zip(candidate.majors, candidate.texts, boxes)]
    rows: dict[int, list[tuple[float, float]]] = {0: list(boxes), 1: []}

    boundaries: list[float] = []
    end_majors: list[float] = []
    places = [label_place(t) for t in candidate.texts]
    known = [p for p in places if p is not None]
    fallback = min(known) if known else 0  # a bare "0" has no place of its own
    most_figures = max((f for t in candidate.texts if (f := significant_figures(t)) is not None), default=1)  # nor figures
    insets = _insets(spec)
    major_positions = [f * spec.length for f in chosen.fractions]
    for value in (spec.lower, spec.upper):
        position = axis_position(spec, value)
        nearest = min(range(len(major_positions)), key=lambda i: abs(major_positions[i] - position))
        if abs(position - major_positions[nearest]) <= TICK_LABEL_MIN_GAP:
            end_majors.append(candidate.majors[nearest])
            continue  # a major already marks this end; its boundary would be a duplicate
        if candidate.log_form is not None and _on_log_side(spec.scale, value):
            figures = significant_figures(candidate.texts[nearest])
            text, _ = log_boundary_text(value, (most_figures if figures is None else figures) + 1, log_form=candidate.log_form)
        else:
            place = places[nearest]
            text, _ = boundary_text(value, fallback if place is None else place, log_form=candidate.log_form, offset=candidate.offset, exponent=candidate.exponent)
        extent = _extent(spec, text, "boundary")
        box = (_tucked(position, extent, spec.length, insets), extent)
        for row in (0, 1) if spec.horizontal else (0,):
            if all(_apart(box, other) for other in rows[row]):
                rows[row].append(box)
                labels.append(PlannedLabel(value, text, "boundary", box[0], row))
                boundaries.append(value)
                break

    taken = set(candidate.majors) | set(boundaries)
    minors = tuple(v for v in candidate.minor_rule(lambda v: axis_position(spec, v)) if v not in taken)
    needed = _needed_length(spec, chosen.fractions, chosen.extents)
    return TickPlan(candidate.majors, minors, tuple(boundaries), tuple(labels), candidate.offset, candidate.exponent, candidate.offset_text, needed, tuple(end_majors))
