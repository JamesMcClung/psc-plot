from typing import Literal

from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser
from lib.plotting.hook import Hook
from lib.plotting.plot_info import PlotInfo2D

type DimName = str
type Which = Literal["major", "minor"]

WHICH_OPTIONS: tuple[Which, ...] = ("major", "minor")
GRID_ITEM_FORMAT = "dim_key[,dim_key...]=which[,which...]"
GRID_COLORS: dict[Which, str] = {"major": "darkgray", "minor": "lightgray"}


class Grid(Hook):
    """Gridlines at the tick plan's ticks: the axes' locators already hold the plan, so this only switches the lines on."""

    def __init__(self, lines: dict[DimName, set[Which]]):
        self.lines = lines

    def post_init_fig(self, message):
        assert isinstance(message.plot_info, PlotInfo2D)
        for dim_name, kinds in self.lines.items():
            axis_id = get_axis_id(message.plot_info, dim_name)
            for which in WHICH_OPTIONS:
                if which in kinds:
                    message.axes.grid(axis=axis_id, which=which, color=GRID_COLORS[which])


def get_axis_id(info: PlotInfo2D, dim_name: str) -> Literal["x", "y"]:
    id_map = {info.x_dim: "x", info.y_dim: "y"}
    if dim_name not in id_map:
        message = f"Dimension '{dim_name}' isn't being shown on an axis. Axis dimensions are: {id_map.keys()}"
        raise ValueError(message)

    return id_map[dim_name]


@arg_parser(
    dest="hooks",
    flags="--grid",
    metavar=GRID_ITEM_FORMAT,
    nargs="+",
    help="Draw gridlines on the given axes, at the plotted ticks: `which` is `major` and/or `minor`, e.g. `--grid y,z=major,minor`. Major lines include the ones at the axes' edges. Linear axes have no minor ticks unless the tick plan makes some.",
)
def parse_grid(args: list[str]) -> Grid:
    lines: dict[DimName, set[Which]] = {}
    for arg in args:
        dims_arg, which_arg = parse_util.parse_assignment(arg, GRID_ITEM_FORMAT)
        dims = parse_util.parse_comma_separated_list(dims_arg)
        kinds = parse_util.parse_comma_separated_list(which_arg)
        if not all(parse_util.is_identifier(dim) for dim in dims):
            parse_util.fail_format(arg, GRID_ITEM_FORMAT)
        for which in kinds:
            if which not in WHICH_OPTIONS:
                parse_util.fail_format(arg, GRID_ITEM_FORMAT)
        for dim in dims:
            lines.setdefault(dim, set()).update(kinds)  # type: ignore[arg-type]
    return Grid(lines)
