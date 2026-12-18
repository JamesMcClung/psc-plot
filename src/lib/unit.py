"""Algebra on units written as LaTeX."""

import re
from collections import Counter
from collections.abc import Iterable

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
