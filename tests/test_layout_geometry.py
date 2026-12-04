import pytest

from lib.plotting.layout.geometry import Box, even_figure_size, sizes_close


def test_box_edges():
    box = Box(1.0, 2.0, 3.0, 4.0)
    assert (box.x1, box.y1) == (4.0, 6.0)


def test_box_to_figure_fraction():
    assert Box(1.0, 2.0, 3.0, 4.0).to_figure_fraction(10.0, 8.0) == pytest.approx((0.1, 0.25, 0.3, 0.5))


def test_sizes_close():
    assert sizes_close(1.0, 1.0 + 1e-12, 100)
    assert not sizes_close(1.0, 1.01, 100)


def test_even_figure_size():
    assert even_figure_size(4.005, 3.0, 100) == pytest.approx((4.02, 3.0))


@pytest.mark.parametrize("dpi", [72, 100, 150])
def test_even_figure_size_survives_agg(dpi):
    """Agg truncates `inches * dpi` to whole dots, so the rounded size must not land a hair below its even count."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    for dots in range(2, 2000, 2):
        width, height = even_figure_size(dots / dpi, dots / dpi, dpi)
        buffer = FigureCanvasAgg(Figure(figsize=(width, height), dpi=dpi)).get_renderer().buffer_rgba()
        assert buffer.shape[:2] == (dots, dots)
