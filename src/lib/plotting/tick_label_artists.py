"""Renders a `TickPlan` on a matplotlib axis: fixed tick locators, matplotlib's own labels off, and our own `Text`s (placed by the plan, tucked and on rows) in their place.

The texts are added to the axes, so they count in its tight bbox. Each sits at its tick's data position and is shifted by a `ScaledTranslation` in inches, so a later resize of the axes can't misplace the tuck or the pad.

Each end of a labeled axis gets the axis' only outer ticks, as long as a major inward tick: dark gray for a boundary label, so it reads as the axis end's value rather than a minor's, or in the ticks' color for a major marking the end itself."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import matplotlib
from matplotlib import pyplot as plt
from matplotlib.axis import Axis
from matplotlib.colorbar import Colorbar
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.text import Text
from matplotlib.ticker import FixedLocator, NullFormatter
from matplotlib.transforms import Affine2D, ScaledTranslation

from lib.plotting.tick_plan import TICK_LABEL_MIN_GAP, AxisSpec, TickPlan, axis_position, plan_ticks
from lib.scale import Scale

Side = Literal["left", "right", "bottom", "top"]
SpineEnd = Literal[0, 1]
"""An end of an axis' spine on screen: 0 is its bottom or left one."""

BOUNDARY_COLOR = "0.35"
"""Boundary labels and their outer ticks: dark gray, to set them apart from the majors'."""
_OFFSET_TEXT_PAD = 2.0
"""Points between the axes (or the labels) and the offset text."""
_ALIGNMENT: dict[str, tuple[str, str]] = {"bottom": ("center", "top"), "top": ("center", "bottom"), "left": ("right", "center"), "right": ("left", "center")}


@dataclass
class OuterTick:
    line: Line2D
    """Drawn from the spine outward."""
    kind: Literal["boundary", "major"]

    @property
    def length(self) -> float:
        """Points."""
        xs, ys = self.line.get_data()
        return max(abs(xs[1] - xs[0]), abs(ys[1] - ys[0]))


_CONFLICT_DASHES = 4
"""Dashes, alternating with gaps, along an outer tick shared by a boundary and an end major."""


def merge_outer_ticks(first: OuterTick | None, second: OuterTick | None) -> None:
    """Two neighbors' outer ticks that touch at a junction. If one is a boundary's and the other an end major's, they're
    drawn as one dashed tick, alternating the major's color with the boundary's and starting at the spine with the major's."""
    if first is None or second is None or first.kind == second.kind:
        return
    major, boundary = (first, second) if first.kind == "major" else (second, first)
    boundary.line.set_visible(False)
    line = major.line
    dash = major.length / _CONFLICT_DASHES / (line.get_linewidth() if plt.rcParams["lines.scale_dashes"] else 1.0)
    line.set_linestyle((0, (dash, dash)))
    line.set_gapcolor(BOUNDARY_COLOR)


@dataclass
class AxisTickLabels:
    axis: Axis
    scale: Scale
    """The panel's resolved scale for this axis."""
    side: Side
    pinned_exponent: int | None
    offset_text: Text
    show_offset_text: bool = True
    show_labels: bool = True
    color: str | None = None
    colorbar: Colorbar | None = None
    """The colorbar whose long axis this is, if any: the ticks go in through it, since it resets its axis' locators on draw."""
    plan_source: "AxisTickLabels | None" = None
    """For an axis sharing another's, the labels whose plan it installs instead of making one."""
    plan: TickPlan | None = None
    texts: list[Text] = field(default_factory=list)
    outer_ticks: dict[SpineEnd, "OuterTick"] = field(default_factory=dict)
    """The outer tick at each end with one: a boundary label's, or an end major's; none while labels are hidden."""
    _spec: AxisSpec | None = None
    _measured: dict[tuple[str, bool], tuple[float, float]] = field(default_factory=dict)
    _probe: Text | None = None

    @classmethod
    def for_axis(cls, axis: Axis, *, scale: Scale, side: Side, pinned_exponent: int | None = None, show_offset_text: bool = True, colorbar: Colorbar | None = None) -> "AxisTickLabels":
        offset_text = Text(text="", clip_on=False)
        axis.axes.add_artist(offset_text)
        labels = cls(axis, scale, side, pinned_exponent, offset_text, show_offset_text, colorbar=colorbar)
        # matplotlib places the axis label past its own tick labels' boxes, which are empty now: past ours instead.
        # The method is private, so a matplotlib without it would silently put axis labels over our texts.
        if not callable(getattr(Axis, "_get_tick_boxes_siblings", None)):
            raise RuntimeError(f"matplotlib {matplotlib.__version__} has no Axis._get_tick_boxes_siblings, which AxisTickLabels overrides to place axis labels past its tick labels")
        axis._get_tick_boxes_siblings = labels._tick_label_boxes
        return labels

    def _tick_label_boxes(self, renderer) -> tuple[list, list]:
        """Our labels' boxes, as matplotlib's `Axis._get_tick_boxes_siblings` gives its own: (bottom or left side, top or right side)."""
        boxes = [text.get_window_extent(renderer) for text in self.texts if text.get_text()]
        return (boxes, []) if self.side in ("bottom", "left") else ([], boxes)

    @property
    def _horizontal(self) -> bool:
        return self.axis is self.axis.axes.xaxis

    @property
    def _rc(self) -> str:
        return "x" if self._horizontal else "y"

    def _font(self) -> FontProperties:
        return FontProperties(size=plt.rcParams[f"{self._rc}tick.labelsize"])

    def _color(self) -> str:
        if self.color is not None:
            return self.color
        color = plt.rcParams[f"{self._rc}tick.labelcolor"]
        return plt.rcParams[f"{self._rc}tick.color"] if color == "inherit" else color

    def _measure(self, renderer, *, boundary: bool) -> Callable[[str], tuple[float, float]]:
        fig = self.axis.axes.figure
        if self._probe is None:
            self._probe = Text(fontproperties=self._font())
            self._probe.set_figure(fig)  # not added to the figure, so never drawn
        points_per_pixel = 72 / fig.dpi

        def measure(text: str) -> tuple[float, float]:
            if (text, boundary) not in self._measured:
                styled, style = _boundary_style(text) if boundary else (text, "normal")
                self._probe.set_text(styled)
                self._probe.set_fontstyle(style)
                box = self._probe.get_window_extent(renderer)
                self._measured[(text, boundary)] = (box.width * points_per_pixel, box.height * points_per_pixel)
            return self._measured[(text, boundary)]

        return measure

    def replan(self, renderer) -> None:
        """Plan for the axis' current size, unless it follows a `plan_source`."""
        if self.plan_source is not None:
            return
        ax = self.axis.axes
        fig = ax.figure
        box = ax.get_window_extent(renderer)
        lower, upper = sorted(self.axis.get_view_interval())
        self._spec = AxisSpec(
            scale=self.scale,
            lower=float(lower),
            upper=float(upper),
            length=(box.width if self._horizontal else box.height) * 72 / fig.dpi,
            horizontal=self._horizontal,
            measure=self._measure(renderer, boundary=False),
            pinned_exponent=self.pinned_exponent,
            measure_boundary=self._measure(renderer, boundary=True),
        )
        self.plan = plan_ticks(self._spec)

    def install(self) -> None:
        """Install the plan; one following a `plan_source` takes that one's, so its source must be replanned first."""
        if self.plan_source is not None:
            self.plan, self._spec = self.plan_source.plan, self.plan_source._spec
        if self.plan is None or self._spec is None:
            raise RuntimeError("replan() must run before install()")
        plan, spec = self.plan, self._spec
        ax = self.axis.axes
        fig = ax.figure
        majors, minors = FixedLocator([*plan.majors, *plan.boundaries]), FixedLocator(plan.minors)
        if self.colorbar is not None:
            self.colorbar.locator, self.colorbar.minorlocator = majors, minors
            self.colorbar.formatter, self.colorbar.minorformatter = NullFormatter(), NullFormatter()
            self.colorbar.update_ticks()
        else:
            self.axis.set_major_locator(majors)
            self.axis.set_minor_locator(minors)
            self.axis.set_major_formatter(NullFormatter())
            self.axis.set_minor_formatter(NullFormatter())
        # The NullFormatter empties matplotlib's labels; hiding them too would make the ticks' position "unknown",
        # which moves the axes' title down onto an x axis it then thinks may be on top.
        self.axis.offsetText.set_visible(False)

        for artist in [*self.texts, *(tick.line for tick in self.outer_ticks.values())]:
            artist.remove()
        self.texts = []
        self.outer_ticks = {}

        pad = plt.rcParams[f"{self._rc}tick.major.pad"]
        row_height = max((spec.measure(label.text)[1] for label in plan.labels), default=0.0) + TICK_LABEL_MIN_GAP
        inverted = self.axis.get_inverted()
        ha, va = _ALIGNMENT[self.side]
        if self._horizontal:
            base = ax.get_xaxis_transform()
            edge = 0.0 if self.side == "bottom" else 1.0
        else:
            base = ax.get_yaxis_transform()
            edge = 0.0 if self.side == "left" else 1.0
        away = -1.0 if self.side in ("bottom", "left") else 1.0
        if self.show_labels:
            for label in plan.labels:
                along = (label.center - axis_position(spec, label.value)) / 72 * (-1.0 if inverted else 1.0)
                out = away * (pad + label.row * row_height) / 72
                shift = ScaledTranslation(along, out, fig.dpi_scale_trans) if self._horizontal else ScaledTranslation(out, along, fig.dpi_scale_trans)
                position = (label.value, edge) if self._horizontal else (edge, label.value)
                boundary = label.kind == "boundary"
                content, style = _boundary_style(label.text) if boundary else (label.text, "normal")
                text = Text(*position, content, ha=ha, va=va, color=BOUNDARY_COLOR if boundary else self._color(), fontproperties=self._font(), fontstyle=style, clip_on=False, transform=base + shift)
                ax.add_artist(text)
                self.texts.append(text)
            for value, kind in [*((v, "boundary") for v in plan.boundaries), *((v, "major") for v in plan.end_majors)]:
                end: SpineEnd = 1 if (axis_position(spec, value) > spec.length / 2) != inverted else 0
                self.outer_ticks[end] = self._outer_tick(base, (value, edge) if self._horizontal else (edge, value), kind, away)
        self._place_offset_text(pad, row_height)

    def _outer_tick(self, base, position: tuple[float, float], kind: Literal["boundary", "major"], away: float) -> "OuterTick":
        ax = self.axis.axes
        rc = f"{self._rc}tick.major"
        length = away * plt.rcParams[f"{rc}.size"]
        # Pinned in points from the tick's spot on the spine, so a resize can't stretch it.
        transform = Affine2D().scale(1 / 72) + ax.figure.dpi_scale_trans + ScaledTranslation(*position, base)
        data = ([0.0, 0.0], [0.0, length]) if self._horizontal else ([0.0, length], [0.0, 0.0])
        color = BOUNDARY_COLOR if kind == "boundary" else plt.rcParams[f"{self._rc}tick.color"]
        line = Line2D(*data, transform=transform, color=color, linewidth=plt.rcParams[f"{rc}.width"], solid_capstyle="butt", dash_capstyle="butt", clip_on=False, zorder=2.1)  # over the junction lines
        line.set_in_layout(False)
        ax.figure.add_artist(line)  # not the axes', whose `lines` other code reads for data
        return OuterTick(line, kind)

    def _place_offset_text(self, pad: float, row_height: float) -> None:
        ax = self.axis.axes
        fig = ax.figure
        assert self.plan is not None
        text = self.offset_text
        visible = self.show_offset_text and bool(self.plan.offset_text)
        text.set_text(self.plan.offset_text if visible else "")
        text.set_fontproperties(self._font())
        text.set_color(self._color())
        if self._horizontal:
            rows = 1 + max((label.row for label in self.plan.labels), default=0) if self.show_labels else 0
            below = self.side == "bottom"
            gap = ((pad + rows * row_height) if rows else _OFFSET_TEXT_PAD) / 72
            text.set_transform(ax.transAxes + ScaledTranslation(0, -gap if below else gap, fig.dpi_scale_trans))
            text.set_position((1.0, 0.0 if below else 1.0))
            text.set_ha("right")
            text.set_va("top" if below else "bottom")
        else:
            text.set_transform(ax.transAxes + ScaledTranslation(0, _OFFSET_TEXT_PAD / 72, fig.dpi_scale_trans))
            left = self.side == "left"
            text.set_position((0.0 if left else 1.0, 1.0))
            text.set_ha("left" if left else "right")
            text.set_va("bottom")

    def extent_from_spine(self, renderer) -> float | None:
        """How far, in points, the drawn labels reach from the axes' edge (pad and rows included), or `None` if there are none."""
        if not self.texts:
            return None
        box = self.axis.axes.get_window_extent(renderer)
        boxes = [text.get_window_extent(renderer) for text in self.texts]
        pixels = {"left": box.x0 - min(b.x0 for b in boxes), "right": max(b.x1 for b in boxes) - box.x1, "bottom": box.y0 - min(b.y0 for b in boxes), "top": max(b.y1 for b in boxes) - box.y1}[self.side]
        return max(pixels, 0.0) * 72 / self.axis.axes.figure.dpi

    def needed_length_inches(self) -> float:
        return self.plan.needed_length / 72 if self.plan else 0.0


def _boundary_style(text: str) -> tuple[str, str]:
    """(text, fontstyle) a boundary label is drawn in: italic. Math text ignores the fontstyle, so it's italicized inside."""
    return text.replace(r"$\mathdefault{", r"$\mathit{", 1), "italic"
