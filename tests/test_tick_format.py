import pytest

from lib.plotting.tick_format import boundary_text, decimals, linear_labels, log_labels, significant_digits


@pytest.mark.parametrize(("mantissa", "n"), [("0.30", 2), ("47", 2), ("200", 1), ("10", 1), ("1.5", 2), ("0", 1), ("0.05", 1), ("−3", 1)])
def test_significant_digits(mantissa, n):
    assert significant_digits(mantissa) == n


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
    ("value", "digits", "kwargs", "text"),
    [
        (0.300288, 2, {"log_form": None}, "0.30"),
        (47.3, 2, {"log_form": "plain"}, "47"),
        (37000, 2, {"log_form": "power"}, r"$\mathdefault{3.7\times10^{4}}$"),
        (1200.27, 2, {"log_form": None, "offset": 1200.0}, "0.27"),
        (2.7e-5, 2, {"log_form": None, "exponent": -5}, "2.7"),
        (-47.3, 2, {"log_form": "plain"}, "−47"),
    ],
)
def test_boundary_text(value, digits, kwargs, text):
    assert boundary_text(value, digits, **kwargs)[0] == text


def test_boundary_mantissa():
    assert boundary_text(37000, 2, log_form="power")[1] == "3.7"
