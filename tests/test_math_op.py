import pytest
from conftest import CONFIG_2D

from lib.data.loader import load
from lib.parsing.parse import parse_steps
from lib.unit import Unit


def _hy_unit_after(steps: list[str]) -> Unit:
    data = load(CONFIG_2D, "pfd").with_active(key="hy_fc")
    for adaptor in parse_steps(steps):
        data = adaptor.apply(data)
    return data.metadata.active_var_info.unit


HY_UNIT = _hy_unit_after([])


def test_pow_raises_unit():
    assert _hy_unit_after(["--pow 2"]) == HY_UNIT**2


@pytest.mark.parametrize("op", ["--mul 2", "--div 2", "--add 2", "--sub 2"])
def test_other_ops_keep_unit(op):
    assert _hy_unit_after([op]) == HY_UNIT
