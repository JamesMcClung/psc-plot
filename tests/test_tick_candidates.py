import math

import numpy as np

from lib.plotting.tick_candidates import candidates
from lib.scale import LinearScale, LogScale, SymLogScale


def test_linear_steps_are_1_2_5():
    steps = {round(c.majors[1] - c.majors[0], 12) for c in candidates(LinearScale(), 0, 1, None)}
    assert steps <= {0.1, 0.2, 0.5, 1.0, 0.01, 0.02, 0.05} and 0.25 not in steps


def test_every_candidate_has_two_majors_in_view():
    for scale, lo, hi in [(LinearScale(), 0, 1), (LogScale(), 1, 1e4), (LogScale(), 15, 80), (SymLogScale(0.1), -78.8, -78.5), (SymLogScale(1e-3), -5e-3, 2e-3)]:
        assert all(len(c.majors) >= 2 and all(lo <= m <= hi for m in c.majors) for c in candidates(scale, lo, hi, None))


def test_log_menu_has_rungs_2_3_4():
    sets = {c.majors for c in candidates(LogScale(), 1, 1e4, None)}
    assert (1, 3, 10, 30, 100, 300, 1000, 3000, 1e4) in sets and (1, 10, 100, 1000, 1e4) in sets and (1, 100, 1e4) in sets


def test_log_rung_1_only_when_natives_fail():
    is_native = lambda v: any(math.isclose(v, m * 10.0**k) for m in (1, 3) for k in range(-1, 6))
    assert all(is_native(v) for c in candidates(LogScale(), 1, 1e4, None) for v in c.majors)
    narrow = candidates(LogScale(), 15, 80, None)
    assert narrow and all(c.majors != (30,) for c in narrow) and any(20 in c.majors and 40 in c.majors for c in narrow)


def test_log_rung_3_minors():
    [c] = [c for c in candidates(LogScale(), 1, 100, None) if c.majors == (1, 10, 100)]
    assert set(c.minor_rule(math.log10)) == {2, 3, 4, 5, 6, 7, 8, 9, 20, 30, 40, 50, 60, 70, 80, 90}


def test_linear_minors_odd_counts():
    c = next(c for c in candidates(LinearScale(), 0, 2, None) if c.majors == (0, 1, 2))
    assert np.allclose(c.minor_rule(lambda v: v * 1000), np.arange(0.1, 2, 0.1)[[i for i in range(19) if i != 9]])  # 9 per interval
    assert np.allclose(c.minor_rule(lambda v: v * 20), [0.25, 0.5, 0.75, 1.25, 1.5, 1.75])  # 3 per interval when tighter
    assert np.allclose(c.minor_rule(lambda v: v * 10), [0.5, 1.5])  # 1 per interval when tight


def test_linear_minors_of_a_5_step_split_it_in_5():
    c = next(c for c in candidates(LinearScale(), 0, 1, None) if c.majors == (0, 0.5, 1))
    assert np.allclose(c.minor_rule(lambda v: v * 1000), [0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 0.9])
    assert c.minor_rule(lambda v: v * 20) == ()  # 4 per interval don't fit, and no other count is allowed


def test_symlog_blank_axis_gets_linear_fallback():
    assert any(len(c.majors) >= 2 for c in candidates(SymLogScale(0.1), -78.8, -78.5, None))


def test_symlog_includes_zero_and_threshold_variants():
    sets = {c.majors for c in candidates(SymLogScale(0.01), -1, 1, None)}
    assert any(0 in s and 0.01 in s and -0.01 in s for s in sets) and any(0 in s and 0.01 not in s for s in sets)


def test_log_form_and_labels():
    plain = next(c for c in candidates(LogScale(), 1, 100, None) if c.majors == (1, 10, 100))
    assert plain.log_form == "plain" and plain.texts == ("1", "10", "100") and plain.exponent == 0
    power = next(c for c in candidates(LogScale(), 1, 1e4, None) if c.majors == (1, 100, 1e4))
    assert power.log_form == "power"
    assert candidates(LinearScale(), 0, 1, None)[0].log_form is None


def test_majors_strictly_increase_on_near_constant_views():
    for scale in (LinearScale(), LogScale()):
        for center in (1.0, 1e3):
            for c in candidates(scale, center * (1 - 1e-14), center * (1 + 1e-14), None):
                assert all(a < b for a, b in zip(c.majors, c.majors[1:]))
