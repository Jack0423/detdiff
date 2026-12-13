"""Generate a small synthetic demo: shapes dataset + two *simulated* models (no real model is involved).

The simulated "candidate" mimics a common quantization story: higher confidence and better recall and tighter boxes on large
objects, but it loses small objects and sometimes calls diamonds squares. Everything is generated from a fixed
seed, so the demo is reproducible and free of third-party licensing.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

CLASSES = {1: "circle", 2: "square", 3: "triangle", 4: "diamond"}
W, H = 320, 240
SMALL = 22


def _shape_svg(cls: int, x: float, y: float, s: float, color: str) -> str:
    cx, cy = x + s / 2, y + s / 2
    if cls == 1:
        return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s / 2:.1f}" fill="{color}"/>'
    if cls == 2:
        return f'<rect x="{x:.1f}" y="{y:.1f}" width="{s:.1f}" height="{s:.1f}" fill="{color}"/>'
    if cls == 3:
        return f'<polygon points="{cx:.1f},{y:.1f} {x + s:.1f},{y + s:.1f} {x:.1f},{y + s:.1f}" fill="{color}"/>'
    return f'<polygon points="{cx:.1f},{y:.1f} {x + s:.1f},{cy:.1f} {cx:.1f},{y + s:.1f} {x:.1f},{cy:.1f}" fill="{color}"/>'


def _jitter(rng: random.Random, b: list[float], amount: float) -> list[float]:
    x, y, w, h = b
    j = amount * max(w, h)
    return [
        round(x + rng.uniform(-j, j), 2),
        round(y + rng.uniform(-j, j), 2),
        round(max(1.0, w + rng.uniform(-j, j)), 2),
        round(max(1.0, h + rng.uniform(-j, j)), 2),
    ]


def build(out_dir: str | Path, n_images: int = 60, seed: int = 7) -> dict[str, Path]:
    out = Path(out_dir)
    img_dir = out / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    images: list[dict[str, Any]] = []
    anns: list[dict[str, Any]] = []
    base: list[dict[str, Any]] = []
    cand: list[dict[str, Any]] = []
    palette = ["#e4572e", "#29335c", "#f3a712", "#669bbc", "#a8c686", "#8e6c8a"]
    for i in range(1, n_images + 1):
        fname = f"scene_{i:03d}.svg"
        images.append({"id": i, "file_name": fname, "width": W, "height": H})
        bg = f"#{rng.randint(225, 245):02x}{rng.randint(225, 245):02x}{rng.randint(225, 245):02x}"
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
            f'<rect width="{W}" height="{H}" fill="{bg}"/>',
        ]
        placed: list[list[float]] = []
        for _ in range(rng.randint(2, 6)):
            for _try in range(30):
                s = rng.uniform(10, SMALL) if rng.random() < 0.25 else rng.uniform(26, 80)
                x, y = rng.uniform(4, W - s - 4), rng.uniform(4, H - s - 4)
                if all(x + s < px or px + ps < x or y + s < py or py + ps < y for px, py, ps, _ in placed):
                    break
            else:
                continue
            cls = rng.randint(1, 4)
            placed.append([x, y, s, cls])
            parts.append(_shape_svg(cls, x, y, s, rng.choice(palette)))
            box = [round(x, 2), round(y, 2), round(s, 2), round(s, 2)]
            anns.append(
                {
                    "id": len(anns) + 1,
                    "image_id": i,
                    "category_id": cls,
                    "bbox": box,
                    "area": round(s * s, 2),
                    "iscrowd": 0,
                }
            )
            # One shared "difficulty" draw makes the two simulated models' errors correlated, like real models.
            u = rng.random()
            small = s < SMALL
            if u < (0.86 if small else 0.9):
                base.append(
                    {
                        "image_id": i,
                        "category_id": cls,
                        "bbox": _jitter(rng, box, 0.06),
                        "score": round(rng.uniform(0.45, 0.95), 3),
                    }
                )
            if u < (0.6 if small else 0.98):
                c_cls = 2 if cls == 4 and rng.random() < 0.25 else cls
                cand.append(
                    {
                        "image_id": i,
                        "category_id": c_cls,
                        "bbox": _jitter(rng, box, 0.06 if small else 0.025),
                        "score": round(min(0.99, rng.uniform(0.5, 0.99)), 3),
                    }
                )
        for preds, p_fp in ((base, 0.35), (cand, 0.3)):
            if rng.random() < p_fp:
                s = rng.uniform(15, 50)
                preds.append(
                    {
                        "image_id": i,
                        "category_id": rng.randint(1, 4),
                        "bbox": [
                            round(rng.uniform(0, W - s), 2),
                            round(rng.uniform(0, H - s), 2),
                            round(s, 2),
                            round(s, 2),
                        ],
                        "score": round(rng.uniform(0.3, 0.7), 3),
                    }
                )
        parts.append("</svg>")
        (img_dir / fname).write_text("\n".join(parts), encoding="utf-8")
    gt = {
        "info": {"description": "VisionDiff synthetic shapes demo (CC0)"},
        "images": images,
        "annotations": anns,
        "categories": [{"id": k, "name": v} for k, v in CLASSES.items()],
    }
    paths = {
        "gt": out / "gt.json",
        "baseline": out / "baseline.json",
        "candidate": out / "candidate.json",
        "images": img_dir,
    }
    for key, obj in (("gt", gt), ("baseline", base), ("candidate", cand)):
        paths[key].write_text(json.dumps(obj, indent=1), encoding="utf-8")
    return paths
