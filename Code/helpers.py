import numpy as np
from numba import njit

grid_size = 100
nest_diameter = 10

# Cell types: undug soil, open tunnel, soil being dug.
solid, air, being_dug = 0, 1, 2

# Direction vectors use (column, row) offsets. North is (0, -1), east is (1, 0).
dx = np.array([0, 1, 1, 1, 0, -1, -1, -1], dtype=np.int64)
dy = np.array([-1, -1, 0, 1, 1, 1, 0, -1], dtype=np.int64)


def make_world(size=grid_size, nest=nest_diameter):
    """Make a square soil grid with an empty round nest in the middle."""
    centre = (size - 1) / 2
    rows, columns = np.mgrid[0:size, 0:size]
    cell_grid = np.full((size, size), solid, dtype=np.int8)
    cell_grid[(columns - centre) ** 2 + (rows - centre) ** 2 <= (nest / 2) ** 2] = air
    return cell_grid


@njit(cache=True)
def place_ants(cell_grid, n_ants):
    """Place two-cell termites in the nest, all heading away from the centre."""
    n = cell_grid.shape[0]
    c = (n - 1) / 2
    ax = np.zeros(n_ants, dtype=np.int64) # head x
    ay = np.zeros(n_ants, dtype=np.int64) # head y
    ah = np.zeros(n_ants, dtype=np.int64) # heading
    aa = np.zeros(n_ants, dtype=np.int64) # action
    at = np.zeros(n_ants, dtype=np.int64) # timer
    occupancy_grid = np.zeros(cell_grid.shape, dtype=np.int8)
    r = 4.0
    for i in range(n_ants):
        while True:
            x = np.random.randint(int(c - r), int(c + r) + 2)
            y = np.random.randint(int(c - r), int(c + r) + 2)
            # Paper says they start off heading away from the centre.
            h, best = 0, -1e9
            for d in range(8):
                score = (dx[d] * (x - c) + dy[d] * (y - c)) / np.hypot(dx[d], dy[d])
                if score > best:
                    h, best = d, score
            bx, by = x - dx[h], y - dy[h]
            if (cell_grid[y, x] == air and cell_grid[by, bx] == air
                    and occupancy_grid[y, x] == 0 and occupancy_grid[by, bx] == 0
                    and (x - c) ** 2 + (y - c) ** 2 <= r ** 2):
                break
        ax[i], ay[i], ah[i] = x, y, h
        occupancy_grid[y, x] += 1
        occupancy_grid[by, bx] += 1
    return ax, ay, ah, aa, at, occupancy_grid


def outside_nest(n):
    rows, columns = np.mgrid[0:n, 0:n]
    return (columns - (n - 1) / 2) ** 2 + (rows - (n - 1) / 2) ** 2 > (nest_diameter / 2 + .5) ** 2


def count_cells(open_cells):
    """Count open tunnel cells outside the nest."""
    return int(np.count_nonzero(open_cells & outside_nest(open_cells.shape[0])))


# The 8 neighbours as (row, column) steps, in order around the cell: N, NE, E, SE, S, SW, W, NW.
ring_steps = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))


def neighbour_ring(cells):
    n = cells.shape[0]
    p = np.pad(cells, 1)
    return np.stack([p[1 + a:n + 1 + a, 1 + b:n + 1 + b] for a, b in ring_steps])


def runs_of(ring):
    # How many separate groups the open neighbours make going round the cell.
    return sum(~ring[k - 1] & ring[k] for k in range(8))


def tip_cells(open_cells):
    """Dead ends: tunnel cells outside the nest where a tunnel stops.

    A cell is a dead end when it touches 1 open cell, or 2 that touch each other. That includes a cell
    poking out diagonally or at a bend. An end 2 cells wide is counted once, on its west or north cell.
    A cell touching 3 or more in a row along one side is a widened tunnel wall, not a dead end.
    """
    cells = open_cells.astype(bool)
    ring = neighbour_ring(cells)
    count = ring.sum(0)
    one_side = cells & outside_nest(cells.shape[0]) & (runs_of(ring) == 1)
    tips = one_side & (count <= 2)
    # A 2-wide end is two corners of a 2 x 2 block side by side, each touching 3 cells around a diagonal.
    # The outer corner of a 2-wide bend has a neighbour touching 4 or more, so it isn't caught.
    start = np.argmax(ring & ~np.roll(ring, 1, axis=0), axis=0)
    corner = one_side & (count == 3) & ((start + 1) % 8 % 2 == 1)
    for k, a, b in ((2, 0, 1), (4, 1, 0)):   # partner to the east or south
        tips |= corner & ring[k] & np.roll(corner, (-a, -b), axis=(0, 1))
    return tips


def count_tips(open_cells):
    """Count dead ends, see tip_cells."""
    return int(np.count_nonzero(tip_cells(open_cells)))
