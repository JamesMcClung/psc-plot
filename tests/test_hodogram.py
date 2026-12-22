import numpy as np
import pytest
from conftest import CONFIG_2D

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
