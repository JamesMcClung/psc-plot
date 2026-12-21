import typing

import numpy as np
import xarray as xr

from lib.data.adaptor import Adaptor
from lib.data.data_with_attrs import Field
from lib.latex import Latex
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser
from lib.unit import UNKNOWN, Unit


class ReduceFunc(typing.Protocol):
    def __call__(self, da: xr.DataArray, dim_names: list[str]) -> xr.DataArray: ...


class ModifyDisplayLatex(typing.Protocol):
    def __call__(self, display_latex: str, dim_names: list[str]) -> str: ...


class ModifyUnit(typing.Protocol):
    def __call__(self, unit: Unit, dim_units: list[Unit]) -> Unit: ...


def _same_unit(unit: Unit, dim_units: list[Unit]) -> Unit:
    return unit


def _times_dim_units(unit: Unit, dim_units: list[Unit]) -> Unit:
    for dim_unit in dim_units:
        unit *= dim_unit
    return unit


REDUCE_FUNCS: dict[str, tuple[ReduceFunc, ModifyDisplayLatex, ModifyUnit]] = {
    "mean": (
        lambda da, dim_names: da.reduce(np.nanmean, dim_names),
        lambda display_latex, dim_names: f"\\langle {display_latex}\\rangle_{{{','.join(dim_names)}}}",
        _same_unit,
    ),
    "integrate": (
        lambda da, dim_names: da.integrate(dim_names),
        lambda display_latex, dim_names: f"\\int \\text{{d}}{'\\text{d}'.join(dim_names)}\\,({display_latex})",
        _times_dim_units,
    ),
    "max": (
        lambda da, dim_names: da.max(dim_names, skipna=True),
        lambda display_latex, dim_names: f"\\max_{{{','.join(dim_names)}}}({display_latex})",
        _same_unit,
    ),
    "min": (
        lambda da, dim_names: da.min(dim_names, skipna=True),
        lambda display_latex, dim_names: f"\\min_{{{','.join(dim_names)}}}({display_latex})",
        _same_unit,
    ),
}


class Reduce(Adaptor):
    def __init__(self, dim_names: str | list[str], func_name: str):
        self.dim_names = [dim_names] if isinstance(dim_names, str) else dim_names
        self.func_name = func_name

    def apply_field(self, data: Field) -> Field:
        if not self.dim_names:
            return data
        reduce_func, modify_display_latex, modify_unit = REDUCE_FUNCS[self.func_name]
        da = data.require_active_subdata()
        info = data.metadata.active_var_info

        # label with each dim's display, skipping length-1 dims (reducing them is a no-op)
        var_infos = data.metadata.var_infos
        labeled_dims = [var_infos[dim].display.latex if dim in var_infos else dim for dim in self.dim_names if da.sizes[dim] > 1]
        if labeled_dims and info.display:
            info = info.assign(display=Latex(modify_display_latex(info.display.latex, labeled_dims)))
        # every dim, length 1 or not: integrating over one still gives its unit
        info = info.assign(unit=modify_unit(info.unit, [var_infos[dim].unit if dim in var_infos else UNKNOWN for dim in self.dim_names]))

        return data.with_active(data=reduce_func(da, self.dim_names), info=info)

    def get_name_fragments(self) -> list[str]:
        if not self.dim_names:
            return []
        return [f"reduce_{','.join(self.dim_names)}={self.func_name}"]


REDUCE_FORMAT = "dim_name[,dim_name ...]=reduce_func"


@arg_parser(
    dest="adaptors",
    flags="--reduce",
    metavar=REDUCE_FORMAT,
    help="reduce the given dimension(s) via the given method",
)
def parse_reduce(arg: str) -> Reduce:
    [dim_names_arg, func_name] = parse_util.parse_assignment(arg, REDUCE_FORMAT)

    dim_names = parse_util.parse_comma_separated_list(dim_names_arg)

    for dim_name in dim_names:
        parse_util.parse_identifier(dim_name, "dim_name")

    parse_util.parse_value(func_name, "reduce_func", REDUCE_FUNCS)

    return Reduce(dim_names, func_name)
