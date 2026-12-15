"""Run the Ultralytics guide's id fix-up snippet verbatim, so the published recipe cannot silently rot."""

from __future__ import annotations

import gzip
import json
import re
import sys
import types
from pathlib import Path

import pytest

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "guides" / "ultralytics.md"
pytestmark = pytest.mark.skipif(not GUIDE.is_file(), reason="guides are not shipped in the sdist")


def _snippet() -> str:
    blocks = re.findall(r"```python\n(.*?)```", GUIDE.read_text(encoding="utf-8"), flags=re.S)
    fixups = [b for b in blocks if "COCO_IDS" in b]
    assert len(fixups) == 1
    return fixups[0]


def _run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, coco_ids: bool) -> list[list[dict]]:
    # JSON is valid YAML; use a json-backed stand-in when PyYAML is not installed.
    try:
        import yaml  # noqa: F401
    except ImportError:
        monkeypatch.setitem(sys.modules, "yaml", types.SimpleNamespace(safe_load=json.load))
    monkeypatch.chdir(tmp_path)
    code = _snippet()  # compiled with optimize=2 below: the guards must survive "python -O"
    if coco_ids:
        code, n = re.subn(r"^COCO_IDS = False", "COCO_IDS = True", code, flags=re.M)
        assert n == 1
    exec(compile(code, str(GUIDE), "exec", optimize=2), {"__name__": "guide_snippet"})
    return [json.loads((tmp_path / f).read_text()) for f in ("baseline_fixed.json", "candidate_fixed.json")]


def _write(tmp_path: Path, gt: dict, names: object, preds: list[dict]) -> None:
    (tmp_path / "instances_val.json").write_text(json.dumps(gt))
    (tmp_path / "your_data.yaml").write_text(json.dumps({"names": names}))
    for name in ("baseline", "candidate"):
        d = tmp_path / "runs" / "detect" / name
        d.mkdir(parents=True)
        (d / "predictions.json").write_text(json.dumps(preds))


@pytest.mark.parametrize(
    "names_yaml",
    ['{"names": ["person", "car"]}', '{"names": {"0": "person", "1": "car"}}', "names:\n  0: person\n  1: car\n"],
)
def test_custom_dataset_remaps_categories_and_numeric_image_ids(tmp_path, monkeypatch, names_yaml):
    if not names_yaml.startswith("{"):
        pytest.importorskip("yaml")  # the dict form needs a real YAML parser
    # GT ids differ from the numeric file stems and from class index + 1: all would look valid unmapped.
    gt = {
        "images": [{"id": 1, "file_name": "images/000123.jpg"}, {"id": 2, "file_name": "000007.jpg"}],
        "categories": [{"id": 3, "name": "car"}, {"id": 1, "name": "person"}],
    }
    preds = [
        {"image_id": 123, "category_id": 2, "bbox": [0, 0, 1, 1], "score": 0.9},
        {"image_id": 7, "category_id": 1, "bbox": [0, 0, 1, 1], "score": 0.8},
    ]
    _write(tmp_path, gt, [], preds)
    (tmp_path / "your_data.yaml").write_text(names_yaml)
    for fixed in _run(tmp_path, monkeypatch, coco_ids=False):
        assert [(p["image_id"], p["category_id"]) for p in fixed] == [(1, 3), (2, 1)]


def test_non_numeric_stems_map_by_name(tmp_path, monkeypatch):
    gt = {"images": [{"id": 5, "file_name": "a/cat_01.png"}], "categories": [{"id": 9, "name": "cat"}]}
    _write(tmp_path, gt, ["cat"], [{"image_id": "cat_01", "category_id": 1, "bbox": [0, 0, 1, 1], "score": 0.5}])
    for fixed in _run(tmp_path, monkeypatch, coco_ids=False):
        assert (fixed[0]["image_id"], fixed[0]["category_id"]) == (5, 9)


def _coco_gt() -> dict:
    with gzip.open(Path(__file__).parent / "fixtures" / "coco_val2017_500" / "gt.json.gz", "rt") as f:
        gt = json.load(f)
    return {"images": gt["images"][:2], "categories": gt["categories"]}


def test_official_coco_ids_are_left_unchanged(tmp_path, monkeypatch):
    # Real COCO GT categories; ids 14 and 90 would be corrupted (or raise) if read as class index + 1.
    gt = _coco_gt()
    names = [c["name"] for c in sorted(gt["categories"], key=lambda c: c["id"])]
    assert len(names) == 80
    img = gt["images"][0]["id"]
    preds = [{"image_id": img, "category_id": cid, "bbox": [0, 0, 1, 1], "score": 0.5} for cid in (1, 14, 90)]
    _write(tmp_path, gt, names, preds)
    for fixed in _run(tmp_path, monkeypatch, coco_ids=True):
        assert fixed == preds


def test_coco_ids_follow_names_into_renumbered_gt(tmp_path, monkeypatch):
    # COCO images with a GT file that numbers categories 1..80: official ids must be translated by name.
    gt = _coco_gt()
    ordered = sorted(gt["categories"], key=lambda c: c["id"])
    names = [c["name"] for c in ordered]
    gt["categories"] = [{"id": i + 1, "name": n} for i, n in enumerate(names)]
    img = gt["images"][1]["id"]
    preds = [{"image_id": img, "category_id": cid, "bbox": [0, 0, 1, 1], "score": 0.5} for cid in (1, 14, 90)]
    _write(tmp_path, gt, names, preds)
    for fixed in _run(tmp_path, monkeypatch, coco_ids=True):
        assert [p["category_id"] for p in fixed] == [1, 13, 80]


def test_duplicate_gt_category_names_fail_loudly(tmp_path, monkeypatch):
    gt = {
        "images": [{"id": 1, "file_name": "1.jpg"}],
        "categories": [{"id": 1, "name": "bat"}, {"id": 2, "name": "bat"}],
    }
    _write(tmp_path, gt, ["bat", "bat"], [{"image_id": 1, "category_id": 1, "bbox": [0, 0, 1, 1], "score": 0.5}])
    with pytest.raises(ValueError, match="duplicate GT category names"):
        _run(tmp_path, monkeypatch, coco_ids=False)


def test_colliding_image_keys_fail_loudly(tmp_path, monkeypatch):
    gt = {
        "images": [{"id": 1, "file_name": "001.jpg"}, {"id": 2, "file_name": "1.jpg"}],
        "categories": [{"id": 1, "name": "bat"}],
    }
    _write(tmp_path, gt, ["bat"], [{"image_id": 1, "category_id": 1, "bbox": [0, 0, 1, 1], "score": 0.5}])
    with pytest.raises(ValueError, match="share the key 1"):
        _run(tmp_path, monkeypatch, coco_ids=False)
