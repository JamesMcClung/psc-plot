from fractions import Fraction
from typing import Callable

import dask.dataframe as dd
import pandas as pd
import xarray as xr

from lib.data.adaptor import BareAdaptor
from lib.data.data_with_attrs import Metadata
from lib.latex import Latex, float_to_latex_str
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser
from lib.unit import Unit, exponent_latex


class MathOp(BareAdaptor):
    def __init__(
        self,
        rhs: float | Fraction,
        name_abbrev: str,
        symbol: str,
        func: Callable[[xr.DataArray, float], xr.DataArray],
        unit_func: Callable[[Unit, float | Fraction], Unit],
        rhs_text: str | None = None,
    ):
        self.rhs = rhs
        self.rhs_text = str(rhs) if rhs_text is None else rhs_text
        self.name_abbrev = name_abbrev
        self.symbol = symbol
        self.func = func
        self.unit_func = unit_func

    def apply_field_bare(self, da: xr.DataArray) -> xr.DataArray:
        return self.func(da, float(self.rhs))

    def apply_list_bare(self, series: pd.Series | dd.Series) -> pd.Series | dd.Series:
        return self.func(series, float(self.rhs))

    def get_name_fragments(self) -> list[str]:
        return [f"{self.name_abbrev}_{self.rhs_text}"]

    def get_modified_display_latex(self, metadata: Metadata) -> Latex:
        rhs_latex = exponent_latex(self.rhs) if isinstance(self.rhs, Fraction) else float_to_latex_str(self.rhs)
        return Latex(f"({metadata.active_var_info.display}){self.symbol}{{{rhs_latex}}}")

    def get_modified_unit(self, metadata: Metadata) -> Unit:
        return self.unit_func(metadata.active_var_info.unit, self.rhs)


def _same_unit(unit: Unit, rhs: float | Fraction) -> Unit:
    # the other ops' operand is a bare number, so it's dimensionless
    return unit


op_params = [
    ("pow", "exponent", "raise to the given power", "^", lambda da, rhs: da**rhs, lambda unit, rhs: unit**rhs),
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
        # --pow's exponent is exact, so its unit is raised exactly (e.g. --pow 1/3 then --pow 3)
        if name_abbrev == "pow":
            return MathOp(parse_util.parse_exponent(arg, metavar), name_abbrev, symbol, func, unit_func, rhs_text=arg)
        return MathOp(parse_util.parse_number(arg, metavar, float), name_abbrev, symbol, func, unit_func)
