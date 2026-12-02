"""Corner labels: where an image's own label goes, inside its plot area, in the corner hiding the least."""

import numpy as np
import pytest
from matplotlib import pyplot as plt

from lib.plotting.corner_labels import CORNERS, CornerLabel, choose_corner, corner_pad_points


def test_choose_corner_minimizes_the_max():
    v1 = {"upper left": 0.1, "upper right": 0.5, "lower left": 0.9, "lower right": 0.3}
    v2 = {"upper left": 0.8, "upper right": 0.4, "lower left": 0.0, "lower right": 0.35}
    assert choose_corner([v1, v2]) == "lower right"


def test_choose_corner_ties_go_to_upper_left():
    assert choose_corner([dict.fromkeys(CORNERS, 0.0)]) == "upper left"
    assert choose_corner([]) == "upper left"


def _axes():
    fig = plt.figure(figsize=(4, 3), dpi=100)
    return fig, fig.add_axes((0.2, 0.2, 0.6, 0.6))


@pytest.mark.parametrize("corner", CORNERS)
def test_corner_label_sits_inside_its_corner(corner):
    fig, ax = _axes()
    label = CornerLabel.create(ax, lambda bbox: np.array([[1.0, 1.0, 1.0, 1.0]]))
    label.text.set_text("X")
    label.place(corner)
    fig.draw_without_rendering()
    renderer = fig.canvas.get_renderer()
    box, axes_box = label.bbox(renderer), ax.get_window_extent(renderer)
    assert not label.text.get_in_layout() and label.corner() == corner
    assert axes_box.x0 <= box.x0 and box.x1 <= axes_box.x1 and axes_box.y0 <= box.y0 and box.y1 <= axes_box.y1

    pad = corner_pad_points() * fig.dpi / 72
    vertical, horizontal = corner.split()
    gap_x = box.x0 - axes_box.x0 if horizontal == "left" else axes_box.x1 - box.x1
    gap_y = axes_box.y1 - box.y1 if vertical == "upper" else box.y0 - axes_box.y0
    assert gap_x == pytest.approx(pad, abs=1) and gap_y == pytest.approx(pad, abs=1.5 * pad)
    plt.close(fig)


def test_empty_corner_label_has_no_bbox():
    fig, ax = _axes()
    label = CornerLabel.create(ax, lambda bbox: np.array([[1.0, 1.0, 1.0, 1.0]]))
    fig.draw_without_rendering()
    assert label.bbox(fig.canvas.get_renderer()) is None
    plt.close(fig)


def test_corner_label_contrasts_beneath():
    fig, ax = _axes()
    label = CornerLabel.create(ax, lambda bbox: np.array([[0.0, 0.0, 0.0, 1.0]]))
    label.text.set_text("X")
    fig.draw_without_rendering()
    label.update_color()
    assert label.text.get_color() == (1.0, 1.0, 1.0)
    plt.close(fig)
