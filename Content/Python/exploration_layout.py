"""Coordinates and routes for the village, terraces, and shrine, in meters."""

import math

HALF_SIZE = 125
CELL_SIZE = 2.5
SPAWN = (-79, -58)
KEEPER = (-74, -53)
LANTERN = (-69, -50)
FORK = (-60, -48)
SHRINE = (82, 66)
LOOKOUT = (-2, 45)

VILLAGE_PATH = (SPAWN, (-78, -55), KEEPER, FORK)
TERRACE_PATH = (FORK, (-48, -21), (-47, 15), (-36, 35), (-15, 49),
                (11, 48), (34, 42), (54, 46), (69, 59), SHRINE)
FOREST_PATH = (FORK, (-38, -57), (-6, -63), (24, -57), (47, -42),
               (62, -23), (67, 8), (74, 38), SHRINE)
PATHS = (VILLAGE_PATH, TERRACE_PATH, FOREST_PATH)

HOUSES = ((-84, -50, 0), (-91, -33, 28), (-78, -30, -15),
          (-67, -34, 12), (-67, -68, 77), (-73, -64, 0))


def distance_to_segment(point, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    offset_x, offset_y = point[0] - ax, point[1] - ay
    ratio = (offset_x * dx + offset_y * dy) / (dx * dx + dy * dy)
    t = min(1, max(0, ratio))
    return math.hypot(offset_x - t * dx, offset_y - t * dy)


def path_distance(x, y):
    return min(distance_to_segment((x, y), a, b)
               for path in PATHS for a, b in zip(path, path[1:]))


def hill(x, y, center, radius):
    return max(0, 1 - math.dist((x, y), center) / radius)


def ground_height(x, y):
    """Smooth ridges form an accessible route up to the lookout."""
    terrace_radius = math.hypot((x + 11) * 1.05, (y - 17) * 1.4)
    terrace_steps = max(0, 5 - math.floor(terrace_radius / 7)) * 0.28
    return (0.85 * math.sin(x / 35) * math.cos(y / 42) + terrace_steps
            + 8.5 * hill(x, y, LOOKOUT, 61)
            + 2.2 * hill(x, y, SHRINE, 31)
            - 0.9 * hill(x, y, (-2, -20), 60))


def ground_surface(x, y):
    """Interpolate the same triangles used by the landscape mesh."""
    left = math.floor(x / CELL_SIZE) * CELL_SIZE
    bottom = math.floor(y / CELL_SIZE) * CELL_SIZE
    fx, fy = (x - left) / CELL_SIZE, (y - bottom) / CELL_SIZE
    a = ground_height(left, bottom)
    c = ground_height(left + CELL_SIZE, bottom + CELL_SIZE)
    if fx >= fy:
        b = ground_height(left + CELL_SIZE, bottom)
        return a * (1 - fx) + b * (fx - fy) + c * fy
    d = ground_height(left, bottom + CELL_SIZE)
    return a * (1 - fy) + c * fx + d * (fy - fx)
