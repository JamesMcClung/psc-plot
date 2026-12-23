import pytest

from lib.plotting.tick_format import boundary_text, decimals, label_place, linear_labels, log_boundary_text, log_labels, significant_figures

P = lambda body: rf"$\mathdefault{{{body}}}$"


@pytest.mark.parametrize(
    ("text", "place"),
    [("30", 1), ("3", 0), ("0.5", -1), ("1.0", -1), ("0.25", -2), ("−30", 1), ("0", None), ("0.0", -1), (P(r"3\times10^{4}"), 4), (P("10^{4}"), 4), (P(r"2.5\times10^{4}"), 3), (P("10^{-5}"), -5), (P(r"−3\times10^{-5}"), -5)],
)
def test_label_place(text, place):
    assert label_place(text) == place


@pytest.mark.parametrize(("mantissa", "n"), [("0.30", 2), ("47", 0), ("1.5", 1), ("−0.125", 3)])
def test_decimals(mantissa, n):
    assert decimals(mantissa) == n


def test_log_labels_plain_when_small_exponents():
    assert log_labels([0.03, 0.3, 3, 30, 300])[0] == ["0.03", "0.3", "3", "30", "300"]


def test_log_labels_power_form_for_whole_axis():
    texts, mantissas = log_labels([10, 1000, 1e5])
    assert texts == [r"$\mathdefault{10^{1}}$", r"$\mathdefault{10^{3}}$", r"$\mathdefault{10^{5}}$"] and mantissas == ["1", "1", "1"]


def test_log_labels_power_form_mantissa():
    assert log_labels([3e4, 1e5])[0][0] == r"$\mathdefault{3\times10^{4}}$"


def test_log_labels_power_form_negative_exponent():
    assert log_labels([1e-5, 3e-5])[0] == [r"$\mathdefault{10^{-5}}$", r"$\mathdefault{3\times10^{-5}}$"]


def test_log_labels_float_noise():
    assert log_labels([0.30000000000000004])[0] == ["0.3"]


def test_log_labels_negative_and_zero():  # symlog
    assert log_labels([-30, 0, 30])[0] == ["−30", "0", "30"]


def test_linear_labels_offset():
    labels = linear_labels([1200.1, 1200.2, 1200.3], 1200.0, 1200.5, None)
    assert labels.texts == ["0.1", "0.2", "0.3"] and labels.offset == 1200.0 and labels.offset_text == "+1.2e3"


def test_linear_labels_pinned_exponent():
    labels = linear_labels([0, 1e-5, 2e-5], 0, 3e-5, -5)
    assert labels.texts == ["0", "1", "2"] and labels.exponent == -5 and labels.offset == 0.0


def test_linear_labels_plain():
    labels = linear_labels([0.0, 0.5, 1.0], 0.0, 1.0, None)
    assert labels.texts == ["0.0", "0.5", "1.0"] and labels.exponent == 0 and labels.offset == 0.0


@pytest.mark.parametrize(
    ("value", "place", "kwargs", "text"),
    [
        (47.3, 1, {"log_form": "plain"}, "47"),
        (-47.3, 1, {"log_form": "plain"}, "−47"),
        (0.2513, -1, {"log_form": None}, "0.25"),
        (0.300288, -1, {"log_form": None}, "0.30"),
        (-0.0103, -1, {"log_form": None}, "−0.01"),
        (37000, 4, {"log_form": "power"}, P(r"3.7\times10^{4}")),
        (47300, 4, {"log_form": "power"}, P(r"4.7\times10^{4}")),
        (-0.0047, -2, {"log_form": "plain"}, "−0.005"),
        (1200.327, -1, {"log_form": None, "offset": 1200.0}, "0.33"),
        (2.7e-5, 0, {"log_form": None, "exponent": -5}, "2.7"),
        (123456, 4, {"log_form": None}, "123000"),
        (99600, 4, {"log_form": "power"}, P(r"1.00\times10^{5}")),
        (0.001, -1, {"log_form": None}, "+0.00"),
        (-0.001, -1, {"log_form": None}, "−0.00"),
        (0.0, -1, {"log_form": None}, "0.00"),
        (-0.4, 1, {"log_form": "plain"}, "−0"),
        (1200.003, -1, {"log_form": None, "offset": 1200.0}, "+0.00"),
        (40, 4, {"log_form": "power"}, "+0"),
        (-40, 4, {"log_form": "power"}, "−0"),
    ],
)
def test_boundary_text(value, place, kwargs, text):
    assert boundary_text(value, place, **kwargs)[0] == text


def test_boundary_mantissa():
    assert boundary_text(37000, 4, log_form="power")[1] == "3.7"


@pytest.mark.parametrize(("text", "n"), [("30", 1), ("3", 1), ("0.01", 1), ("1.0", 2), ("0.30", 2), ("−1.5", 2), ("100", 1), ("0", None), (P(r"3\times10^{4}"), 1), (P("10^{-5}"), 1), (P(r"2.5\times10^{4}"), 2)])
def test_significant_figures(text, n):
    assert significant_figures(text) == n


@pytest.mark.parametrize(
    ("value", "n", "log_form", "text"),
    [
        (47300, 2, "power", P(r"4.7\times10^{4}")),
        (3.2e-7, 2, "power", P(r"3.2\times10^{-7}")),
        (-37000, 2, "power", P(r"−3.7\times10^{4}")),
        (99600, 2, "power", P(r"1.0\times10^{5}")),
        (0.0013, 2, "plain", "0.0013"),
        (47.3, 2, "plain", "47"),
        (473, 2, "plain", "470"),
        (7, 2, "plain", "7.0"),
        (9.96, 2, "plain", "10"),
    ],
)
def test_log_boundary_text(value, n, log_form, text):
    assert log_boundary_text(value, n, log_form=log_form)[0] == text


def test_linear_labels_ignore_mathtext_rcparam():
    import matplotlib as mpl

    with mpl.rc_context({"axes.formatter.use_mathtext": True}):
        labels = linear_labels([0, 1e-5, 2e-5], 0, 3e-5, None)
        assert label_place(labels.texts[1]) == 0
    assert labels.texts == ["0", "1", "2"] and labels.exponent == -5
