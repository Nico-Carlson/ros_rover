import math


def fit_heading(pairs, guess=0.0, prior_dist=10.0):
    """Angle (rad) that rotates odom displacements into east/north.

    pairs: list of ((odom_x, odom_y), (east, north)), measured from the start.
    """
    # Start with a "vote" for the guessed heading
    weight = prior_dist**2
    c = weight * math.cos(guess)
    s = weight * math.sin(guess)

    for (ox, oy), (e, n) in pairs:
        c += ox * e + oy * n  # how much the two vectors agree (dot)
        s += ox * n - oy * e  # how far GPS is turned from odom (cross)

    return math.atan2(s, c)


EARTH_RADIUS = 6378137.0  # meters


def latlon_to_en(lat, lon, start_lat, start_lon):
    """Meters east and north of the start point."""
    north = math.radians(lat - start_lat) * EARTH_RADIUS
    east = (
        math.radians(lon - start_lon) * EARTH_RADIUS * math.cos(math.radians(start_lat))
    )
    return east, north


def pin_to_odom(pin_en, heading, start_xy):
    """Pin (east, north from the start) -> (x, y) in the odom frame."""
    e, n = pin_en
    c, s = math.cos(heading), math.sin(heading)
    x = start_xy[0] + c * e + s * n
    y = start_xy[1] - s * e + c * n
    return x, y


def step_toward(here, target, max_dist=20.0):
    """target if it's close enough, else a point max_dist toward it."""
    dist = math.dist(here, target)
    if dist <= max_dist:
        return target
    scale = max_dist / dist
    return (
        here[0] + (target[0] - here[0]) * scale,
        here[1] + (target[1] - here[1]) * scale,
    )
