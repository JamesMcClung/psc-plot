"""Tests for `--grid`: its `dim_key[,dim_key…]=which[,which…]` syntax, and gridlines following the tick plan."""

import argparse

import numpy as np
import pytest
from conftest import make_initialized_plot

from lib.plotting.hooks.grid import parse_grid


def test_parse_grid_lists():
    assert parse_grid(["y,z=major,minor"]).lines == {"y": {"major", "minor"}, "z": {"major", "minor"}}


def test_parse_grid_merges_arguments():
    assert parse_grid(["y=major", "y,z=minor"]).lines == {"y": {"major", "minor"}, "z": {"minor"}}


@pytest.mark.parametrize("arg", ["y=0.5", "y", "y=major,tiny", "=major"])
def test_parse_grid_rejects_other_syntax(arg):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_grid([arg])


def _gridline_positions(axis, which):
    lines = axis.get_gridlines() if which == "major" else [tick.gridline for tick in axis.get_minor_ticks()]
    return np.array(sorted(line.get_xdata()[0] if axis.axis_name == "x" else line.get_ydata()[0] for line in lines if line.get_visible()))


def test_gridlines_at_planned_ticks():
    """Gridlines sit exactly at the installed plan: the majors plus the boundaries, and the minors."""
    plot = make_initialized_plot("pfd hx_fc -i t=-1 -v y z --grid y,z=major,minor".split())
    [panel] = plot.grid.panels.values()
    plan_x = panel.tick_labels[panel.axes[0].xaxis].plan
    plan_y = panel.tick_labels[panel.axes[0].yaxis].plan
    ax = panel.axes[0]
    np.testing.assert_allclose(_gridline_positions(ax.xaxis, "major"), sorted([*plan_x.majors, *plan_x.boundaries]))
    np.testing.assert_allclose(_gridline_positions(ax.yaxis, "major"), sorted([*plan_y.majors, *plan_y.boundaries]))
    np.testing.assert_allclose(_gridline_positions(ax.xaxis, "minor"), sorted(plan_x.minors))


def test_only_requested_dims_and_kinds_are_drawn():
    plot = make_initialized_plot("pfd hx_fc -i t=-1 -v y z --grid y=major".split())
    [panel] = plot.grid.panels.values()
    ax = panel.axes[0]
    assert any(line.get_visible() for line in ax.xaxis.get_gridlines())
    assert not any(line.get_visible() for line in ax.yaxis.get_gridlines())
    assert not any(tick.gridline.get_visible() for tick in ax.xaxis.get_minor_ticks())
