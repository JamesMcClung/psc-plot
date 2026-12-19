import pytest
from conftest import CONFIG_2D

from lib.data.loader import load
from lib.parsing.parse import parse_steps


def _hy_unit_after(steps: list[str]) -> str:
    data = load(CONFIG_2D, "pfd").with_active(key="hy_fc")
    for adaptor in parse_steps(steps):
        data = adaptor.apply(data)
    return data.metadata.active_var_info.unit.latex


def test_pow_raises_unit():
    assert _hy_unit_after(["--pow 2"]) == "(m_\\text{e}\\omega_\\text{pe}/e)^{2}"


@pytest.mark.parametrize("op", ["--mul 2", "--div 2", "--add 2", "--sub 2"])
def test_other_ops_keep_unit(op):
    assert _hy_unit_after([op]) == "m_\\text{e}\\omega_\\text{pe}/e"
