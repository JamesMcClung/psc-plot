"""Tests for `--reduce`'s display label (also used by `-v`'s implicit mean)."""

from __future__ import annotations

import pytest
from conftest import CONFIG_2D

from lib.data.adaptors.reduce import Reduce
from lib.data.data_with_attrs import Field
from lib.data.loader import load
from lib.parsing.parse import parse_args
from lib.run.compile import compile_plot_pipeline
from lib.unit import UNKNOWN, Unit

D_UNIT = Unit.parse("d_\\text{e}")


def _active_display(argv: str) -> str:
    world = compile_plot_pipeline(parse_args(argv.split()), CONFIG_2D).run_world()
    return world.require_active_data().metadata.active_var_info.display.latex


def test_label_uses_dim_displays():
    # theta's key is "theta", its display "\theta"
    display = _active_display("pfd hx_fc --fourier y,z=rad --transform-polar k_y k_z -v k_p")
    assert display.endswith(r"\rangle_{\theta}"), display


def test_label_skips_length_1_dims():
    # test-2d has nx = 1, so averaging over x is a no-op and shouldn't be labeled
    display = _active_display("pfd hx_fc --reduce x,z=mean -v y")
    assert display.endswith(r"\rangle_{z}"), display


def test_label_omitted_when_every_dim_has_length_1():
    display = _active_display("pfd hx_fc --reduce x=mean -v y z")
    assert r"\langle" not in display, display


def _hx() -> Field:
    return load(CONFIG_2D, "pfd").with_active(key="hx_fc")


def test_integrate_multiplies_unit_by_dim_units():
    data = _hx()
    assert Reduce(["y", "z"], "integrate").apply(data).active_info.unit == data.active_info.unit * D_UNIT**2


@pytest.mark.parametrize("func", ["mean", "max", "min"])
def test_other_reductions_keep_unit(func):
    data = _hx()
    assert Reduce(["y", "z"], func).apply(data).active_info.unit == data.active_info.unit


def test_integrate_over_dim_without_var_info_is_unknown():
    data = _hx()
    data = data.assign(var_infos={key: info for key, info in data.metadata.var_infos.items() if key != "z"})
    assert Reduce(["z"], "integrate").apply(data).active_info.unit == UNKNOWN
