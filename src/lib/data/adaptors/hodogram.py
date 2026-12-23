import dask.array as da
import dask.dataframe as dd
import xarray as xr

from lib.data.adaptor import WorldAdaptor
from lib.data.data_with_attrs import Field, LazyList, ListMetadata
from lib.data.ensure_derived import ensure_derived
from lib.parsing import parse_util
from lib.parsing.args_registry import arg_parser


class Hodogram(WorldAdaptor):
    """Pairs the active field with another at each point, as a list with a column for each and for every dim.

    HACK: `--scatter` for two variables. Merge the two if this outlives its first use."""

    def __init__(self, other_key: str):
        self.other_key = other_key

    def apply_world(self, world):
        data = world.require_active_data()
        if not isinstance(data, Field):
            raise ValueError("--hodogram takes field data")

        key = data.require_active_key()
        data = ensure_derived(data, self.other_key, world.config)

        # selections (e.g. --idx, --pos) only apply to the active variable, so apply them to the other:
        # single values by selecting them, ranges by the inner join
        active, other = data[key], data[self.other_key]
        other = other.sel({dim: active.coords[dim] for dim in other.dims if dim not in active.dims})
        active, other = xr.align(active, other, join="inner")
        if active.size == 0:
            raise ValueError(f"{key} and {self.other_key} have no points in common")

        has_t = "t" in active.dims
        dims = [*(["t"] if has_t else []), *(dim for dim in active.dims if dim != "t")]
        columns = {key: active, self.other_key: other} | {dim: active[dim].broadcast_like(active) for dim in dims}

        # one partition per step, so that each frame only loads its own
        n_steps = active.sizes["t"] if has_t else 1
        chunks = (active.size // n_steps,) * n_steps
        arrays = [da.asarray(column.transpose(*dims).data).ravel().rechunk((chunks,)) for column in columns.values()]
        df = dd.from_dask_array(da.stack(arrays, axis=1).rechunk({1: -1}), columns=list(columns))

        metadata = ListMetadata.create_from(
            data.metadata,
            active_key=key,
            coordss={dim: coord.values for dim, coord in active.coords.items()},
            weight_key=key,
            subject=None,
            partition_dim="t" if has_t else None,
            partition_ranges=[(i, i + 1) for i in range(n_steps)] if has_t else None,
            # with several dims, the points don't form a curve
            connected=sum(active.sizes[dim] > 1 for dim in dims if dim != "t") <= 1,
        )
        # stored beside the field rather than over it, so that one command can make several hodograms
        return world.with_active(data=LazyList(df, metadata), prepath=f"{world.active_prepath}-hodogram")

    def get_name_fragments(self) -> list[str]:
        return [f"hodogram_{self.other_key}"]


@arg_parser(
    dest="adaptors",
    flags="--hodogram",
    metavar="var_key",
    help="pair the active field with another from the same prepath, point by point, giving a list to plot one against the other, e.g. '-w hz_fc --hodogram hx_fc -v hx_fc hz_fc color=y'",
)
def parse_hodogram(arg: str) -> Hodogram:
    return Hodogram(parse_util.parse_identifier(arg, "var_key"))
