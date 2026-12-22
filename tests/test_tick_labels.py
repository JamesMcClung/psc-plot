"""Tick labels never stick out past their axes' ends, and never overlap."""

import itertools

import matplotlib.pyplot as plt
import pytest
from conftest import make_initialized_plot, tick_label_texts
from matplotlib.axis import Axis, XAxis
from matplotlib.text import Text

from lib.plotting.tick_labels import thin_crowded_ticks, tuck_tick_labels, visible_tick_labels
from lib.plotting.tick_plan import TICK_LABEL_MIN_GAP

PLOTS = [
    "pfd hx_fc -i t=-1 -v y",
    "pfd hx_fc -i t=-1 -v y z",
    "-w pfd::hx_fc -i t=3 -cv y z loc=1,1 -w pfd::hy_fc -i t=3 --mul 1e-5 -cv y z loc=1,2 -w pfd::hz_fc -i t=3 -cv y z loc=1,3",
    "pfd ex_ec --copy -i t=0 -v y --copy ex_ec -i t=-1 -v y loc=1,2 -w ex_ec -v t loc=1,3",
    "pfd_moments px_e -i y=0 -v t -w pfd::hx_fc -i y=0 -v t",
    "prt.i --bin px=20 pz=20 --scale log --nan0 -v px pz",
]


def _drawn_plot(args: str):
    plot = make_initialized_plot(args.split())
    plot.fig.draw_without_rendering()
    return plot


def _axes_with_labels(plot) -> list[tuple[Axis, list[Text]]]:
    """Every cartesian axis with the tick labels drawn on it: the planner's on plot axes, matplotlib's on colorbars."""
    plot_axes = [(axis, tick_label_texts(plot, axis)) for panel in plot.grid.panels.values() for axis in panel.tick_labels]
    cbar_axes = [(axis, visible_tick_labels(axis)) for panel in plot.grid.panels.values() for colorbar in panel.colorbars for axis in (colorbar.cbar.ax.xaxis, colorbar.cbar.ax.yaxis)]
    return plot_axes + cbar_axes


def _plot_axes_top_down(plot):
    return sorted([panel.axes[0] for panel in plot.grid.panels.values()], key=lambda ax: -ax.get_position().y1)


@pytest.mark.parametrize("args", PLOTS)
def test_no_tick_label_overhangs(args: str):
    plot = _drawn_plot(args)
    renderer = plot.fig.canvas.get_renderer()
    for axis, labels in _axes_with_labels(plot):
        box = axis.axes.get_window_extent(renderer)
        for label in labels:
            extent = label.get_window_extent(renderer)
            if isinstance(axis, XAxis):
                assert box.x0 - 1 <= extent.x0 and extent.x1 <= box.x1 + 1, (args, label.get_text())
            else:
                assert box.y0 - 1 <= extent.y0 and extent.y1 <= box.y1 + 1, (args, label.get_text())


def _assert_no_overlaps(plot, args: str):
    renderer = plot.fig.canvas.get_renderer()
    for _, labels in _axes_with_labels(plot):
        extents = [label.get_window_extent(renderer) for label in labels]
        for a, b in itertools.combinations(extents, 2):
            assert not a.overlaps(b), (args, a, b)


@pytest.mark.parametrize("args", PLOTS)
def test_no_tick_labels_overlap(args: str):
    _assert_no_overlaps(_drawn_plot(args), args)


def test_crowded_axis_thinned():
    args = "pfd hx_fc -i t=-1 -v y --figsize 1.6,auto"
    plot = _drawn_plot(args)
    _assert_no_overlaps(plot, args)
    ax = plot.grid.panels[(1, 1)].axes[0]
    assert len(tick_label_texts(plot, ax.xaxis)) >= 2


def test_stack_junction_labels_dont_overlap():
    """The lower panel's top y label and the upper panel's bottom one, at the edge they share."""
    plot = _drawn_plot(PLOTS[2])
    renderer = plot.fig.canvas.get_renderer()
    plot_axes = _plot_axes_top_down(plot)
    for upper, lower in zip(plot_axes[:-1], plot_axes[1:]):
        for a in tick_label_texts(plot, upper.yaxis):
            for b in tick_label_texts(plot, lower.yaxis):
                assert not a.get_window_extent(renderer).overlaps(b.get_window_extent(renderer))


def test_thinning_terminates():
    """A log axis spanning less than a decade can't thin further; thinning still returns."""
    fig, ax = plt.subplots(figsize=(0.5, 0.5))
    ax.set_yscale("log")
    ax.set_ylim(2, 5)
    fig.draw_without_rendering()
    thin_crowded_ticks(ax.yaxis, fig.canvas.get_renderer())
    tuck_tick_labels(ax.yaxis, fig.canvas.get_renderer())


def test_tuck_leaves_interior_labels_alone():
    fig, ax = plt.subplots()
    ax.set_xlim(0, 1)
    fig.draw_without_rendering()
    tuck_tick_labels(ax.xaxis, fig.canvas.get_renderer())
    middle = [label for label in ax.xaxis.get_ticklabels() if label.get_text() == "0.4"]
    assert middle and middle[0].get_ha() == "center"
    assert isinstance(ax.xaxis, XAxis)


def test_stacked_upper_panels_keep_x_labels_hidden():
    plot = _drawn_plot(PLOTS[2])
    plot_axes = _plot_axes_top_down(plot)
    for upper in plot_axes[:-1]:
        assert not tick_label_texts(plot, upper.xaxis)
    assert tick_label_texts(plot, plot_axes[-1].xaxis)


def test_stacked_images_keep_both_junction_labels_apart():
    """Stacked images span z from 0 to 0.5 exactly, so the upper's 0.0 and the middle's boundary label 0.50 meet at
    the edge: both stay, each held half the minimum gap short of the edge, so they never touch."""
    plot = _drawn_plot(PLOTS[2])
    renderer = plot.fig.canvas.get_renderer()
    upper, middle, _ = _plot_axes_top_down(plot)
    [zero] = [label for label in tick_label_texts(plot, upper.yaxis) if label.get_text() == "0.0"]
    [half] = [label for label in tick_label_texts(plot, middle.yaxis) if label.get_text() == "0.50"]
    gap = zero.get_window_extent(renderer).y0 - half.get_window_extent(renderer).y1
    assert gap >= TICK_LABEL_MIN_GAP * plot.fig.dpi / 72 - 0.5
