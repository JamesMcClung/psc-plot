"""Plot axes get their ticks and labels from the tick planner, end to end."""

import numpy as np
import pytest
from conftest import _DATA_DIR
from matplotlib.colors import same_color

from lib.config import PscPlotConfig
from lib.parsing.parse import parse_args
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
    assert labels.texts and all(same_color(text.get_color(), line.get_color()) for text in labels.texts)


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
