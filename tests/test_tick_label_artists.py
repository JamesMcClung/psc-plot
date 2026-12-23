import matplotlib

matplotlib.use("Agg")
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from lib.plotting.tick_label_artists import AxisTickLabels
from lib.scale import LinearScale


def make(xlim=(0, 1), width=3.0, show_labels=True, color=None, install=True):
    fig = Figure(figsize=(width + 0.6, 2.0), dpi=100)
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes((0.3 / (width + 0.6), 0.3, width / (width + 0.6), 0.5))
    ax.set_xlim(*xlim)
    labels = AxisTickLabels.for_axis(ax.xaxis, side="bottom", scale=LinearScale())
    labels.show_labels = show_labels
    labels.color = color
    renderer = canvas.get_renderer()
    labels.replan(renderer)
    if install:
        labels.install()
    fig.draw_without_rendering()
    return fig, ax, labels, renderer


def test_installs_plan_as_fixed_locators():
    _, ax, labels, _ = make()
    assert list(ax.xaxis.get_majorticklocs()) == [*labels.plan.majors, *labels.plan.boundaries]


def test_matplotlib_labels_off():
    _, ax, _, _ = make()
    assert not any(t.label1.get_visible() and t.label1.get_text() for t in ax.xaxis.get_major_ticks())


def test_texts_match_plan():
    _, _, labels, _ = make()
    assert [t.get_text() for t in labels.texts] == [l.text for l in labels.plan.labels]


def test_tucked_text_inside_axes():
    _, ax, labels, renderer = make()
    box = ax.get_window_extent(renderer)
    assert all(box.x0 - 0.5 <= t.get_window_extent(renderer).x0 and t.get_window_extent(renderer).x1 <= box.x1 + 0.5 for t in labels.texts)


def test_texts_count_in_tight_bbox():
    _, ax, _, renderer = make()
    assert ax.get_tightbbox(renderer).y0 < ax.get_window_extent(renderer).y0 - 5


def test_hidden_labels_draw_nothing():
    _, ax, labels, _ = make(show_labels=False)
    assert labels.texts == [] and list(ax.xaxis.get_majorticklocs())


def test_color_override():
    _, _, labels, _ = make(color="C1")
    assert all(t.get_color() == "C1" for t in labels.texts)


def test_second_row_sits_lower():
    _, _, labels, renderer = make(xlim=(0, 0.31), width=0.9)
    rows = {l.row for l in labels.plan.labels}
    assert rows == {0, 1}
    boxes = {row: [t.get_window_extent(renderer) for t, l in zip(labels.texts, labels.plan.labels) if l.row == row] for row in rows}
    assert max(b.y1 for b in boxes[1]) < min(b.y0 for b in boxes[0])


def test_reinstall_does_not_leak_artists():
    fig, ax, labels, renderer = make()
    count = len(ax.get_children())
    labels.replan(renderer)
    labels.install()
    assert len(ax.get_children()) == count and len(labels.texts) == len(labels.plan.labels)


def test_probe_is_not_drawn():
    fig, ax, labels, _ = make()
    assert labels._probe is not None and labels._probe not in ax.get_children() and labels._probe not in fig.get_children()


def test_needed_length_inches():
    _, _, labels, _ = make()
    assert labels.needed_length_inches() == pytest.approx(labels.plan.needed_length / 72)
    fresh = AxisTickLabels.for_axis(make(install=False)[1].yaxis, side="left", scale=LinearScale())
    assert fresh.needed_length_inches() == 0


def test_follower_installs_its_sources_plan_without_planning():
    _, _, source, renderer = make()
    _, other_ax, _, _ = make(xlim=(0, 7))
    follower = AxisTickLabels.for_axis(other_ax.xaxis, side="bottom", scale=LinearScale())
    follower.plan_source = source
    follower.replan(renderer)
    assert follower.plan is None
    follower.install()
    assert follower.plan is source.plan and list(other_ax.xaxis.get_majorticklocs()) == [*source.plan.majors, *source.plan.boundaries]


@pytest.mark.parametrize("side", ["left", "right"])
def test_vertical_axis_texts_sit_outside_and_inside_span(side):
    fig = Figure(figsize=(3, 2), dpi=100)
    renderer = FigureCanvasAgg(fig).get_renderer()
    ax = fig.add_axes((0.3, 0.2, 0.4, 0.6))
    ax.set_ylim(0, 1)
    labels = AxisTickLabels.for_axis(ax.yaxis, side=side, scale=LinearScale())
    labels.replan(renderer)
    labels.install()
    fig.draw_without_rendering()
    box = ax.get_window_extent(renderer)
    for t in labels.texts:
        text_box = t.get_window_extent(renderer)
        assert box.y0 - 0.5 <= text_box.y0 and text_box.y1 <= box.y1 + 0.5
        assert text_box.x1 <= box.x0 if side == "left" else text_box.x0 >= box.x1


def test_fails_loudly_without_matplotlibs_tick_box_hook(monkeypatch):
    from matplotlib.axis import Axis

    monkeypatch.delattr(Axis, "_get_tick_boxes_siblings")
    with pytest.raises(RuntimeError, match="_get_tick_boxes_siblings"):
        make()


def test_axis_labels_clear_our_tick_labels():
    from conftest import make_initialized_plot

    plot = make_initialized_plot("pfd hx_fc -i t=-1 -v y z".split())
    fig = plot.fig
    fig.draw_without_rendering()
    renderer = fig.canvas.get_renderer()
    panel = plot.grid.panels[(1, 1)]
    ax = panel.axes[0]
    x_texts, y_texts = panel.tick_labels[ax.xaxis].texts, panel.tick_labels[ax.yaxis].texts
    assert x_texts and y_texts
    x_label, y_label = ax.xaxis.label.get_window_extent(renderer), ax.yaxis.label.get_window_extent(renderer)
    assert all(x_label.y1 <= t.get_window_extent(renderer).y0 for t in x_texts)
    assert all(y_label.x1 <= t.get_window_extent(renderer).x0 for t in y_texts)
