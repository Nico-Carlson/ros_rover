import math
import random

from heading_fit import fit_heading

NOISE = 1.5  # GPS error per axis in meters (placeholder)


def one_drive(dist):
    # The starting fix is noisy too
    start_e = random.gauss(0, NOISE)
    start_n = random.gauss(0, NOISE)
    pairs = []
    for d in range(1, dist + 1):  # one fix per meter
        e = random.gauss(0, NOISE) - start_e
        n = d + random.gauss(0, NOISE) - start_n
        pairs.append(((d, 0), (e, n)))
    return math.degrees(fit_heading(pairs))


for dist in (5, 10, 20, 40, 80):
    errors = sorted(abs(one_drive(dist) - 90) for _ in range(500))
    print(
        f"{dist:3d} m: median {errors[250]:5.1f} deg, 90% under {errors[450]:5.1f} deg"
    )
