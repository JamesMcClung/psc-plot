from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.collections import LineCollection, PathCollection, QuadMesh
from matplotlib.image import AxesImage
from matplotlib.lines import Line2D
from matplotlib.transforms import Bbox

from lib.plotting.plot_info import ImageInfo, LineInfo, PlotInfo, PolarMeshInfo, ScatterInfo


@dataclass
class DataSetter[A: Artist = Artist, I: PlotInfo = PlotInfo](ABC):
    artist: A
    info: I

    def __init__(self, axes: Axes, info: I):
        self.info = info
        self.artist = self.setup_artist(axes, info)

    @staticmethod
    @abstractmethod
    def setup_artist(axes: Axes, info: I) -> A: ...

    @staticmethod
    def dispatch_init(axes: Axes, info: PlotInfo) -> DataSetter:
        if isinstance(info, LineInfo):
            return LineSetter(axes, info)
        if isinstance(info, ImageInfo):
            if _evenly_spaced(info.x_edges) and _evenly_spaced(info.y_edges):
                return ImageSetter(axes, info)
            return MeshImageSetter(axes, info)
        if isinstance(info, ScatterInfo):
            return ConnectedScatterSetter(axes, info) if info.connected else ScatterSetter(axes, info)
        if isinstance(info, PolarMeshInfo):
            return PolarMeshSetter(axes, info)
        assert False

    @abstractmethod
    def update(self): ...

    def get_colors_within(self, bbox: Bbox) -> np.ndarray | None:
        """The RGBA colors, of shape `(..., 4)`, the artist paints within `bbox` (in display coordinates), or `None`
        if unknown."""
        return None


class LineSetter(DataSetter[Line2D, LineInfo]):
    def update(self):
        self.artist.set_xdata(self.info.x_data)
        self.artist.set_ydata(self.info.y_data)
        self.artist.set_linestyle(self.info.line_style)

    @staticmethod
    def setup_artist(ax: Axes, info: LineInfo) -> Line2D:
        [line] = ax.plot(info.x_data, info.y_data, linestyle=info.line_style, scalex=False, scaley=False)
        return line


class ImageSetter(DataSetter[AxesImage, ImageInfo]):
    def update(self):
        self.artist.set_data(self.info.data)

    @staticmethod
    def setup_artist(ax: Axes, info: ImageInfo) -> AxesImage:
        return ax.imshow(
            info.data,
            origin="lower",
            extent=(*info.dim_bounds[info.x_dim], *info.dim_bounds[info.y_dim]),
            norm=info.dim_scales[info.color_dim].to_color_norm(),
            interpolation="nearest",
            aspect="auto",  # the layout engine sizes the plot area to the aspect
        )

    def get_colors_within(self, bbox: Bbox) -> np.ndarray | None:
        data = self.artist.get_array()
        if data is None:
            return None

        ny, nx = data.shape
        x0, x1, y0, y1 = self.artist.get_extent()
        (bx0, by0), (bx1, by1) = self.artist.axes.transData.inverted().transform(bbox.get_points())

        # The pixels (of the data, not the screen) the bbox overlaps, clipped to the image. origin="lower", so
        # rows count up from y0.
        i0, i1 = sorted(np.clip(np.floor((np.array([bx0, bx1]) - x0) / (x1 - x0) * nx), 0, nx - 1).astype(int))
        j0, j1 = sorted(np.clip(np.floor((np.array([by0, by1]) - y0) / (y1 - y0) * ny), 0, ny - 1).astype(int))

        return self.artist.to_rgba(data[j0 : j1 + 1, i0 : i1 + 1])


class MeshImageSetter(DataSetter[QuadMesh, ImageInfo]):
    """An image whose cells aren't evenly spaced in data space, e.g. bins made with a log or symlog scale, which
    `imshow` can't place."""

    def update(self):
        self.artist.set_array(self.info.data)

    @staticmethod
    def setup_artist(ax: Axes, info: ImageInfo) -> QuadMesh:
        return ax.pcolormesh(
            info.x_edges,
            info.y_edges,
            info.data,
            shading="flat",
            norm=info.dim_scales[info.color_dim].to_color_norm(),
        )

    def get_colors_within(self, bbox: Bbox) -> np.ndarray | None:
        data = self.artist.get_array()
        if data is None:
            return None

        x_edges, y_edges = self.info.x_edges, self.info.y_edges
        data = np.reshape(data, (len(y_edges) - 1, len(x_edges) - 1))
        (bx0, by0), (bx1, by1) = self.artist.axes.transData.inverted().transform(bbox.get_points())

        i0, i1 = sorted(_cells_containing(x_edges, [bx0, bx1]))
        j0, j1 = sorted(_cells_containing(y_edges, [by0, by1]))

        return self.artist.to_rgba(data[j0 : j1 + 1, i0 : i1 + 1])


def _evenly_spaced(edges: np.ndarray) -> bool:
    spacings = np.diff(edges)
    return bool(np.allclose(spacings, spacings[0]))


def _cells_containing(edges: np.ndarray, values: list[float]) -> np.ndarray:
    """The index of the cell each value lies in, clipped to the cells there are."""
    return np.clip(np.searchsorted(edges, values, side="right") - 1, 0, len(edges) - 2)


class ScatterSetter(DataSetter[PathCollection, ScatterInfo]):
    def update(self):
        self.artist.set_array(self.info.color_data)
        self.artist.set_offsets(self.info.xy_data)

    @staticmethod
    def setup_artist(ax: Axes, info: ScatterInfo) -> PathCollection:
        if info.color_dim:
            return ax.scatter(
                info.xy_data[:, 0],
                info.xy_data[:, 1],
                c=info.color_data,
                norm=info.dim_scales[info.color_dim].to_color_norm(),
                s=1,
            )
        else:
            return ax.scatter(
                info.xy_data[:, 0],
                info.xy_data[:, 1],
                color=ax._get_lines.get_next_color(),
                s=0.5,
            )


class ConnectedScatterSetter(DataSetter[LineCollection, ScatterInfo]):
    """A line through the points in order. It's made of one segment per pair of points, since a `Line2D` can't vary in color."""

    def update(self):
        self.artist.set_segments(self._get_segments(self.info))
        self.artist.set_array(self._get_segment_colors(self.info))

    @staticmethod
    def _get_segments(info: ScatterInfo) -> np.ndarray:
        return np.stack([info.xy_data[:-1], info.xy_data[1:]], axis=1)

    @staticmethod
    def _get_segment_colors(info: ScatterInfo) -> np.ndarray | None:
        if info.color_data is None:
            return None
        colors = np.asarray(info.color_data)
        return (colors[:-1] + colors[1:]) / 2

    @classmethod
    def setup_artist(cls, ax: Axes, info: ScatterInfo) -> LineCollection:
        segments = cls._get_segments(info)
        if info.color_dim:
            artist = LineCollection(segments, array=cls._get_segment_colors(info), norm=info.dim_scales[info.color_dim].to_color_norm())
        else:
            artist = LineCollection(segments, colors=ax._get_lines.get_next_color())
        ax.add_collection(artist, autolim=False)
        return artist


class PolarMeshSetter(DataSetter[QuadMesh, PolarMeshInfo]):
    def update(self):
        self.artist.set_array(self.info.data)

    @staticmethod
    def setup_artist(ax: Axes, info: PolarMeshInfo) -> QuadMesh:
        return ax.pcolormesh(
            *np.meshgrid(info.theta_vertices, info.r_vertices),
            info.data,
            shading="flat",
            norm=info.dim_scales[info.color_dim].to_color_norm(),
        )
