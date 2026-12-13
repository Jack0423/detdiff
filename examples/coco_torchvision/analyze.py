"""Turn the case-study predictions into the numbers quoted in docs/case-studies/torchvision-mobilenet-800-vs-320.md.

Runs the real `detdiff compare` CLI at several score thresholds, then adds a paired image-level bootstrap for the
aggregate deltas (detdiff itself reports point estimates only). Needs only detdiff (no torch).

    python analyze.py --data out --out analysis
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import random
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from detdiff.io import load_ground_truth, load_predictions
from detdiff.matching import average_precision

THRESHOLDS = [0.5 + 0.05 * i for i in range(10)]


def compare(data: Path, out: Path, conf: float, extra: list[str]) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    tag = f"conf{conf:g}"
    cmd = [
        sys.executable,
        "-m",
        "detdiff",
        "compare",
        "--gt",
        str(data / "gt.json"),
        "--baseline",
        str(data / "baseline_800.json"),
        "--candidate",
        str(data / "candidate_320.json"),
        "--conf",
        str(conf),
        "--json",
        str(out / f"result_{tag}.json"),
        *extra,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if p.returncode not in (0, 1):
        raise SystemExit(p.stderr)
    (out / f"terminal_{tag}.txt").write_text(p.stdout)
    return json.loads((out / f"result_{tag}.json").read_text())


def mean_ap(gts, dets, cats, imgs) -> float:
    per_cat = average_precision(gts, dets, cats, imgs, THRESHOLDS)
    vals = [sum(v) / len(v) for v in per_cat.values() if v and all(x is not None for x in v)]
    return sum(vals) / len(vals)


def bootstrap(data: Path, result: dict, n_ap: int, n_recall: int, seed: int) -> dict:
    rng = random.Random(seed)
    ds = load_ground_truth(data / "gt.json")
    base = load_predictions(data / "baseline_800.json", ds, "baseline")
    cand = load_predictions(data / "candidate_320.json", ds, "candidate")
    img_ids = sorted(ds.images)
    by_img = {k: defaultdict(list) for k in ("gt", "b", "c")}
    for key, boxes in (("gt", ds.annotations), ("b", base), ("c", cand)):
        for bx in boxes:
            by_img[key][bx.image_id].append(bx)
    cats = list(ds.categories)

    # Recall delta at the operating point: resample images, using detdiff's own per-image TP counts.
    per_img = {im["id"]: im for im in result["images"]}
    gt_n = {i: sum(1 for g in by_img["gt"][i] if not g.iscrowd) for i in img_ids}
    rec = []
    for _ in range(n_recall):
        s = [rng.choice(img_ids) for _ in img_ids]
        n = sum(gt_n[i] for i in s)
        bt = sum(per_img[i]["base"]["tp"] if i in per_img else 0 for i in s)
        ct = sum(per_img[i]["cand"]["tp"] if i in per_img else 0 for i in s)
        rec.append((ct - bt) / n)

    # mAP@50:95 delta: resample images (duplicates get distinct ids) and recompute COCO AP for both models.
    aps = []
    for _ in range(n_ap):
        s = [rng.choice(img_ids) for _ in img_ids]
        g, b, c, ids = [], [], [], []
        for k, i in enumerate(s):
            nid = (k, i)
            ids.append(nid)
            g += [dataclasses.replace(x, image_id=nid) for x in by_img["gt"][i]]
            b += [dataclasses.replace(x, image_id=nid) for x in by_img["b"][i]]
            c += [dataclasses.replace(x, image_id=nid) for x in by_img["c"][i]]
        aps.append(mean_ap(g, c, cats, ids) - mean_ap(g, b, cats, ids))

    def ci(xs: list[float]) -> list[float]:
        xs = sorted(xs)
        return [round(xs[int(0.025 * len(xs))], 4), round(xs[int(0.975 * len(xs)) - 1], 4)]

    return {
        "method": "paired image-level bootstrap, 95% percentile interval",
        "seed": seed,
        "delta_recall": {"resamples": n_recall, "ci95": ci(rec)},
        "delta_map50_95": {"resamples": n_ap, "ci95": ci(aps)},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("out"))
    ap.add_argument("--out", type=Path, default=Path("analysis"))
    ap.add_argument("--images", type=Path, help="val2017 image folder, for a local-only HTML report")
    ap.add_argument("--bootstrap-ap", type=int, default=200)
    ap.add_argument("--bootstrap-recall", type=int, default=2000)
    a = ap.parse_args()
    extra = ["--markdown", str(a.out / "summary.md"), "--report", str(a.out / "report.html")]
    if a.images:
        extra += ["--images", str(a.images)]
    main_res = compare(a.data, a.out, 0.5, extra)
    sens = {}
    for conf in (0.25, 0.5, 0.7):
        r = main_res if conf == 0.5 else compare(a.data, a.out, conf, [])
        o = r["overall"]
        sens[str(conf)] = {
            k: o[k]
            for k in (
                "base_recall",
                "cand_recall",
                "base_precision",
                "cand_precision",
                "fixed",
                "regressed",
                "new_fp",
                "removed_fp",
            )
        }
    summary = {
        "operating_point": main_res["settings"],
        "counts": main_res["counts"],
        "overall": main_res["overall"],
        "sizes": main_res["sizes"],
        "classes": sorted(
            (
                {
                    k: c[k]
                    for k in ("name", "gt", "base_tp", "cand_tp", "fixed", "regressed", "new_fp", "base_ap", "cand_ap")
                }
                for c in main_res["classes"]
                if c["gt"]
            ),
            key=lambda c: c["cand_tp"] - c["base_tp"],
        ),
        "sensitivity": sens,
        "bootstrap": bootstrap(a.data, main_res, a.bootstrap_ap, a.bootstrap_recall, seed=0),
        "run_meta": json.loads((a.data / "run_meta.json").read_text()),
    }
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: summary[k] for k in ("overall", "bootstrap", "sensitivity")}, indent=1))


if __name__ == "__main__":
    main()
