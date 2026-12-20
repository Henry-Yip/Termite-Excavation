"""Pictures for the title, model and observables slides (3, 6-9, 11-13).

Same runs as the slides where we found them: the title (G = 300, N = 9, T = 100) and the four runs of slide 9
(N = 5, T = 100) use main.py's seeds and match cell for cell (in 5 animation frames the slide shows the termites
a little earlier, see the README). The rule diagrams and the pipeline steps are redrawn: the pipeline run on the
slides came from an older model version, here it is the typical slow run.
Writes into sweep_figures/slides/.
"""
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import skimage as ski
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Circle, ConnectionPatch, Ellipse, FancyArrowPatch, Rectangle
from PIL import Image

from ant_rules import simulate, simulate_light
from helpers import air, make_world
from main import palette
from slide_figures import out, typical_grid
import scan_analyze as sa

warnings.filterwarnings("ignore")
turn_weights = np.array([.9, .25, .25, .05, .05])
seed_of = lambda n: 20261109 + n * 100000   # main.py's seeds
soil, tunnel = np.array(palette[0]) / 255, np.array(palette[1]) / 255
red, orange, green, blue = "#9B2C2F", "#EB912C", "#318054", "#2A6FB8"
bg, pipe_blue, chamber_yellow = np.array([255, 235, 195]) / 255, np.array([166, 206, 227]) / 255, "#F0D83A"


def run(n, dig, seed, size=100):
    g = make_world(size)
    dug = simulate_light(g, 3_000_000, seed, (n, turn_weights, .05, .9, 30, dig), np.zeros(4, dtype=np.int64), True)
    return (g == air) | (dug >= 0), dug


def title(name):
    """Slide 3: tunnels coloured by when they were dug, middle 200 rows of the grid."""
    grid, dug = run(9, 100, seed_of(9) + 1, size=300)
    pixels = np.zeros(grid.shape + (3,))
    pixels[:] = np.array([52, 37, 26]) / 255
    pixels[grid] = tunnel
    t = dug[dug >= 0].astype(float)
    # purple to orange to pale yellow, read off the slide's picture (within 2 of 255 per channel)
    dug_colors = LinearSegmentedColormap.from_list("dug", ["#9E51D7", "#F7733F", "#FEED80"])
    pixels[dug >= 0] = dug_colors((t - t.min()) / (t.max() - t.min()))[:, :3]
    img = Image.fromarray((pixels[50:250] * 255).astype(np.uint8))
    img.resize((img.width * 6, img.height * 6), Image.NEAREST).save(out / name)


def animations():
    """Slide 9: the four runs, 3 pixels per cell, termites in main.py's colours."""
    flat = [v for color in palette for v in color]
    flat += [0] * (768 - len(flat))
    runs = []
    for k in range(4):
        world = make_world()
        nest = world == air
        args = (5, turn_weights, .05, .9, 30, 100)
        world, dug_at, piles, steps, frame_steps, frame_ants = simulate(world, 400000, seed_of(5) + k, args, 100)
        frames = []
        for i in range(len(frame_steps)):
            pixels = np.zeros(world.shape, np.uint8)
            pixels[nest | ((dug_at >= 0) & (dug_at <= frame_steps[i]))] = 1
            for x, y, state in frame_ants[i]:
                pixels[y, x] = 3 + state
            image = Image.fromarray(pixels, mode="P").resize((300, 300), Image.NEAREST)
            image.putpalette(flat)
            frames.append(image)
        runs.append(frames)
        print(f"run {k + 1}: seed {seed_of(5) + k}, {steps:,} steps")
    # 80 ms a frame, the last one held so all four end together, 2 s after the longest run
    longest = max(len(frames) for frames in runs)
    for k, frames in enumerate(runs):
        hold = 80 * (longest - len(frames)) + 2080
        frames[0].save(out / f"model_run{k + 1}.gif", save_all=True, append_images=frames[1:],
                       duration=[80] * (len(frames) - 1) + [hold], loop=0)


def grains(ax, cells):
    """Soil cells as round grains on the tunnel colour."""
    ax.set_facecolor(tunnel)
    for (y, x), solid in np.ndenumerate(~cells):
        if solid:
            ax.add_patch(Circle((x, y), .48, color=soil, linewidth=0))
    ax.set_xlim(-.5, cells.shape[1] - .5)
    ax.set_ylim(cells.shape[0] - .5, -.5)
    ax.set_xticks([]); ax.set_yticks([])


def environment(name):
    """Slide 6: the grid of run 1 and a zoom where every soil cell is a grain."""
    grid, _ = run(5, 100, seed_of(5))
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 4.2))
    left.imshow(np.where(grid[..., None], tunnel, soil), interpolation="nearest")
    left.set_xticks([]); left.set_yticks([])
    y0, x0 = 59, 43   # the slide's zoom: a loop just below the nest
    left.add_patch(Rectangle((x0 - .5, y0 - .5), 12, 12, fill=False, color="black", linewidth=1.5))
    grains(right, grid[y0:y0 + 12, x0:x0 + 12])
    for ax in (left, right):   # black frames as on the slide
        for side in ax.spines.values():
            side.set_color("black")
            side.set_linewidth(1.5)
    for (xa, ya), (xb, yb) in [((x0 + 11.5, y0 - .5), (-.5, -.5)), ((x0 + 11.5, y0 + 11.5), (-.5, 11.5))]:
        fig.add_artist(ConnectionPatch((xa, ya), (xb, yb), "data", "data", axesA=left, axesB=right, linewidth=1.5))
    fig.tight_layout(w_pad=4)
    fig.savefig(out / name, dpi=200)
    plt.close(fig)


def termite(ax, x, y, color, angle=90, size=1.):
    """Head, body and abdomen as three ovals, legs as short lines."""
    d = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))]) * size
    for k, (r, w) in enumerate([(.16, .32), (.14, .26), (.3, .44)]):
        cx, cy = np.array([x, y]) + d * (.3 - .32 * k)
        ax.add_patch(Ellipse((cx, cy), w * size, 2 * r * size, angle=angle - 90, color=color))
    side = np.array([-d[1], d[0]])
    for k in (-.25, 0, .25):
        for s in (-1, 1):
            a = np.array([x, y]) + d * k
            ax.plot(*zip(a, a + side * s * .35 + d * k * .4), color=color, linewidth=1.5)


def turning(name):
    """Slide 7, left: the five forward directions and their chances."""
    w = turn_weights / turn_weights.sum()
    fig, ax = plt.subplots(figsize=(4, 4))
    for i in range(5):
        for j in range(5):
            ax.add_patch(Rectangle((i, j), .96, .96, color=tunnel))
    termite(ax, 2.48, 2.2, red, size=1.1)
    for (dx, dy), (cx, cy), p in [((0, 1), (2, 4), w[0]), ((-1, 1), (0, 4), w[1]), ((1, 1), (4, 4), w[2]),
                                  ((-1, 0), (0, 2), w[3]), ((1, 0), (4, 2), w[4])]:
        ax.add_patch(FancyArrowPatch((2.48 + .55 * dx, 2.6 + .5 * dy), (2.48 + 1.1 * dx, 2.6 + 1.05 * dy),
                                     arrowstyle="-|>", mutation_scale=14, color="#222222", linewidth=1.5))
        ax.text(cx + .48, cy + .48, f"{p:.0%}", ha="center", va="center", color="#C0392B", fontsize=14, weight="bold")
    ax.set_xlim(0, 5); ax.set_ylim(0, 5); ax.set_aspect("equal"); ax.axis("off")
    fig.savefig(out / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def states(name):
    """Slide 7, right: free, digging and carrying, and what moves a termite between them."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    spots = {"Free": ((1.5, 2), red, "walk"), "Digging": ((5, 3.3), orange, "wait T steps"),
             "Carrying": ((5, .7), green, "walk D steps")}
    for label, ((x, y), color, sub) in spots.items():
        ax.add_patch(Circle((x, y), .85, color=color))
        ax.text(x, y + .2, label, ha="center", va="center", color="white", fontsize=17, weight="bold")
        ax.text(x, y - .3, sub, ha="center", va="center", color="white", fontsize=11)
    arrows = [((2.2, 2.6), (4.2, 3.4), .25, "blocked by soil\n→ start digging", (2.6, 3.5)),
              ((5.75, 2.9), (5.75, 1.1), -.5, "done → take soil\n& turn around", (7.2, 2)),
              ((4.2, .5), (2.1, 1.35), -.25, "done → drop soil\n& turn around", (2.6, .3)),
              ((2.35, 1.95), (4.15, 1.0), -.1, "find loose soil\n→ pick it up", (3.6, 1.95))]
    for a, b, bend, text, (tx, ty) in arrows:
        ax.add_patch(FancyArrowPatch(a, b, connectionstyle=f"arc3,rad={bend}", arrowstyle="-|>", mutation_scale=16,
                                     color="#222222", linewidth=1.5))
        ax.text(tx, ty, text, ha="center", va="center", fontsize=10.5)
    ax.set_xlim(0, 8); ax.set_ylim(-.4, 4.4); ax.set_aspect("equal"); ax.axis("off")
    fig.savefig(out / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def encounters(name):
    """Slide 8: red meets blue in a tunnel, and the three things red can do."""
    w = 7
    panels = [("Encounter", "", "Red meets another termite: what does red do?"),
              ("Squeeze past", "$p_p = 0.90$", "Red's head moves onto blue's cell"),
              ("Turn around", "$p_t = 0.05$", "Head and body swap ends"),
              ("Dig to the side", "$p_d = 0.05$", "New branch starts left or right (50/50)")]
    fig, axes = plt.subplots(1, 4, figsize=(13, 2.6))
    for ax, (head, chance, note) in zip(axes, panels):
        for x in range(w):
            for y in (0, 2):
                ax.add_patch(Circle((x, y), .48, color=soil))
        if head == "Dig to the side":
            ax.patches[2 * 3 + 1].set_color(orange)
            ax.add_patch(FancyArrowPatch((3.05, 1.2), (3.05, 1.55), arrowstyle="-|>", mutation_scale=10, color="black"))
        termite(ax, 2.75, 1, red, angle=0, size=.9)
        termite(ax, 4.15, 1, blue, angle=180, size=.9)
        if head == "Encounter":
            ax.text(3.45, 1.3, "?", ha="center", va="center", fontsize=12, weight="bold")
        if head == "Squeeze past":
            ax.add_patch(FancyArrowPatch((2.8, 1.42), (3.9, 1.42), arrowstyle="-|>", mutation_scale=10, color="black"))
        if head == "Turn around":
            ax.add_patch(FancyArrowPatch((3.1, 1.38), (2.3, 1.38), connectionstyle="arc3,rad=.5", arrowstyle="-|>",
                                         mutation_scale=10, color="black"))
        ax.set_title(head + ("\n" + chance if chance else "\n"), fontsize=11, weight="bold")
        ax.text(3, -.95, note, ha="center", fontsize=8.5)
        ax.add_patch(Rectangle((-.5, -.5), w, 3, fill=False, color="#555555", linewidth=1))
        ax.set_xlim(-.6, w - .4); ax.set_ylim(-1.2, 2.6); ax.set_aspect("equal"); ax.axis("off")
    fig.tight_layout()
    fig.savefig(out / name, dpi=200)
    plt.close(fig)


def draw_graph(ax, graph, kinds=True):
    for s, e, k in graph.edges(keys=True):
        p = graph[s][e][k]["pts"]
        ax.plot(p[:, 1], p[:, 0], color="#777777", linewidth=1)
    for node in graph.nodes():
        y, x = graph.nodes[node]["o"]
        deg = graph.degree(node)
        if not kinds:
            color = "#C000C0"
        elif graph.nodes[node].get("chamber_id", 0):
            color = "orange"
        else:
            color = "black" if deg == 1 else "#C000C0"
        ax.plot(x, y, "o", color=color, markersize=3)


def pipeline(name):
    """Slide 11: the network pipeline step by step on the typical slow run (G = 100, N = 9, T = 1000)."""
    grid, cells, seed = typical_grid(1000, .9)
    walls = (~grid).astype(np.uint8)
    sp = 2
    big = lambda a: np.kron(a, np.ones((sp, sp)))
    cleaned = np.sign(ski.morphology.remove_small_objects(ski.measure.label(walls, connectivity=1), max_size=2))
    skeleton = ski.morphology.skeletonize(1 - big(cleaned))
    raw = sa.get_graph(walls, SUPER_PIXEL_SIZE=sp, CLEAN_LOOPS=False, CLEAN_TWO_EDGE_NODE=False)[0]
    graph, _, chambers = sa.get_graph(walls, SUPER_PIXEL_SIZE=sp)
    steps = ["1. Dug structure", "2. Remove lone particles", "3. Skeletonize", "4. Obtain chambers",
             "5. Join nodes", "6. Clean up"]
    fig, axes = plt.subplots(2, 3, figsize=(12, 8.4))
    for ax, step in zip(axes.flat, steps):
        base = cleaned if step != steps[0] else walls
        img = np.where(big(base)[..., None] > 0, bg, pipe_blue)
        if step in steps[3:]:
            img[chambers > 0] = matplotlib.colors.to_rgb(chamber_yellow)
        if step == steps[2]:
            img[skeleton] = (.3, .3, .3)
        ax.imshow(img, interpolation="nearest")
        if step == steps[4]:
            draw_graph(ax, raw, kinds=False)
        if step == steps[5]:
            draw_graph(ax, graph)
        ax.set_title(step, fontsize=13)
        ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(out / name, dpi=200)
    plt.close(fig)
    m = sa.calculate_network_metrics(graph, SUPER_PIXEL_SIZE=sp)
    print(f"{name}: seed {seed}, {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges, "
          f"{m['num_cycles_faces']} faces, meshedness {m['meshedness_coefficient']:.3f}")


def metrics(name):
    """Slides 12-13: a small graph with one face, and the formulas of the measures."""
    g = nx.Graph([(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (1, 5), (5, 6), (2, 7), (7, 8), (8, 9), (3, 10), (10, 11),
                  (11, 12)])
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw=dict(width_ratios=[1, 1.4]))
    nx.draw(g, nx.kamada_kawai_layout(g), ax=left, node_size=40, node_color="#1F77B4", edge_color="black")
    left.set_title(f"n = {g.number_of_nodes()}, e = {g.number_of_edges()}, "
                   f"f = e − n + 1 = {g.number_of_edges() - g.number_of_nodes() + 1}", fontsize=12)
    formulas = [r"Faces (Euler): $f = e - n + 1$", r"Meshedness: $M = f / f_{max} = f / (2n - 5)$",
                r"Betweenness: $B(v_i) = \sum_{s,t} \sigma(v_i)_{s,t} \, / \, \sigma_{s,t}$",
                r"Degree assortativity: $r = \sum_{xy} xy\,(e_{xy} - a_x b_y) \, / \, (\sigma_a \sigma_b)$"]
    for k, f in enumerate(formulas):
        right.text(0, .85 - .24 * k, f, fontsize=15, va="center")
    right.axis("off")
    fig.tight_layout()
    fig.savefig(out / name, dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    out.mkdir(parents=True, exist_ok=True)
    title("model_title.png")
    environment("model_environment.png")
    turning("model_turning.png")
    states("model_states.png")
    encounters("model_encounters.png")
    animations()
    pipeline("model_pipeline.png")
    metrics("model_metrics.png")
