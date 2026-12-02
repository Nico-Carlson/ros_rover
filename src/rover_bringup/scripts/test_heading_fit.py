import math

from heading_fit import fit_heading, latlon_to_en


def test_no_data_returns_guess():
    assert math.isclose(fit_heading([], guess=1.0), 1.0)


def test_long_drive_beats_guess():
    angle = fit_heading([((100, 0), (0, 100))])
    assert abs(math.degrees(angle) - 90) < 1


def test_short_drive_barely_moves_guess():
    angle = fit_heading([((2, 0), (0, 2))])
    assert abs(math.degrees(angle)) < 5


def test_latlon_to_en():
    east, north = latlon_to_en(48.001, -114.0, 48.0, -114.0)
    assert math.isclose(east, 0.0, abs_tol=0.01)
    assert math.isclose(north, 111.3, abs_tol=0.5)

    east, north = latlon_to_en(48.0, -113.999, 48.0, -114.0)
    assert math.isclose(east, 74.5, abs_tol=0.5)
    assert math.isclose(north, 0.0, abs_tol=0.01)
