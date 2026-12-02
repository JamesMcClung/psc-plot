"""Corner labels: where an image's own label goes, inside its plot area, in the corner hiding the least."""

import numpy as np
import pytest
from conftest import _DATA_DIR
from matplotlib import pyplot as plt

from lib.config import PscPlotConfig
from lib.parsing.parse import parse_args
from lib.plotting.corner_labels import CORNERS, Corner, CornerLabel, choose_corner, corner_pad_points
from lib.plotting.plt_util import color_variation
from lib.run.compile import compile_plot_pipeline

STACK_COMPONENTS = "pfd_moments px_e -i t=-1 -v y z loc=1,1 -w py_e -v y z loc=1,2 -w pz_e -v y z loc=1,3"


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


def _plot(args: str):
    plot = compile_plot_pipeline(parse_args(args.split()), PscPlotConfig.create_minimal(data_root=_DATA_DIR / "test-2d")).run_plot()
    plot._initialize()
    plot.fig.draw_without_rendering()
    return plot


def _variations(panel, label: CornerLabel, renderer) -> dict[Corner, float]:
    """Independently of the grid: per corner, the variation beneath the label there. Leaves it where it was."""
    original = label.corner()
    variations = {}
    for corner in CORNERS:
        label.place(corner)
        variations[corner] = color_variation(panel._get_colors_beneath(label.bbox(renderer)))
    label.place(original)
    return variations


def test_group_shares_the_least_varied_corner():
    plot = _plot(STACK_COMPONENTS)
    [group] = plot.grid.corner_label_groups
    [corner] = {label.corner() for _, label in group}
    renderer = plot.fig.canvas.get_renderer()
    variations = [_variations(panel, label, renderer) for panel, label in group]
    worst = {c: max(v[c] for v in variations) for c in CORNERS}
    assert worst[corner] == pytest.approx(min(worst.values()))
    assert len(set(worst.values())) > 1  # the data decides, not a tie


def test_lone_image_corner_stays_put():
    plot = _plot("pfd hx_fc -i t=-1 -v y z")  # its corner is empty
    [[(_, label)]] = plot.grid.corner_label_groups
    assert label.corner() == "upper left"


def _anchor(label: CornerLabel, renderer) -> tuple[float, float]:
    """The text's corner-side edges, which stay put however wide the text is."""
    box = label.bbox(renderer)
    vertical, horizontal = label.corner().split()
    return (round(box.x0 if horizontal == "left" else box.x1), round(box.y1 if vertical == "upper" else box.y0))


def test_corner_fixed_across_frames():
    plot = _plot("pfd_moments px_e -v y z loc=1,1 -w py_e -i t=0 -v y z loc=1,2")  # the times differ, so the corners say them
    renderer = plot.fig.canvas.get_renderer()
    [group] = plot.grid.corner_label_groups
    anchors, texts = [], set()
    for frame in range(3):
        plot._next_frame(frame)
        plot.fig.draw_without_rendering()
        anchors.append([_anchor(label, renderer) for _, label in group])
        texts.add(group[0][1].text.get_text())
    assert anchors[0] == anchors[1] == anchors[2]
    assert len(texts) == 3


def test_overlaid_images_stack_their_corner_labels():
    plot = _plot("pfd hx_fc -i t=-1 -v y z -w pfd::hz_fc -i t=-1 -v y z loc=1,1")
    [panel] = plot.grid.panels.values()
    renderer = plot.fig.canvas.get_renderer()
    boxes = [label.bbox(renderer) for label in panel.corner_labels]
    assert len(boxes) == 2 and all(boxes)
    lower, upper = sorted(boxes, key=lambda box: box.y0)
    assert lower.y1 <= upper.y0 + 0.5  # stacked, touching at most
    assert {label.corner() for label in panel.corner_labels} == {panel.corner_labels[0].corner()}
