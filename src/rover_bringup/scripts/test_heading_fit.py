import math

from heading_fit import fit_heading, latlon_to_en, pin_to_odom, step_toward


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


def test_pin_to_odom():
    # Odom x points north, so a pin 30 m north is straight ahead
    x, y = pin_to_odom((0, 30), math.pi / 2, (5, 2))
    assert math.isclose(x, 35)
    assert math.isclose(y, 2)

    # A pin 10 m east is then to the right (negative y)
    x, y = pin_to_odom((10, 0), math.pi / 2, (0, 0))
    assert math.isclose(x, 0, abs_tol=1e-9)
    assert math.isclose(y, -10)


def test_step_toward():
    assert step_toward((0, 0), (3, 4)) == (3, 4)

    x, y = step_toward((10, 0), (110, 0))
    assert math.isclose(x, 18)
    assert math.isclose(y, 0)
