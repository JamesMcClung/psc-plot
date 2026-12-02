from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Literal

from matplotlib import pyplot as plt

from lib.config import PscPlotConfig
from lib.data.data_with_attrs import DataWithAttrs
from lib.plotting.hook import DrawMessage, Hook
from lib.plotting.layout.engine import run_layout
from lib.plotting.layout.options import LayoutOptions
from lib.plotting.renderer import Renderer
from lib.plotting.setup_fig import setup_fig
from lib.profiling.profiler import PLOT_INIT, profile_stage

type SaveFormat = Literal["mp4", "gif", "png"]


class Plot(ABC):
    def __init__(self, renderers: list[Renderer[DataWithAttrs]], config: PscPlotConfig, layout_options: LayoutOptions):
        self.renderers = renderers
        self.config = config
        self.layout_options = layout_options
        self.hooks: list[Hook] = []

        self._initialized = False

    def _initialize(self):
        if self._initialized:
            return
        self._initialized = True

        with profile_stage(PLOT_INIT):
            self.fig, self.grid = setup_fig([r.plot_info for r in self.renderers], self.layout_options)
            # TODO hooks should be per-renderer; for now, just apply them to the 1st one
            self.post_init_fig(DrawMessage(plot_info=self.renderers[0].plot_info, axes=self.fig.axes[0], frame_data=self.renderers[0]._get_data_at_frame(0)))
            run_layout(self.fig, self.grid, self.layout_options)
            self.grid.update_ticks()
            self.grid.update_corner_label_colors()

    def add_hook(self, hook: Hook):
        self.hooks.append(hook)

    def show(self):
        self._initialize()
        plt.show()

    @abstractmethod
    def save_to_path(self, path: Path): ...

    @abstractmethod
    def render_offscreen(self, max_frames: int | None = None):
        """Render every frame, or the first `max_frames`, to the canvas and discard it, without showing or saving."""

    @abstractmethod
    def allowed_save_formats(self) -> list[SaveFormat]: ...

    def default_save_format(self) -> SaveFormat:
        return self.allowed_save_formats()[0]

    def post_init_fig(self, message: DrawMessage):
        for hook in self.hooks:
            hook.post_init_fig(message)

    def post_update_fig(self, message: DrawMessage):
        for hook in self.hooks:
            hook.post_update_fig(message)
