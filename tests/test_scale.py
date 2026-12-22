"""`lib.scale`: symlog's C¹ transition, automatic threshold, `resolve`, and bin edges."""

import pytest

from lib.scale import SymLogScale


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
