"""Corner labels: an image's own label, drawn inside a corner of its plot area, the way a line's label goes in a legend.

The text takes no layout room and is pinned in points from its corner, so it never moves a plot area. Its corner is
picked once, after layout, as the one hiding the least (`choose_corner`); its color follows what's beneath it, every
frame, like the inward ticks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.backend_bases import RendererBase
from matplotlib.text import Text
from matplotlib.transforms import Bbox, ScaledTranslation

from lib.plotting import plt_util
from lib.plotting.style import scaled_font_size
from lib.plotting.ticks import ColorsBeneath

type Corner = Literal["upper left", "upper right", "lower left", "lower right"]

CORNERS: tuple[Corner, ...] = ("upper left", "upper right", "lower left", "lower right")
"""Every corner, in order of preference when they tie."""


def corner_pad_points() -> float:
    """Points between a corner label and its axes' edges: clear of the inward ticks, plus a little."""
    return max(plt.rcParams["xtick.major.size"], plt.rcParams["ytick.major.size"]) + 2.0


def choose_corner(variations: list[dict[Corner, float]]) -> Corner:
    """The corner where the most varied of the panels (one dict of per-corner variations each) varies least, so
    the labels hide the least of the data."""
    return min(CORNERS, key=lambda corner: max((variation[corner] for variation in variations), default=0.0))


@dataclass
class CornerLabel:
    text: Text
    colors_beneath: ColorsBeneath
    stack_offset: float = 0.0
    """Points further in from its corner than the pad, past the labels of the panel's other images before it."""

    @staticmethod
    def create(ax: Axes, colors_beneath: ColorsBeneath) -> CornerLabel:
        text = ax.text(0.0, 0.0, "", fontsize=scaled_font_size("axes.labelsize"), zorder=3)
        text.set_in_layout(False)
        label = CornerLabel(text, colors_beneath)
        label.place(CORNERS[0])
        return label

    def place(self, corner: Corner):
        vertical, horizontal = corner.split()
        right, upper = horizontal == "right", vertical == "upper"
        pad = corner_pad_points() / 72
        dy = pad + self.stack_offset / 72
        offset = ScaledTranslation(-pad if right else pad, -dy if upper else dy, self.text.get_figure(root=True).dpi_scale_trans)
        self.text.set_position((float(right), float(upper)))
        self.text.set_transform(self.text.axes.transAxes + offset)
        self.text.set_horizontalalignment(horizontal)
        self.text.set_verticalalignment("top" if upper else "bottom")

    def corner(self) -> Corner:
        horizontal = self.text.get_horizontalalignment()
        vertical = "upper" if self.text.get_verticalalignment() == "top" else "lower"
        return f"{vertical} {horizontal}"  # type: ignore[return-value]

    def bbox(self, renderer: RendererBase) -> Bbox | None:
        """Where the text is drawn, in display coordinates; `None` if it's empty."""
        if not self.text.get_text():
            return None
        return self.text.get_window_extent(renderer)

    def update_color(self):
        if box := self.bbox(self.text.get_figure(root=True).canvas.get_renderer()):
            self.text.set_color(plt_util.get_contrasting_color(self.colors_beneath(box)))
