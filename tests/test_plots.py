import pytest
from conftest import make_plot

MPL_KWARGS = dict(tolerance=0.1, savefig_kwarg={"dpi": 100}, style="default")


# --- Fields ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_1d():
    """X-component of magnetic field, implicitly averaged across z."""
    return make_plot("pfd hx_fc -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_1d():
    """X-component of magnetic field at the last time step, implicitly averaged across z."""
    return make_plot("pfd hx_fc -i t=-1 -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_2d():
    """2D view of x-component of magnetic field."""
    return make_plot("pfd hx_fc -v y z".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_2d():
    """2D view of x-component of magnetic field at the last time step."""
    return make_plot("pfd hx_fc -i t=-1 -v y z".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_2d_contour():
    """`test_static_2d` with `--contour` lines over the image."""
    return make_plot("prt.i --bin px=20 pz=20 -v px pz --contour 5".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_2d_contour_log():
    """`--contour` on a log color scale, so the contour levels are logarithmically spaced."""
    return make_plot("prt.i --bin px=20 pz=20 --scale log --nan0 -v px pz --contour 5".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_2d_derived():
    """2D view of magnetic field square-amplitude. Since each component of H is centered differently, and `--derive` doesn't currently support recentering, use the builtin derived field `h2_cc`."""
    return make_plot("pfd h2_cc -v y z".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_2d_idx():
    """2D slice of x-component of magnetic field at the x=1 index."""
    return make_plot("pfd hx_fc -i x=1 -v y z".split(), data_dir="test-3d")


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_2d_pos():
    """2D slice of x-component of magnetic field nearest to y=0.06."""
    return make_plot("pfd hx_fc --pos y=0.06 -v x z".split(), data_dir="test-3d")


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_1d_downsample():
    """Downsample (i.e., coarsen) by a factor of 2."""
    return make_plot("pfd hx_fc --downsample y=2 -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_1d_bin():
    """Downsample via binning, specifying the final dimension size rather than the downsample factor."""
    return make_plot("pfd hx_fc --bin y=8 -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_1d_rolling():
    """Smooth data via a rolling average."""
    return make_plot("pfd hx_fc --roll y=3 -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_2d_spectogram():
    """Spectrogram of wavenumber vs. time."""
    return make_plot("pfd ey_ec -f y=rad --mag --pow 2 --pos k_y=0: --nan0 --scale log -v t k_y".split())


# --- Multiplots ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_multiline_different_vars():
    """Two line plots of different variables."""
    return make_plot("pfd hx_fc -v y -w hz_fc -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_multiline_different_idxs():
    """Two line plots of the same variable at different slices."""
    return make_plot("pfd --derive hx_fc_copy=hx_fc -i z=0 --display B_x -v y -w hx_fc -i z=1 -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_image_and_line():
    """An image overplotted with a line from a different file."""
    return make_plot("prt.i --bin y py=100 --nan0 --scale log -cv y py -w pfd::ey_ec -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_image_and_cuts():
    """Chronotopogram of a field with some select cuts shown as lines."""
    return make_plot("pfd ey_ec --scale symlog#.001 -v t y --copy ey_ec -i y=0 -v t --copy ey_ec -i y=-1 -v t".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_suptitle():
    """Particle densities for electrons and ions in the same figure."""
    return make_plot("prt.i -i t=1: --bin y z -v y z --with prt.e -i t=1: --bin y z -v y z loc=1,2".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_stacked_images_with_scaled_cbar():
    """Vertically stacking (and sharing x-axes) components of magnetic field, sharing one colorbar. The --mul is to force a multiplicative factor, which is common in practice but not represented in the test data."""
    return make_plot("-w pfd::hx_fc -i t=3 --mul 1e-5 -cv y z loc=1,1 -w pfd::hy_fc -i t=3 --mul 1e-5 -cv y z loc=1,2 -w pfd::hz_fc -i t=3 --mul 1e-5 -cv y z loc=1,3".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_stacked_images_with_log_scale():
    """Vertically stacking ion and electron phase density plots. The --mul is to make sure no multiplicative factor is pulled out into the label, which would be silly for a log scale."""
    return make_plot("prt.i -b y py --mul 1e5 --scale log --nan0 -v y py -w prt.e -b y py --scale log --nan0 -v y py loc=1,2".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_stacked_images_with_overplotted_scatter():
    """Contrived example of scatter on top of a stacked image."""
    return make_plot("pfd ey_ec -i t=-1 -v y z -w ez_ec -i t=-1 -v y z loc=1,2 -w prt.i -i t=-1 -cv y z loc=1,1".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_stacked_plots_with_incompatible_x():
    """Contrived example where two plots share an x-axis, but not a third below."""
    return make_plot("pfd ex_ec --copy -i t=0 -v y --copy ex_ec -i t=-1 -v y loc=1,2 -w ex_ec -v t loc=1,3".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_stacked_lines_with_subjects_on_y_axes():
    """Each panel overlays one variable at two slices: its y axis shows the subject, so the legend shows just the slices."""
    return make_plot("pfd_moments Txx_i --copy -i y=0 -v t loc=1,1 -w Txx_i -i y=-1 -v t loc=1,1 -w Tyy_i --copy -i y=0 -v t loc=1,2 -w Tyy_i -i y=-1 -v t loc=1,2".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_lines_of_different_subjects_on_one_y_axis():
    """Two variables sharing a y axis: the axis shows just the unit, so the legend keeps the subjects."""
    return make_plot("pfd_moments Txx_i -i y=0 -v t -w Tyy_i -i y=0 -v t".split())


# --- Cross-dataset plots ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_crossdata_derive():
    """Power of electric field acting on ions."""
    return make_plot("pfd --derive ipower=ey_ec*pfd_moments::jy_i".split())


# --- Cross-subdir plots ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_crossdir_with():
    """2D vs. 3D B_x(y). The "y"s aren't the same length, and that's ok."""
    return make_plot("test-2d/pfd hx_fc --display \\text{2d} -v y --with test-3d/pfd::hx_fc --display \\text{3d} -v y".split(), data_dir=".")


# --- Turbulence power spectrum ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_spectrum_1d():
    """1D power spectrum of the x-component of the magnetic field. Note `--pos` and `-i` to remove negative and 0-mode, respectively. The `--mul 2` recovers the (symmetric) power of negative modes."""
    return make_plot("pfd hx_fc -f y=rad z=rad --mag --pow 2 --pos k_y=0: -i k_y=1: --mul 2 --scale log k_y=log -v k_y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_spectrum_3d():
    """Total power spectrum of the magnetic field, with a power-law fit. The builtin `hhat2_xyz` is the sum of the squares of the Fourier-transformed copmonents of the magnetic field. The combination of `--scatter` and `--transform-spherical` avoids interpolating onto a grid when doing the coordinate transformation. Note `--pos` removes the 0-mode. The first `-v` plots the data; the rest fits a power law on `k_s` in [25, 45] by linear regression in log-log space (`--log`, then a linear `--fit` against `log(k_s)`, then `--exp` back) and plots the curve on the same axes, labeled with the fitted coefficients. The `-c` (in `-cv`) works around a bug."""
    return make_plot("pfd hhat2_xyz --scatter --transform-spherical k_y k_z k_x --pos k_s=1e-8: --scale hhat2_xyz=log -cv k_s hhat2_xyz --pos k_s=25:45 --log --fit c gamma t fit=c-gamma*log(k_s) --exp -v k_s".split(), data_dir="test-3d")


# --- Particles ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_scatter_electron_positions():
    """A real-space scatter plot of electron positions, with cell edges shown via `--grid`. Grid line positions aren't coordinate-informed, so the spacing is manually specified."""
    return make_plot("prt --species e -v y z --grid y=0.0625 z=0.0625".split(), data_dir="test-3d")


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_scatter_ion_phase():
    """A phase-space scatter plot of ions. Color is used to show pz, but requires `--compute` (the `-c` in `-cv`) due to a bug."""
    return make_plot("prt --species i -cv y py color=pz".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_2d_binned_phase():
    """A clearer way to see phase space distributions for many particles. Since y is a dimension with coordinates, those coordinates are automatically used as bin edges. The combination of `--nan0` and `--scale log` makes faint phase-space structures very easy to see."""
    return make_plot("prt --species i --bin y py=16 --nan0 --scale log -v y py".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_scatter():
    """Static scatter plot of electron positions at the last time step."""
    return make_plot("prt --species e -i t=-1 -v y z time= --grid y=0.0625 z=0.0625".split(), data_dir="test-3d")


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_scatter_with_variable():
    """Scatter plot with explicit variable: py on y-axis, y on x-axis."""
    return make_plot("prt py --species i -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_animated_scatter_mul():
    """Scatter plot with --mul applied to the active variable."""
    return make_plot("prt py --species i --mul 2 -v y".split())


# --- Particles (ADIOS2 .bp) ---
# Each test points at the same baseline PNG as its H5 counterpart. Test data
# was generated from the same PSC runs for both formats, so the plots should
# match pixel-for-pixel within the existing tolerance.


@pytest.mark.mpl_image_compare(filename="test_animated_scatter_ion_phase.png", **MPL_KWARGS)
def test_animated_scatter_ion_phase_bp():
    """BP twin of test_animated_scatter_ion_phase."""
    return make_plot("prt.i -cv y py color=pz".split())


@pytest.mark.mpl_image_compare(filename="test_animated_2d_binned_phase.png", **MPL_KWARGS)
def test_animated_2d_binned_phase_bp():
    """BP twin of test_animated_2d_binned_phase."""
    return make_plot("prt.i --bin y py=16 --nan0 --scale log -v y py".split())


@pytest.mark.mpl_image_compare(filename="test_static_scatter.png", **MPL_KWARGS)
def test_static_scatter_bp():
    """BP twin of test_static_scatter."""
    return make_plot("prt.e -i t=-1 -v y z time= --grid y=0.0625 z=0.0625".split(), data_dir="test-3d")


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_hamscan():
    """Archetypal scan for hammerhead distributions ("hams")."""
    return make_plot("prt.e -i t=-1 --derive pzx=(pz^2+px^2)^.5 --bin y py=20 pzx=20 t= -cv py pzx time=y".split(), data_dir="test-2d")


# --- Particle moments ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_1d_rho_i():
    """A typical plot of initial ion charge density, implicitly averaged across z."""
    return make_plot("pfd_moments rho_i -v y time=".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_1d_rho_derive():
    """Use --derive to get the total charge density, like so. Note that some initial field must be set (rho_i), but the result of --derive is what ends up being plotted."""
    return make_plot("pfd_moments rho_i --derive rho=rho_i+rho_e -v y time=".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_1d_rho():
    """Total charge density is also (currently) a predefined deriveable variable."""
    return make_plot("pfd_moments rho -v y time=".split())


# --- Gauss error ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_gauss_spatial():
    """Maximum absolute error in Gauss' law. Note `mag` (magnitude, or absolute value) before `--reduce`. As usual, `--nan0` and `--scale log` play well together."""
    return make_plot("gauss error --mag --reduce x,z=max --nan0 --scale log -v y".split(), data_dir="test-3d")


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_gauss_temporal():
    """Maximum absolte error in Gauss' law as a function of time. Note `time=` in `-v` to disable the default behavior of `time=t`."""
    return make_plot("gauss error --mag --reduce x,y,z=max --nan0 --scale log -v t time=".split(), data_dir="test-3d")


# --- Misc ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_vline():
    """`--vline` supports a labeled and unlabeled version."""
    return make_plot("prt -v y z --vline 0.15=label 0.03".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_scale_symlog():
    """Symlog scale with specific linear threshold."""
    return make_plot("pfd hx_fc --scale symlog#.01 -v y z".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_symlog_binned_image():
    """Bins made on a symlog axis, drawn on their edges (evenly spaced along the axis)."""
    return make_plot("prt.i -i t=-1 --scale px=symlog --bin y=8 px=10 -v y px".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_polar_grid():
    """Polar plot."""
    return make_plot("pfd hx_fc --transform-polar y z -v r_p theta".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_static_polar():
    """Static polar plot at the last time step."""
    return make_plot("pfd hx_fc -i t=-1 --transform-polar y z -v r_p theta time=".split())


# --- Display/unit overrides ---


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_display_override():
    """`--display NAME=VALUE` overrides the LaTeX rendering of the named variable."""
    return make_plot("pfd hx_fc --display hx_fc=\\text{test} -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_display_override_dim():
    """`--display DIM=VALUE` overrides the LaTeX rendering of a dimension's axis label."""
    return make_plot("pfd hx_fc --display y=\\chi -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_unit_override():
    """`--unit NAME=VALUE` appends a unit bracket to the axis label."""
    return make_plot("pfd hx_fc --unit hx_fc=\\text{test} -v y".split())


@pytest.mark.mpl_image_compare(**MPL_KWARGS)
def test_unit_override_dim():
    """`--unit DIM=VALUE` overrides the unit shown in a dimension's axis label."""
    return make_plot("pfd hx_fc --unit y=\\text{test} -v y".split())
