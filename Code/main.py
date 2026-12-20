import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw

from ant_rules import simulate
from helpers import air, count_cells, count_tips, make_world

here = Path(__file__).resolve().parent

# Colors for soil, tunnel, soil pile, then free, digging and carrying termites.
palette = [(142, 93, 51), (237, 230, 213), (209, 177, 129),
           (155, 44, 47), (235, 145, 44), (49, 128, 84), (38, 43, 44), (255, 255, 255)]


def growth_curve(dug_at, steps, every):
    # Cells dug by each recorded step.
    times = np.sort(dug_at[dug_at >= 0])
    record = np.arange(0, steps + 1, every)
    return record, np.searchsorted(times, record, side="right")


def save_pattern_figure(results, path, passing, deposit):
    columns = min(2, len(results))
    rows = (len(results) + columns - 1) // columns
    fig, axes = plt.subplots(rows, columns, figsize=(4.4 * columns, 4.6 * rows), squeeze=False)
    colors = np.array(palette[:3]) / 255
    for ax, r in zip(axes.flat, results):
        pixels = np.where(r["world"] == air, 1, 0)
        pixels[(r["piles"] > 0) & (r["world"] == air)] = 2
        ax.imshow(colors[pixels], interpolation="nearest")
        ax.set_title(f"N = {r['n']}: {r['cells']} cells, {r['tips']} tips, {r['steps']:,} steps", fontsize=10)
        ax.set_xticks([])
        ax.set_yticks([])
    for ax in axes.flat[len(results):]:
        ax.axis("off")
    fig.suptitle(f"Seo et al. 2018 termite tunnels, P = {passing:g}, D = {deposit}")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_growth_figure(results, path, every):
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    shades = ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"]
    for k, r in enumerate(results):
        record, cells = growth_curve(r["dug_at"], r["steps"], every)
        ax.plot(record / 1000, cells, color=shades[k % len(shades)], linewidth=2, label=f"N = {r['n']}")
    ax.set(xlabel="Model steps (thousands)", ylabel="Excavated cells", ylim=(0, None),
           title="Tunnel growth until a tunnel reaches the edge")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_animation(r, path):
    # Up to 120 frames, the paper has no physical time for a step.
    flat = [v for color in palette for v in color]
    flat += [0] * (768 - len(flat))
    nest = (r["world"] == air) & (r["dug_at"] < 0)
    header, scale = 6, 5
    frames = []
    for index in np.linspace(0, len(r["frame_steps"]) - 1, min(120, len(r["frame_steps"]))).astype(int):
        step = r["frame_steps"][index]
        pixels = np.zeros(r["world"].shape, np.uint8)
        pixels[nest | ((r["dug_at"] >= 0) & (r["dug_at"] <= step))] = 1
        for x, y, state in r["frame_ants"][index]:
            pixels[y, x] = 3 + state
        image = Image.fromarray(np.pad(pixels, ((header, 0), (0, 0)), constant_values=6), mode="P")
        image = image.resize((image.width * scale, image.height * scale), Image.NEAREST)
        image.putpalette(flat)
        dug = int(np.count_nonzero((r["dug_at"] >= 0) & (r["dug_at"] <= step)))
        ImageDraw.Draw(image).text((8, 9), f"N = {r['n']} | step {step:,} | {dug} cells dug", fill=7)
        frames.append(image)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=90, loop=0)


def main():
    parser = argparse.ArgumentParser(description="Run the Seo et al. 2018 termite tunnel model.")
    parser.add_argument("--ants", type=int, default=None, help="one N, default compares 3, 5, 7 and 9")
    parser.add_argument("--steps", type=int, default=400000, help="step limit, runs also stop at the edge")
    parser.add_argument("--seed", type=int, default=20261109)
    parser.add_argument("--passing", type=float, default=0.9, help="the paper's P")
    parser.add_argument("--deposit", type=int, default=30, help="the paper's D, in cells")
    parser.add_argument("--frame-every", type=int, default=1000)
    args = parser.parse_args()
    
    turn_weights = np.array([.9, .25, .25, .05, .05]) # 
    p_turn = (1-args.passing)/2
    dig_time = 960 # The paper doesn't give this, we picked it by comparing with its Fig. 5.

    for folder in ("figures", "animations"):
        (here / folder).mkdir(exist_ok=True)
    populations = [args.ants] if args.ants else [3, 5, 7, 9]
    results = []
    for n in populations:
        # Same seeds as our CNN data script (not in this repo), so run N here is its sample 0.
        sim_args = (n, turn_weights, p_turn, args.passing, args.deposit, dig_time)
        world, dug_at, piles, steps, frame_steps, frame_ants = simulate(
            make_world(), args.steps, args.seed + n * 100000, sim_args,
            args.frame_every)
        open_cells = world == air
        r = dict(n=n, world=world, dug_at=dug_at, piles=piles, steps=steps, frame_steps=frame_steps,
                 frame_ants=frame_ants, cells=count_cells(open_cells), tips=count_tips(open_cells))
        results.append(r)
        record, cells = growth_curve(dug_at, steps, 1000)
        with open(here.parent / "Results" / "runs" / f"seo2018_N{n}_curve.csv", "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(("step", "excavated_cells"))
            writer.writerows(zip(record, cells))
        print(f"N={n}: {r['cells']} cells, {r['tips']} tips, {steps:,} steps")

    stem = "seo2018_tunnel_pattern_comparison" if len(results) > 1 else f"seo2018_N{populations[0]}_tunnel_pattern"
    save_pattern_figure(results, here / "figures" / f"{stem}.png", args.passing, args.deposit)
    save_growth_figure(results, here / "figures" / "seo2018_excavation_curves.png", 1000)
    gif = [r for r in results if r["n"] == 5] or results
    save_animation(gif[0], here / "animations" / f"seo2018_N{gif[0]['n']}_animation.gif")
    print(f"Saved figures to {here / 'figures'} and the animation to {here / 'animations'}")


if __name__ == "__main__":
    main()
