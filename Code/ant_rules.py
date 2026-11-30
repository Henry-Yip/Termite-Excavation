import numpy as np
from numba import njit

from helpers import air, solid, being_dug, dx, dy, place_ants

# What a termite is doing. No pheromones in this model.
free, digging, carrying = 0, 1, 2
meeting_side, busy_tip_overlap, busy_tip_no_overlap, ordinary_tip = 0, 1, 2, 3

# Paper's weights for 0, -45, +45, -90 and +90 degrees. They sum to 1.5.
turn_offsets = np.array([0, -1, 1, -2, 2], dtype=np.int64)

# Results of move_to.
moved, met_ant, at_edge = 1, 2, 3

@njit(cache=True)
def turn_around(i, ax, ay, ah):
    # Head and body swap ends, so this always works.
    h = ah[i]
    ax[i], ay[i] = ax[i] - dx[h], ay[i] - dy[h]
    ah[i] = (h + 4) % 8

@njit(cache=True)
def move_to(i, d, ax, ay, ah, occupancy, squeeze):
    # Head moves one cell, the old head becomes the body.
    x, y, h = ax[i], ay[i], ah[i]
    bx, by = x - dx[h], y - dy[h]
    nx, ny = x + dx[d], y + dy[d]
    if occupancy[ny, nx] > 0 and not (nx == bx and ny == by) and not squeeze:
        return met_ant
    occupancy[by, bx] -= 1
    occupancy[ny, nx] += 1
    ax[i], ay[i], ah[i] = nx, ny, d
    n = occupancy.shape[0]
    if nx == 0 or ny == 0 or nx == n - 1 or ny == n - 1:
        return at_edge
    return moved

@njit(cache=True)
def pick_turn(weights, n):
    # Random index, in proportion to the first n weights.
    choice = np.random.random() * weights[:n].sum()
    total = 0.0
    for k in range(n):
        total += weights[k]
        if choice < total:
            return k
    return n - 1

@njit(cache=True)
def start_dig(i, tx, ty, d, aa, at, target, cell_grid):
    cell_grid[ty, tx] = being_dug
    target[i, 0], target[i, 1], target[i, 2] = tx, ty, d
    aa[i], at[i] = digging, 0

@njit(cache=True)
def drop_soil(i, ax, ay, ah, aa, at, soil_piles, pile_owner):
    # Paper piles parcels on the same site. They don't block the tunnel.
    x, y = ax[i], ay[i]
    soil_piles[y, x] += 1
    pile_owner[y, x] = i
    turn_around(i, ax, ay, ah)
    aa[i], at[i] = free, 0

@njit(cache=True)
def encounter(i, d, ax, ay, ah, aa, at, target, cell_grid, occupancy, p_pass, p_turn, dig_counts):
    """Two termites meet: pass, turn back or start a side branch (paper's Fig. 3).

    Returns True if a tunnel reached the edge.
    """
    x, y = ax[i], ay[i]
    n = cell_grid.shape[0]
    r = np.random.random()
    if r < p_pass:
        # One squeezes past the other.
        return move_to(i, d, ax, ay, ah, occupancy, True) == at_edge
    if r < p_pass + p_turn:
        turn_around(i, ax, ay, ah)
        return False
    # Dig to the left or right of the meeting point. Carriers can't dig.
    if aa[i] == free:
        side = (d + (2 if np.random.random() < .5 else 6)) % 8
        sx, sy = x + dx[side], y + dy[side]
        if 0 <= sx < n and 0 <= sy < n:
            if cell_grid[sy, sx] == solid:
                start_dig(i, sx, sy, side, aa, at, target, cell_grid)
                dig_counts[meeting_side] += 1
            elif cell_grid[sy, sx] == air:
                return move_to(i, side, ax, ay, ah, occupancy, False) == at_edge
    return False

@njit(cache=True)
def perform_action(i, step, ax, ay, ah, aa, at, target, dug_at, cell_grid,
                   occupancy, soil_piles, pile_owner, 
                   open_dirs, open_weights, soil_dirs, soil_weights,
                   turn_weights, p_turn, p_pass, deposit_dist, dig_time, dig_counts, busy_forks):
    """One termite's turn. Returns True if a tunnel reached the edge."""

    x, y, h = ax[i], ay[i], ah[i]
    n = cell_grid.shape[0]
    c = (n - 1) / 2

    # Digging termites wait until the cell is done.
    if aa[i] == digging:
        at[i] += 1
        if at[i] < dig_time:
            return False
        tx, ty, d = target[i, 0], target[i, 1], target[i, 2]
        cell_grid[ty, tx] = air
        dug_at[ty, tx] = step
        # The new cell becomes the body, the termite now faces back.
        bx, by = x - dx[h], y - dy[h]
        occupancy[by, bx] -= 1
        occupancy[ty, tx] += 1
        ah[i] = (d + 4) % 8
        aa[i], at[i] = carrying, 0
        return tx == 0 or ty == 0 or tx == n - 1 or ty == n - 1

    # Carriers walk D steps back, then drop the soil and turn around.
    if aa[i] == carrying:
        if at[i] >= deposit_dist:
            drop_soil(i, ax, ay, ah, aa, at, soil_piles, pile_owner)
            return False
        for _ in range(8):
            d = (h + turn_offsets[pick_turn(turn_weights, 5)]) % 8
            nx, ny = x + dx[d], y + dy[d]
            if not (0 <= nx < n and 0 <= ny < n) or cell_grid[ny, nx] != air:
                continue
            result = move_to(i, d, ax, ay, ah, occupancy, False)
            if result == met_ant:
                return encounter(i, d, ax, ay, ah, aa, at, target, cell_grid, occupancy, p_pass, p_turn,
                                 dig_counts)
            at[i] += 1
            return result == at_edge
        # Stuck, e.g. a short tunnel. Leave the soil here.
        drop_soil(i, ax, ay, ah, aa, at, soil_piles, pile_owner)
        return False

    # Free termites carry on soil someone else dropped here.
    if soil_piles[y, x] > 0 and pile_owner[y, x] != i:
        soil_piles[y, x] -= 1
        if soil_piles[y, x] == 0:
            pile_owner[y, x] = -1
        turn_around(i, ax, ay, ah)
        aa[i], at[i] = carrying, 0
        return False

    # Sort the five forward directions into open tunnel and soil.
    
    n_open, n_soil, n_being_dug = 0, 0, 0
    for k in range(5):
        d = (h + turn_offsets[k]) % 8
        nx, ny = x + dx[d], y + dy[d]
        if not (0 <= nx < n and 0 <= ny < n):
            continue
        if cell_grid[ny, nx] == air:
            open_dirs[n_open], open_weights[n_open] = d, turn_weights[k]
            n_open += 1
        elif cell_grid[ny, nx] == being_dug:
            n_being_dug += 1
        elif cell_grid[ny, nx] == solid:
            # The no turning back horizon only limits new digging, not walking.
            # Otherwise termites dig a new branch at every bend.
            if dx[d] * (x - c) + dy[d] * (y - c) >= 0:
                soil_dirs[n_soil], soil_weights[n_soil] = d, turn_weights[k]
                n_soil += 1

    # Dig when nothing is open.
    if n_open == 0 and n_soil > 0:
        if n_being_dug > 0 and not busy_forks:
            # Test switch (sweep_busy_forks.py): don't dig beside a tunnel end someone is digging, turn back.
            turn_around(i, ax, ay, ah)
            return False
        d = soil_dirs[pick_turn(soil_weights, n_soil)]
        start_dig(i, x + dx[d], y + dy[d], d, aa, at, target, cell_grid)
        if n_being_dug > 0:
            bx, by = x - dx[h], y - dy[h]
            overlap = occupancy[y, x] > 1 or occupancy[by, bx] > 1
            cause = busy_tip_overlap if overlap else busy_tip_no_overlap
            dig_counts[cause] += 1
        else:
            dig_counts[ordinary_tip] += 1
        return False

    if n_open > 0:
        d = open_dirs[pick_turn(open_weights, n_open)]
        result = move_to(i, d, ax, ay, ah, occupancy, False)
        if result == met_ant:
            return encounter(i, d, ax, ay, ah, aa, at, target, cell_grid, occupancy, p_pass, p_turn,
                             dig_counts)
        return result == at_edge

    # Nothing ahead at all, so turn around instead of getting stuck.
    turn_around(i, ax, ay, ah)
    return False

@njit(cache=True)
def skip_digging(aa, at, dig_time, room):
    # When all termites dig, jump to just before the first one is done (at most room steps).
    if dig_time <= 10:
        return 0
    min_left = dig_time
    for i in range(len(aa)):
        if aa[i] != digging:
            return 0
        min_left = min(min_left, dig_time - at[i])
    skip = min(min_left - 1, room)
    for i in range(len(aa)):
        at[i] += skip
    return skip

@njit(cache=True)
def simulate_light(cell_grid, max_steps, seed, sim_args, dig_counts=None, busy_forks=True):
    """Run until a tunnel reaches the grid edge or max_steps runs out. busy_forks=False is a test switch."""
    np.random.seed(seed)
    if dig_counts is None:
        dig_counts = np.zeros(4, dtype=np.int64)
    n_ants, turn_weights, p_turn, p_pass, deposit_dist, dig_time = sim_args
    ax, ay, ah, aa, at, occupancy = place_ants(cell_grid, n_ants)
    shape = cell_grid.shape
    target = np.zeros((n_ants, 3), dtype=np.int64)
    dug_at = np.full(shape, -1, np.int32)
    soil_piles = np.zeros(shape, dtype=np.int16)
    pile_owner = np.full(shape, -1, dtype=np.int16)
    
    open_dirs = np.zeros(5, dtype=np.int64)
    open_weights = np.zeros(5)
    soil_dirs = np.zeros(5, dtype=np.int64)
    soil_weights = np.zeros(5)
    order = np.arange(n_ants)
    steps = 0
    while steps < max_steps:
        steps += skip_digging(aa, at, dig_time, max_steps - steps - 1)
        # Randomize action order to avoid a fixed priority.
        np.random.shuffle(order)
        steps += 1
        done = False
        for i in order:
            if perform_action(i, steps, ax, ay, ah, aa, at, target, dug_at, cell_grid,
                              occupancy, soil_piles, pile_owner, 
                              open_dirs, open_weights, soil_dirs, soil_weights,
                              turn_weights, p_turn, p_pass, deposit_dist, dig_time, dig_counts, busy_forks):
                done = True
                break
        if done:
            break
    return dug_at

@njit(cache=True)
def simulate(cell_grid, max_steps, seed, sim_args, frame_every, busy_forks=True):
    """Run until a tunnel reaches the grid edge or max_steps runs out. busy_forks=False is a test switch."""
    np.random.seed(seed)
    n_ants, turn_weights, p_turn, p_pass, deposit_dist, dig_time = sim_args
    dig_counts = np.zeros(4, dtype=np.int64)
    ax, ay, ah, aa, at, occupancy = place_ants(cell_grid, n_ants)
    shape = cell_grid.shape
    target = np.zeros((n_ants, 3), dtype=np.int64)
    dug_at = np.full(shape, -1, np.int32)
    soil_piles = np.zeros(shape, dtype=np.int16)
    pile_owner = np.full(shape, -1, dtype=np.int16)
    
    frame_steps = np.zeros(max_steps // frame_every + 2, np.int64)
    frame_ants = np.zeros((len(frame_steps), n_ants, 3), np.int16)
    
    open_dirs = np.zeros(5, dtype=np.int64)
    open_weights = np.zeros(5)
    soil_dirs = np.zeros(5, dtype=np.int64)
    soil_weights = np.zeros(5)
    order = np.arange(n_ants)
    frame = 0
    steps = 0
    while steps <= max_steps:
        if steps % frame_every == 0:
            frame_steps[frame] = steps
            for i in range(n_ants):
                frame_ants[frame, i] = ax[i], ay[i], aa[i]
            frame += 1
        if steps == max_steps:
            break
        skip = skip_digging(aa, at, dig_time, max_steps - steps - 1)
        # Nobody moves while all dig, so the frames inside the jump look like now.
        while frame * frame_every <= steps + skip:
            frame_steps[frame] = frame * frame_every
            for i in range(n_ants):
                frame_ants[frame, i] = ax[i], ay[i], aa[i]
            frame += 1
        steps += skip
        # Randomize action order to avoid a fixed priority.
        np.random.shuffle(order)
        steps += 1
        done = False
        for i in order:
            if perform_action(i, steps, ax, ay, ah, aa, at, target, dug_at, cell_grid,
                              occupancy, soil_piles, pile_owner, 
                              open_dirs, open_weights, soil_dirs, soil_weights,
                              turn_weights, p_turn, p_pass, deposit_dist, dig_time, dig_counts, busy_forks):
                done = True
                break
        if done:
            break
    # Last frame shows the finished tunnels.
    if frame_steps[frame - 1] != steps and frame < len(frame_steps):
        frame_steps[frame] = steps
        for i in range(n_ants):
            frame_ants[frame, i] = ax[i], ay[i], aa[i]
        frame += 1
    return cell_grid, dug_at, soil_piles, steps, frame_steps[:frame], frame_ants[:frame]
