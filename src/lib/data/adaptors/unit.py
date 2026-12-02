from lib.data.adaptor import Adaptor
from lib.data.data_with_attrs import DataWithAttrs
from lib.data.types import VarKey
from lib.latex import Latex
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser


class Unit(Adaptor):
    def __init__(self, key: VarKey | None, latex: Latex):
        self.key = key
        self.latex = latex

    def apply(self, data: DataWithAttrs) -> DataWithAttrs:
        metadata = data.metadata

        key = self.key or metadata.active_key
        if key is None:
            raise ValueError("--unit requires a target; specify a variable as a positional argument or use --unit TARGET=VALUE")

        if key not in metadata.var_infos:
            raise ValueError(f"--unit target {key!r} is not a known key ({sorted(metadata.var_infos)})")

        info = metadata.var_infos[key].assign(unit=self.latex)
        return data.with_info(key, info)

    def get_name_fragments(self) -> list[str]:
        maybe_key = self.key + "=" if self.key else ""
        return [f"unit_{maybe_key}{self.latex}"]


_UNIT_FORMAT = "[var_key=]unit_latex"


@arg_parser(
    dest="adaptors",
    flags="--unit",
    metavar=_UNIT_FORMAT,
    help=("Override the LaTeX used to render the given quantity's unit. The name may be the active variable (default) or a variable key."),
)
def parse_unit(arg: str) -> Unit:
    if "=" in arg:
        key_arg, latex_arg = parse_util.parse_optional_assignment(arg, _UNIT_FORMAT)
        key = parse_util.parse_identifier(key_arg, "var_key")
    else:
        key = None
        latex_arg = arg

    latex = Latex(latex_arg or "")

    return Unit(key, latex)
