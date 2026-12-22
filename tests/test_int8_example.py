"""The INT8 case study's analysis script must agree with detdiff (its quantization step needs onnxruntime and is not run in CI)."""

from __future__ import annotations

import importlib.util
import json
import random
import subprocess
import sys
import types
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from detdiff.io import Box, Dataset
from detdiff.matching import IOU_THRS_COCO, average_precision

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "yolo_int8"
FIXTURE = ROOT / "tests" / "fixtures" / "coco_val2017_500" / "manifest.json"
pytestmark = pytest.mark.skipif(not EXAMPLE.is_dir(), reason="examples are not shipped in the sdist")


def _png(path: Path, w: int, h: int) -> None:
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + w.to_bytes(4, "big")
        + h.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
        + b"\x00" * 4
        + b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def _analyze() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("int8_analyze", EXAMPLE / "analyze.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _explicit_map(ds: Dataset, dets: list[Box], weight: dict[int, int]) -> float:
    """Reference: really duplicate the images (copies adjacent, in image order) and call detdiff's own COCO AP."""
    ids = [(i, k) for i in sorted(ds.images) for k in range(weight.get(i, 0))]
    gts, copies = (
        [replace(b, image_id=(i, k)) for i, k in ids for b in boxes if b.image_id == i]
        for boxes in (ds.annotations, dets)
    )
    per_class = average_precision(gts, copies, ds.categories, ids, IOU_THRS_COCO)
    vals = [v for aps in per_class.values() for v in aps if v is not None]
    return sum(vals) / len(vals)


def test_reweighted_map_equals_duplicated_images_with_tied_scores() -> None:
    mod = _analyze()
    # One image, TP then FP with the same score, sampled twice: TP FP TP FP, not TP TP FP FP.
    gt = Box(0, 0, 0, 0, 10, 10)
    dets = [Box(0, 0, 0, 0, 10, 10, 0.5), Box(0, 0, 50, 50, 10, 10, 0.5)]
    ds = Dataset(images={0: {}}, categories={0: "a"}, annotations=[gt])
    # precision 1 up to recall 0.5 (51 levels), then 2/3 (50 levels)
    assert mod.weighted_map(mod._match(ds, dets), {0: 2}) == pytest.approx((51 + 50 * 2 / 3) / 101)

    rng = random.Random(0)
    differs = 0
    for _ in range(60):
        images = {i: {} for i in range(5)}
        gts = [Box(i, rng.randrange(3), 40 * k, 0, 20, 20) for i in images for k in range(rng.randrange(1, 4))]
        found = [
            replace(
                g,
                x=g.x + rng.choice([0, 2, 5, 30]),
                category_id=rng.choice([g.category_id, 0]),
                score=rng.choice([0.3, 0.5, 0.7]),
            )
            for g in gts
            for _ in range(rng.randrange(3))
        ]
        ds = Dataset(images=images, categories={0: "a", 1: "b", 2: "c"}, annotations=gts)
        weight = Counter(rng.choices(list(images), k=5))  # some images absent, some repeated
        side = mod._match(ds, found)
        expected = _explicit_map(ds, found, weight)
        assert mod.weighted_map(side, weight) == pytest.approx(expected, abs=1e-12)
        differs += abs(expected - mod.weighted_map(side, dict.fromkeys(images, 1))) > 1e-6
    assert differs > 30  # the weights matter


def test_recall_intervals_use_the_size_buckets_and_vary() -> None:
    limits = [("small", 0.0, 1024.0), ("medium", 1024.0, 9216.0), ("large", 9216.0, None)]
    sides = {31.9: "regressed", 32: "fixed", 95.9: "both_hit", 96: "regressed"}
    images = [{"objects": [{"status": st, "bbox": [0, 0, w, w]}]} for w, st in sides.items()]
    result = {"sizes": [{"bucket": b, "min_area": lo, "max_area": hi} for b, lo, hi in limits], "images": images}
    r = _analyze().recall_intervals(result, 400)
    assert r["small"] == r["large"] == [-100.0, -100.0]  # one object each
    assert r["medium"] == [0.0, 100.0]  # one gained, one unchanged
    lo, hi = r["overall"]
    assert lo < -25 < hi  # the point estimate is -1 of 4


def test_calibration_images_are_not_evaluation_images() -> None:
    calibration = json.loads((EXAMPLE / "calibration_ids.json").read_text())["image_ids"]
    assert len(calibration) == len(set(calibration)) == 200
    evaluation = json.loads(FIXTURE.read_text())["image_ids"]
    assert not set(calibration) & set(evaluation)
    hashes = json.loads((EXAMPLE / "image_sha256.json").read_text())["sha256"]
    assert set(hashes) == {f"{i:012d}.jpg" for i in calibration + evaluation}


def test_analysis_on_a_hand_checked_dataset(tmp_path: Path) -> None:
    images, labels = tmp_path / "ds" / "images" / "val", tmp_path / "ds" / "labels" / "val"
    dirs = [images, labels, tmp_path / "a", tmp_path / "b"]
    for d in dirs:
        d.mkdir(parents=True)
    (tmp_path / "ds" / "names.txt").write_text("cat\n")
    box = "0 0.5 0.5 0.5 0.5"
    for i in range(4):  # baseline finds all four large objects; the candidate finds none (disjoint boxes)
        _png(images / f"{i}.png", 400, 400)
        (labels / f"{i}.txt").write_text(box + "\n")
        (tmp_path / "a" / f"{i}.txt").write_text(f"{box} 0.{i + 5}\n")
        (tmp_path / "b" / f"{i}.txt").write_text("0 0.1 0.1 0.1 0.1 0.5\n")
    cmd = [sys.executable, str(EXAMPLE / "analyze.py"), "--dataset", str(tmp_path / "ds"), "--jobs", "1"]
    cmd += ["--baseline", str(tmp_path / "a"), "--candidate", str(tmp_path / "b")]
    p = subprocess.run(
        [*cmd, "--resamples-ap", "3", "--resamples-recall", "5"], capture_output=True, text=True, check=False
    )
    assert p.returncode == 0, p.stderr
    r = json.loads(p.stdout)
    assert r["ci95_pp"]["map50_95"] == [-100.0, -100.0]
    assert r["ci95_pp"]["recall"]["large"] == r["ci95_pp"]["recall"]["overall"] == [-100.0, -100.0]
    assert r["scores_at_operating_point"]["baseline"]["distinct_scores"] == 4
    assert r["scores_at_operating_point"]["candidate"] == {
        "detections": 4,
        "distinct_scores": 1,
        "most_common": [[0.5, 4]],
    }
