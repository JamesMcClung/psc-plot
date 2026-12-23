import numpy as np
import pytest
from conftest import CONFIG_2D, make_plot
from matplotlib.collections import LineCollection

from lib.data.data_world import DataWorld
from lib.data.loader import load
from lib.data.pipeline import Pipeline
from lib.parsing.parse import parse_steps


@pytest.mark.parametrize(
    "selection, isel",
    [
        ([], {}),
        (["--idx t=-1"], {"t": -1}),
        (["--idx t=1: y=2:5"], {"t": slice(1, None), "y": slice(2, 5)}),
    ],
)
def test_pairs_fields_point_by_point(selection, isel):
    pipeline = Pipeline(tuple(parse_steps(["--with pfd::hz_fc", *selection, "--hodogram hx_fc"])))
    data = pipeline.run(DataWorld(config=CONFIG_2D)).require_active_data()
    df = data.compute().data

    pfd = load(CONFIG_2D, "pfd")
    dims = [dim for dim in ("t", "z", "y", "x") if dim in df]
    df = df.sort_values(dims)
    for key in ("hx_fc", "hz_fc"):
        expected = pfd[key].isel(isel).transpose(*dims).values.ravel()
        np.testing.assert_array_equal(df[key], expected)


@pytest.mark.parametrize("color", [[], ["color=y"]])
@pytest.mark.parametrize("selection, n_segments", [(["--idx", "z=0"], 15), ([], None)])
def test_draws_line_along_single_dim(color, selection, n_segments):
    fig = make_plot(["pfd", "hz_fc", *selection, "--hodogram", "hx_fc", "-v", "hx_fc", "hz_fc", *color])
    lines = [artist for ax in fig.axes for artist in ax.collections if isinstance(artist, LineCollection) and len(artist.get_segments()) > 1]
    assert [len(line.get_segments()) for line in lines] == ([n_segments] if n_segments else [])
