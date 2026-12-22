from __future__ import annotations

from abc import ABC, abstractmethod

import dask.dataframe as dd
import pandas as pd
import xarray as xr

from lib.data.data_with_attrs import DataWithAttrs, Field, List, Metadata
from lib.data.data_world import DataWorld
from lib.has_name_fragments import HasNameFragments
from lib.latex import Latex
from lib.unit import Unit


def _fail_apply_field(adaptor_type: type[Adaptor]):
    message = f"{adaptor_type.__module__}.{adaptor_type.__name__} does not accept list data. Try converting to a field with --bin."
    raise RuntimeError(message)


def _fail_apply_list(adaptor_type: type[Adaptor]):
    message = f"{adaptor_type.__module__}.{adaptor_type.__name__} does not accept field data. Try converting to a list with --scatter."
    raise RuntimeError(message)


class WorldAdaptor(ABC, HasNameFragments):
    @abstractmethod
    def apply_world(self, world: DataWorld) -> DataWorld: ...


class Adaptor(WorldAdaptor):
    def apply_world(self, world: DataWorld) -> DataWorld:
        return world.with_active(data=self.apply(world.active_data))

    def apply(self, data: DataWithAttrs) -> DataWithAttrs:
        if isinstance(data, List):
            return self.apply_list(data)
        elif isinstance(data, Field):
            return self.apply_field(data)
        else:
            message = f"unrecognized data type: {data.__class__!r}"
            raise Exception(message)

    def apply_list(self, data: List) -> DataWithAttrs:
        _fail_apply_field(self.__class__)

    def apply_field(self, data: Field) -> DataWithAttrs:
        _fail_apply_list(self.__class__)


class MetadataAdaptor(Adaptor):
    """Wraps `apply` to perform standard metadata mutations. An empty display stays empty: there's nothing to modify."""

    def get_modified_display_latex(self, metadata: Metadata) -> Latex:
        return metadata.active_var_info.display

    def get_modified_unit(self, metadata: Metadata) -> Unit:
        return metadata.active_var_info.unit

    def apply(self, data: DataWithAttrs) -> DataWithAttrs:
        data = super().apply(data)

        if info := data.active_info:
            display_latex = self.get_modified_display_latex(data.metadata) if info.display else info.display
            unit = self.get_modified_unit(data.metadata)
            data = data.with_active(info=info.assign(display=display_latex, unit=unit))

        return data


class BareAdaptor(MetadataAdaptor):
    """An adaptor that works with the raw data, no metadata required."""

    def apply_field(self, data: Field) -> DataWithAttrs:
        return data.with_active(data=self.apply_field_bare(data.require_active_subdata()))

    def apply_list(self, data: List) -> DataWithAttrs:
        return data.with_active(data=self.apply_list_bare(data.require_active_subdata()))

    def apply_field_bare(self, da: xr.DataArray) -> xr.DataArray:
        _fail_apply_field(self.__class__)

    def apply_list_bare(self, series: pd.Series | dd.Series) -> pd.Series | dd.Series:
        _fail_apply_list(self.__class__)
