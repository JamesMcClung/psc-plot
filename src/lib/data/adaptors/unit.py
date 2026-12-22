import argparse

from lib.data.adaptor import Adaptor
from lib.data.data_with_attrs import DataWithAttrs
from lib.data.types import VarKey
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser
from lib.unit import Unit, UnitParseError


class SetUnit(Adaptor):
    def __init__(self, key: VarKey | None, text: str):
        self.key = key
        self.text = text
        self.unit = Unit.parse(text)

    def apply(self, data: DataWithAttrs) -> DataWithAttrs:
        metadata = data.metadata

        key = self.key or metadata.active_key
        if key is None:
            raise ValueError("--unit requires a target; specify a variable as a positional argument or use --unit TARGET=VALUE")

        if key not in metadata.var_infos:
            raise ValueError(f"--unit target {key!r} is not a known key ({sorted(metadata.var_infos)})")

        info = metadata.var_infos[key].assign(unit=self.unit)
        return data.with_info(key, info)

    def get_name_fragments(self) -> list[str]:
        maybe_key = self.key + "=" if self.key else ""
        return [f"unit_{maybe_key}{self.text}"]


_UNIT_FORMAT = "[var_key=]unit"


@arg_parser(
    dest="adaptors",
    flags="--unit",
    metavar=_UNIT_FORMAT,
    help=(
        "Set the given quantity's unit: a product of LaTeX atoms as math mode reads it (km is k m; {km} or \\text{km} is one atom), each optionally raised (^2, ^{-1}, ^{1/3}), with one optional / before the denominator's atoms, e.g. 'm_\\text{e} c^2 / e'. 1 is dimensionless; an empty unit is unknown. The name may be the active variable (default) or a variable key."
    ),
)
def parse_unit(arg: str) -> SetUnit:
    key, text = None, arg
    if "=" in arg:
        key_arg, text = parse_util.parse_assignment(arg, _UNIT_FORMAT)
        key = parse_util.parse_identifier(key_arg, "var_key")
    try:
        return SetUnit(key, text)
    except UnitParseError as e:
        raise argparse.ArgumentTypeError(str(e)) from e
