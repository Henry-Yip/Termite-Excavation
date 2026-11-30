# small pictures for the outline, summary and limitations cards: illustrations only, no text or numbers
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, Rectangle
from PIL import Image, ImageSequence
from scipy import ndimage

SRC = Path(__file__).resolve().parents[1] / "sweep_figures" / "slides"
OUT = Path(__file__).parent / "static" / "figures"
WIDE = 2.35   # outline card picture, width / height

soil, tunnel, face = (142, 93, 51), (237, 230, 213), (230, 160, 40)
hex_ = lambda c: "#%02X%02X%02X" % c
red, blue, pheromone = "#B03A2E", "#1A5BB0", "#3DBE6E"
graph_bg, edge, dead_end, junction = "#F4F2ED", "#2A78D6", "#8C8C8C", "#104281"


def fit(im, aspect, fill):
    # pad to the card's shape instead of cutting more
    w, h = im.size
    canvas = Image.new("RGB", (max(w, round(h * aspect)), max(h, round(w / aspect))), fill)
    canvas.paste(im, ((canvas.width - w) // 2, (canvas.height - h) // 2))
    return canvas


def crop(name, box, out, aspect=None):
    im = Image.open(SRC / name).convert("RGB").crop(box)
    if aspect:
        im = fit(im, aspect, im.getpixel((0, 0)))
    im.save(OUT / out)


def tunnels_with_faces(dig):
    # the slide 4 picture (6 pixels per cell), soil patches enclosed by tunnels in orange
    px = np.asarray(Image.open(SRC / f"tunnels_big_dig{dig}.png").convert("RGB"))
    grid = px[3::6, 3::6]
    open_ = np.abs(grid.astype(int) - tunnel).sum(axis=2) < 30
    lab, n = ndimage.label(~open_)
    edge_labels = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    sizes = ndimage.sum(~open_, lab, range(1, n + 1))
    enclosed = [k for k in range(1, n + 1) if k not in edge_labels and sizes[k - 1] >= 3]   # as the pipeline
    open_ |= np.isin(lab, [k for k in range(1, n + 1) if sizes[k - 1] < 3])   # 1- and 2-cell pillars count as open there
    rgb = np.where(open_[..., None], tunnel, soil).astype(np.uint8)
    rgb[np.isin(lab, enclosed)] = face
    return rgb


def faces_pair(out):
    # fast and slow side by side, the middle of each run
    halves = [Image.fromarray(tunnels_with_faces(dig)[25:75, 22:78]).resize((450, 400), Image.NEAREST)
              for dig in (1, 1000)]
    canvas = Image.new("RGB", (940, 400), "white")
    canvas.paste(halves[0], (0, 0))
    canvas.paste(halves[1], (490, 0))
    canvas.save(OUT / out)


def fast_slow(out):
    # the outline's first card: fast and slow side by side, no colouring
    halves = [Image.open(SRC / f"tunnels_big_dig{dig}.png").convert("RGB").crop((132, 150, 468, 450)).resize((450, 400))
              for dig in (1, 1000)]
    canvas_ = Image.new("RGB", (940, 400), "white")
    canvas_.paste(halves[0], (0, 0))
    canvas_.paste(halves[1], (490, 0))
    canvas_.save(OUT / out)


def crop_animation(name, box, out):
    # the trap animations without their title and counter rows, as the teammate cropped them
    im = Image.open(SRC / name)
    frames, durations = [], []
    for frame in ImageSequence.Iterator(im):
        durations.append(frame.info.get("duration", 100))
        frames.append(frame.convert("RGB").crop(box))
    frames[0].save(OUT / out, save_all=True, append_images=frames[1:], duration=durations,
                   loop=im.info.get("loop", 0))


def canvas(bg):
    fig, ax = plt.subplots(figsize=(4.7, 2.0), dpi=200)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 11.75)
    ax.set_ylim(0, 5)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor(bg)
    return fig, ax


def degree_sketch(out):
    # a dead end, a junction and a crossing, drawn like the tunnel graphs
    fig, ax = canvas(graph_bg)
    for cx, angles, color in ((1.95, [180], dead_end), (5.875, [180, 45, -45], junction),
                              (9.8, [0, 90, 180, 270], junction)):
        for a in angles:
            r = np.radians(a)
            ax.plot([cx, cx + 1.75 * np.cos(r)], [2.5, 2.5 + 1.75 * np.sin(r)], color=edge, lw=5,
                    solid_capstyle="round", zorder=1)
        ax.add_patch(Circle((cx, 2.5), .42, facecolor=color, edgecolor="white", lw=2.5, zorder=2))
    fig.savefig(OUT / out, facecolor=graph_bg)
    plt.close(fig)


def termite(ax, x, y, dx, color):
    # head at (x, y) facing dx: round head with antennae, thorax with six legs, striped abdomen behind
    at = lambda u, v: (x + u * dx, y + v)
    line = dict(color=color, solid_capstyle="round", solid_joinstyle="round", zorder=3)
    for side in (-1, 1):
        for base, knee, foot in ((-.2, .02, .14), (-.28, -.26, -.24), (-.36, -.5, -.62)):   # front, middle, back
            ax.plot(*zip(at(base, 0), at(knee, side * .2), at(foot, side * .34)), lw=2.2, **line)
        ax.plot(*zip(at(.1, side * .05), at(.24, side * .2), at(.4, side * .24)), lw=1.8, **line)   # antenna
    ax.add_patch(Circle(at(0, 0), .17, color=color, lw=0, zorder=4))
    ax.add_patch(Ellipse(at(-.28, 0), .3, .17, color=color, lw=0, zorder=4))
    belly = Ellipse(at(-.72, 0), .64, .34, color=color, lw=0, zorder=4)
    ax.add_patch(belly)
    for u in (-.54, -.64, -.74, -.84):   # segments
        ax.plot(*zip(at(u, -.2), at(u, .2)), color=hex_(tunnel), lw=1.1, alpha=.8, zorder=5)[0].set_clip_path(belly)


def arrow(ax, start, end, rad=0.):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=16, lw=2.5, color="white",
                                 connectionstyle=f"arc3,rad={rad}", zorder=5))


def turn_pass_sketch(out):
    # left: a termite that goes straight or turns; right: two termites that meet and pass
    fig, ax = canvas(hex_(soil))
    cells = [(x, 2) for x in range(0, 4)] + [(4, y) for y in range(0, 5)]          # tunnel with a crossing
    cells += [(x, 2) for x in range(7, 12)]                                       # straight tunnel
    for x, y in cells:
        ax.add_patch(Rectangle((x, y), 1, 1, color=hex_(tunnel), lw=0))
    termite(ax, 3.0, 2.5, 1, red)
    arrow(ax, (3.6, 2.5), (5.3, 2.5))
    arrow(ax, (3.6, 2.7), (4.5, 4.4), -.35)
    arrow(ax, (3.6, 2.3), (4.5, .6), .35)
    termite(ax, 8.75, 2.5, 1, red)
    termite(ax, 10.1, 2.5, -1, blue)
    arrow(ax, (8.6, 3.15), (11.1, 3.15), -.55)   # red goes over
    arrow(ax, (10.1, 1.85), (7.6, 1.85), -.55)   # blue goes under
    fig.savefig(OUT / out, facecolor=hex_(soil))
    plt.close(fig)


def pheromone_sketch(out):
    # left: digging pheromone at a tunnel end draws another digger; right: a termite carrying a grain lays a trail
    # that the next one follows (Buhl et al. 2005; our model has neither)
    fig, ax = canvas(hex_(soil))
    for x in [x for x in range(4)] + [6.75 + i for i in range(5)]:
        ax.add_patch(Rectangle((x, 2), 1, 1, color=hex_(tunnel), lw=0))
    for r, a in ((1.4, .22), (1.0, .3), (.6, .4)):
        ax.add_patch(Circle((4.0, 2.5), r, color=pheromone, alpha=a, lw=0, zorder=2))
    termite(ax, 3.65, 2.5, 1, red)
    termite(ax, 1.3, 2.5, 1, blue)
    arrow(ax, (1.8, 2.5), (2.55, 2.5))
    for i in range(4):   # trail, strongest right behind the carrier
        ax.add_patch(Rectangle((6.75 + i, 2), 1, 1, color=pheromone, alpha=.15 + .12 * i, lw=0, zorder=2))
    termite(ax, 11.0, 2.5, 1, red)
    ax.add_patch(Circle((11.38, 2.5), .14, facecolor=hex_(soil), edgecolor="white", lw=1.5, zorder=4))   # the grain
    termite(ax, 8.15, 2.5, 1, blue)
    arrow(ax, (8.65, 2.5), (9.85, 2.5))
    fig.savefig(OUT / out, facecolor=hex_(soil))
    plt.close(fig)


def three_d_sketch(out):
    # left: the flat grid we dig in now; right: a block of soil with tunnels going down
    fig, ax = canvas("white")
    shade = lambda f: hex_(tuple(round(c * f) for c in soil))
    ax.add_patch(Rectangle((.5, .7), 3.6, 3.6, color=hex_(soil), lw=0))
    for end in ((.8, 3.9), (3.8, 4.0), (.9, 1.0), (3.8, 1.2), (2.3, 4.1)):
        ax.plot([2.3, end[0]], [2.5, end[1]], color=hex_(tunnel), lw=5, solid_capstyle="butt", zorder=1)
    ax.add_patch(Circle((2.3, 2.5), .4, color=hex_(tunnel), lw=0, zorder=2))
    ax.add_patch(FancyArrowPatch((4.7, 2.5), (6.1, 2.5), arrowstyle="-|>", mutation_scale=18, lw=3,
                                 color="#595959"))
    front = [(6.6, .4), (9.6, .4), (9.6, 2.6), (6.6, 2.6)]
    top = [(6.6, 2.6), (9.6, 2.6), (11.1, 3.8), (8.1, 3.8)]
    side = [(9.6, .4), (11.1, 1.6), (11.1, 3.8), (9.6, 2.6)]
    for face_, f in ((front, .85), (top, 1.), (side, .7)):
        ax.add_patch(plt.Polygon(face_, color=shade(f), lw=0))
    ax.add_patch(matplotlib.patches.Ellipse((8.5, 3.0), .9, .36, color=hex_(tunnel), lw=0))   # nest opening
    for path in (((8.5, 2.9), (8.5, 1.7), (7.4, .9)), ((8.5, 1.7), (9.1, 1.2), (9.1, .7)),
                 ((8.5, 1.7), (9.6, 1.7))):
        ax.plot(*zip(*path), color=hex_(tunnel), lw=5, solid_joinstyle="round", solid_capstyle="butt", zorder=2)
    ax.plot([9.6, 10.35, 10.35], [1.7, 2.3, 1.5], color=hex_(tunnel), lw=4, solid_joinstyle="round",
            solid_capstyle="butt", zorder=2)
    fig.savefig(OUT / out, facecolor="white")
    plt.close(fig)


def arena_without_labels(out):
    # the three arenas, their size labels left out
    im = np.asarray(Image.open(SRC / "talk_arena_pictures.png").convert("RGB"))
    brown = np.abs(im.astype(int) - soil).sum(axis=2) < 40
    lab, n = ndimage.label(brown)
    boxes = [b for b in ndimage.find_objects(lab) if (b[0].stop - b[0].start) > 100]
    clean = np.full_like(im, 255)
    for b in boxes:
        clean[b] = im[b]
    top = min(b[0].start for b in boxes) - 20
    bottom = max(b[0].stop for b in boxes) + 20
    left = min(b[1].start for b in boxes) - 20
    right = max(b[1].stop for b in boxes) + 20
    fit(Image.fromarray(clean[top:bottom, left:right]), WIDE, "white").save(OUT / out)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    crop("trap_dig1000_end.png", (40, 110, 800, 470), "thumb_trap.png", WIDE)
    faces_pair("thumb_faces.png")
    crop("network_pair.png", (40, 37, 1080, 530), "thumb_chambers.png", WIDE)
    degree_sketch("thumb_degree.png")
    turn_pass_sketch("thumb_turning.png")
    pheromone_sketch("thumb_pheromone.png")
    three_d_sketch("thumb_3d.png")
    arena_without_labels("thumb_arena.png")
    fast_slow("thumb_fastslow.png")
    for dig in (1, 1000):   # slide 2: top and bottom rows cut, 800 x 611 of 800 x 738
        crop_animation(f"trap_dig{dig}.gif", (0, 67, 800, 678), f"trap_dig{dig}_crop.gif")
        crop(f"trap_dig{dig}_end.png", (0, 67, 800, 678), f"trap_dig{dig}_end_crop.png")
    crop("tunnels_big_dig1000.png", (30, 185, 570, 415), "thumb_slow.png")   # limitations card
    for dig in (1, 1000):   # summary: fast and slow side by side
        crop(f"tunnels_big_dig{dig}.png", (110, 110, 490, 490), f"thumb_square_dig{dig}.png")
