import numpy as np

from lib.data.data_with_attrs import Field
from lib.data.plot_target import SpatialDimsXY
from lib.plotting.plot_info import ImageInfo
from lib.plotting.renderer import Renderer
from lib.scale import Scale


def cell_edges(coords: np.ndarray, scale: Scale) -> np.ndarray:
    """The edges of the cells whose left edges are `coords`. They're evenly spaced either in data space (a grid) or
    along `scale`'s axis (bins made with that scale, e.g. by `--bin`); the last edge extends that spacing."""
    coords = np.asarray(coords, dtype=float)
    spacings = np.diff(coords)
    if np.allclose(spacings, spacings[0]):
        return np.append(coords, coords[-1] + spacings[0])
    transform = scale.resolve((coords[0], coords[-1])).transform()
    positions = transform.transform(coords)
    return np.append(coords, transform.inverted().transform([2 * positions[-1] - positions[-2]]))


class Field2dRenderer(Renderer[Field, SpatialDimsXY, ImageInfo]):
    def _init_plot_info(self) -> ImageInfo:
        [x_dim, y_dim] = self.plot_target.spatial_dims.unpack()
        color_dim = self.plot_target.color_dim

        frame_data = self._get_data_at_frame(0)

        data = frame_data.require_active_subdata().transpose(y_dim, x_dim)
        x_edges = cell_edges(data[x_dim], frame_data.metadata.var_infos[x_dim].scale)
        y_edges = cell_edges(data[y_dim], frame_data.metadata.var_infos[y_dim].scale)

        plot_info = ImageInfo(
            data=data,
            x_edges=x_edges,
            y_edges=y_edges,
            x_dim=x_dim,
            y_dim=y_dim,
            color_dim=color_dim,
            time_dim=self.plot_target.time_dim,
            subject_dim=color_dim,
            dim_scales={
                x_dim: frame_data.metadata.var_infos[x_dim].scale,
                y_dim: frame_data.metadata.var_infos[y_dim].scale,
                color_dim: frame_data.metadata.var_infos[color_dim].scale,
            },
            dim_bounds={
                x_dim: (x_edges[0], x_edges[-1]),
                y_dim: (y_edges[0], y_edges[-1]),
                color_dim: self.plot_target.data.bounds(color_dim),
            },
            dim_displays={
                x_dim: frame_data.metadata.var_infos[x_dim].display,
                y_dim: frame_data.metadata.var_infos[y_dim].display,
                color_dim: frame_data.metadata.var_infos[color_dim].display,
            },
            dim_units={
                x_dim: frame_data.metadata.var_infos[x_dim].unit,
                y_dim: frame_data.metadata.var_infos[y_dim].unit,
                color_dim: frame_data.metadata.var_infos[color_dim].unit,
            },
            axes_index=self.plot_target.axes_loc,
        )

        for dim, coord in frame_data.coordss().items():
            if coord.shape == ():
                plot_info.scalar_coord_values[dim] = coord
                plot_info.dim_displays[dim] = frame_data.metadata.var_infos[dim].display
                plot_info.dim_units[dim] = frame_data.metadata.var_infos[dim].unit

        return plot_info

    def update_plot_info(self, frame: int):
        frame_data = self._get_data_at_frame(frame)

        [x_dim, y_dim] = self.plot_target.spatial_dims.unpack()
        data = frame_data.require_active_subdata().transpose(y_dim, x_dim)

        self.plot_info.data = data
        self.plot_info.scalar_coord_values = self.get_scalar_coord_values(frame)
