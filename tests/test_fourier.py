import argparse

import numpy as np
import pytest
import xarray as xr
from conftest import CONFIG_2D

from lib.data.adaptors.fourier import Fourier, parse_fourier
from lib.data.loader import load


def _pfd_hy():
    return load(CONFIG_2D, "pfd").with_active(key="hy_fc")


def test_parse_dims_with_angles():
    assert parse_fourier(["y=rad", "z=rev"]).dims == {"y": "rad", "z": "rev"}


def test_parse_comma_separated_dims():
    assert parse_fourier(["x,y=rad", "z=rev"]).dims == {"x": "rad", "y": "rad", "z": "rev"}


@pytest.mark.parametrize("arg", ["y", "y=deg", "y="])
def test_parse_requires_angle(arg):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_fourier([arg])


def test_rev_coords_are_rad_coords_over_2pi():
    rad = Fourier({"y": "rad"}).apply(_pfd_hy())["hy_fc"]
    rev = Fourier({"y": "rev"}).apply(_pfd_hy())["hy_fc"]
    np.testing.assert_allclose(rev.coords["k_y"], rad.coords["k_y"] / (2 * np.pi))
    np.testing.assert_allclose(rev.values, rad.values)


@pytest.mark.parametrize("angle", ["rad", "rev"])
def test_inverse_restores_dim_info(angle):
    data = _pfd_hy()
    inverse = Fourier({"k_y": angle}).apply(Fourier({"y": angle}).apply(data))
    assert inverse.metadata.var_infos["y"] == data.metadata.var_infos["y"]


def test_inverse_angle_must_match():
    k_data = Fourier({"y": "rad"}).apply(_pfd_hy())
    with pytest.raises(ValueError, match="k_y is in rad"):
        Fourier({"k_y": "rev"}).apply(k_data)


def test_name_fragment_includes_angles():
    assert Fourier({"y": "rad", "z": "rev"}).get_name_fragments() == ["fourier_y=rad,z=rev"]


@pytest.mark.parametrize("angle", ["rad", "rev"])
def test_inverse_restores_data_and_coords(angle):
    data = _pfd_hy()
    inverse = Fourier({"k_y": angle}).apply(Fourier({"y": angle}).apply(data))
    xr.testing.assert_allclose(inverse["hy_fc"].real.transpose(*data["hy_fc"].dims), data["hy_fc"])


def _hy_with_ny(ny: int):
    data = _pfd_hy()
    return data.with_active(data=data["hy_fc"].isel(y=slice(0, ny)))


@pytest.mark.parametrize("option, attr", [("nodisplay", "no_display"), ("positiveonly", "positive_only"), ("dropnyquist", "drop_nyquist")])
def test_parse_options(option, attr):
    assert getattr(parse_fourier([option, "y=rad"]), attr)


@pytest.mark.parametrize("arg", ["nyquist", "dropnyquist=1"])
def test_parse_rejects_unknown_option(arg):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_fourier([arg, "y=rad"])


def test_dropnyquist_drops_lowest_mode_of_even_length_dim():
    full = Fourier({"y": "rad"}).apply(_hy_with_ny(8))["hy_fc"]
    dropped = Fourier({"y": "rad"}, drop_nyquist=True).apply(_hy_with_ny(8))["hy_fc"]
    assert full.sizes["k_y"] == 8
    xr.testing.assert_equal(dropped, full.isel(k_y=slice(1, None)))
    np.testing.assert_allclose(dropped.coords["k_y"], -dropped.coords["k_y"][::-1])


def test_dropnyquist_keeps_every_mode_of_odd_length_dim():
    full = Fourier({"y": "rad"}).apply(_hy_with_ny(7))["hy_fc"]
    dropped = Fourier({"y": "rad"}, drop_nyquist=True).apply(_hy_with_ny(7))["hy_fc"]
    xr.testing.assert_equal(dropped, full)


@pytest.mark.parametrize("option", ["positiveonly", "dropnyquist"])
def test_forward_only_options_reject_inverse(option):
    k_data = Fourier({"y": "rad"}).apply(_pfd_hy())
    with pytest.raises(ValueError, match=option):
        parse_fourier([option, "k_y=rad"]).apply(k_data)


def test_name_fragment_lists_options_in_canonical_order():
    fourier = parse_fourier(["dropnyquist", "positiveonly", "nodisplay", "y=rad"])
    assert fourier.get_name_fragments() == ["fourier_nodisplay_positiveonly_dropnyquist_y=rad"]


def test_parse_requires_a_dim():
    with pytest.raises(argparse.ArgumentTypeError, match="at least one"):
        parse_fourier(["dropnyquist"])


@pytest.mark.parametrize("ny", [7, 8])
def test_positiveonly_keeps_strictly_positive_modes(ny):
    full = Fourier({"y": "rad"}).apply(_hy_with_ny(ny))["hy_fc"]
    positive = Fourier({"y": "rad"}, positive_only=True).apply(_hy_with_ny(ny))["hy_fc"]
    xr.testing.assert_equal(positive, full.where(full.k_y > 0, drop=True))
    assert positive.sizes["k_y"] == 3


def test_display_wraps_active_var_by_default():
    data = Fourier({"y": "rad"}).apply(_pfd_hy())
    assert data.active_info.display.latex == "\\mathcal{F}_{y}[B_y]"


def test_nodisplay_keeps_active_var_display():
    data = parse_fourier(["nodisplay", "y=rad"]).apply(_pfd_hy())
    assert data.active_info.display.latex == "B_y"
    assert data.metadata.var_infos["k_y"].display.latex == "k_y"


def test_nodisplay_allows_inverse():
    k_data = Fourier({"y": "rad"}).apply(_pfd_hy())
    assert Fourier({"k_y": "rad"}, no_display=True).apply(k_data).active_info.display.latex == "\\mathcal{F}_{y}[B_y]"


B_UNIT = "m_\\text{e}\\omega_\\text{pe}/e"


def _unit(data) -> str:
    return data.metadata.active_var_info.unit.latex


def test_forward_multiplies_unit_by_dim_unit():
    # xrft's true_amplitude approximates the continuous transform, integral of B dy
    assert _unit(Fourier({"y": "rad"}).apply(_pfd_hy())) == f"({B_UNIT})\\,d_\\text{{e}}"


def test_forward_over_dims_with_one_unit_raises_it_to_their_count():
    assert _unit(Fourier({"y": "rad", "z": "rad"}).apply(_pfd_hy())) == f"({B_UNIT})\\,d_\\text{{e}}^{{2}}"


def test_successive_forwards_combine_powers():
    assert _unit(Fourier({"z": "rad"}).apply(Fourier({"y": "rad"}).apply(_pfd_hy()))) == f"({B_UNIT})\\,d_\\text{{e}}^{{2}}"


def test_inverse_restores_unit():
    data = Fourier({"y": "rad", "z": "rad"}).apply(_pfd_hy())
    assert _unit(Fourier({"k_y": "rad", "k_z": "rad"}).apply(data)) == B_UNIT


def test_partial_inverse_lowers_power():
    data = Fourier({"y": "rad", "z": "rad"}).apply(_pfd_hy())
    assert _unit(Fourier({"k_z": "rad"}).apply(data)) == f"({B_UNIT})\\,d_\\text{{e}}"


def test_inverse_without_forward_divides():
    data = Fourier({"y": "rad"}).apply(_pfd_hy())
    data = data.with_active(info=data.metadata.active_var_info.assign(unit=B_UNIT))
    assert _unit(Fourier({"k_y": "rad"}).apply(data)) == f"({B_UNIT})\\,d_\\text{{e}}^{{-1}}"


def test_unitless_variable_gets_dim_unit():
    data = _pfd_hy()
    data = data.with_active(info=data.metadata.active_var_info.assign(unit=""))
    assert _unit(Fourier({"y": "rad"}).apply(data)) == "d_\\text{e}"


def test_compound_dim_unit_is_parenthesized_when_raised():
    data = _pfd_hy()
    infos = {**data.metadata.var_infos}
    for key in "yz":
        infos[key] = infos[key].assign(unit="\\omega_\\text{pe}^{-1}")
    data = data.assign(var_infos=infos)
    assert _unit(Fourier({"y": "rad", "z": "rad"}).apply(data)) == f"({B_UNIT})\\,(\\omega_\\text{{pe}}^{{-1}})^{{2}}"


def test_unit_without_slash_is_not_parenthesized():
    data = _pfd_hy()
    data = data.with_active(info=data.metadata.active_var_info.assign(unit="c"))
    assert _unit(Fourier({"y": "rad"}).apply(data)) == "c\\,d_\\text{e}"
