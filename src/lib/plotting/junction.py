"""Where flush panels meet: a separator line from the shared corner out past both sides' tick labels, and the two
sides' outer ticks there, merged when they disagree."""

from dataclasses import dataclass

from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.backend_bases import RendererBase
from matplotlib.lines import Line2D
from matplotlib.transforms import Affine2D, ScaledTranslation

from lib.plotting.tick_label_artists import BOUNDARY_COLOR, AxisTickLabels, OuterTick, SpineEnd

_CONFLICT_DASHES = 4
"""Dashes, alternating with gaps, along an outer tick shared by a boundary and an end major."""


@dataclass(frozen=True)
class JunctionSide:
    labels: AxisTickLabels
    end: SpineEnd
    """The end of `labels`' spine at the junction."""

    @property
    def outer_tick(self) -> OuterTick | None:
        return self.labels.outer_ticks.get(self.end)


@dataclass(frozen=True)
class Junction:
    line: Line2D
    direction: tuple[float, float]
    """The line's, from the corner."""
    sides: tuple[JunctionSide, JunctionSide]

    @classmethod
    def add(cls, ax: Axes, corner: tuple[float, float], direction: tuple[float, float], sides: tuple[JunctionSide, JunctionSide]) -> "Junction":
        """`corner` is the junction's, in `ax`'s axes coordinates. The line is drawn once `update_line` has run."""
        fig = ax.figure
        # Pinned in points from the corner, so a resize can't move it off the spine.
        transform = Affine2D().scale(1 / 72) + fig.dpi_scale_trans + ScaledTranslation(*corner, ax.transAxes)
        line = Line2D([0.0, 0.0], [0.0, 0.0], transform=transform, color=plt.rcParams["axes.edgecolor"], linewidth=plt.rcParams["axes.linewidth"], solid_capstyle="butt", clip_on=False, visible=False)
        fig.add_artist(line)  # not the axes', whose `lines` other code reads for data
        line.set_in_layout(False)
        return cls(line, direction, sides)

    @property
    def outer_tick_reach(self) -> float:
        """Points from the spine to the tips of the outer ticks here: where the line starts, so it can't hide their colors."""
        return max((tick.length for side in self.sides if (tick := side.outer_tick) is not None), default=0.0)

    def merge_outer_ticks(self) -> None:
        """If one side's outer tick is a boundary's and the other's an end major's, they're drawn as one dashed tick,
        alternating the major's color with the boundary's and starting at the spine with the major's."""
        first, second = (side.outer_tick for side in self.sides)
        if first is None or second is None or first.kind == second.kind:
            return
        major, boundary = (first, second) if first.kind == "major" else (second, first)
        boundary.line.set_visible(False)
        line = major.line
        dash = major.length / _CONFLICT_DASHES / (line.get_linewidth() if plt.rcParams["lines.scale_dashes"] else 1.0)
        line.set_linestyle((0, (dash, dash)))
        line.set_gapcolor(BOUNDARY_COLOR)

    def update_line(self, renderer: RendererBase) -> None:
        """Stretch the line through both sides' labels; none if either side has none. Call after the labels are placed."""
        extents = [side.labels.extent_from_spine(renderer) for side in self.sides]
        length = max(extents) if all(extent is not None for extent in extents) else 0.0
        start = self.outer_tick_reach
        dx, dy = self.direction
        self.line.set_data([dx * start, dx * length], [dy * start, dy * length])
        self.line.set_visible(length > start)
