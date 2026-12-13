"""Regression gates for CI. Limits are absolute drops on a 0-1 scale; a gate fails when drop > limit (+1e-12 float tolerance)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .io import InputError

TOL = 1e-12  # float tolerance: a drop counts as exceeding the limit only if drop > limit + TOL


@dataclass
class Gates:
    max_recall_drop: float | None = None
    max_precision_drop: float | None = None
    max_ap_drop: float | None = None  # AP50:95 (COCO mAP)
    max_class_recall_drop: float | None = None  # per class with ground truth
    max_regressed_images: int | None = None  # images with any lost TP or new FP

    def any(self) -> bool:
        return any(v is not None for v in vars(self).values())


def evaluate(result: dict[str, Any], gates: Gates) -> list[dict[str, Any]]:
    """Return one entry per configured gate: ``{name, limit, value, passed}``.

    Raises :class:`InputError` if a gate needs ground truth but none was given, or a metric is unavailable.
    """
    if not gates.any():
        return []
    if result["mode"] != "ground_truth":
        raise InputError("regression gates need ground truth (--gt); without it only behaviour diffs are reported")
    o = result["overall"]
    out: list[dict[str, Any]] = []

    def drop(name: str, metric: str, limit: float | None) -> None:
        if limit is None:
            return
        b, c = o[f"base_{metric}"], o[f"cand_{metric}"]
        if b is None or c is None:
            raise InputError(f"gate {name}: overall {metric} is unavailable (no detections or no ground truth)")
        d = b - c
        out.append({"name": name, "limit": limit, "value": round(d, 6), "passed": not d > limit + TOL})

    drop("max_recall_drop", "recall", gates.max_recall_drop)
    drop("max_precision_drop", "precision", gates.max_precision_drop)
    drop("max_ap_drop", "ap", gates.max_ap_drop)
    if gates.max_class_recall_drop is not None:
        worst = None
        for row in result["classes"]:
            if not row["in_gt"] or row["gt"] == 0:
                continue
            d = row["base_recall"] - row["cand_recall"]
            if worst is None or d > worst[0]:
                worst = (d, row["name"])
        if worst is None:
            raise InputError("gate max_class_recall_drop: no class has ground truth to evaluate")
        else:
            out.append(
                {
                    "name": "max_class_recall_drop",
                    "limit": gates.max_class_recall_drop,
                    "value": round(worst[0], 6),
                    "class": worst[1],
                    "passed": not worst[0] > gates.max_class_recall_drop + TOL,
                }
            )
    if gates.max_regressed_images is not None:
        n = o["regressed_images"]
        out.append(
            {
                "name": "max_regressed_images",
                "limit": gates.max_regressed_images,
                "value": n,
                "passed": not n > gates.max_regressed_images,
            }
        )
    return out
