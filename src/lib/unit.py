"""Units: products of atoms (opaque LaTeX symbols) raised to exact powers."""

from __future__ import annotations

import re
from collections.abc import Iterable
from fractions import Fraction
from typing import NoReturn

from lib.latex import Latex


class UnitParseError(ValueError):
    pass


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
        """Parse LaTeX math, e.g. `m_\\text{e} c^2 / e`. Empty is unknown; `1` is dimensionless. See `_UnitParser`."""
        return _UnitParser(text).parse()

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
        # a float converts via its decimal string, so `0.5` is `1/2`
        exponent = Fraction(str(exponent)) if isinstance(exponent, float) else Fraction(exponent)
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


# a number in `^{…}`: an integer, decimal or fraction
_EXPONENT = re.compile(r"-?\d+(?:\.\d+)?|-?\d+/\d+")
# control symbols that only space out a product, as `to_latex` does with `\,`
_SPACES = {",", ";", ":", "!", " "}


class _UnitParser:
    """Reads a unit as LaTeX math reads a product: juxtaposed atoms, so `m_ec^2` is `m_e c^2` and `km` is `k m`.

    An atom is a letter, a command with the braced groups directly after it (`\\omega`, `\\text{km}`; a space before
    a group ends the command, since its arity is unknown), or a braced group (`{km}`, one multi-char atom). Atoms are
    kept verbatim, with their subscript (`_e`, `_{xy}`, `_\\text{e}`) but not their exponent (`^2`, `^{-1}`, `^{1/3}`,
    `^{0.5}`), either of which may come first. Whitespace and the spacing commands `\\,` `\\;` `\\:` `\\!` `\\ `
    separate factors; a standalone `1` is no factor at all; everything after one optional `/` is the denominator."""

    def __init__(self, text: str):
        self.text = text
        self.pos = 0

    def parse(self) -> Unit:
        if not self.text.strip():
            return UNKNOWN
        factors, sign = [], 1
        while self._skip_spaces():
            char = self.text[self.pos]
            if char == "/":
                if sign == -1:
                    self._fail("at most one '/' is allowed")
                self.pos += 1
                sign = -1
                if not self._skip_spaces():
                    self._fail("nothing follows '/'")
            elif char == "1" and not self.text[self.pos + 1 : self.pos + 2].isdigit():
                self.pos += 1
            else:
                atom, exponent = self._factor()
                factors.append((atom, sign * exponent))
        return Unit(factors)

    def _factor(self) -> tuple[str, Fraction]:
        atom, subscript, exponent = self._atom(), None, None
        while self._skip_spaces() and self.text[self.pos] in "_^":
            script = self.text[self.pos]
            if (subscript if script == "_" else exponent) is not None:
                self._fail(f"a second {script!r}")
            self.pos += 1
            if not self._skip_spaces():
                self._fail(f"nothing follows {script!r}")
            if script == "_":
                subscript = self._script_argument()
            else:
                exponent = self._exponent()
        return atom + ("" if subscript is None else "_" + subscript), Fraction(1) if exponent is None else exponent

    def _atom(self) -> str:
        char = self.text[self.pos]
        if char.isalpha():
            self.pos += 1
            return char
        if char == "\\":
            return self._command()
        if char == "{":
            return self._group()
        self._fail(f"expected an atom, not {char!r}")

    def _script_argument(self) -> str:
        char = self.text[self.pos]
        if char.isalnum():
            self.pos += 1
            return char
        return self._atom()

    def _exponent(self) -> Fraction:
        start = self.pos
        if self.text[self.pos].isdigit():
            self.pos += 1
            return Fraction(self.text[start])
        if self.text[self.pos] != "{":
            self._fail("expected ^d or ^{n}")
        number = self._group()[1:-1].strip()
        if not _EXPONENT.fullmatch(number):
            self._fail(f"exponent {number!r} isn't an integer, decimal or fraction", start)
        try:
            return Fraction(number)
        except ZeroDivisionError:
            self._fail("zero denominator", start)

    def _command(self) -> str:
        start = self.pos
        self.pos += 1
        while self.pos < len(self.text) and self.text[self.pos].isalpha():
            self.pos += 1
        if self.pos == start + 1:
            self._fail("expected a command name after '\\'")
        while self.pos < len(self.text) and self.text[self.pos] == "{":
            self._group()
        return self.text[start : self.pos]

    def _group(self) -> str:
        """A balanced `{…}`, braces included."""
        start, depth = self.pos, 0
        while self.pos < len(self.text):
            depth += {"{": 1, "}": -1}.get(self.text[self.pos], 0)
            self.pos += 1
            if depth == 0:
                return self.text[start : self.pos]
        self._fail("unclosed '{'", start)

    def _skip_spaces(self) -> bool:
        """Skip whitespace and spacing commands; whether anything is left."""
        while self.pos < len(self.text):
            if self.text[self.pos].isspace():
                self.pos += 1
            elif self.text[self.pos] == "\\" and self.text[self.pos + 1 : self.pos + 2] in _SPACES:
                self.pos += 2
            else:
                return True
        return False

    def _fail(self, problem: str, pos: int | None = None) -> NoReturn:
        pos = self.pos if pos is None else pos
        raise UnitParseError(f"{problem} at position {pos} in unit {self.text!r}")


def _factor_latex(atom: str, exponent: Fraction) -> str:
    return atom if exponent == 1 else f"{atom}^{{{exponent}}}"


UNKNOWN = Unit(None)
DIMENSIONLESS = Unit(())
