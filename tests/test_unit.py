from fractions import Fraction

import pytest

from lib.unit import DIMENSIONLESS, UNKNOWN, Unit, UnitParseError

D = "d_\\text{e}"
W = "\\omega_\\text{pe}"
E = f"m_\\text{{e}} c {W} / e"


def test_parse_and_render_round_trip_spaced_latex():
    assert Unit.parse(E).to_latex().latex == f"m_\\text{{e}}\\,c\\,{W}/e"


def test_exponent_forms():
    assert Unit.parse("c^2") == Unit.parse("c c") == Unit.parse("c^{2}")
    assert Unit.parse(f"{W}^{{-1}}").to_latex().latex == f"{W}^{{-1}}"
    assert Unit.parse("n_0^{1/3}").to_latex().latex == "n_0^{1/3}"
    assert Unit.parse("x^{-2/3} y^{-1}").to_latex().latex == "x^{-2/3}\\,y^{-1}"
    assert Unit.parse("B^{0.5}") == Unit.parse("B^{1/2}")


def test_one_is_dimensionless_and_empty_is_unknown():
    assert Unit.parse("1") == DIMENSIONLESS and Unit.parse("1").is_known and Unit.parse("1").is_dimensionless
    assert Unit.parse("") == UNKNOWN == Unit.parse("  ") and not UNKNOWN.is_known and not UNKNOWN.is_dimensionless
    assert Unit.parse(f"1 / {D}") == DIMENSIONLESS / Unit.parse(D)
    assert DIMENSIONLESS.to_latex().latex == UNKNOWN.to_latex().latex == ""
    assert UNKNOWN != DIMENSIONLESS


def test_juxtaposed_atoms_are_a_product():
    assert Unit.parse("m_ec^2/e") == Unit.parse("m_e c^2 / e")
    assert Unit.parse("km") == Unit.parse("k m")
    assert Unit.parse("c^{2}x") == Unit.parse("c^2 x")
    assert Unit.parse(f"{W}{D}") == Unit.parse(f"{W} {D}")


def test_braced_groups_and_command_arguments_are_one_atom():
    assert Unit.parse("{km}^2 / s").to_latex().latex == "{km}^{2}/s"
    assert Unit.parse("{km}") != Unit.parse("k m")
    assert Unit.parse("\\text{km s}^{-1}").to_latex().latex == "\\text{km s}^{-1}"
    # a space ends the command: its arity is unknown
    assert Unit.parse("\\omega {ab}") == Unit.parse("\\omega") * Unit.parse("{ab}")


def test_subscript_and_exponent_in_either_order():
    assert Unit.parse("x^2_e") == Unit.parse("x_e^2") == Unit.parse("x_e x_e")
    assert Unit.parse("n_{xy} n _ \\text{e}") == Unit.parse("n_{xy} n_\\text{e}")


def test_rendering_parses_back():
    for text in [E, f"{D}^{{-2/3}} c^{{1/2}}", "1 / x", "{km}^2"]:
        unit = Unit.parse(text)
        assert Unit.parse(unit.to_latex().latex) == unit


@pytest.mark.parametrize("text", ["a / b / c", "^2", "c^{1.5/2}", "c^{x}", "/", "c^", "x^{1/0}", "a}{b", "{ab", "x_1_2", "x^2^3", "2", "10", "1^2", "\\", "c^x"])
def test_malformed_raises(text):
    with pytest.raises(UnitParseError):
        Unit.parse(text)


def test_algebra_cancels_and_drops_zero_exponents():
    e = Unit.parse(E)
    assert e / Unit.parse("c") == Unit.parse(f"m_\\text{{e}} {W} / e")
    assert (e**2).to_latex().latex == f"m_\\text{{e}}^{{2}}\\,c^{{2}}\\,{W}^{{2}}/e^{{2}}"
    assert e**0 == DIMENSIONLESS
    assert (Unit.parse("c") ** Fraction(1, 3)) ** 3 == Unit.parse("c")
    assert Unit.parse("c") ** 0.5 == Unit.parse("c^{1/2}")


def test_unknown_absorbs():
    c = Unit.parse("c")
    assert UNKNOWN * c == UNKNOWN == c / UNKNOWN == UNKNOWN**2 == UNKNOWN**0


def test_equality_ignores_order_but_rendering_keeps_it():
    a, b = Unit.parse("m c"), Unit.parse("c m")
    assert a == b and hash(a) == hash(b)
    assert a.to_latex().latex == "m\\,c" and b.to_latex().latex == "c\\,m"


def test_product_order_is_first_appearance():
    assert (Unit.parse("a / b") * Unit.parse("c b^2")).to_latex().latex == "a\\,b\\,c"


def test_str():
    assert (str(Unit.parse("a / b")), str(DIMENSIONLESS), str(UNKNOWN)) == ("a/b", "1", "unknown")
