"""Plot axes get their ticks and labels from the tick planner, end to end."""

import numpy as np
import pytest
from conftest import _DATA_DIR
from matplotlib import pyplot as plt
from matplotlib.colors import same_color

from lib.config import PscPlotConfig
from lib.parsing.parse import parse_args
from lib.plotting.tick_label_artists import BOUNDARY_COLOR, _boundary_style
from lib.plotting.tick_plan import TICK_LABEL_MIN_GAP
from lib.run.compile import compile_plot_pipeline


def _plot(args: str):
    plot = compile_plot_pipeline(parse_args(args.split()), PscPlotConfig.create_minimal(data_root=_DATA_DIR / "test-2d")).run_plot()
    plot._initialize()
    plot.fig.draw_without_rendering()
    return plot


def _majors(labels) -> list:
    return [label for label in labels.plan.labels if label.kind == "major"]


def test_symlog_far_from_zero_has_labeled_majors():
    """y ∈ [0.5, 1.06], where symlog's own majors hold only the decade 1."""
    plot = _plot("pfd hx_fc -i t=-1 -i y=8: --scale y=symlog -v y z")
    panel = plot.grid.panels[(1, 1)]
    labels = panel.tick_labels[panel.axes[0].xaxis]
    assert len(_majors(labels)) >= 2 and len(labels.texts) >= 2


def test_stacked_upper_panel_draws_no_x_labels():
    plot = _plot("pfd ex_ec --copy -i t=0 -v y --copy ex_ec -i t=-1 -v y loc=1,2")
    upper, lower = plot.grid.panels[(1, 1)], plot.grid.panels[(1, 2)]
    upper_x, lower_x = upper.axes[0].xaxis, lower.axes[0].xaxis
    assert not upper.tick_labels[upper_x].texts
    assert len(lower.tick_labels[lower_x].texts) >= 2
    assert np.array_equal(upper_x.get_majorticklocs(), lower_x.get_majorticklocs())


def test_twin_axis_labels_colored_like_lines():
    plot = _plot("pfd_moments px_e -i y=0 -v t -w pfd::hx_fc -i y=0 -v t")
    panel = plot.grid.panels[(1, 1)]
    _, right = panel.axes
    [line] = right.lines
    labels = panel.tick_labels[right.yaxis]
    assert labels.side == "right"
    majors = [text for text, label in zip(labels.texts, labels.plan.labels, strict=True) if label.kind == "major"]  # boundary labels are gray
    assert majors and all(same_color(text.get_color(), line.get_color()) for text in majors)


def _snapshot(plot):
    return [(text.get_text(), tuple(np.round(text.get_window_extent().get_points().ravel(), 3))) for panel in plot.grid.panels.values() for labels in panel.tick_labels.values() for text in labels.texts]


def test_animation_ticks_identical_across_frames():
    plot = _plot("pfd hx_fc -v y")
    before = _snapshot(plot)
    locs = [labels.axis.get_majorticklocs().tolist() for panel in plot.grid.panels.values() for labels in panel.tick_labels.values()]
    for renderer in plot.renderers:
        renderer.update_plot_info(5)
    plot.grid.update()
    plot.fig.draw_without_rendering()
    assert _snapshot(plot) == before
    assert [labels.axis.get_majorticklocs().tolist() for panel in plot.grid.panels.values() for labels in panel.tick_labels.values()] == locs


def test_tiny_plot_grows_for_two_labels():
    with pytest.warns(UserWarning, match="--figsize"):
        plot = _plot("pfd hx_fc -i t=-1 -v y z --figsize 1,1")
    for panel in plot.grid.panels.values():
        for labels in panel.tick_labels.values():
            assert len(_majors(labels)) >= 2 and len([text for text in labels.texts]) >= 2


def _colorbar(plot):
    [colorbar] = plot.grid.panels[(1, 1)].colorbars
    return colorbar


def _drawn_matplotlib_labels(axis) -> list[str]:
    return [label.get_text() for label in [*axis.get_ticklabels(), *axis.get_ticklabels(minor=True)] if label.get_text()]


def test_log_colorbar_under_a_decade_labels_no_minors():
    """[0.97, 1.03]: under a decade, where matplotlib used to label its minor ticks."""
    colorbar = _colorbar(_plot("pfd hx_fc -i t=-1 --add 1 --scale log -v y z"))
    labels = colorbar.tick_labels
    lower, upper = colorbar.cbar.mappable.get_clim()
    assert 0 < lower and upper < 10 * lower
    assert len(_majors(labels)) >= 2
    assert all(label.kind in ("major", "boundary") for label in labels.plan.labels)
    assert [text.get_text() for text in labels.texts] == [label.text for label in labels.plan.labels]
    assert not set(labels.plan.minors) & {label.value for label in labels.plan.labels}
    assert not _drawn_matplotlib_labels(colorbar.cbar.long_axis)


def test_linear_colorbar_pinned_multiplier():
    colorbar = _colorbar(_plot("pfd hx_fc -i t=-1 --mul 1e-5 -v y z"))
    labels = colorbar.tick_labels
    assert labels.pinned_exponent == -7 and labels.plan.exponent == -7
    assert len(_majors(labels)) >= 2
    # The labels are the factored values, e.g. "2" for 2×10⁻⁷, and the multiplier is in the bar's bottom text.
    assert all(abs(float(text.get_text().replace("\N{MINUS SIGN}", "-"))) < 10 for text in labels.texts)
    assert colorbar.texts.bottom.get_text() == "$\\times 10^{-7}$"
    assert not labels.offset_text.get_text()
    assert not _drawn_matplotlib_labels(colorbar.cbar.long_axis)


def test_symlog_colorbar_never_blank():
    """A positive quantity over [0.97, 1.03], where symlog's own majors hold only the decade 1."""
    colorbar = _colorbar(_plot("pfd hx_fc -i t=-1 --add 1 --scale symlog#0.001 -v y z"))
    labels = colorbar.tick_labels
    lower, upper = sorted(colorbar.cbar.long_axis.get_view_interval())
    assert 0 < lower and upper < 10 * lower
    assert len(_majors(labels)) >= 2 and len(labels.texts) >= 2


STACK = "-w pfd::hx_fc -i t=3 -cv y z loc=1,1 -w pfd::hy_fc -i t=3 --mul 1e-5 -cv y z loc=1,2 -w pfd::hz_fc -i t=3 -cv y z loc=1,3"
SIDE_BY_SIDE = "pfd hx_fc -v y loc=1,1 -w hx_fc -v y loc=2,1"


def _line_points(line) -> np.ndarray:
    """The line's end points, in display pixels."""
    return line.get_transform().transform(np.column_stack([line.get_xdata(), line.get_ydata()]))


def _outer_tick_pixels(plot, junction) -> float:
    """How far the outer ticks at a junction reach from the spine, which is where its line starts."""
    _, _, (first, first_end), (second, second_end) = junction
    ticks = [tick for tick in (first.outer_ticks.get(first_end), second.outer_ticks.get(second_end)) if tick is not None]
    return max((tick.length for tick in ticks), default=0.0) * plot.fig.dpi / 72


def test_stack_junction_has_separator_and_hides_nothing():
    plot = _plot(STACK)
    renderer = plot.fig.canvas.get_renderer()
    lines = plot.grid.junction_lines
    assert len(lines) == 2  # one per junction: images have no twins
    panels = [plot.grid.panels[(1, row)] for row in (1, 2, 3)]
    for line, upper, lower in zip(lines, panels, panels[1:]):
        (x0, y0), (x1, y1) = _line_points(line)
        junction = upper.axes[0].get_window_extent(renderer)
        assert y0 == pytest.approx(y1) and y0 == pytest.approx(junction.y0, abs=0.5)
        assert x0 == pytest.approx(junction.x0 - _outer_tick_pixels(plot, plot.grid._junctions[lines.index(line)]), abs=0.5)  # from the outer ticks' tips...
        for panel in (upper, lower):  # ...out past both axes' labels
            for text in panel.tick_labels[panel.axes[0].yaxis].texts:
                assert x1 <= text.get_window_extent(renderer).x0 + 0.5
    for panel in panels:
        for labels in panel.tick_labels.values():
            if labels.show_labels:
                assert len(labels.texts) == len(labels.plan.labels) and all(text.get_visible() for text in labels.texts)


def test_flush_ends_inset_labels():
    plot = _plot(STACK)
    renderer = plot.fig.canvas.get_renderer()
    upper, middle = plot.grid.panels[(1, 1)], plot.grid.panels[(1, 2)]
    junction = upper.axes[0].get_window_extent(renderer).y0
    lowest = min(text.get_window_extent(renderer).y0 for text in upper.tick_labels[upper.axes[0].yaxis].texts)
    assert lowest - junction >= TICK_LABEL_MIN_GAP * plot.fig.dpi / 72 - 0.5
    highest = max(text.get_window_extent(renderer).y1 for text in middle.tick_labels[middle.axes[0].yaxis].texts)
    assert middle.axes[0].get_window_extent(renderer).y1 - highest >= TICK_LABEL_MIN_GAP * plot.fig.dpi / 72 - 0.5


def test_side_by_side_junction_line_is_vertical():
    plot = _plot(SIDE_BY_SIDE)
    renderer = plot.fig.canvas.get_renderer()
    [line] = plot.grid.junction_lines
    (x0, y0), (x1, y1) = _line_points(line)
    left, right = plot.grid.panels[(1, 1)], plot.grid.panels[(2, 1)]
    box = left.axes[0].get_window_extent(renderer)
    assert x0 == pytest.approx(x1) and x0 == pytest.approx(box.x1, abs=0.5)
    assert y0 == pytest.approx(box.y0 - _outer_tick_pixels(plot, plot.grid._junctions[0]), abs=0.5) and y1 < y0  # down from the outer ticks' tips
    for panel in (left, right):
        for text in panel.tick_labels[panel.axes[0].xaxis].texts:
            assert y1 <= text.get_window_extent(renderer).y0 + 0.5


def test_no_junction_lines_without_junctions():
    assert _plot("pfd hx_fc -i t=-1 -v y").grid.junction_lines == []


def test_near_constant_colorbar_plans():
    """Values within 1e-14 of 1 once hung the planner; the bar factors out the 1 and labels the rest."""
    colorbar = _colorbar(_plot("pfd hx_fc -i t=-1 --mul 1e-12 --add 1 -v y z"))
    plan = colorbar.tick_labels.plan
    assert len(set(plan.majors)) >= 2 and plan.offset == 1.0


def test_axis_ends_get_outer_ticks_as_long_as_majors():
    """`hx_fc` at t=0 spans y ∈ [0, 0.94]: a major marks the low end, a boundary label the high one; z has boundaries both ends."""
    plot = _plot("pfd hx_fc -i t=0 -v y")
    renderer = plot.fig.canvas.get_renderer()
    panel = plot.grid.panels[(1, 1)]
    ax = panel.axes[0]
    box = ax.get_window_extent(renderer)
    size = plt.rcParams["xtick.major.size"] * plot.fig.dpi / 72
    x_ticks = panel.tick_labels[ax.xaxis].outer_ticks
    assert {end: tick.kind for end, tick in x_ticks.items()} == {0: "major", 1: "boundary"}
    assert same_color(x_ticks[0].line.get_color(), plt.rcParams["xtick.color"]) and same_color(x_ticks[1].line.get_color(), BOUNDARY_COLOR)
    for end, tick in x_ticks.items():
        (x0, y0), (x1, y1) = _line_points(tick.line)
        assert x0 == pytest.approx(x1) and x0 == pytest.approx(box.x1 if end else box.x0, abs=0.5)
        assert y0 == pytest.approx(box.y0, abs=0.5) and y0 - y1 == pytest.approx(size)  # down from the spine
    y_ticks = panel.tick_labels[ax.yaxis].outer_ticks
    assert {end: tick.kind for end, tick in y_ticks.items()} == {0: "boundary", 1: "boundary"}
    for end, tick in y_ticks.items():
        (x0, y0), (x1, y1) = _line_points(tick.line)
        assert y0 == pytest.approx(y1) and y0 == pytest.approx(box.y1 if end else box.y0, abs=0.5)
        assert x0 == pytest.approx(box.x0, abs=0.5) and x0 - x1 == pytest.approx(size)  # left from the spine


def test_no_outer_ticks_on_hidden_labels():
    plot = _plot(STACK)
    for panel in plot.grid.panels.values():
        for labels in panel.tick_labels.values():
            assert bool(labels.outer_ticks) == labels.show_labels


def test_boundary_labels_italic_and_gray():
    plot = _plot("pfd hx_fc -i t=0 -v y")
    labels = plot.grid.panels[(1, 1)].tick_labels[plot.grid.panels[(1, 1)].axes[0].yaxis]
    kinds = {label.kind for label in labels.plan.labels}
    assert kinds == {"major", "boundary"}
    for text, label in zip(labels.texts, labels.plan.labels, strict=True):
        boundary = label.kind == "boundary"
        assert (text.get_fontstyle() == "italic") == boundary
        assert same_color(text.get_color(), BOUNDARY_COLOR) == boundary


def test_power_form_boundary_labels_italicized_inside_math():
    assert _boundary_style(r"$\mathdefault{4.7\times10^{4}}$") == (r"$\mathit{4.7\times10^{4}}$", "italic")


def test_conflicting_outer_ticks_at_a_junction_merge_into_a_dashed_one():
    """The upper panel's −0.05 major marks its low end; the lower's 0.013 boundary label its high one."""
    plot = _plot("pfd ex_ec -i t=0 -v y --copy hx_fc -i t=0 -v y loc=1,2")
    [(line, _, (above, above_end), (below, below_end))] = plot.grid._junctions
    major, boundary = above.outer_ticks[above_end], below.outer_ticks[below_end]
    assert (major.kind, boundary.kind) == ("major", "boundary")
    assert not boundary.line.get_visible() and major.line.get_visible()
    assert major.line.get_linestyle() == "--" and same_color(major.line.get_gapcolor(), BOUNDARY_COLOR)
    assert same_color(major.line.get_color(), plt.rcParams["ytick.color"])  # the dashes start at the spine, in the major's color
    xs, _ = line.get_data()
    assert abs(xs[0]) == pytest.approx(major.length)  # the junction line picks up where the tick leaves off


def test_matching_outer_ticks_at_a_junction_stay_solid():
    plot = _plot(STACK)
    for _, _, (first, first_end), (second, second_end) in plot.grid._junctions:
        for tick in (first.outer_ticks.get(first_end), second.outer_ticks.get(second_end)):
            if tick is not None:
                assert tick.line.get_linestyle() == "-" and tick.line.get_visible()
