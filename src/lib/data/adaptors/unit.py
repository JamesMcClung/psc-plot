import argparse

from lib.data.adaptor import Adaptor
from lib.data.data_with_attrs import DataWithAttrs
from lib.data.types import VarKey
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser
from lib.unit import Unit, UnitParseError


class SetUnit(Adaptor):
    def __init__(self, key: VarKey | None, unit: Unit, text: str):
        self.key = key
        self.unit = unit
        self.text = text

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


def _parse_unit_text(text: str) -> Unit:
    try:
        return Unit.parse(text)
    except UnitParseError as e:
        raise argparse.ArgumentTypeError(str(e)) from e


@arg_parser(
    dest="adaptors",
    flags="--unit",
    metavar=_UNIT_FORMAT,
    help=("Set the given quantity's unit: space-separated LaTeX atoms, each optionally raised (^2, ^{-1}, ^{1/3}), with one optional lone / before the denominator's atoms, e.g. 'm_\\text{e} c^2 / e'. 1 is dimensionless; an empty unit is unknown. The name may be the active variable (default) or a variable key."),
)
def parse_unit(arg: str) -> SetUnit:
    if "=" in arg:
        key_arg, text = parse_util.parse_assignment(arg, _UNIT_FORMAT)
        return SetUnit(parse_util.parse_identifier(key_arg, "var_key"), _parse_unit_text(text), text)
    return SetUnit(None, _parse_unit_text(arg), arg)
