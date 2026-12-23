import numpy as np
import pytest

from lib.plotting.tick_plan import TICK_LABEL_MIN_GAP, AxisSpec, axis_position, plan_ticks
from lib.scale import LinearScale, LogScale, SymLogScale


def measure(text: str) -> tuple[float, float]:
    return 6.0 * len(text), 10.0


def spec(**kw) -> AxisSpec:
    return AxisSpec(**{"scale": LinearScale(), "lower": 0.0, "upper": 1.0, "length": 300.0, "horizontal": True, "measure": measure, **kw})


def _extent(text: str) -> float:
    return 6.0 * len(text)


def test_axis_position_maps_bounds_to_ends():
    s = spec(scale=LogScale(), lower=1, upper=100)
    assert (axis_position(s, 1), axis_position(s, 10), axis_position(s, 100)) == pytest.approx((0, 150, 300))


def test_at_least_two_labeled_majors():
    assert len([l for l in plan_ticks(spec()).labels if l.kind == "major"]) >= 2


def test_fewest_majors_meeting_coverage():
    plan = plan_ticks(spec())
    # ScalarFormatter labels: "0", "1" cover 12pt < 300/8; "0.0", "0.5", "1.0" cover 54pt ≥ 37.5
    assert np.allclose(plan.majors, (0, 0.5, 1))


def test_coverage_counts_widths_on_vertical_axes_too():
    horizontal = plan_ticks(spec())
    vertical = plan_ticks(spec(horizontal=False))
    assert vertical.majors == horizontal.majors


@pytest.mark.parametrize("length", [40, 80, 300])
@pytest.mark.parametrize("scale,lower,upper", [(LinearScale(), 0, 1), (LogScale(), 1, 100), (SymLogScale(10.0), 0, 1000)])
def test_labels_never_overlap(length, scale, lower, upper):
    plan = plan_ticks(spec(scale=scale, lower=lower, upper=upper, length=length))
    assert plan.needed_length <= length  # these all fit, so the overlap check below isn't vacuous
    for row in {l.row for l in plan.labels}:
        on_row = sorted((l for l in plan.labels if l.row == row), key=lambda l: l.center)
        for prev, nxt in zip(on_row, on_row[1:]):
            assert (nxt.center - _extent(nxt.text) / 2) - (prev.center + _extent(prev.text) / 2) >= TICK_LABEL_MIN_GAP - 1e-9


def test_tucked_to_box_not_tick():
    plan = plan_ticks(spec(lower=-0.01, upper=1))  # a major at 0 sits 3pt inside the low end
    first = min((l for l in plan.labels if l.kind == "major"), key=lambda l: l.center)
    assert first.center - 6.0 * len(first.text) / 2 == pytest.approx(TICK_LABEL_MIN_GAP)


def test_ends_inset_by_the_gap():
    labels = sorted(plan_ticks(spec()).labels, key=lambda l: l.center)
    assert labels[0].center - _extent(labels[0].text) / 2 == pytest.approx(TICK_LABEL_MIN_GAP)
    assert labels[-1].center + _extent(labels[-1].text) / 2 == pytest.approx(300.0 - TICK_LABEL_MIN_GAP)


def _boundary_texts(plan):
    return [l.text for l in plan.labels if l.kind == "boundary"]


def test_boundary_one_digit_finer_than_nearest_major_linear():
    plan = plan_ticks(spec(upper=0.2513))
    assert plan.majors == (0.0, 0.1, 0.2) and _boundary_texts(plan) == ["0.25"]  # nearest major "0.2" has place -1


def test_boundary_nearest_major_is_by_position_not_finest():
    plan = plan_ticks(spec(lower=-0.0103, upper=1.0))
    assert plan.majors == (0.0, 0.5, 1.0) and _boundary_texts(plan) == ["−0.01"]


def test_boundary_log_plain_from_nearest_major():
    plan = plan_ticks(spec(scale=LogScale(), lower=1.0, upper=47.3))
    assert plan.majors == (1.0, 3.0, 10.0, 30.0) and _boundary_texts(plan) == ["47"]  # nearest "30" has place 1


def test_boundary_log_power_from_nearest_major():
    plan = plan_ticks(spec(scale=LogScale(), lower=1.0, upper=37000))
    assert plan.majors == (1.0, 1000.0) and _boundary_texts(plan) == [r"$\mathdefault{3.7\times10^{4}}$"]  # nearest "10³" has 1 significant figure


def test_boundary_dropped_when_it_collides():  # length 400 picks 0.1 steps, so "0.3" sits at the edge where "0.30" would go
    plan = plan_ticks(spec(upper=0.300288, length=400))
    assert 0.300288 not in plan.boundaries
    assert 0.300288 not in plan.minors


def test_boundary_dropped_when_it_collides_on_vertical_axes():
    assert 0.300288 not in plan_ticks(spec(upper=0.300288, length=400, horizontal=False, measure=lambda t: (10.0, 6.0 * len(t)))).boundaries


def test_bound_at_a_major_gets_no_boundary():
    plan = plan_ticks(spec())  # majors 0, 0.5, 1: both bounds are majors
    assert plan.boundaries == () and all(l.kind == "major" for l in plan.labels)


def test_boundary_moves_to_second_row_on_horizontal_axes():
    plan = plan_ticks(spec(upper=0.31, length=60))  # majors "0.0", "0.2"; "0.31" overlaps "0.2" on row 0
    assert [l.row for l in plan.labels if l.kind == "boundary" and l.value == 0.31] == [1]


def test_vertical_axes_have_no_second_row():
    assert all(l.row == 0 for l in plan_ticks(spec(upper=0.31, length=60, horizontal=False, measure=lambda t: (10.0, 6.0 * len(t)))).labels)


def test_needed_length_when_two_dont_fit():
    plan = plan_ticks(spec(length=10))
    assert plan.needed_length > 10 and len(plan.majors) >= 2


def test_needed_length_is_where_the_pair_just_fits():
    # "0" and "1", tucked to the ends, need 2 + 6 + 2 + 6 + 2 pt
    assert plan_ticks(spec(length=10)).needed_length == pytest.approx(18.0, abs=1e-6)


def test_minors_exclude_majors_and_boundaries():
    plan = plan_ticks(spec(upper=0.27))
    assert plan.minors and not set(plan.minors) & (set(plan.majors) | set(plan.boundaries))


def test_symlog_sub_decade_axis_is_not_blank():
    assert len(plan_ticks(spec(scale=SymLogScale(0.1), lower=-78.8, upper=-78.5)).majors) >= 2


def test_log_minor_labels_never_appear():
    plan = plan_ticks(spec(scale=LogScale(), lower=2, upper=8))
    assert all(l.kind == "boundary" or l.value in plan.majors for l in plan.labels)


@pytest.mark.parametrize("length", [0.0, -5.0])
def test_zero_length_axis_plans_without_error(length):
    plan = plan_ticks(spec(length=length))
    assert len(plan.majors) >= 2 and 0 < plan.needed_length < float("inf")  # placements may be degenerate, but the length the labels need is still known


@pytest.mark.parametrize("scale", [LinearScale(), LogScale()], ids=["linear", "log-rung-1"])
@pytest.mark.parametrize("center", [1.0, 1e3])
def test_near_constant_view_plans_distinct_majors(scale, center):
    """A span of 1e-14 of its magnitude, where majors rounded to absolute significant digits collapse into one."""
    plan = plan_ticks(spec(scale=scale, lower=center * (1 - 1e-14), upper=center * (1 + 1e-14)))
    assert len(set(plan.majors)) >= 2 and list(plan.majors) == sorted(set(plan.majors))
    assert plan.needed_length < float("inf")


def test_near_constant_linear_view_factors_out_an_offset():
    plan = plan_ticks(spec(lower=1 - 1e-14, upper=1 + 1e-14))
    assert plan.offset == 1.0 and plan.offset_text and len({l.text for l in plan.labels if l.kind == "major"}) >= 2


def test_needed_length_gives_up_on_labels_that_never_fit():
    from lib.plotting.tick_plan import _needed_length

    with pytest.warns(UserWarning, match="never fit"):
        needed = _needed_length(spec(), [0.5, 0.5], [6.0, 6.0])  # one position: no length separates them
    assert 0 < needed < float("inf")


def test_log_boundary_has_one_more_significant_figure_than_nearest_major():
    plan = plan_ticks(spec(scale=LogScale(), lower=3.2e-7, upper=1e3))
    assert plan.majors == (1e-5, 1.0) and _boundary_texts(plan) == [r"$\mathdefault{3.2\times10^{-7}}$"]  # nearest "10⁻⁵"; the upper one doesn't fit


def test_log_boundary_plain_form_counts_significant_figures():
    plan = plan_ticks(spec(scale=LogScale(), lower=0.0013, upper=7))
    assert plan.majors == (0.01, 0.1, 1.0) and _boundary_texts(plan) == ["0.0013", "7.0"]


def test_log_boundary_never_reads_zero():
    plan = plan_ticks(spec(scale=LogScale(), lower=1e-30, upper=1e30, length=100))
    assert "0" not in _boundary_texts(plan) and plan.boundaries


def test_symlog_boundary_rule_by_region():
    plan = plan_ticks(spec(scale=SymLogScale(1.0), lower=0.2, upper=50))
    # 0.2 is in the linear region: one place finer than "1"; 50 is on the log side: one more significant figure than "30"
    assert plan.majors == (1.0, 3.0, 10.0, 30.0) and _boundary_texts(plan) == ["0.2", "50"]


def test_boundaries_measured_by_their_own_measure():
    tall = lambda t: (6.0 * len(t), 100.0)
    plain, styled = plan_ticks(spec(upper=0.97, horizontal=False)), plan_ticks(spec(upper=0.97, horizontal=False, measure_boundary=tall))
    assert plain.boundaries and not styled.boundaries  # too tall to fit beside the majors


def test_end_majors_are_the_majors_at_the_ends():
    assert plan_ticks(spec()).end_majors == (0.0, 1.0)
    plan = plan_ticks(spec(upper=0.97))
    assert plan.end_majors == (0.0,) and plan.boundaries == (0.97,)
