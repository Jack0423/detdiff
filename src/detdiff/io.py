"""Loading and validating COCO-style ground truth and detection results."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class InputError(ValueError):
    """Raised for invalid user input (maps to CLI exit code 2)."""


@dataclass(frozen=True)
class Box:
    """An axis-aligned box in COCO ``[x, y, w, h]`` pixel format."""

    image_id: Any
    category_id: Any
    x: float
    y: float
    w: float
    h: float
    score: float = 1.0
    iscrowd: bool = False
    uid: int = -1  # stable index within its source file
    ignore: bool = False  # COCO "gtIgnore": crowd, or GT area outside COCO's "all" range
    gt_area: float | None = None  # the annotation's "area" field (segment area), used for size buckets

    def __post_init__(self) -> None:
        if self.iscrowd and not self.ignore:
            object.__setattr__(self, "ignore", True)

    @property
    def area(self) -> float:
        return self.w * self.h

    @property
    def size_area(self) -> float:
        """Area used for size buckets: the GT "area" field when given (as COCOeval), else the box area."""
        return self.gt_area if self.gt_area is not None else self.area

    def as_list(self) -> list[float]:
        return [round(self.x, 2), round(self.y, 2), round(self.w, 2), round(self.h, 2)]


@dataclass
class Dataset:
    images: dict[Any, dict[str, Any]] = field(default_factory=dict)
    categories: dict[Any, str] = field(default_factory=dict)
    annotations: list[Box] = field(default_factory=list)
    has_gt: bool = True
    class_indices: bool = False  # ids are class indices on both sides by construction (YOLO txt): no remap advice


def _read_json(path: str | Path) -> Any:
    p = Path(path)
    if not p.is_file():
        raise InputError(f"file not found: {p}")
    try:
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise InputError(f"{p}: invalid JSON ({e})") from e
    except UnicodeDecodeError as e:
        raise InputError(f"{p}: not UTF-8 text") from e


def _num(v: Any, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise InputError(f"{what} must be a number, got {v!r}")
    try:
        f = float(v)
    except OverflowError as e:
        raise InputError(f"{what} is out of range") from e
    if not math.isfinite(f):
        raise InputError(f"{what} must be finite, got {v!r}")
    return f


def _bbox(raw: Any, where: str) -> tuple[float, float, float, float]:
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        raise InputError(f"{where}: 'bbox' must be [x, y, w, h]")
    x, y, w, h = (_num(v, f"{where}: bbox value") for v in raw)
    if w < 0 or h < 0:
        raise InputError(f"{where}: bbox width/height must be >= 0, got {raw!r}")
    return x, y, w, h


def _opt_size(v: Any, what: str) -> float | None:
    if v is None:
        return None
    f = _num(v, what)
    if f < 0:
        raise InputError(f"{what} must be >= 0")
    return f


COCO_AREA_MAX = 1e10  # COCOeval area range "all" is [0, 1e5 ** 2]


def _hashable_id(v: Any, where: str) -> Any:
    if isinstance(v, bool) or not isinstance(v, (int, str)):
        raise InputError(f"{where} must be an int or string, got {v!r}")
    return v


def load_ground_truth(path: str | Path) -> Dataset:
    data = _read_json(path)
    if not isinstance(data, dict):
        raise InputError(f"{path}: ground truth must be a COCO object with 'images', 'annotations', 'categories'")
    for key in ("images", "annotations", "categories"):
        if not isinstance(data.get(key), list):
            raise InputError(f"{path}: missing list '{key}'")
    ds = Dataset()
    for i, img in enumerate(data["images"]):
        if not isinstance(img, dict) or "id" not in img:
            raise InputError(f"{path}: images[{i}] needs an 'id'")
        iid = _hashable_id(img["id"], f"{path}: images[{i}].id")
        if iid in ds.images:
            raise InputError(f"{path}: duplicate image id {iid!r}")
        ds.images[iid] = {
            "file_name": str(img.get("file_name", "")),
            "width": _opt_size(img.get("width"), f"{path}: images[{i}].width"),
            "height": _opt_size(img.get("height"), f"{path}: images[{i}].height"),
        }
    for i, cat in enumerate(data["categories"]):
        if not isinstance(cat, dict) or "id" not in cat:
            raise InputError(f"{path}: categories[{i}] needs an 'id'")
        cid = _hashable_id(cat["id"], f"{path}: categories[{i}].id")
        ds.categories[cid] = str(cat.get("name", cid))
    for i, ann in enumerate(data["annotations"]):
        where = f"{path}: annotations[{i}]"
        if not isinstance(ann, dict):
            raise InputError(f"{where} must be an object")
        for key in ("image_id", "category_id", "bbox"):
            if key not in ann:
                raise InputError(f"{where} missing '{key}'")
        iid = _hashable_id(ann["image_id"], f"{where}.image_id")
        if iid not in ds.images:
            raise InputError(f"{where}: unknown image_id {iid!r}")
        cid = _hashable_id(ann["category_id"], f"{where}.category_id")
        if cid not in ds.categories:
            raise InputError(f"{where}: unknown category_id {cid!r}")
        x, y, w, h = _bbox(ann["bbox"], where)
        crowd = ann.get("iscrowd", 0)
        if crowd not in (0, 1) or isinstance(crowd, float):
            raise InputError(f"{where}: 'iscrowd' must be 0 or 1, got {crowd!r}")
        area = _num(ann["area"], f"{where}.area") if ann.get("area") is not None else w * h
        if area < 0:
            raise InputError(f"{where}: 'area' must be >= 0, got {area!r}")
        ignore = bool(crowd) or not (0 <= area <= COCO_AREA_MAX)
        ds.annotations.append(Box(iid, cid, x, y, w, h, 1.0, bool(crowd), len(ds.annotations), ignore, area))
    return ds


def load_predictions(path: str | Path, dataset: Dataset | None, label: str) -> list[Box]:
    """Load a COCO results file (list of detections).

    A ``{"annotations": [...]}`` object is accepted too. When a dataset with ground truth is given, every
    ``image_id`` must exist in it; unknown categories are allowed (they can only be false positives).
    """
    data = _read_json(path)
    if isinstance(data, dict) and isinstance(data.get("annotations"), list):
        data = data["annotations"]
    if not isinstance(data, list):
        raise InputError(f"{path}: {label} predictions must be a JSON list of detections")
    out: list[Box] = []
    for i, det in enumerate(data):
        where = f"{path}: {label}[{i}]"
        if not isinstance(det, dict):
            raise InputError(f"{where} must be an object")
        for key in ("image_id", "category_id", "bbox", "score"):
            if key not in det:
                raise InputError(f"{where} missing '{key}'")
        iid = _hashable_id(det["image_id"], f"{where}.image_id")
        if dataset is not None and dataset.has_gt and iid not in dataset.images:
            raise InputError(f"{where}: image_id {iid!r} is not in the ground truth")
        cid = _hashable_id(det["category_id"], f"{where}.category_id")
        score = _num(det["score"], f"{where}.score")
        x, y, w, h = _bbox(det["bbox"], where)
        out.append(Box(iid, cid, x, y, w, h, score, False, uid=i))
    return out


def dataset_from_predictions(*pred_sets: list[Box]) -> Dataset:
    """Build an image/category index when no ground truth is available."""
    ds = Dataset(has_gt=False)
    for preds in pred_sets:
        for b in preds:
            ds.images.setdefault(b.image_id, {"file_name": "", "width": None, "height": None})
            ds.categories.setdefault(b.category_id, str(b.category_id))
    return ds
