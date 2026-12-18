"""Algebra on units written as LaTeX."""

import re

from lib.latex import Latex


def multiply_unit(unit: Latex, factor: Latex, power: int) -> Latex:
    """`unit` times `factor^power`, combining with a trailing power of `factor`, so that opposite powers cancel."""
    if not factor or power == 0:
        return unit
    base = f"({factor})" if re.search(r"[\^/(\s]|\\,", factor.latex) else factor.latex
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
    """`latex` without the parentheses `multiply_unit` put around it, if it is one parenthesized group."""
    if latex.startswith("(") and latex.endswith(")") and all(depth > 0 for depth in _depths(latex)[1:]):
        return latex[1:-1]
    return latex
