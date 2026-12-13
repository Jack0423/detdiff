"""COCO-compatible box matching and AP computation (pure Python).

Matching follows ``pycocotools.cocoeval.COCOeval.evaluateImg`` for bbox / area range "all":

* evaluation is per (image, category);
* detections are sorted by descending score (stable) and truncated to ``max_dets``;
* ground truth is ordered regular first, crowd last (stable);
* each detection takes the eligible GT with the highest IoU >= threshold (ties: the later GT wins, as in COCO);
  regular GT can be matched once; a crowd GT can absorb any number of detections, and a detection that matched
  a regular GT never falls through to a crowd GT;
* IoU against a crowd GT is ``intersection / detection_area``;
* a detection matched to crowd is *ignored* (neither TP nor FP).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .io import COCO_AREA_MAX, Box

EPS = 2.220446049250313e-16  # np.spacing(1), used by COCOeval in precision
REC_THRS = [i * 0.01 for i in range(101)]  # == np.linspace(0, 1, 101)
_STEP = (0.95 - 0.5) / 9
IOU_THRS_COCO = [0.5 + i * _STEP for i in range(9)] + [0.95]  # == np.linspace(.5, .95, 10)


def iou(d: Box, g: Box) -> float:
    ix = min(d.x + d.w, g.x + g.w) - max(d.x, g.x)
    iy = min(d.y + d.h, g.y + g.h) - max(d.y, g.y)
    if ix <= 0 or iy <= 0:
        return 0.0
    inter = ix * iy
    union = d.area if g.iscrowd else d.area + g.area - inter
    return inter / union if union > 0 else 0.0


def _same_box(a: Box, b: Box) -> bool:
    return (a.x, a.y, a.w, a.h) == (b.x, b.y, b.w, b.h) and a.area > 0


def op_iou(d: Box, g: Box) -> float:
    """IoU for the operating point: exactly 1 for identical boxes (avoids float error such as 0.999999999999998
    for tiny boxes at large coordinates). Not used for AP, which must reproduce COCOeval bit for bit."""
    return 1.0 if _same_box(d, g) else iou(d, g)


def plain_iou(a: Box, b: Box) -> float:
    """Symmetric IoU, ignoring crowd semantics (used for prediction-to-prediction pairing)."""
    if _same_box(a, b):
        return 1.0
    ix = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    iy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    if ix <= 0 or iy <= 0:
        return 0.0
    inter = ix * iy
    union = a.area + b.area - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Match:
    det: Box
    kind: str  # "tp" | "fp" | "ignored"
    gt: Box | None = None
    iou: float = 0.0


def sort_dets(dets: Iterable[Box], max_dets: int | None) -> list[Box]:
    out = sorted(dets, key=lambda b: -b.score)  # Python sort is stable, like mergesort
    return out[:max_dets] if max_dets is not None else out


def match_image(
    gts: list[Box], dets: list[Box], thr: float, max_dets: int | None = 100, coco_clamp: bool = True
) -> list[Match]:
    """Match the detections of one (image, category) against its ground truth.

    ``coco_clamp`` enables two COCOeval quirks used for AP parity: the threshold is capped at ``1 - 1e-10`` and
    unmatched detections with area > 1e10 are ignored. The operating point (``coco_clamp=False``) uses the user's
    threshold (with a 1e-12 float tolerance, exact IoU 1 for identical boxes, and IoU > 0 always required), ignores only crowd GT, and counts every unmatched detection as a
    false positive.
    """

    # AP (coco_clamp) follows COCOeval's gtIgnore (crowd or area out of range); the operating point ignores crowd only.
    def ign(g: Box) -> bool:
        return g.ignore if coco_clamp else g.iscrowd

    gts = sorted(gts, key=ign)
    dets = sort_dets(dets, max_dets)
    taken = [False] * len(gts)
    out: list[Match] = []
    for d in dets:
        # Operating point: exact user threshold minus 1e-12 so identical boxes with decimals reach IoU 1.
        best_iou = min(thr, 1 - 1e-10) if coco_clamp else thr - 1e-12
        m = -1
        m_iou = 0.0
        for gi, g in enumerate(gts):
            if taken[gi] and not g.iscrowd:
                continue
            if m > -1 and not ign(gts[m]) and ign(g):
                break
            o = iou(d, g) if coco_clamp else op_iou(d, g)
            if o < best_iou or (not coco_clamp and o <= 0):
                continue
            best_iou = o
            m = gi
            m_iou = o
        if m == -1:
            # COCOeval also ignores unmatched detections whose area is outside the "all" range.
            out.append(Match(d, "ignored" if coco_clamp and not 0 <= d.area <= COCO_AREA_MAX else "fp"))
            continue
        if not gts[m].iscrowd:
            taken[m] = True
        out.append(Match(d, "ignored" if ign(gts[m]) else "tp", gts[m], m_iou))
    return out


def group(boxes: Iterable[Box]) -> dict[tuple[Any, Any], list[Box]]:
    g: dict[tuple[Any, Any], list[Box]] = defaultdict(list)
    for b in boxes:
        g[(b.image_id, b.category_id)].append(b)
    return g


def _id_key(v: Any) -> tuple[str, Any]:
    return (type(v).__name__, v)


def average_precision(
    gts: list[Box],
    dets: list[Box],
    categories: Iterable[Any],
    image_ids: Iterable[Any],
    thresholds: list[float],
    max_dets: int = 100,
) -> dict[Any, list[float | None]]:
    """Per-category AP for each IoU threshold (COCO 101-point interpolation).

    Returns ``{category: [ap_at_thr0, ...]}``; ``None`` where the category has no regular GT (COCO's ``-1``).
    """
    gt_g, dt_g = group(gts), group(dets)
    # COCO visits images in sorted id order; only (image, category) pairs with GT or detections can contribute.
    rank = {img: r for r, img in enumerate(sorted(set(image_ids), key=_id_key))}
    imgs_by_cat: dict[Any, list[Any]] = defaultdict(list)
    npos_by_cat: dict[Any, int] = defaultdict(int)
    for img, cat in set(gt_g) | set(dt_g):
        if img in rank:
            imgs_by_cat[cat].append(img)
    for (img, cat), bs in gt_g.items():
        if img in rank:
            npos_by_cat[cat] += sum(1 for b in bs if not b.ignore)
    result: dict[Any, list[float | None]] = {}
    for cat in categories:
        npos = npos_by_cat.get(cat, 0)
        imgs = sorted(imgs_by_cat.get(cat, []), key=rank.__getitem__)
        aps: list[float | None] = []
        for thr in thresholds:
            if npos == 0:
                aps.append(None)
                continue
            scored: list[tuple[float, bool]] = []
            for img in imgs:
                for m in match_image(gt_g.get((img, cat), []), dt_g.get((img, cat), []), thr, max_dets):
                    if m.kind != "ignored":
                        scored.append((m.det.score, m.kind == "tp"))
            scored.sort(key=lambda s: -s[0])
            tp = fp = 0
            rc: list[float] = []
            pr: list[float] = []
            for _, is_tp in scored:
                tp += is_tp
                fp += not is_tp
                rc.append(tp / npos)
                pr.append(tp / (tp + fp + EPS))
            for i in range(len(pr) - 1, 0, -1):
                if pr[i] > pr[i - 1]:
                    pr[i - 1] = pr[i]
            total = 0.0
            j = 0
            for r in REC_THRS:  # searchsorted(rc, r, side="left")
                while j < len(rc) and rc[j] < r:
                    j += 1
                if j < len(rc):
                    total += pr[j]
            aps.append(total / len(REC_THRS))
        result[cat] = aps
    return result
