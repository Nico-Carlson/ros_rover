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
