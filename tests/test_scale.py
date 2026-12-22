"""`lib.scale`: symlog's C¹ transition, automatic threshold, `resolve`, and bin edges."""

import math

import numpy as np
import pytest
from conftest import CONFIG_2D

from lib.parsing.parse import parse_args
from lib.run.compile import compile_plot_pipeline
from lib.scale import LinearScale, SymLogScale, auto_linear_threshold


def _one_sided_slopes(f, x: float, h: float) -> tuple[float, float]:
    return (f(x) - f(x - h)) / h, (f(x + h) - f(x)) / h


@pytest.mark.parametrize("t", [1e-3, 0.01, 1.0, 50.0])
def test_symlog_axis_transform_is_c1_at_threshold(t):
    transform = SymLogScale(t).to_axis_scale().get_transform()
    for x in (t, -t):
        left, right = _one_sided_slopes(transform.transform, x, t * 1e-6)
        assert left == pytest.approx(right, rel=1e-4)


def test_symlog_norm_is_c1_at_threshold():
    t = 0.01
    norm = SymLogScale(t).to_color_norm()
    norm.vmin, norm.vmax = -10.0, 10.0
    for x in (t, -t):
        left, right = _one_sided_slopes(lambda v: float(norm(v)), x, t * 1e-6)
        assert left == pytest.approx(right, rel=1e-4)


@pytest.mark.parametrize(
    ("lower", "upper", "t"),
    [
        (-3.7, 2.0, 0.01),
        (0.0, 1.0, 0.01),
        (0.0, 999.0, 1.0),
        (0.0, 1000.0, 10.0),
        (-500.0, -2.0, 1.0),
        (0.0, 0.0, 1.0),
        (np.nan, np.nan, 1.0),
        (-np.inf, 1.0, 1.0),
    ],
)
def test_auto_linear_threshold(lower, upper, t):
    assert auto_linear_threshold(lower, upper) == t


def test_resolve_auto_symlog():
    assert SymLogScale(None).resolve((-3.7, 2.0)) == SymLogScale(0.01)


def test_resolve_keeps_explicit_and_other_scales():
    assert SymLogScale(0.5).resolve((-1e6, 1e6)) == SymLogScale(0.5)
    assert LinearScale().resolve((0.0, 1.0)) == LinearScale()


@pytest.mark.parametrize("method", ["to_axis_scale", "to_color_norm", "minor_locator"])
def test_unresolved_symlog_refuses_matplotlib(method):
    with pytest.raises(ValueError, match="resolve"):
        getattr(SymLogScale(None), method)()


@pytest.mark.parametrize("scale", [SymLogScale(None), SymLogScale(0.1)])
def test_symlog_bin_edges_uniform_in_transformed_space(scale):
    edges = scale.get_bin_edges(-20.0, 300.0, 16)
    assert len(edges) == 17 and edges[0] == pytest.approx(-20.0) and edges[-1] == pytest.approx(300.0)
    assert np.all(np.diff(edges) > 0)
    transformed = scale.resolve((-20.0, 300.0)).to_axis_scale().get_transform().transform(edges)
    assert np.allclose(np.diff(transformed), np.diff(transformed)[0])


def _plot(args: str):
    plot = compile_plot_pipeline(parse_args(args.split()), CONFIG_2D).run_plot()
    plot._initialize()
    plot.fig.draw_without_rendering()
    return plot


@pytest.mark.parametrize(
    ("args", "key"),
    [
        ("pfd hx_fc -i t=-1 --scale symlog -v y z", "hx_fc"),  # image color
        ("pfd hx_fc --scale symlog -v y z", "hx_fc"),  # animated: global bounds
        ("pfd hx_fc -i t=-1 --scale symlog -v y", "hx_fc"),  # 1D y axis
        ("prt.i -i t=-1 --scale pz=symlog -cv y z color=pz", "pz"),  # scatter color
    ],
)
def test_renderer_resolves_auto_symlog(args, key):
    info = _plot(args).renderers[0].plot_info
    scale = info.dim_scales[key]
    assert scale == SymLogScale(auto_linear_threshold(*info.dim_bounds[key]))
    assert math.log10(scale.linear_threshold).is_integer()


def test_polar_r_resolves_auto_symlog():
    info = _plot("pfd hx_fc -i t=-1 --transform-polar y z --scale r_p=symlog -v r_p theta time=").renderers[0].plot_info
    assert info.dim_scales["r_p"] == SymLogScale(auto_linear_threshold(info.r_vertices[0], info.r_vertices[-1]))
