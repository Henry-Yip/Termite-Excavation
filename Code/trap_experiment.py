"""Two termites shut in one dead-end tunnel: does slow digging make the second one fork beside the busy end?

The model's own turn (ant_rules.perform_action) for two termites in a straight tunnel cut into solid soil, A at the
tunnel end, B three cells behind it, both facing the end. P = 1, so termites always pass when they meet and a meeting
can never start a fork: every fork here comes from a busy tunnel end. Paper's turn weights and D. Each run stops
when 16 cells have been dug. Dig time 1 against 1000, 1,000 seeds each.

Saves Results/runs/trap_runs.csv, prints the share of runs with a fork beside a busy end, and animates one run
of each as sweep_figures/slides/trap_dig<d>.gif, with the last frame as trap_dig<d>_end.png (for the PDF). The seed
shown (185) is picked for the clearest branching, not typical: with slow digging both its forks beside the busy end
grow into long branches, a tree of three arms (most slow runs fork more, median 6, but most forks stay short side
pockets); with fast digging it digs one long tunnel without a fork, like 77% of runs.
"""
import csv
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont

from ant_rules import digging, perform_action
from helpers import air, dx, dy, solid
from main import palette
from sensitivity_analysis_sweep import baseline

here = Path(__file__).resolve().parent
size, length, cells_to_dig = 41, 8, 16   # grid, tunnel length, when a run stops
turn_weights = np.array(baseline["turn_weights"], dtype=np.float64)
deposit_dist = baseline["deposit_dist"]
seeds = 1000
shown_seed = 185   # picked for its clear branches, see above
colors = [(176, 58, 46), (26, 91, 176)]   # red at the tunnel end, blue behind it, as in the schematic
ink, ink_soft = (17, 17, 17), (85, 85, 85)
fonts = "/System/Library/Fonts/Supplemental/"


@njit(cache=True)
def trap_run(dig_time, seed, record, busy_forks=True, p=1., max_steps=200_000):
    """One run. Returns dug_at, the dig causes and, if record, every step's termites (x, y, heading, action, target
    x, target y) for both, the forks beside a busy end so far, and the step each fork cell was started."""
    np.random.seed(seed)
    n, c = size, (size - 1) // 2
    cell_grid = np.full((n, n), solid, np.int8)
    for x in range(c, c + length):
        cell_grid[c, x] = air
    ax = np.array([c + length - 1, c + length - 4], dtype=np.int64)   # A at the end, B behind
    ay = np.array([c, c], dtype=np.int64)
    ah = np.array([2, 2], dtype=np.int64)   # both face east, towards the end
    aa = np.zeros(2, dtype=np.int64)
    at = np.zeros(2, dtype=np.int64)
    occupancy = np.zeros((n, n), dtype=np.int8)
    for i in range(2):
        occupancy[ay[i], ax[i]] += 1
        occupancy[ay[i], ax[i] - 1] += 1   # body behind the head
    target = np.zeros((2, 3), dtype=np.int64)
    dug_at = np.full((n, n), -1, np.int32)
    soil_piles = np.zeros((n, n), dtype=np.int16)
    pile_owner = np.full((n, n), -1, dtype=np.int16)
    open_dirs, soil_dirs = np.zeros(5, dtype=np.int64), np.zeros(5, dtype=np.int64)
    open_weights, soil_weights = np.zeros(5), np.zeros(5)
    counts = np.zeros(4, dtype=np.int64)
    frames = np.zeros((max_steps if record else 1, 2, 6), dtype=np.int16)
    forks = np.zeros(max_steps if record else 1, dtype=np.int16)
    fork_at = np.full((n, n), -1, np.int32)
    order = np.arange(2)
    dug, step = 0, 0
    while step < max_steps and dug < cells_to_dig:
        np.random.shuffle(order)
        step += 1
        for i in order:
            before = counts[1] + counts[2]
            perform_action(i, step, ax, ay, ah, aa, at, target, dug_at, cell_grid, occupancy, soil_piles, pile_owner,
                           open_dirs, open_weights, soil_dirs, soil_weights, turn_weights, (1 - p) / 2, p,
                           deposit_dist, dig_time, counts, busy_forks)
            if counts[1] + counts[2] > before:   # i just started digging beside a busy end
                fork_at[target[i, 1], target[i, 0]] = step
        dug = 0
        for y in range(n):
            for x in range(n):
                if dug_at[y, x] >= 0:
                    dug += 1
        if record:
            for i in range(2):
                frames[step - 1, i, 0], frames[step - 1, i, 1] = ax[i], ay[i]
                frames[step - 1, i, 2], frames[step - 1, i, 3] = ah[i], aa[i]
                frames[step - 1, i, 4], frames[step - 1, i, 5] = target[i, 0], target[i, 1]
            forks[step - 1] = counts[1] + counts[2]
    return dug_at, counts, frames[:step], forks[:step], fork_at, step



def tips(dug_at):
    """Tunnel ends: open cells with exactly one open neighbour (8 around), the tunnel's own start left out."""
    c = (size - 1) // 2
    open_ = dug_at >= 0
    open_[c, c:c + length] = True
    padded = np.pad(open_, 1)
    neighbours = sum(np.roll(np.roll(padded, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                     if dy or dx)[1:-1, 1:-1]
    ends = open_ & (neighbours == 1)
    ends[c, c] = False
    return int(ends.sum())


def font(size, bold=False):
    return ImageFont.truetype(fonts + ("Arial Bold.ttf" if bold else "Arial.ttf"), size)


def state(dug_at, frames, k):
    """Open cells, cells being dug and the two termites (head, body) after step k + 1."""
    c = (size - 1) // 2
    open_ = (dug_at >= 0) & (dug_at <= k + 1)
    open_[c, c:c + length] = True
    busy = {(int(f[4]), int(f[5])) for f in frames[k] if f[3] == digging}
    ants = [((int(f[0]), int(f[1])), (int(f[0] - dx[f[2]]), int(f[1] - dy[f[2]]))) for f in frames[k]]
    return open_, busy, ants


def side_by_side(ants, shift=.29):
    """Head and body centres (in cells) to draw. Termites sharing a cell (waiting at the end, passing, meeting at a
    corner) keep their full length but move sideways, each across its own axis, the way that keeps them furthest
    apart; on a tie red goes to one side and blue to the other, whichever way they face."""
    ends = [(np.array(h, float), np.array(b, float)) for h, b in ants]
    if not set(ants[0]) & set(ants[1]):
        return ends
    normals = []
    for head, body in ends:
        n = np.array([body[1] - head[1], head[0] - body[0]])
        n /= np.hypot(*n)
        normals.append(-n if n[1] < 0 or (n[1] == 0 and n[0] < 0) else n)
    t = np.linspace(0, 1, 11)[:, None]

    def moved(signs):
        return [(h + s * shift * n, b + s * shift * n) for (h, b), s, n in zip(ends, signs, normals)]

    def gap(signs):
        (ha, ba), (hb, bb) = moved(signs)
        a, b = ha + t * (ba - ha), hb + t * (bb - hb)
        return np.hypot(*(a[:, None] - b[None]).transpose(2, 0, 1)).min()

    return moved(max([(-1, 1), (1, -1), (-1, -1), (1, 1)], key=gap))


def draw_frame(open_, busy, ants, crop, title, cells, step, scale=32, top=70, bottom=60):
    x0, x1, y0, y1 = crop
    w, h = (x1 - x0) * scale, (y1 - y0) * scale
    image = Image.new("RGB", (w, top + h + bottom), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    for y in range(y0, y1):
        for x in range(x0, x1):
            box = ((x - x0) * scale, top + (y - y0) * scale, (x - x0 + 1) * scale - 1, top + (y - y0 + 1) * scale - 1)
            draw.rectangle(box, fill=palette[2] if (x, y) in busy else palette[1] if open_[y, x] else palette[0])
            if (x, y) in busy:   # hatched, as in the schematic
                for t in range(-scale, scale, 8):
                    draw.line((box[0] + max(t, 0), box[1] + max(-t, 0), box[0] + min(scale, scale + t) - 1,
                               box[1] + min(scale, scale - t) - 1), fill=(90, 58, 30), width=2)
    for i, (head, body) in enumerate(side_by_side(ants)):
        px = lambda p: ((p[0] - x0 + .5) * scale, top + (p[1] - y0 + .5) * scale)
        head, body = px(head), px(body)
        draw.line((*body, *head), fill=colors[i], width=int(scale * .3))
        for (x, y), r in ((body, .15), (head, .2)):
            draw.ellipse((x - r * scale, y - r * scale, x + r * scale, y + r * scale), fill=colors[i])
    draw.text((w / 2, top / 2), title, font=font(38, True), fill=ink, anchor="mm")
    draw.text((8, top + h + 30), f"Cells dug: {cells}", font=font(30), fill=ink, anchor="lm")
    draw.text((w - 8, top + h + 30), f"Step {step:,}", font=font(28), fill=ink_soft, anchor="rm")
    return image


def save_gif(dig, crop, path):
    """Animate one run: a frame whenever something changes, held longer while both termites dig."""
    dug_at, _, frames, forks, fork_at, steps = trap_run(dig, shown_seed, True)
    title = "Fast digging (dig time 1)" if dig == 1 else "Slow digging (dig time 1000)"
    images, durations, last, moves = [], [], None, 0
    for k in range(steps):
        open_, busy, ants = state(dug_at, frames, k)
        key = (open_.tobytes(), tuple(sorted(busy)), tuple(ants))
        if key == last and k < steps - 1:
            durations[-1] = max(durations[-1], min(durations[-1] + .5, 250))   # nothing moves: hold, up to 0.25 s
            continue
        event = last is None or key[:2] != last[:2] or (k and forks[k] > forks[k - 1])
        last = key
        moves += 1
        if not event and moves % 4 and k < steps - 1:   # only every fourth walking step
            continue
        images.append(draw_frame(open_, busy, ants, crop, title, int(((dug_at >= 0) & (dug_at <= k + 1)).sum()), k + 1))
        durations.append(600. if k and forks[k] > forks[k - 1] else 90.)   # pause on every fork
    durations[-1] = 2500   # hold the end
    shared = images[-1].convert("P", palette=Image.ADAPTIVE, colors=64)
    gif = [im.quantize(palette=shared, dither=Image.Dither.NONE) for im in images]
    gif[0].save(path, save_all=True, append_images=gif[1:], duration=[int(d) for d in durations], loop=0)
    images[-1].save(path.with_name(path.stem + "_end.png"))
    return len(images), sum(durations) / 1000


def crop_box(margin=2):
    """One window for both runs: every cell they dig, plus the tunnel, plus a margin."""
    c = (size - 1) // 2
    open_ = np.zeros((size, size), bool)
    for dig in (1, 1000):
        open_ |= trap_run(dig, shown_seed, False)[0] >= 0
    open_[c, c:c + length] = True
    ys, xs = np.nonzero(open_)
    return (max(xs.min() - margin, 0), min(xs.max() + margin + 1, size), max(ys.min() - margin, 0),
            min(ys.max() + margin + 1, size))


def main():
    rows = []
    for dig in (1, 1000):
        for s in range(seeds):
            dug_at, counts, _, _, _, steps = trap_run(dig, s, False)
            rows.append(dict(dig_time=dig, seed=s, steps=steps, busy_forks=int(counts[1] + counts[2]),
                             meeting_forks=int(counts[0]), ordinary_digs=int(counts[3]), tunnel_ends=tips(dug_at)))
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "trap_runs.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for dig in (1, 1000):
        r = [x for x in rows if x["dig_time"] == dig]
        forked = sum(x["busy_forks"] > 0 for x in r)
        print(f"dig time {dig}: {forked} of {len(r)} runs fork beside a busy end, median "
              f"{np.median([x['busy_forks'] for x in r]):.0f} such forks and {np.median([x['tunnel_ends'] for x in r]):.0f} "
              f"tunnel ends per run, meeting forks {sum(x['meeting_forks'] for x in r)}, median steps "
              f"{np.median([x['steps'] for x in r]):,.0f}")
    out = here / "sweep_figures" / "slides"
    out.mkdir(parents=True, exist_ok=True)
    crop = crop_box()
    for dig in (1, 1000):
        n, seconds = save_gif(dig, crop, out / f"trap_dig{dig}.gif")
        print(f"trap_dig{dig}.gif: {n} frames, {seconds:.0f} s")


if __name__ == "__main__":
    main()
