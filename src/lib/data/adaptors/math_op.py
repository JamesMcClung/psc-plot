from typing import Callable

import dask.dataframe as dd
import pandas as pd
import xarray as xr

from lib.data.adaptor import BareAdaptor
from lib.data.data_with_attrs import Metadata
from lib.latex import Latex, float_to_latex_str
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser
from lib.unit import power_unit


class MathOp(BareAdaptor):
    def __init__(
        self,
        rhs: float,
        name_abbrev: str,
        symbol: str,
        func: Callable[[xr.DataArray, float], xr.DataArray],
        unit_func: Callable[[Latex, float], Latex],
    ):
        self.rhs = rhs
        self.name_abbrev = name_abbrev
        self.symbol = symbol
        self.func = func
        self.unit_func = unit_func

    def apply_field_bare(self, da: xr.DataArray) -> xr.DataArray:
        return self.func(da, self.rhs)

    def apply_list_bare(self, series: pd.Series | dd.Series) -> pd.Series | dd.Series:
        return self.func(series, self.rhs)

    def get_name_fragments(self) -> list[str]:
        return [f"{self.name_abbrev}_{self.rhs}"]

    def get_modified_display_latex(self, metadata: Metadata) -> Latex:
        return Latex(f"({metadata.active_var_info.display}){self.symbol}{{{float_to_latex_str(self.rhs)}}}")

    def get_modified_unit_latex(self, metadata: Metadata) -> Latex:
        return self.unit_func(metadata.active_var_info.unit, self.rhs)


def _same_unit(unit: Latex, rhs: float) -> Latex:
    # the other ops' operand is a bare number, so it's dimensionless
    return unit


op_params = [
    ("pow", "exponent", "raise to the given power", "^", lambda da, rhs: da**rhs, power_unit),
    ("div", "divisor", "divide by the given value", "/", lambda da, rhs: da / rhs, _same_unit),
    ("mul", "multiplier", "multiply by the given value", "*", lambda da, rhs: da * rhs, _same_unit),
    ("add", "summand", "add the given value", "+", lambda da, rhs: da + rhs, _same_unit),
    ("sub", "subtrahend", "subtract the given value", "-", lambda da, rhs: da - rhs, _same_unit),
]

for name_abbrev, metavar, help, symbol, func, unit_func in op_params:

    @arg_parser(
        dest="adaptors",
        flags=f"--{name_abbrev}",
        metavar=metavar,
        help=help,
        nargs="just one",
    )
    def parse(arg: str, *, metavar=metavar, name_abbrev=name_abbrev, symbol=symbol, func=func, unit_func=unit_func) -> MathOp:
        # without these default kwargs, the function def captures by reference,
        # so it ends up using the final set of values of the loop,
        # and thus all the parsers would just parse the last kind of math op
        rhs = parse_util.parse_number(arg, metavar, float)
        return MathOp(rhs, name_abbrev, symbol, func, unit_func)
