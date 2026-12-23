"""Tick label text for the tick planner: log/symlog and linear majors, and boundary ticks.

Majors' texts come with their mantissas (the bare number part), which is what the precision rules count."""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import matplotlib as mpl
import numpy as np
from matplotlib.ticker import ScalarFormatter

from lib.latex import float_to_latex_str

_MINUS = "\N{MINUS SIGN}"
_MAX_PLAIN_EXPONENT = 2
_SIG_DIGITS = 12
"""Values are rounded to this many significant digits first, to absorb float noise like 0.30000000000000004."""


@dataclass(frozen=True)
class LinearLabels:
    texts: list[str]
    """Their own mantissas: any offset and multiplier go in `offset_text`."""
    offset: float
    exponent: int
    offset_text: str


def _minus(text: str) -> str:
    return text.replace("-", _MINUS) if mpl.rcParams["axes.unicode_minus"] else text


_POWER_LABEL = re.compile(r"(?:(?P<mantissa>[\d.]+)\\times)?10\^\{(?P<exponent>[-\d]+)\}")


def label_place(text: str) -> int | None:
    """The power of ten of the label's last significant digit, as written (an integer's trailing zeros aren't significant, a decimal's are). For ×10ᵉ labels it's in value space: e plus the mantissa's place. None for a bare "0", which has no place of its own."""
    power = _POWER_LABEL.search(text)
    if power is not None:
        mantissa = power["mantissa"] or "1"
        return int(power["exponent"]) + (-len(mantissa.partition(".")[2]) if "." in mantissa else 0)
    digits = text.replace(_MINUS, "").replace("-", "")
    if digits == "0":
        return None
    if "." in digits:
        return -len(digits.partition(".")[2])
    return len(digits) - len(digits.rstrip("0"))


def significant_figures(text: str) -> int | None:
    """How many significant figures the label has, as written (an integer's trailing zeros aren't significant, a decimal's are). For ×10ᵉ labels, the mantissa's ("10ᵉ" has one). None for a bare "0"."""
    power = _POWER_LABEL.search(text)
    digits = (power["mantissa"] or "1") if power is not None else text.replace(_MINUS, "").replace("-", "")
    if digits.strip("0.") == "":
        return None
    if "." in digits:
        return len(digits.replace(".", "").lstrip("0"))
    return len(digits.strip("0"))


def decimals(mantissa: str) -> int:
    return len(mantissa.partition(".")[2])


def _split_scientific(value: float, precision: int) -> tuple[str, int]:
    """(unsigned mantissa digits with `precision` decimals, exponent) of |value|."""
    mantissa, _, exponent = f"{abs(value):.{precision}e}".partition("e")
    return mantissa, int(exponent)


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
    formatter = ScalarFormatter(useOffset=pinned_exponent is None, useMathText=False)  # plain texts, whatever the rcParams, since they're parsed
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
    return LinearLabels(texts, offset, exponent, formatter.get_offset())


def factored_text(offset: float, exponent: int) -> str:
    """What the tick labels have factored out of them, e.g. `×10⁻⁵ +1200`: values are label × 10**exponent + offset."""
    multiplier = f"$\\times 10^{{{exponent}}}$" if exponent else ""
    # In full, since the labels are counted from it; 12 significant digits drop only float noise like 123456.20000000001.
    shift = f"${'+' if offset > 0 else ''}{float_to_latex_str(offset, '.12g')}$" if offset else ""
    return " ".join(part for part in [multiplier, shift] if part)


def boundary_text(value: float, place: int, *, log_form: Literal["plain", "power"] | None, offset: float = 0.0, exponent: int = 0) -> str:
    """A boundary tick's label, rounded to 10**(place − 1) with trailing zeros kept. `place` is in the label's own space: factored for linear (`log_form=None`: the value is factored as (value − offset) / 10**exponent), the value's for symlog's linear region. Log sides use `log_boundary_text`.

    A nonzero value that rounds to zero keeps its sign, + included, so its label can't pass for a major at 0."""
    step = place - 1
    if log_form == "power":
        rounded = float(f"{round(value, -step):.{_SIG_DIGITS - 1}e}")
        if rounded == 0:
            return _minus(_zero_sign(value) + "0")
        mantissa, exp = _split_scientific(rounded, max(0, math.floor(math.log10(abs(rounded)) + 1e-9) - step))
        return _power_text("-" if rounded < 0 else "", mantissa, exp)
    shown = value if log_form == "plain" else (value - offset) / 10.0**exponent
    rounded = float(f"{round(shown, -step):.{_SIG_DIGITS - 1}e}")
    body = f"{abs(rounded):.{max(0, -step)}f}"
    sign = _zero_sign(shown) if rounded == 0 else ("-" if rounded < 0 else "")
    return _minus(sign + body)


def _zero_sign(value: float) -> str:
    """The sign written on a label that rounded `value` to zero."""
    return "-" if value < 0 else "+" if value > 0 else ""


def log_boundary_text(value: float, significant: int, *, log_form: Literal["plain", "power"]) -> str:
    """A boundary tick's label on a log side, with `significant` figures counted in the value's own decade, trailing zeros kept."""
    mantissa, exp = _split_scientific(value, significant - 1)
    sign = "-" if value < 0 else ""
    if log_form == "power":
        return _power_text(sign, mantissa, exp)
    return _minus(sign + f"{float(f'{mantissa}e{exp}'):.{max(0, significant - 1 - exp)}f}")
