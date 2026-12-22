"""Uncertainty and score granularity for the INT8 case study (detdiff itself reports point estimates only).

python analyze.py --dataset work/dataset --baseline runs/detect/fp32/labels --candidate runs/detect/int8_head/labels
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path

from detdiff.io import Box, Dataset
from detdiff.matching import IOU_THRS_COCO, REC_THRS, group, match_image
from detdiff.yolo import load_names, load_yolo

Side = list  # per class: (GT count per image, per IoU threshold [(image, [is TP, ...]), ...])
_sides: list[Side] = []
_ids: list = []


def _load(dataset: Path, baseline: Path, candidate: Path) -> tuple[Dataset, list[list[Box]]]:
    preds = [("baseline", baseline), ("candidate", candidate)]
    ds, loaded, _ = load_yolo(
        dataset / "labels" / "val", preds, dataset / "images" / "val", load_names(dataset / "names.txt")
    )
    return ds, loaded


def _match(ds: Dataset, dets: list[Box]) -> Side:
    """Match once per class: GT count per image, and per IoU threshold the detections by score, as
    runs of equal score within one image."""
    gt_g, dt_g = group(ds.annotations), group(dets)
    out = []
    for cat in ds.categories:
        npos = {i: len(gt_g[(i, cat)]) for i in ds.images if (i, cat) in gt_g}
        imgs = [i for i in sorted(ds.images) if (i, cat) in dt_g]
        ranked = []
        for thr in IOU_THRS_COCO:
            pairs = ((i, m) for i in imgs for m in match_image(gt_g.get((i, cat), []), dt_g[(i, cat)], thr))
            ms = [(m.det.score, i, m.kind == "tp") for i, m in pairs]
            runs = groupby(sorted(ms, key=lambda m: -m[0]), key=lambda m: m[:2])
            ranked.append([(i, [tp for _, _, tp in run]) for (_, i), run in runs])
        out.append((npos, ranked))
    return out


def weighted_map(side: Side, weight: dict) -> float:
    """COCO mAP@50:95 where image i counts weight[i] times (matching within an image does not depend on the sample).

    Same result as really duplicating the images, with the copies of an image next to each other in the image order: COCO
    sorts stably, so each copy keeps the order of its equal-score detections (common for INT8 scores)."""
    vals = []
    for npos_by_img, ranked in side:
        npos = sum(n * weight.get(i, 0) for i, n in npos_by_img.items())
        if not npos:
            continue
        for dets in ranked:
            tp = n = 0
            curve = []  # (recall, precision) after each TP; precision only drops in between
            for i, run in dets:
                for _ in range(weight.get(i, 0)):
                    for is_tp in run:
                        n += 1
                        if is_tp:
                            tp += 1
                            curve.append((tp / npos, tp / n))
            best, total, k = 0.0, 0.0, len(curve) - 1
            for r in reversed(REC_THRS):  # interpolated precision: the best at any recall >= r
                while k >= 0 and curve[k][0] >= r:
                    best = max(best, curve[k][1])
                    k -= 1
                total += best
            vals.append(total / len(REC_THRS))
    return sum(vals) / len(vals)


def _init(*paths: Path) -> None:
    ds, loaded = _load(*paths)
    _ids[:] = sorted(ds.images)
    _sides[:] = [_match(ds, dets) for dets in loaded]


def _ap_delta(seed: int) -> float:
    weight = Counter(random.Random(seed).choices(_ids, k=len(_ids)))
    return weighted_map(_sides[1], weight) - weighted_map(_sides[0], weight)


def ci95(xs: list[float]) -> list[float]:
    xs = sorted(xs)
    return [round(100 * xs[int(0.025 * len(xs))], 2), round(100 * xs[int(0.975 * len(xs)) - 1], 2)]


def recall_intervals(result: dict, n: int) -> dict[str, list[float]]:
    """Paired image-level bootstrap of the recall change in percentage points, overall and by box area."""
    limits = {b["bucket"]: (b["min_area"], b["max_area"] or float("inf")) for b in result["sizes"]}
    limits["overall"] = (0.0, float("inf"))
    out = {}
    for name, (lo, hi) in limits.items():
        rows = []
        for im in result["images"]:
            objs = [o["status"] for o in im["objects"] if lo <= o["bbox"][2] * o["bbox"][3] < hi]
            rows.append((len(objs), objs.count("fixed") - objs.count("regressed")))
        if not any(g for g, _ in rows):
            continue  # no object of this size
        rng = random.Random(0)
        deltas = []
        for _ in range(n):
            s = rng.choices(rows, k=len(rows))
            if total := sum(g for g, _ in s):
                deltas.append(sum(d for _, d in s) / total)
        if deltas:
            out[name] = ci95(deltas)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    for name in ("dataset", "baseline", "candidate"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    ap.add_argument("--resamples-ap", type=int, default=200)
    ap.add_argument("--resamples-recall", type=int, default=2000)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    if min(a.resamples_ap, a.resamples_recall, a.jobs) < 1:
        ap.error("--resamples-ap, --resamples-recall and --jobs must be positive")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "result.json"
        cmd = [sys.executable, "-m", "detdiff", "compare", "--gt", a.dataset / "labels" / "val"]
        cmd += ["--images", a.dataset / "images" / "val", "--names", a.dataset / "names.txt"]
        cmd += ["--baseline", a.baseline, "--candidate", a.candidate, "--json", out, "--report", ""]
        subprocess.run([str(c) for c in cmd], check=True, stdout=subprocess.DEVNULL)
        result = json.loads(out.read_text())
    paths = (a.dataset, a.baseline, a.candidate)
    with ProcessPoolExecutor(a.jobs, initializer=_init, initargs=paths) as pool:
        ap_deltas = list(pool.map(_ap_delta, range(a.resamples_ap)))
    ds, loaded = _load(*paths)
    scores = {}
    for name, key, boxes in zip(("baseline", "candidate"), ("base_ap", "cand_ap"), loaded):
        # The reweighted mAP without resampling must be detdiff's own mAP.
        if abs(weighted_map(_match(ds, boxes), dict.fromkeys(ds.images, 1)) - result["overall"][key]) > 1e-9:
            raise SystemExit(f"{name}: mAP does not match detdiff")
        kept = [b.score for b in boxes if b.score >= result["settings"]["conf"]]
        top = Counter(kept).most_common(1)  # [(score, count)], empty without detections
        scores[name] = {"detections": len(kept), "distinct_scores": len(set(kept)), "most_common": top}
    summary = {
        "ci95_pp": {"map50_95": ci95(ap_deltas), "recall": recall_intervals(result, a.resamples_recall)},
        "scores_at_operating_point": scores,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
