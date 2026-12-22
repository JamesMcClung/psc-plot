import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal, Self

import numpy as np
from matplotlib.colors import Normalize, SymLogNorm
from matplotlib.scale import ScaleBase, SymmetricalLogScale
from matplotlib.ticker import Locator, LogLocator, SymmetricalLogLocator

from lib.parsing import parse_util

type BuiltinAxisScaleKey = Literal["linear", "log"]
SCALES: list[BuiltinAxisScaleKey] = list(BuiltinAxisScaleKey.__value__.__args__)
type AxisScaleArg = BuiltinAxisScaleKey | ScaleBase

type BuiltinColorNormKey = Literal["linear", "log"]
BUILTIN_COLOR_NORM_KEYS: tuple[BuiltinColorNormKey, ...] = BuiltinColorNormKey.__value__.__args__
type ColorNormArg = BuiltinColorNormKey | Normalize

type ScaleKey = Literal["linear", "log", "symlog"]
SCALE_KEYS: tuple[ScaleKey, ...] = ScaleKey.__value__.__args__


@dataclass(frozen=True, unsafe_hash=True)
class Scale(ABC):
    scale_key: ScaleKey

    def __init_subclass__(cls):
        SCALE_TYPES.append(cls)

    def to_axis_scale(self) -> AxisScaleArg:
        return self.scale_key

    def to_color_norm(self) -> ColorNormArg:
        return self.scale_key

    def to_name_fragment_part(self) -> str:
        return str(self.scale_key)

    def minor_locator(self) -> Locator | None:
        """Where minor ticks go on an axis (or colorbar) of this scale, or `None` for matplotlib's default."""
        return None

    @classmethod
    def to_argparse_format(cls) -> str:
        return cls.scale_key

    @classmethod
    def try_from_argparse_format(cls, arg: str) -> Self | None:
        if arg == cls.scale_key:
            return cls()
        return None

    @abstractmethod
    def get_bin_edges(self, min: float, max: float, nbins: int) -> np.ndarray: ...


SCALE_TYPES: list[Scale] = []  # automatically populated with subclasses


@dataclass(frozen=True, unsafe_hash=True)
class LinearScale(Scale):
    scale_key: ScaleKey = field(init=False, default="linear")

    def get_bin_edges(self, min: float, max: float, nbins: int) -> np.ndarray:
        return np.linspace(min, max, num=nbins + 1, endpoint=True)


@dataclass(frozen=True, unsafe_hash=True)
class LogScale(Scale):
    scale_key: ScaleKey = field(init=False, default="log")

    def get_bin_edges(self, min: float, max: float, nbins: int) -> np.ndarray:
        return np.exp(np.linspace(np.log(min), np.log(max), num=nbins + 1, endpoint=True))

    def minor_locator(self) -> Locator | None:
        return LogLocator(base=10, subs="auto")


LINEAR_THRESHOLD_ARG_FORMAT = "linear_threshold"

SYMLOG_BASE = 10
SYMLOG_C1_LINSCALE = (1 - 1 / SYMLOG_BASE) / math.log(SYMLOG_BASE)
"""Makes matplotlib's symlog C¹: its linear piece then has the log piece's slope at the threshold, so `[-t, t]` always spans `2 / ln 10` decades."""


@dataclass(frozen=True, unsafe_hash=True)
class SymLogScale(Scale):
    linear_threshold: float
    scale_key: ScaleKey = field(init=False, default="symlog")

    def to_axis_scale(self) -> AxisScaleArg:
        linthresh = self.linear_threshold  # or self._choose_linear_threshold(data)
        return SymmetricalLogScale(None, base=SYMLOG_BASE, linthresh=linthresh, linscale=SYMLOG_C1_LINSCALE)

    def to_color_norm(self) -> ColorNormArg:
        linthresh = self.linear_threshold  # or self._choose_linear_threshold(data)
        return SymLogNorm(linthresh, linscale=SYMLOG_C1_LINSCALE, base=SYMLOG_BASE)

    def minor_locator(self) -> Locator | None:
        return SymmetricalLogLocator(base=10, linthresh=self.linear_threshold, subs=np.arange(2, 10))

    def to_name_fragment_part(self) -> str:
        if self.linear_threshold is None:
            return self.scale_key
        return f"{self.scale_key}{parse_util.SUBARG_DELIM}{self.linear_threshold}"

    @classmethod
    def to_argparse_format(cls) -> str:
        return f"{cls.scale_key}[{parse_util.SUBARG_DELIM}{LINEAR_THRESHOLD_ARG_FORMAT}]"

    @classmethod
    def try_from_argparse_format(cls, arg: str) -> Self | None:
        scale_key_arg, linear_threshold_arg = parse_util.parse_optional_assignment(arg, cls.to_argparse_format(), delim=parse_util.SUBARG_DELIM)

        if scale_key_arg != cls.scale_key:
            return None

        linear_threshold = parse_util.parse_optional_number(linear_threshold_arg, LINEAR_THRESHOLD_ARG_FORMAT, float)

        return cls(linear_threshold)

    def get_bin_edges(self, min: float, max: float, nbins: int) -> np.ndarray:
        raise NotImplementedError(f"Not implemented: bin edges for symlog scale")

    def __eq__(self, value):
        return isinstance(value, SymLogScale) and value.scale_key == self.scale_key and self.linear_threshold == value.linear_threshold
