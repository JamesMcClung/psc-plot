"""An image's cell edges, rebuilt from its coords (the cells' left edges) and the dim's scale."""

import numpy as np
import pytest
from conftest import CONFIG_2D

from lib.parsing.parse import parse_args
from lib.plotting.renderers.field_2d import cell_edges
from lib.run.compile import compile_plot_pipeline
from lib.scale import LinearScale, LogScale, SymLogScale


def test_uniform_coords_extend_by_their_spacing():
    assert np.allclose(cell_edges(np.array([0.0, 0.5, 1.0]), LinearScale()), [0.0, 0.5, 1.0, 1.5])


def test_uniform_coords_ignore_a_nonlinear_scale():
    """A field's grid stays uniform in data space even on a log or symlog axis."""
    assert np.allclose(cell_edges(np.array([1.0, 2.0, 3.0]), LogScale()), [1.0, 2.0, 3.0, 4.0])


def test_log_bins_extend_geometrically():
    assert np.allclose(cell_edges(np.array([1.0, 10.0, 100.0]), LogScale()), [1.0, 10.0, 100.0, 1000.0])


@pytest.mark.parametrize("scale", [SymLogScale(0.1), SymLogScale(None)])
def test_symlog_bins_rebuild_their_edges(scale):
    edges = scale.get_bin_edges(-20.0, 300.0, 16)
    assert np.allclose(cell_edges(edges[:-1], scale.resolve((-20.0, 300.0))), edges)


def test_symlog_binned_image_spans_the_data():
    plot = compile_plot_pipeline(parse_args("prt.i -i t=-1 --scale py=symlog --bin y=8 py=10 -v y py".split()), CONFIG_2D).run_plot()
    info = plot.renderers[0].plot_info
    edges = info.dim_scales["py"].get_bin_edges(*info.dim_bounds["py"], 10)
    assert np.allclose(info.y_edges, edges)
