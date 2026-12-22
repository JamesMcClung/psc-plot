"""`--contour` places its lines at the image's cell centers, even when cells aren't evenly spaced."""

import matplotlib.pyplot as plt
import numpy as np
import pytest

from lib.plotting.hook import DrawMessage
from lib.plotting.hooks.contour import Contour
from lib.plotting.plot_info import ImageInfo
from lib.scale import LinearScale, LogScale, Scale


def _contour_vertices(y_edges: np.ndarray, n_intervals: int, y_scale: Scale = LinearScale()) -> np.ndarray:
    ny = len(y_edges) - 1
    data = np.repeat(np.arange(ny, dtype=float)[:, None], 3, axis=1)  # row j holds j everywhere
    info = ImageInfo(
        data=data,
        x_edges=np.array([0.0, 1.0, 2.0, 3.0]),
        y_edges=y_edges,
        x_dim="x",
        y_dim="y",
        color_dim="f",
        dim_scales={"x": LinearScale(), "y": y_scale, "f": LinearScale()},
        dim_bounds={"x": (0.0, 3.0), "y": (y_edges[0], y_edges[-1]), "f": (0.0, ny - 1.0)},
    )
    _, ax = plt.subplots()
    hook = Contour(n_intervals)
    hook.post_init_fig(DrawMessage(plot_info=info, axes=ax, frame_data=None))
    return np.concatenate([path.vertices for path in hook.contours.get_paths() if len(path.vertices)])


def test_contour_between_uneven_rows_sits_between_their_centers():
    # centers 0.5, 2, 5, 11; levels 0, 1, 2, 3 cross rows exactly, at their centers
    vertices = _contour_vertices(np.array([0.0, 1.0, 3.0, 7.0, 15.0]), 3)
    assert set(np.round(vertices[:, 1], 9)) <= {0.5, 2.0, 5.0, 11.0}


def test_contour_on_even_rows_is_unchanged():
    vertices = _contour_vertices(np.array([0.0, 1.0, 2.0, 3.0]), 2)
    assert set(np.round(vertices[:, 1], 9)) <= {0.5, 1.5, 2.5}
    assert vertices[:, 0].min() == pytest.approx(0.5) and vertices[:, 0].max() == pytest.approx(2.5)


def test_contour_on_log_bins_sits_at_their_middles_along_the_axis():
    vertices = _contour_vertices(np.array([1.0, 10.0, 100.0, 1000.0]), 2, LogScale())
    assert set(np.round(np.log10(vertices[:, 1]), 9)) <= {0.5, 1.5, 2.5}
