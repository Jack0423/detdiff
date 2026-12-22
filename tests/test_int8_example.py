"""The INT8 case study's analysis script must agree with detdiff (its quantization step needs onnxruntime and is not run in CI)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_calibration_images_are_not_evaluation_images() -> None:
    calibration = json.loads((EXAMPLE / "calibration_ids.json").read_text())["image_ids"]
    assert len(set(calibration)) == 200
    assert not set(calibration) & set(json.loads(FIXTURE.read_text())["image_ids"])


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
        "most_common": [0.5, 4],
    }
