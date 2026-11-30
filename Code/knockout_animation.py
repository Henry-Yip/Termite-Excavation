"""Knockout test as an animation: the same termites dig with and without forks beside busy tunnel ends.

P = 1, dig time 1000, N = 9, 100 x 100 grid, seed 9 of sweep_busy_forks.py (cells and loops close to the medians of
its 100 seeds in both settings). Both runs are replayed with the termites recorded and shown on one clock, with the
cells dug and graph_pipeline's loops counted as they grow.

Saves sweep_figures/slides/knockout_animation.gif and its last frame as knockout_animation_end.png (for the PDF).
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ant_rules import simulate
from helpers import air, count_cells
from main import palette
from sensitivity_analysis_sweep import base_seed, baseline, max_steps, p_turn_of, world_template
from sweep_dig_time import calculate_network_metrics, get_graph, grid_size

here = Path(__file__).resolve().parent
out = here / "sweep_figures" / "slides"
n_ants, dig_time, p_pass, seed = 9, 1000, 1., 9
n_frames, frame_ms, hold_ms = 110, 80, 3500
scale, gap, top, bottom = 6, 50, 84, 150   # px per cell, between panels, above and below them
on_color, off_color, termite_color = (26, 91, 176), (107, 114, 128), (176, 58, 46)   # as in the knockout chart
ink, ink_soft = (17, 17, 17), (85, 85, 85)
fonts = "/System/Library/Fonts/Supplemental/"


def font(size, bold=False):
    return ImageFont.truetype(fonts + ("Arial Bold.ttf" if bold else "Arial.ttf"), size)


def replay(forks):
    sim_args = (n_ants, np.array(baseline["turn_weights"], dtype=np.float64), p_turn_of(p_pass), p_pass,
                baseline["deposit_dist"], dig_time)
    template = world_template(grid_size)
    _, dug_at, _, steps, frame_steps, frame_ants = simulate(template.copy(), max_steps,
                                                           base_seed + n_ants * 100000 + seed, sim_args, 100, forks)
    return dict(nest=template == air, dug_at=dug_at, steps=steps, frame_steps=frame_steps, frame_ants=frame_ants)


def loops(open_cells):
    graph = get_graph((~open_cells).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0]
    return int(calculate_network_metrics(graph, SUPER_PIXEL_SIZE=2)["num_cycles_faces"])


def state_at(run, step):
    """Open cells, cells being dug and termite positions at one step (the run's last step once it has ended)."""
    step = min(step, run["steps"])
    dug_at = run["dug_at"]
    open_cells = run["nest"] | ((dug_at >= 0) & (dug_at <= step))
    busy = (dug_at > step) & (dug_at - dig_time < step)   # digging takes dig_time steps
    k = np.searchsorted(run["frame_steps"], step, side="right") - 1
    return open_cells, busy, run["frame_ants"][k]


def panel(open_cells, busy, ants):
    pixels = np.where(open_cells[..., None], palette[1], palette[0]).astype(np.uint8)
    pixels[busy] = palette[2]
    image = Image.fromarray(pixels).resize((grid_size * scale,) * 2, Image.NEAREST)
    draw = ImageDraw.Draw(image)
    for x, y, _ in ants:
        cx, cy = (x + .5) * scale, (y + .5) * scale
        draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=termite_color, outline=(255, 255, 255), width=2)
    return image


def frame(runs, step, last):
    width = 2 * grid_size * scale + gap
    image = Image.new("RGB", (width, top + grid_size * scale + bottom), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    for k, (run, title, color) in enumerate(zip(runs, ("Model as it is", "Busy-end forks off"),
                                                (on_color, off_color))):
        x0 = k * (grid_size * scale + gap)
        open_cells, busy, ants = state_at(run, step)
        image.paste(panel(open_cells, busy, ants), (x0, top))
        draw.text((x0 + grid_size * scale / 2, top / 2), title, font=font(44, True), fill=color, anchor="mm")
        cells, n_loops = count_cells(open_cells), loops(open_cells)
        draw.text((x0 + grid_size * scale / 2, top + grid_size * scale + 40),
                  f"{cells} cells dug, {n_loops} face{'' if n_loops == 1 else 's'}", font=font(40, last), fill=ink,
                  anchor="mm")
        run.setdefault("counts", []).append((cells, n_loops))
    # Key on the left, clock on the right.
    y = top + grid_size * scale + 115
    draw.ellipse((4, y - 12, 28, y + 12), fill=termite_color)
    draw.text((38, y), "Termite", font=font(32), fill=ink_soft, anchor="lm")
    draw.rectangle((200, y - 12, 224, y + 12), fill=palette[2], outline=palette[0])
    draw.text((234, y), "Cell being dug", font=font(32), fill=ink_soft, anchor="lm")
    draw.text((width - 4, y), f"Step {step:,}", font=font(32), fill=ink_soft, anchor="rm")
    return image


def main():
    runs = [replay(True), replay(False)]
    end = max(r["steps"] for r in runs)
    steps = np.linspace(0, end, n_frames).astype(int)
    frames = [frame(runs, int(s), k == n_frames - 1) for k, s in enumerate(steps)]
    for r, forks in zip(runs, (True, False)):
        print(f"busy forks {'on' if forks else 'off'}: {r['steps']:,} steps, ends on {r['counts'][-1][0]} cells, "
              f"{r['counts'][-1][1]} loops")
    # One palette for every frame, so the colours don't flicker.
    shared = frames[-1].convert("P", palette=Image.ADAPTIVE, colors=96)
    gif = [f.quantize(palette=shared, dither=Image.Dither.NONE) for f in frames]
    out.mkdir(parents=True, exist_ok=True)
    gif[0].save(out / "knockout_animation.gif", save_all=True, append_images=gif[1:],
                duration=[frame_ms] * (n_frames - 1) + [hold_ms], loop=0)
    frames[-1].save(out / "knockout_animation_end.png")
    print(f"Saved {(out / 'knockout_animation.gif').relative_to(here)}")


if __name__ == "__main__":
    main()
