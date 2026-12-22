"""An image's cell edges, rebuilt from its coords (the cells' left edges) and the dim's scale."""

import numpy as np
import pytest
from conftest import CONFIG_2D
from matplotlib.collections import QuadMesh
from matplotlib.image import AxesImage
from matplotlib.transforms import Bbox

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
    plot = compile_plot_pipeline(parse_args("prt.i -i t=-1 --scale px=symlog --bin y=8 px=10 -v y px".split()), CONFIG_2D).run_plot()
    info = plot.renderers[0].plot_info
    edges = info.dim_scales["px"].get_bin_edges(*info.dim_bounds["px"], 10)
    assert np.allclose(info.y_edges, edges)


def _drawn(args: str):
    plot = compile_plot_pipeline(parse_args(args.split()), CONFIG_2D).run_plot()
    plot._initialize()
    plot.fig.draw_without_rendering()
    [setter] = plot.grid.panels[(1, 1)].data_setters
    return setter


SYMLOG_BINNED = "prt.i -i t=-1 --scale px=symlog --bin y=8 px=10 -v y px"


def test_uniform_image_stays_an_image():
    assert isinstance(_drawn("pfd hx_fc -i t=-1 -v y z").artist, AxesImage)


def test_symlog_binned_image_is_drawn_on_its_edges():
    setter = _drawn(SYMLOG_BINNED)
    assert isinstance(setter.artist, QuadMesh)
    corners = setter.artist.get_coordinates()  # (ny + 1, nx + 1, 2)
    assert np.allclose(corners[0, :, 0], setter.info.x_edges)
    assert np.allclose(corners[:, 0, 1], setter.info.y_edges)


def test_mesh_colors_within_each_cell():
    setter = _drawn(SYMLOG_BINNED)
    info = setter.info
    data = np.asarray(info.data)
    for j in range(data.shape[0]):
        for i in range(data.shape[1]):
            center = [(info.x_edges[i] + info.x_edges[i + 1]) / 2, (info.y_edges[j] + info.y_edges[j + 1]) / 2]
            x, y = setter.artist.axes.transData.transform(center)
            colors = setter.get_colors_within(Bbox.from_extents(x - 0.5, y - 0.5, x + 0.5, y + 0.5))
            assert np.allclose(colors.reshape(-1, 4), setter.artist.to_rgba(data[j, i])), (i, j)
