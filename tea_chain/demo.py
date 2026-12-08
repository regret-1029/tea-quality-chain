"""Deterministic demo: generate synthetic sample images and run a full
5-stage inspection on them.

Everything is seeded (``DEMO_SEED = 20261207``), so the demo produces
the same images, scores and reports on every machine. Images are drawn
directly into pixel arrays — no Pillow needed — and saved as PNG when
Pillow is available, otherwise as PPM.
"""

from __future__ import annotations

import math
import os
import random

from tea_chain import image as image_mod
from tea_chain.image import ImageData
from tea_chain.ledger import append_record, verify
from tea_chain.models import Batch
from tea_chain.report import render_json, render_markdown
from tea_chain.stages import STAGE_NAMES, inspect_all

DEMO_SEED = 20261207
DEMO_BATCH_ID = "DEMO-2026-1207-01"
WIDTH, HEIGHT = 240, 180


def _draw_ellipse(pixels: list[list[tuple[int, int, int]]],
                  cx: float, cy: float, rx: float, ry: float, angle: float,
                  color: tuple[int, int, int], rng: random.Random,
                  jitter: int = 12) -> None:
    """Fill a rotated ellipse into the pixel grid, with per-pixel jitter."""
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    h, w = len(pixels), len(pixels[0])
    x0, x1 = max(0, int(cx - rx - 1)), min(w, int(cx + rx + 2))
    y0, y1 = max(0, int(cy - ry - 1)), min(h, int(cy + ry + 2))
    for y in range(y0, y1):
        for x in range(x0, x1):
            dx, dy = x - cx, y - cy
            ex = dx * cos_a + dy * sin_a
            ey = -dx * sin_a + dy * cos_a
            if (ex / rx) ** 2 + (ey / ry) ** 2 <= 1.0:
                j = lambda c: max(0, min(255, c + rng.randint(-jitter, jitter)))
                pixels[y][x] = (j(color[0]), j(color[1]), j(color[2]))


def _blank(bg: tuple[int, int, int]) -> list[list[tuple[int, int, int]]]:
    return [[bg for _ in range(WIDTH)] for _ in range(HEIGHT)]


def _flatten(grid: list[list[tuple[int, int, int]]]) -> ImageData:
    return ImageData(width=WIDTH, height=HEIGHT,
                     pixels=[px for row in grid for px in row])


def make_cultivation(rng: random.Random) -> ImageData:
    """Canopy: dense small green leaves over dark soil."""
    grid = _blank((58, 44, 30))
    for _ in range(170):
        cx, cy = rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT)
        color = (rng.randint(30, 60), rng.randint(120, 165), rng.randint(35, 70))
        _draw_ellipse(grid, cx, cy, rng.uniform(10, 22), rng.uniform(5, 10),
                      rng.uniform(0, math.pi), color, rng)
    return _flatten(grid)


def make_harvest(rng: random.Random) -> ImageData:
    """Fresh pick: large tender bright-green leaves on a white tray."""
    grid = _blank((245, 245, 240))
    for _ in range(48):
        cx, cy = rng.uniform(15, WIDTH - 15), rng.uniform(15, HEIGHT - 15)
        color = (rng.randint(70, 100), rng.randint(165, 200), rng.randint(60, 90))
        _draw_ellipse(grid, cx, cy, rng.uniform(22, 34), rng.uniform(10, 16),
                      rng.uniform(0, math.pi), color, rng)
    return _flatten(grid)


def make_processing(rng: random.Random) -> ImageData:
    """Dried leaf: darker, curled, slightly brown-green strips on white."""
    grid = _blank((242, 242, 238))
    for _ in range(60):
        cx, cy = rng.uniform(10, WIDTH - 10), rng.uniform(10, HEIGHT - 10)
        color = (rng.randint(85, 115), rng.randint(105, 135), rng.randint(45, 70))
        _draw_ellipse(grid, cx, cy, rng.uniform(12, 22), rng.uniform(3, 5),
                      rng.uniform(0, math.pi), color, rng)
    return _flatten(grid)


def make_packaging(rng: random.Random) -> ImageData:
    """Sealed pack: a mid-green box filling most of the frame, pale label."""
    grid = _blank((238, 238, 235))
    for y in range(20, HEIGHT - 20):
        for x in range(15, WIDTH - 15):
            j = rng.randint(-8, 8)
            grid[y][x] = (52 + j, 118 + j, 66 + j)
    for y in range(55, 125):
        for x in range(70, WIDTH - 70):
            grid[y][x] = (240, 238, 225)  # label
    for y in range(70, 78):  # label text bars
        for x in range(85, WIDTH - 85):
            grid[y][x] = (40, 40, 40)
    for y in range(88, 96):
        for x in range(85, WIDTH - 105):
            grid[y][x] = (40, 40, 40)
    return _flatten(grid)


GENERATORS = {
    "cultivation": make_cultivation,
    "harvest": make_harvest,
    "processing": make_processing,
    "packaging": make_packaging,
}


def save_image(img: ImageData, path: str) -> str:
    """Save as PNG with Pillow when available, else PPM. Returns the path."""
    try:
        from PIL import Image
        pil = Image.new("RGB", (img.width, img.height))
        pil.putdata(img.pixels)
        pil.save(path)
        return path
    except ImportError:
        ppm_path = os.path.splitext(path)[0] + ".ppm"
        image_mod.save_ppm(img, ppm_path)
        return ppm_path


def run_demo(out_dir: str = "demo_samples", batch_id: str = DEMO_BATCH_ID,
             verbose: bool = True) -> Batch:
    """Generate the four sample images, inspect all five stages, write the
    ledger and the JSON + Markdown reports. Returns the finished batch."""
    rng = random.Random(DEMO_SEED)
    os.makedirs(out_dir, exist_ok=True)
    ledger_path = os.path.join(out_dir, "ledger.jsonl")

    batch = Batch(batch_id=batch_id, origin="云南 · 普洱 (demo)",
                  cultivar="大叶种 (demo)", harvest_date="2026-12-07")
    features_by_stage: dict[str, dict] = {}
    image_paths: dict[str, str] = {}
    for stage in ("cultivation", "harvest", "processing", "packaging"):
        img = GENERATORS[stage](rng)
        path = save_image(img, os.path.join(out_dir, f"{stage}.png"))
        image_paths[stage] = path
        features_by_stage[stage] = image_mod.extract_features(img)

    results = inspect_all(features_by_stage, context={}, image_paths=image_paths)
    # Traceability is inspected after the ledger exists, so it can verify it.
    image_results = [r for r in results if r.stage != "traceability"]
    for result in image_results:
        batch.add_result(result)
        append_record(ledger_path, batch.batch_id, result.stage,
                      result.score, result.grade.value, result.findings)
    ledger_ok, problems = verify(ledger_path)
    context = {"batch_id": batch.batch_id, "origin": batch.origin,
               "cultivar": batch.cultivar, "harvest_date": batch.harvest_date,
               "ledger_ok": ledger_ok}
    trace = inspect_all({}, context=context)
    trace_result = trace[0]
    batch.add_result(trace_result)
    append_record(ledger_path, batch.batch_id, trace_result.stage,
                  trace_result.score, trace_result.grade.value,
                  trace_result.findings)

    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as fh:
        fh.write(render_json(batch))
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(render_markdown(batch))

    if verbose:
        print(f"batch: {batch.batch_id}")
        for result in batch.results:
            print(f"  {result.stage:<13} {result.score:6.2f}  {result.grade.value}")
        print(f"overall: {batch.overall_grade.value} "
              f"({batch.overall_score:.2f}/100) "
              f"{'PASS' if batch.passed else 'REJECT'}")
        print(f"ledger: {ledger_path} "
              f"({'verified OK' if ledger_ok else 'FAILED: ' + '; '.join(problems)})")
        print(f"images + reports in: {out_dir}/")
    return batch


if __name__ == "__main__":
    run_demo()
