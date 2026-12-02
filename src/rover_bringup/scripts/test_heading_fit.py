import math

from heading_fit import fit_heading


def test_no_data_returns_guess():
    assert math.isclose(fit_heading([], guess=1.0), 1.0)


def test_long_drive_beats_guess():
    angle = fit_heading([((100, 0), (0, 100))])
    assert abs(math.degrees(angle) - 90) < 1


def test_short_drive_barely_moves_guess():
    angle = fit_heading([((2, 0), (0, 2))])
    assert abs(math.degrees(angle)) < 5
