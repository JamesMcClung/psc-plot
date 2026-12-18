import pytest

from lib.latex import Latex
from lib.unit import power_unit

B = "m_\\text{e}\\omega_\\text{pe}/e"
D = "d_\\text{e}"


@pytest.mark.parametrize(
    "unit, exponent, expected",
    [
        ("c", 2, "c^{2}"),
        (D, 2, f"{D}^{{2}}"),
        ("\\text{rad}", 2, "\\text{rad}^{2}"),
        ("c", 0.5, "c^{0.5}"),
        ("m_\\text{e}c", 2, "(m_\\text{e}c)^{2}"),
        (B, 2, f"({B})^{{2}}"),
    ],
)
def test_raises_unit(unit, exponent, expected):
    assert power_unit(Latex(unit), exponent).latex == expected


def test_exponent_one_keeps_unit():
    assert power_unit(Latex(B), 1).latex == B


def test_exponent_zero_leaves_no_unit():
    assert power_unit(Latex(B), 0).latex == ""


def test_unitless_stays_unitless():
    assert power_unit(Latex(""), 2).latex == ""


@pytest.mark.parametrize(
    "unit, exponent, expected",
    [
        ("c^{2}", 3, "c^{6}"),
        ("\\omega_\\text{pe}^{-1}", 2, "\\omega_\\text{pe}^{-2}"),
        ("c^{2}", 0.5, "c"),
        (f"({B})^2", 0.5, B),
        (f"({B})^{{2}}", 0.5, B),
    ],
)
def test_multiplies_existing_power(unit, exponent, expected):
    assert power_unit(Latex(unit), exponent).latex == expected


def test_raises_each_factor_of_a_product():
    assert power_unit(Latex(f"({B})\\,{D}^{{2}}"), 2).latex == f"({B})^{{2}}\\,{D}^{{4}}"


def test_spaced_unit_with_top_level_slash_is_raised_whole():
    # E's unit: the \, is just spacing; the slash divides the whole product
    e = "m_\\text{e}c\\,\\omega_\\text{pe}/e"
    assert power_unit(Latex(e), 2).latex == f"({e})^{{2}}"
