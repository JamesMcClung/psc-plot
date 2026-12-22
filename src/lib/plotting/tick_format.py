"""Tick label text for the tick planner: log/symlog and linear majors, and boundary ticks.

Texts come with their mantissas (the bare number part), which is what the precision rules count."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import matplotlib as mpl
import numpy as np
from matplotlib.ticker import ScalarFormatter

_MINUS = "\N{MINUS SIGN}"
_MAX_PLAIN_EXPONENT = 2
_SIG_DIGITS = 12
"""Values are rounded to this many significant digits first, to absorb float noise like 0.30000000000000004."""


@dataclass(frozen=True)
class LinearLabels:
    texts: list[str]
    mantissas: list[str]
    offset: float
    exponent: int
    offset_text: str


def _minus(text: str) -> str:
    return text.replace("-", _MINUS) if mpl.rcParams["axes.unicode_minus"] else text


def significant_digits(mantissa: str) -> int:
    """An integer's trailing zeros aren't significant; a decimal's are. "0" counts 1."""
    digits = mantissa.replace(_MINUS, "").replace("-", "")
    if "." in digits:
        digits = digits.replace(".", "").lstrip("0")
    else:
        digits = digits.strip("0")
    return max(1, len(digits))


def decimals(mantissa: str) -> int:
    return len(mantissa.partition(".")[2])


def _split_scientific(value: float, precision: int) -> tuple[str, int]:
    """(unsigned mantissa digits with `precision` decimals, exponent) of |value|."""
    mantissa, _, exponent = f"{abs(value):.{precision}e}".partition("e")
    return mantissa, int(exponent)


def _plain(value: float, digits: int) -> str:
    """|value| to `digits` significant digits, trailing zeros kept."""
    return np.format_float_positional(abs(value), precision=digits, unique=False, fractional=False, trim="k").rstrip(".")


def _power_text(sign: str, mantissa: str, exponent: int) -> str:
    body = f"10^{{{exponent}}}" if mantissa == "1" else rf"{mantissa}\times10^{{{exponent}}}"
    return rf"$\mathdefault{{{_minus(sign)}{body}}}$"


def log_labels(values: Sequence[float]) -> tuple[list[str], list[str]]:
    """(texts, mantissas) for one axis's majors. All are plain numbers if every non-zero one has |exponent| <= 2, else all ×10ᵏ."""
    parts = [(("-" if v < 0 else ""), *_split_scientific(v, _SIG_DIGITS - 1)) if v != 0 else None for v in values]
    stripped = [None if p is None else (p[0], p[1].rstrip("0").rstrip("."), p[2]) for p in parts]
    plain = all(p is None or abs(p[2]) <= _MAX_PLAIN_EXPONENT for p in stripped)
    texts: list[str] = []
    mantissas: list[str] = []
    for v, p in zip(values, stripped):
        if p is None:
            texts.append("0")
            mantissas.append("0")
        elif plain:
            text = _minus(p[0] + np.format_float_positional(float(f"{abs(v):.{_SIG_DIGITS - 1}e}"), trim="-"))
            texts.append(text)
            mantissas.append(text)
        else:
            texts.append(_power_text(*p))
            mantissas.append(p[1])
    return texts, mantissas


def linear_labels(values: Sequence[float], lower: float, upper: float, pinned_exponent: int | None) -> LinearLabels:
    """The labels a `ScalarFormatter` gives `values` on a view of [lower, upper], counted after factoring out any offset or multiplier."""
    formatter = ScalarFormatter(useOffset=pinned_exponent is None)
    if pinned_exponent is not None:
        formatter.set_powerlimits((pinned_exponent, pinned_exponent))
    formatter.create_dummy_axis()
    formatter.axis.set_view_interval(lower, upper)
    formatter.set_locs(list(values))
    texts = [formatter(v) for v in values]
    offset = float(formatter.offset)
    exponent = 0
    for v, text in zip(values, texts):
        try:
            label = float(text.replace(_MINUS, "-"))
        except ValueError:
            continue
        if label != 0 and v != offset:
            exponent = round(math.log10(abs((v - offset) / label)))
            break
    return LinearLabels(texts, list(texts), offset, exponent, formatter.get_offset())


def boundary_text(value: float, digits: int, *, log_form: Literal["plain", "power"] | None, offset: float = 0.0, exponent: int = 0) -> tuple[str, str]:
    """(text, mantissa) of a boundary tick's label, to `digits` significant digits. `log_form=None` is linear: the value is factored as (value − offset) / 10**exponent."""
    if log_form == "power":
        if value == 0:
            return "0", "0"
        mantissa, exp = _split_scientific(value, digits - 1)
        return _power_text("-" if value < 0 else "", mantissa, exp), mantissa
    shown = value if log_form == "plain" else (value - offset) / 10.0**exponent
    shown = float(f"{shown:.{_SIG_DIGITS - 1}e}")
    text = "0" if shown == 0 else _minus(("-" if shown < 0 else "") + _plain(shown, digits))
    return text, text
