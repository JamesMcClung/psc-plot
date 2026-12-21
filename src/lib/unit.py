"""Units: products of atoms (opaque LaTeX symbols) raised to exact powers."""

from __future__ import annotations

import re
from collections.abc import Iterable
from fractions import Fraction

from lib.latex import Latex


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
            if not _braces_balanced(match["atom"]):
                # e.g. `\text{km s}`, split at its space: reordering the halves would break the LaTeX
                raise UnitParseError(f"unbalanced braces in {token!r} in unit {text!r}; atoms can't contain spaces")
            try:
                exponent = Fraction(match["digit"] or match["braced"] or 1)
            except ZeroDivisionError:
                raise UnitParseError(f"zero denominator in {token!r} in unit {text!r}")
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


def _braces_balanced(latex: str) -> bool:
    depth = 0
    for char in latex:
        depth += (char == "{") - (char == "}")
        if depth < 0:
            return False
    return depth == 0


def _factor_latex(atom: str, exponent: Fraction) -> str:
    return atom if exponent == 1 else f"{atom}^{{{exponent_latex(exponent)}}}"


UNKNOWN = Unit(None)
DIMENSIONLESS = Unit(())
