from matplotlib.axes import Axes
from matplotlib.backend_bases import RendererBase
from matplotlib.figure import Figure

from lib.plotting import plt_util
from lib.plotting.corner_labels import CornerLabel
from lib.plotting.junction import Junction, JunctionSide
from lib.plotting.labeler import SubjectLabeler, UnitLabeler
from lib.plotting.layout.auto_size import auto_plot_sizes, is_aspect_locked
from lib.plotting.layout.colorbars import ColorbarAssignment, GridModel, assign_colorbars
from lib.plotting.layout.geometry import sizes_close
from lib.plotting.layout.options import LayoutOptions
from lib.plotting.panel import Panel, color_key
from lib.plotting.plot_info import PlotInfo
from lib.plotting.style import scaled_font_size

type AxesIdx = tuple[int, int]


class Grid:
    def __init__(self, fig: Figure, infos: list[PlotInfo], dpi: float):
        self.fig = fig
        self.infos: dict[AxesIdx, list[PlotInfo]] = {}
        self.panels: dict[AxesIdx, Panel] = {}
        self.suptitle = self.fig.suptitle("", fontsize=scaled_font_size("figure.titlesize"))
        self.suptitle_labeler = SubjectLabeler(self.suptitle.set_text)

        for info in infos:
            self.infos.setdefault(info.axes_index, []).append(info)

        self.auto_sizes = auto_plot_sizes(self.infos, dpi)
        """Each panel's auto plot-area size, in inches: what sharing is decided from, and the layout starts from."""
        self.aspect_locked = {loc: is_aspect_locked(infos) for loc, infos in self.infos.items()}

        self.ncols = max(idx[0] for idx in self.infos)
        self.nrows = max(idx[1] for idx in self.infos)

        self.flush_row_boundaries: set[int] = set()
        """Rows `r` whose panels sit flush against those of row `r + 1`, sharing their x axes."""
        self.flush_col_boundaries: set[int] = set()
        """Columns `c` whose panels sit flush against those of column `c + 1`, sharing their y axes."""
        self.junctions: list[Junction] = []
        """One per junction side where flush panels both have tick labels."""
        self.corner_label_groups: list[list[tuple[Panel, CornerLabel]]] = []
        """The corner labels of the images each colorbar keys, which go in the same corner."""

    def setup_ax(self, loc: AxesIdx) -> Axes:
        infos = self.infos[loc]
        projection = infos[0].projection
        for info in infos[1:]:
            if info.projection != projection:
                raise ValueError("incompatible plots (TODO: better error message)")
        return self.fig.add_axes((0.0, 0.0, 1.0, 1.0), projection=projection)  # the layout engine places it

    def set_panel(self, loc: AxesIdx, panel: Panel):
        if len(self.panels) == 1:
            first_panel = list(self.panels.values())[0]  # next() isn't typed for some reason
            self._wire_suptitle(first_panel)

        if len(self.panels) >= 1:
            self._wire_suptitle(panel)

        self.panels[loc] = panel

    def _sizes_match(self, a: AxesIdx, b: AxesIdx, side: int, options: LayoutOptions) -> bool:
        """Whether `a` and `b` have the same auto `side` (0: width, 1: height), and keep it: a fixed `--figsize` side
        scales an aspect-locked plot area in both directions and any other in one, so with a fixed side they must
        both be locked or both not."""
        if not sizes_close(self.auto_sizes[a][side], self.auto_sizes[b][side], options.dpi):
            return False
        fixed = options.figsize.width is not None or options.figsize.height is not None
        return not fixed or self.aspect_locked[a] == self.aspect_locked[b]

    def share_x_axes_vertically(self, options: LayoutOptions):
        """Stack panels down each column where they can share an x axis. Plot edges line up across the whole
        grid, so a row boundary is flush only if every column with panels on both sides of it can share there."""
        for row in range(1, self.nrows):
            pairs = [((col, row), (col, row + 1)) for col in range(1, self.ncols + 1) if (col, row) in self.panels and (col, row + 1) in self.panels]
            if pairs and all(self.panels[above].can_share_x_axis(self.panels[below]) and self._sizes_match(above, below, 0, options) for above, below in pairs):
                for above, below in pairs:
                    self.panels[above].share_x_axis(self.panels[below])
                self.flush_row_boundaries.add(row)

    def _col_pairs(self, col: int) -> list[tuple[AxesIdx, AxesIdx]]:
        return [((col, row), (col + 1, row)) for row in range(1, self.nrows + 1) if (col, row) in self.panels and (col + 1, row) in self.panels]

    def _shareable_col_boundaries(self, options: LayoutOptions) -> set[int]:
        """Columns whose panels could sit flush against the next column's, sharing y axes, colorbars aside. Plot
        edges line up across the whole grid, so every row with panels on both sides must be able to share, and
        plot heights must already match, and stay matched under a fixed `--figsize` side."""
        shareable = set()
        for col in range(1, self.ncols):
            pairs = self._col_pairs(col)
            # A panel with several color quantities needs a vertical bar for each, so it sits apart from its neighbors.
            if pairs and all(not self.panels[left].has_mixed_colors() and not self.panels[right].has_mixed_colors() and self.panels[left].can_share_y_axis(self.panels[right]) and self._sizes_match(left, right, 1, options) for left, right in pairs):
                shareable.add(col)
        return shareable

    def _x_stacks(self) -> list[list[AxesIdx]]:
        """Each column's runs of panels that share an x axis all the way down, top to bottom."""
        stacks = []
        for loc in sorted(self.panels, key=lambda loc: (loc[0], loc[1])):
            above = self.panels.get((loc[0], loc[1] - 1))
            if above is not None and above.shared_x_below is self.panels[loc]:
                stacks[-1].append(loc)
            else:
                stacks.append([loc])
        return stacks

    def arrange_colorbars(self, options: LayoutOptions):
        """Decide which colorbars the images get, and which column boundaries sit flush sharing y axes (they
        constrain each other: see `layout.colorbars`); then share those y axes and make those colorbars. Call
        after `share_x_axes_vertically`."""
        model = GridModel({loc: panel.color_key() for loc, panel in self.panels.items()}, self._x_stacks(), self._shareable_col_boundaries(options))
        plan = assign_colorbars(model)

        for col in sorted(plan.flush_col_boundaries):
            for left, right in self._col_pairs(col):
                self.panels[left].share_y_axis(self.panels[right])
            self.flush_col_boundaries.add(col)

        for assignment in plan.colorbars:
            keyed = [(self.panels[loc], artist, info) for loc in assignment.keyed for artist, info in self.panels[loc].color_artists]
            # Images keyed together share a color quantity, unless a lone panel mixes several: then one bar each.
            for key in dict.fromkeys(color_key(info) for _, _, info in keyed):
                self._add_colorbar(assignment, [(panel, artist, info) for panel, artist, info in keyed if color_key(info) == key])

    def _add_colorbar(self, assignment: ColorbarAssignment, keyed: list):
        _, first_artist, first_info = keyed[0]
        cbar = self.fig.colorbar(first_artist, cax=self.fig.add_axes((0.0, 0.0, 1.0, 1.0)), orientation=assignment.orientation)  # the layout engine places it
        plt_util.update_shared_cbar([artist for _, artist, _ in keyed], [info.dim_bounds[info.color_dim] for _, _, info in keyed])

        owner = self.panels[assignment.anchors[0]]
        texts = owner.add_colorbar(cbar, assignment, first_info)
        one_line = assignment.orientation == "horizontal"
        infos = [info for _, _, info in keyed]
        if all(info.subject_dim == info.color_dim for info in infos):
            unit_labeler = UnitLabeler(texts.top.set_text, "color", infos, require_display_match=False, line_break_before_unit=not one_line)
            self.corner_label_groups.append([(panel, panel.wire_colorbar_labeler(info, unit_labeler, fallback_parent=self.suptitle_labeler)) for panel, _, info in keyed])
        else:  # e.g. particles colored by a quantity: no subject to name
            owner.cbar_labelers.append(UnitLabeler(texts.top.set_text, "color", infos, line_break_before_unit=not one_line))

    def add_junctions(self):
        """A `Junction` at each junction side. Call once the panels have their tick labels."""
        for panel in self.panels.values():
            if below := panel.shared_x_below:
                for i, (above_ax, below_ax) in enumerate(zip(panel.axes, below.axes)):  # main axes, and twins if both have one
                    corner, direction = ((0.0, 0.0), (-1.0, 0.0)) if i == 0 else ((1.0, 0.0), (1.0, 0.0))
                    self.junctions.append(Junction.add(above_ax, corner, direction, (JunctionSide(panel.tick_labels[above_ax.yaxis], 0), JunctionSide(below.tick_labels[below_ax.yaxis], 1))))
            if right := panel.shared_y_right:
                ax = panel.axes[0]
                self.junctions.append(Junction.add(ax, (1.0, 0.0), (0.0, -1.0), (JunctionSide(panel.tick_labels[ax.xaxis], 1), JunctionSide(right.tick_labels[right.axes[0].xaxis], 0))))

    def update_ticks(self):
        for panel in self.panels.values():
            panel.update_ticks()

    def adjust_to_draw(self):
        """Steps that measure where things were drawn. The layout engine runs them after each of its passes."""
        renderer = self.fig.canvas.get_renderer()
        for panel in self.panels.values():
            panel.replan_ticks(renderer)
        for panel in self.panels.values():  # after every replan, since shared axes install their sources' plans
            panel.install_ticks()
        for junction in self.junctions:
            junction.merge_outer_ticks()
        self.fig.draw_without_rendering()
        renderer = self.fig.canvas.get_renderer()
        for junction in self.junctions:
            junction.update_line(renderer)
        for panel in self.panels.values():
            panel.update_cbar_bottom_texts()

    def _wire_suptitle(self, panel: Panel):
        for subject_labeler in panel.get_subject_labelers(toplevel_only=True):
            self.suptitle_labeler.add_child(subject_labeler)

    def update_labels(self):
        for panel in self.panels.values():
            panel.update_labels()

        if self.suptitle_labeler:
            self.suptitle_labeler.update()

    def update_label_texts(self):
        """`update_labels`, but leaving the legends be: cheap enough to run for every frame up front."""
        for panel in self.panels.values():
            panel.update_label_texts()

        if self.suptitle_labeler:
            self.suptitle_labeler.update()

    def update_data(self):
        for panel in self.panels.values():
            panel.update_data()

    def update_bounds(self):
        for panel in self.panels.values():
            panel.update_bounds()

    def update(self):
        self.update_data()
        self.update_bounds()
        self.update_ticks()
        self.update_labels()
        self.update_corner_label_colors()

    def update_corner_label_colors(self):
        """Color each corner label against what's beneath it. After the labels, since the text decides what that is."""
        for panel in self.panels.values():
            panel.update_corner_label_colors()
