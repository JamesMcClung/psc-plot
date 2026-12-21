"""Units: products of atoms (opaque LaTeX symbols) raised to exact powers."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from fractions import Fraction

from lib.latex import Latex


def multiply_unit(unit: Latex, factor: Latex, power: int) -> Latex:
    """`unit` times `factor^power`, combining with a trailing power of `factor`, so that opposite powers cancel."""
    if not factor or power == 0:
        return unit
    base = _raisable(factor.latex)
    trailing = re.search(rf"(?:^|\\,)(?:{re.escape(factor.latex)}|{re.escape(base)}\^\{{(-?\d+)\}})$", unit.latex)
    prefix = unit.latex
    if trailing:
        prefix = unit.latex[: trailing.start()]
        power += int(trailing[1]) if trailing[1] else 1
    if power == 0:
        return Latex(_unwrapped(prefix))
    term = factor.latex if power == 1 else f"{base}^{{{power}}}"
    if not prefix:
        return Latex(term)
    # `a/b\,c` reads as a/(bc)
    if _has_top_level_slash(prefix):
        prefix = f"({prefix})"
    return Latex(f"{prefix}\\,{term}")


def multiply_units(unit: Latex, factors: Iterable[tuple[Latex, int]]) -> Latex:
    """`unit` times each `factor^power`, with a factor's powers summed first."""
    powers = Counter()
    for factor, power in factors:
        powers[factor] += power
    for factor, power in powers.items():
        unit = multiply_unit(unit, factor, power)
    return unit


def _depths(latex: str) -> list[int]:
    """The bracket depth before each character of `latex`, counting both () and {}."""
    depths, depth = [], 0
    for char in latex:
        depths.append(depth)
        depth += (char in "({") - (char in ")}")
    return depths


def _has_top_level_slash(latex: str) -> bool:
    return any(char == "/" and depth == 0 for char, depth in zip(latex, _depths(latex)))


def _unwrapped(latex: str) -> str:
    """`latex` without its parentheses, if it is one parenthesized group."""
    if latex.startswith("(") and latex.endswith(")") and all(depth > 0 for depth in _depths(latex)[1:]):
        return latex[1:-1]
    return latex


# one symbol, e.g. `c`, `d_\text{e}`, `\omega_\text{pe}`, `\text{rad}`
_COMMAND = r"\\[A-Za-z]+(?:\{[^{}]*\})?"
_ATOM = rf"(?:{_COMMAND}|[A-Za-z])(?:_(?:\{{(?:[^{{}}]|\{{[^{{}}]*\}})*\}}|{_COMMAND}|[A-Za-z0-9]))?"
_POWERED = re.compile(r"(?P<base>.+?)\^(?:\{(?P<braced>-?[\d.]+)\}|(?P<digit>\d))")


def power_unit(unit: Latex, exponent: float) -> Latex:
    """`unit^exponent`: each factor of a product is raised, multiplying any power it already has."""
    if exponent == 1 or not unit:
        return unit
    if exponent == 0:
        return Latex("")
    factors = [unit.latex] if _has_top_level_slash(unit.latex) else _top_level_split(unit.latex, "\\,")
    return Latex("\\,".join(_power_factor(factor, exponent) for factor in factors))


def _power_factor(factor: str, exponent: float) -> str:
    if powered := _POWERED.fullmatch(factor):
        base = powered["base"]
        if _is_atom(base) or _is_group(base):
            exponent *= float(powered["braced"] or powered["digit"])
            factor = base
    if exponent == 1:
        return _unwrapped(factor)
    return f"{_raisable(factor)}^{{{exponent:g}}}"


def _raisable(latex: str) -> str:
    """`latex`, parenthesized unless it's one symbol or group, so that a power applies to all of it."""
    return latex if _is_atom(latex) or _is_group(latex) else f"({latex})"


def _is_atom(latex: str) -> bool:
    return re.fullmatch(_ATOM, latex) is not None


def _is_group(latex: str) -> bool:
    return _unwrapped(latex) != latex


def _top_level_split(latex: str, separator: str) -> list[str]:
    parts, start, depths = [], 0, _depths(latex)
    for match in re.finditer(re.escape(separator), latex):
        if depths[match.start()] == 0:
            parts.append(latex[start : match.start()])
            start = match.end()
    parts.append(latex[start:])
    return parts


class UnitParseError(ValueError):
    pass


def to_exponent(x: int | float | Fraction | str) -> Fraction:
    """`x` as an exact exponent; a float converts via its decimal string, so `0.5` is `1/2`."""
    if isinstance(x, float):
        return Fraction(str(x))
    return Fraction(x)


def exponent_latex(exponent: Fraction) -> str:
    return str(exponent)


# an atom, then optionally `^d` or `^{n}`, with `n` an integer, decimal or fraction
_TOKEN = re.compile(r"(?P<atom>[^^]+)(?:\^(?:(?P<digit>\d)|\{(?P<braced>-?\d+(?:\.\d+)?|-?\d+/\d+)\}))?")


class Unit:
    """A product of atoms with exponents, or unknown. Atoms keep the order they first appeared in, for rendering;
    equality ignores it."""

    __slots__ = ("_factors",)

    def __init__(self, factors: Iterable[tuple[str, Fraction]] | None):
        if factors is None:
            self._factors = None
            return
        powers: dict[str, Fraction] = {}
        for atom, exponent in factors:
            powers[atom] = powers.get(atom, Fraction(0)) + exponent
        self._factors = tuple((atom, exponent) for atom, exponent in powers.items() if exponent != 0)

    @classmethod
    def parse(cls, text: str) -> Unit:
        """Parse space-separated LaTeX atoms, e.g. `m_\\text{e} c^2 / e`. Empty is unknown; `1` is dimensionless."""
        tokens = text.split()
        if not tokens:
            return UNKNOWN
        if tokens.count("/") > 1:
            raise UnitParseError(f"at most one '/' is allowed in unit {text!r}")
        factors, sign = [], 1
        for token in tokens:
            if token == "/":
                sign = -1
                continue
            if token == "1":
                continue
            match = _TOKEN.fullmatch(token)
            if not match:
                raise UnitParseError(f"can't parse {token!r} in unit {text!r}; expected an atom with an optional ^d or ^{{n}}")
            exponent = Fraction(match["digit"] or match["braced"] or 1)
            factors.append((match["atom"], sign * exponent))
        if sign == -1 and tokens[-1] == "/":
            raise UnitParseError(f"nothing follows '/' in unit {text!r}")
        return cls(factors)

    @property
    def is_known(self) -> bool:
        return self._factors is not None

    @property
    def is_dimensionless(self) -> bool:
        return self._factors == ()

    def __mul__(self, other: Unit) -> Unit:
        if self._factors is None or other._factors is None:
            return UNKNOWN
        return Unit((*self._factors, *other._factors))

    def __truediv__(self, other: Unit) -> Unit:
        if other._factors is None:
            return UNKNOWN
        return self * Unit((atom, -exponent) for atom, exponent in other._factors)

    def __pow__(self, exponent: int | float | Fraction) -> Unit:
        if self._factors is None:
            return UNKNOWN
        exponent = to_exponent(exponent)
        return Unit((atom, power * exponent) for atom, power in self._factors)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Unit):
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    def _key(self) -> frozenset | None:
        return None if self._factors is None else frozenset(self._factors)

    def to_latex(self) -> Latex:
        if not self._factors:
            return Latex("")
        numerator = [_factor_latex(atom, exponent) for atom, exponent in self._factors if exponent > 0]
        if not numerator:
            # `1/\omega` beside a coord value reads as part of the number
            return Latex("\\,".join(_factor_latex(atom, exponent) for atom, exponent in self._factors))
        denominator = [_factor_latex(atom, -exponent) for atom, exponent in self._factors if exponent < 0]
        latex = "\\,".join(numerator)
        if denominator:
            latex += "/" + "\\,".join(denominator)
        return Latex(latex)

    def __str__(self) -> str:
        if self._factors is None:
            return "unknown"
        return self.to_latex().latex or "1"

    def __repr__(self) -> str:
        return f"Unit({str(self)!r})"


def _factor_latex(atom: str, exponent: Fraction) -> str:
    return atom if exponent == 1 else f"{atom}^{{{exponent_latex(exponent)}}}"


UNKNOWN = Unit(None)
DIMENSIONLESS = Unit(())
