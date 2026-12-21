import pytest
import xarray as xr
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


def _hy_display_after(steps: list[str]) -> str:
    data = load(CONFIG_2D, "pfd").with_active(key="hy_fc")
    for adaptor in parse_steps(steps):
        data = adaptor.apply(data)
    return data.metadata.active_var_info.display.latex


def test_pow_fraction_raises_unit_exactly():
    assert _hy_unit_after(["--pow 1/3", "--pow 3"]) == HY_UNIT


def test_pow_fraction_display():
    assert _hy_display_after(["--pow 1/3"]) == "(B_y)^{1/3}"


def test_pow_integer_display_has_no_decimal():
    assert _hy_display_after(["--pow 2"]) == "(B_y)^{2}"


def test_pow_fraction_applies_to_data():
    data = load(CONFIG_2D, "pfd").with_active(key="hy_fc")
    [adaptor] = parse_steps(["--pow 1/2"])
    xr.testing.assert_allclose(adaptor.apply(data)["hy_fc"], data["hy_fc"] ** 0.5)


def test_pow_rejects_junk():
    with pytest.raises(Exception, match="Expected exponent to be a number or fraction; got '1/x'"):
        parse_steps(["--pow 1/x"])
