"""Compare a baseline and a candidate model on the same dataset."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from typing import Any

from . import __version__
from .io import Box, Dataset
from .matching import IOU_THRS_COCO, Match, average_precision, group, match_image, op_iou, plain_iou

LOC_MIN_IOU = 0.1  # TIDE's background threshold: same-class overlap in [0.1, thr) counts as localization error
# COCO size buckets (pixels^2). COCO's ranges share their endpoints; here they partition: [0, 32^2), [32^2, 96^2), rest.
SIZE_BUCKETS = (("small", 0.0, 32.0**2), ("medium", 32.0**2, 96.0**2), ("large", 96.0**2, float("inf")))
_SIZE_COUNTS = ("gt", "base_tp", "cand_tp", "fixed", "regressed", "base_fp", "cand_fp", "new_fp", "removed_fp")


def size_bucket(area: float) -> str:
    """COCO size bucket of an area: GT uses the annotation's area, detections their box area."""
    for name, _lo, hi in SIZE_BUCKETS:
        if area < hi:
            return name
    return SIZE_BUCKETS[-1][0]


def _size_table() -> dict[str, dict[str, int]]:
    return {name: dict.fromkeys(_SIZE_COUNTS, 0) for name, _, _ in SIZE_BUCKETS}


def _size_rows(table: dict[str, dict[str, int]]) -> list[dict[str, Any]]:
    rows = []
    for name, lo, hi in SIZE_BUCKETS:
        t = table[name]
        row: dict[str, Any] = {"bucket": name, "min_area": lo, "max_area": None if hi == float("inf") else hi, **t}
        for tag in ("base", "cand"):
            row[f"{tag}_recall"] = _ratio(t[f"{tag}_tp"], t["gt"])
        row["delta_recall"] = _delta(row["base_recall"], row["cand_recall"])
        rows.append(row)
    return rows


@dataclass
class Settings:
    iou: float = 0.5
    conf: float = 0.25
    max_dets: int = 100


def _ratio(a: int, b: int) -> float | None:
    return a / b if b else None


def _f1(p: float | None, r: float | None) -> float | None:
    if p is None or r is None:
        return None
    return 2 * p * r / (p + r) if (p + r) > 0 else 0.0


def _delta(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else b - a


def _mean(xs: list[float | None]) -> float | None:
    vals = [x for x in xs if x is not None]
    return sum(vals) / len(vals) if vals else None


def _pair_greedy(a: list[Box], b: list[Box], thr: float) -> tuple[list[tuple[Box, Box, float]], list[Box], list[Box]]:
    """One-to-one pairing with IoU >= thr that maximizes the number of pairs.

    Starts from a greedy matching by descending IoU (ties: source order), then adds augmenting paths
    (Kuhn's algorithm, edges tried in descending IoU) so no pair that could exist is reported as new/removed.
    """
    adj: list[list[tuple[float, int]]] = [[] for _ in a]
    cands = []
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            o = plain_iou(x, y)
            if o > 0 and o >= thr - 1e-12:  # same rule as operating-point matching
                cands.append((-o, i, j))
                adj[i].append((-o, j))
    for row in adj:
        row.sort()
    cands.sort()
    match_a: dict[int, int] = {}
    match_b: dict[int, int] = {}
    for _, i, j in cands:
        if i not in match_a and j not in match_b:
            match_a[i], match_b[j] = j, i

    def augment(root: int) -> None:
        """Iterative DFS for an augmenting path from unmatched ``root`` (no recursion limit)."""
        seen: set[int] = set()
        stack: list[tuple[int, int]] = [(root, 0)]  # (a-node, next edge index)
        via: list[int] = []  # b-node taken to reach stack[k + 1]
        while stack:
            i, k = stack[-1]
            if k >= len(adj[i]):
                stack.pop()
                if via:
                    via.pop()
                continue
            stack[-1] = (i, k + 1)
            j = adj[i][k][1]
            if j in seen:
                continue
            seen.add(j)
            if j in match_b:
                via.append(j)
                stack.append((match_b[j], 0))
                continue
            # free b-node found: flip the path
            path_b = [*via, j]
            for (ai, _), bj in zip(stack, path_b):
                match_a[ai], match_b[bj] = bj, ai
            return

    for i in range(len(a)):
        if i not in match_a and adj[i]:
            augment(i)
    pairs = [(a[i], b[j], plain_iou(a[i], b[j])) for i, j in sorted(match_a.items())]
    return pairs, [x for i, x in enumerate(a) if i not in match_a], [y for j, y in enumerate(b) if j not in match_b]


def _box_json(b: Box, **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"cls": b.category_id, "bbox": b.as_list(), "score": round(b.score, 4)}
    d.update(extra)
    return d


def _fp_type(d: Box, gts_img: list[Box], matched_gt_uids: set[int], thr: float) -> str:
    """Classify a false positive (duplicate > class confusion > localization > background)."""
    same = [g for g in gts_img if not g.iscrowd and g.category_id == d.category_id]
    other = [g for g in gts_img if not g.iscrowd and g.category_id != d.category_id]

    def hit(g: Box, t: float) -> bool:  # operating-point overlap rule (see matching.match_image)
        o = op_iou(d, g)
        return o > 0 and o >= t - 1e-12

    if any(g.uid in matched_gt_uids and hit(g, thr) for g in same):
        return "duplicate"
    if any(hit(g, thr) for g in other):
        return "class_confusion"
    if any(hit(g, LOC_MIN_IOU) for g in same):
        return "localization"
    return "background"


def _run_model(ds: Dataset, preds: list[Box], s: Settings) -> dict[str, Any]:
    kept = [p for p in preds if p.score >= s.conf]
    gt_g, dt_g = group(ds.annotations), group(kept)
    matches: list[Match] = []
    for key in set(gt_g) | set(dt_g):
        matches.extend(match_image(gt_g.get(key, []), dt_g.get(key, []), s.iou, s.max_dets, coco_clamp=False))
    gt_hit = {m.gt.uid: m for m in matches if m.kind == "tp" and m.gt is not None}
    gts_by_img: dict[Any, list[Box]] = defaultdict(list)
    for g in ds.annotations:
        gts_by_img[g.image_id].append(g)
    hit_uids = set(gt_hit)
    fps = [(m.det, _fp_type(m.det, gts_by_img[m.det.image_id], hit_uids, s.iou)) for m in matches if m.kind == "fp"]
    return {"gt_hit": gt_hit, "fps": fps, "kept": kept, "ignored": sum(m.kind == "ignored" for m in matches)}


MIN_RANK_GT = 10  # default minimum GT objects for a class to appear in "largest per-class recall drops"


def ranked_class_drops(result: dict[str, Any], min_gt: int, limit: int = 5) -> tuple[list[dict[str, Any]], int]:
    """Classes with a recall drop, worst first, among classes with >= ``min_gt`` GT objects.

    Returns the ranked rows and how many classes with a drop were left out for having fewer GT objects
    (their per-class recall is too noisy to rank; they stay in the JSON and HTML report).
    """
    drops = [c for c in result["classes"] if c["delta_recall"] is not None and c["delta_recall"] < 0]
    kept = sorted((c for c in drops if c["gt"] >= min_gt), key=lambda c: (c["delta_recall"], str(c["name"])))
    return kept[:limit], len(drops) - sum(1 for c in drops if c["gt"] >= min_gt)


MIN_ALIGNMENT_EVIDENCE = 30  # overlapping detections needed before judging category-id alignment
ALIGNMENT_WARN_BELOW = 0.5
INDEX_HINT_MARGIN = 0.2  # an index reading must beat the ids as given by this much to be suggested


def category_agreement(ds: Dataset, preds: list[Box], s: Settings) -> dict[str, Any]:
    """Class-agnostic sanity check of category ids.

    For each detection at the operating point (score >= conf) that overlaps a regular GT box with IoU >= the
    operating IoU, look at the best-overlapping GT box regardless of class. ``agreement`` is the share whose
    category id equals that GT's. A working detector usually agrees most of the time; misaligned id schemes
    (e.g. 1-based class indices vs COCO's 1..90 ids) agree rarely. Also reports the agreement the same pairs would
    have if the ids were 0- or 1-based indices into the GT categories sorted by id.
    """
    gts_by_img: dict[Any, list[Box]] = {}
    for g in ds.annotations:
        if not g.iscrowd:
            gts_by_img.setdefault(g.image_id, []).append(g)
    sorted_ids = sorted(ds.categories, key=lambda v: (type(v).__name__, v))
    pairs: list[tuple[Any, Any]] = []
    for d in preds:
        if d.score < s.conf:
            continue
        best, best_g = 0.0, None
        for g in gts_by_img.get(d.image_id, ()):
            o = plain_iou(d, g)
            if o > best:
                best, best_g = o, g
        if best_g is not None and best >= s.iou - 1e-12:
            pairs.append((d.category_id, best_g.category_id))
    n = len(pairs)

    def rate(mapper: Any) -> float | None:
        return sum(1 for p, g in pairs if mapper(p) == g) / n if n else None

    def index_map(offset: int) -> Any:
        def f(p: Any) -> Any:
            k = p - offset if isinstance(p, int) and not isinstance(p, bool) else -1
            return sorted_ids[k] if 0 <= k < len(sorted_ids) else object()

        return f

    return {
        "overlapping_detections": n,
        "agreement": rate(lambda p: p),
        "agreement_if_1_based_index": rate(index_map(1)),
        "agreement_if_0_based_index": rate(index_map(0)),
    }


def _alignment_warning(label: str, a: dict[str, Any]) -> str | None:
    """Warn when ids agree rarely, or when reading them as class indices would agree clearly better."""
    if a["overlapping_detections"] < MIN_ALIGNMENT_EVIDENCE or a["agreement"] is None:
        return None
    hint = None
    for key, desc in (("agreement_if_1_based_index", "1-based"), ("agreement_if_0_based_index", "0-based")):
        alt = a[key]
        if alt is not None and alt >= max(ALIGNMENT_WARN_BELOW, a["agreement"] + INDEX_HINT_MARGIN):
            hint = (desc, alt)
            break
    if a["agreement"] >= ALIGNMENT_WARN_BELOW and hint is None:
        return None
    msg = (
        f"Category ids of the {label} look misaligned with the ground truth: only {a['agreement']:.0%} of its "
        f"{a['overlapping_detections']} detections that overlap a GT box carry that box's category id. "
        "Per-class and AP numbers are unreliable until the ids are fixed."
    )
    if hint:
        msg += (
            f" The ids look like {hint[0]} class indices (agreement would be {hint[1]:.0%} if mapped onto the GT "
            "category ids sorted ascending), as Ultralytics writes for custom datasets; see "
            "https://github.com/Jack0423/detdiff/blob/main/docs/guides/ultralytics.md"
        )
    return msg


def compare(ds: Dataset, baseline: list[Box], candidate: list[Box], settings: Settings | None = None) -> dict[str, Any]:
    s = settings or Settings()
    if not ds.has_gt:
        return compare_without_gt(ds, baseline, candidate, s)
    # GT identity is the position in the dataset, whatever uids a caller of the Python API supplied.
    ds = Dataset(ds.images, ds.categories, [replace(g, uid=i) for i, g in enumerate(ds.annotations)], True)
    base, cand = _run_model(ds, baseline, s), _run_model(ds, candidate, s)
    regular = [g for g in ds.annotations if not g.iscrowd]

    cats = list(ds.categories)
    extra_cats = sorted({p.category_id for p in baseline + candidate} - set(cats), key=lambda v: (type(v).__name__, v))
    per_img: dict[Any, dict[str, Any]] = {
        i: {
            "id": i,
            "file_name": meta["file_name"],
            "width": meta["width"],
            "height": meta["height"],
            "lost_tp": 0,
            "gained_tp": 0,
            "new_fp": 0,
            "removed_fp": 0,
            "base": {"tp": 0, "fp": 0, "fn": 0},
            "cand": {"tp": 0, "fp": 0, "fn": 0},
            "objects": [],
            "base_fp": [],
            "cand_fp": [],
        }
        for i, meta in ds.images.items()
    }
    per_cls: dict[Any, dict[str, Any]] = {
        c: {
            "gt": 0,
            "base_tp": 0,
            "cand_tp": 0,
            "base_fp": 0,
            "cand_fp": 0,
            "fixed": 0,
            "regressed": 0,
            "new_fp": 0,
            "removed_fp": 0,
        }
        for c in cats + extra_cats
    }
    sizes: dict[Any, dict[str, dict[str, int]]] = {c: _size_table() for c in per_cls}

    for g in regular:
        b, c = base["gt_hit"].get(g.uid), cand["gt_hit"].get(g.uid)
        status = {
            (True, True): "both_hit",
            (False, True): "fixed",
            (True, False): "regressed",
            (False, False): "both_miss",
        }[(b is not None, c is not None)]
        im, pc = per_img[g.image_id], per_cls[g.category_id]
        sz = sizes[g.category_id][size_bucket(g.size_area)]
        pc["gt"] += 1
        sz["gt"] += 1
        for tag, m in (("base", b), ("cand", c)):
            im[tag]["tp" if m else "fn"] += 1
            pc[f"{tag}_tp"] += bool(m)
            sz[f"{tag}_tp"] += bool(m)
        if status == "fixed":
            im["gained_tp"] += 1
            pc["fixed"] += 1
            sz["fixed"] += 1
        elif status == "regressed":
            im["lost_tp"] += 1
            pc["regressed"] += 1
            sz["regressed"] += 1
        obj = {"cls": g.category_id, "bbox": g.as_list(), "status": status}
        if b:
            obj["base"] = _box_json(b.det, iou=round(b.iou, 4))
        if c:
            obj["cand"] = _box_json(c.det, iou=round(c.iou, 4))
        if b and c:
            obj["iou_delta"] = round(c.iou - b.iou, 4)
        im["objects"].append(obj)

    for tag, res in (("base", base), ("cand", cand)):
        for d, _kind in res["fps"]:
            per_img[d.image_id][tag]["fp"] += 1
            per_cls[d.category_id][f"{tag}_fp"] += 1
            sizes[d.category_id][size_bucket(d.area)][f"{tag}_fp"] += 1

    # FP diff: one-to-one pairing per (image, class); unpaired candidate FPs are new, unpaired baseline FPs removed.
    bfp: dict[tuple[Any, Any], list[tuple[Box, str]]] = defaultdict(list)
    cfp: dict[tuple[Any, Any], list[tuple[Box, str]]] = defaultdict(list)
    for d, k in base["fps"]:
        bfp[(d.image_id, d.category_id)].append((d, k))
    for d, k in cand["fps"]:
        cfp[(d.image_id, d.category_id)].append((d, k))
    for key in set(bfp) | set(cfp):
        bl, cl = bfp.get(key, []), cfp.get(key, [])
        kinds = {id(d): k for d, k in bl + cl}
        pairs, only_b, only_c = _pair_greedy([d for d, _ in bl], [d for d, _ in cl], s.iou)
        im = per_img[key[0]]
        for d in only_b:
            im["base_fp"].append(_box_json(d, type=kinds[id(d)], change="removed"))
            im["removed_fp"] += 1
            per_cls[key[1]]["removed_fp"] += 1
            sizes[key[1]][size_bucket(d.area)]["removed_fp"] += 1
        for d in only_c:
            im["cand_fp"].append(_box_json(d, type=kinds[id(d)], change="new"))
            im["new_fp"] += 1
            per_cls[key[1]]["new_fp"] += 1
            sizes[key[1]][size_bucket(d.area)]["new_fp"] += 1
        for x, y, _ in pairs:
            im["base_fp"].append(_box_json(x, type=kinds[id(x)], change="persisting"))
            im["cand_fp"].append(_box_json(y, type=kinds[id(y)], change="persisting"))

    # AP is independent of --conf: it uses all detections, like COCOeval.
    img_ids = list(ds.images)
    ap_b = average_precision(ds.annotations, baseline, cats, img_ids, IOU_THRS_COCO, s.max_dets)
    ap_c = average_precision(ds.annotations, candidate, cats, img_ids, IOU_THRS_COCO, s.max_dets)

    classes = []
    for c, pc in per_cls.items():
        row = {"id": c, "name": ds.categories.get(c, f"{c} (not in GT)"), "in_gt": c in ds.categories, **pc}
        for tag in ("base", "cand"):
            p = _ratio(pc[f"{tag}_tp"], pc[f"{tag}_tp"] + pc[f"{tag}_fp"])
            r = _ratio(pc[f"{tag}_tp"], pc["gt"])
            row[f"{tag}_precision"], row[f"{tag}_recall"], row[f"{tag}_f1"] = p, r, _f1(p, r)
            aps = (ap_b if tag == "base" else ap_c).get(c)
            row[f"{tag}_ap50"] = aps[0] if aps else None
            row[f"{tag}_ap"] = _mean(aps) if aps and aps[0] is not None else None
        for m in ("precision", "recall", "f1", "ap50", "ap"):
            row[f"delta_{m}"] = _delta(row[f"base_{m}"], row[f"cand_{m}"])
        row["sizes"] = _size_rows(sizes[c])
        classes.append(row)

    overall: dict[str, Any] = {"gt": len(regular)}
    for tag in ("base", "cand"):
        tp = sum(r[f"{tag}_tp"] for r in classes)
        fp = sum(r[f"{tag}_fp"] for r in classes)
        p, r = _ratio(tp, tp + fp), _ratio(tp, len(regular))
        overall.update(
            {
                f"{tag}_tp": tp,
                f"{tag}_fp": fp,
                f"{tag}_fn": len(regular) - tp,
                f"{tag}_precision": p,
                f"{tag}_recall": r,
                f"{tag}_f1": _f1(p, r),
                f"{tag}_ap50": _mean([x[f"{tag}_ap50"] for x in classes if x["in_gt"]]),
                f"{tag}_ap": _mean([x[f"{tag}_ap"] for x in classes if x["in_gt"]]),
            }
        )
    for m in ("precision", "recall", "f1", "ap50", "ap"):
        overall[f"delta_{m}"] = _delta(overall[f"base_{m}"], overall[f"cand_{m}"])
    for k in ("fixed", "regressed", "new_fp", "removed_fp"):
        overall[k] = sum(r[k] for r in classes)

    total_sizes = _size_table()
    for tbl in sizes.values():
        for name, counts in tbl.items():
            for k, v in counts.items():
                total_sizes[name][k] += v

    images = []
    for im in per_img.values():
        im["severity"] = im["lost_tp"] + im["new_fp"]
        im["net"] = im["gained_tp"] + im["removed_fp"] - im["lost_tp"] - im["new_fp"]
        images.append(im)
    images.sort(key=lambda r: (-r["severity"], r["net"], str(r["id"])))
    overall["regressed_images"] = sum(1 for r in images if r["severity"] > 0)
    overall["improved_images"] = sum(1 for r in images if r["gained_tp"] + r["removed_fp"] > 0)

    alignment = {"baseline": category_agreement(ds, baseline, s), "candidate": category_agreement(ds, candidate, s)}
    warnings = [w for w in (_alignment_warning(k, v) for k, v in alignment.items()) if w]
    if extra_cats:
        warnings.append(
            f"Predictions use category ids not in ground truth: {extra_cats}. They count as false "
            "positives at the operating point and are excluded from AP (as in COCOeval)."
        )
    if base["ignored"] or cand["ignored"]:
        warnings.append(
            "Some detections were ignored (matched a crowd region or an ignored GT box): neither TP nor FP."
        )
    return {
        "tool": "detdiff",
        "version": __version__,
        "mode": "ground_truth",
        "settings": {"iou": s.iou, "conf": s.conf, "max_dets": s.max_dets},
        "counts": {
            "images": len(ds.images),
            "classes": len(ds.categories),
            "base_detections": len(baseline),
            "cand_detections": len(candidate),
            "base_kept": len(base["kept"]),
            "cand_kept": len(cand["kept"]),
        },
        "overall": overall,
        "sizes": _size_rows(total_sizes),
        "classes": classes,
        "images": images,
        "diagnostics": {"category_agreement": alignment},
        "warnings": warnings,
    }


def compare_without_gt(ds: Dataset, baseline: list[Box], candidate: list[Box], s: Settings) -> dict[str, Any]:
    """Behaviour diff when no ground truth exists. Says nothing about accuracy."""
    b_g = group(p for p in baseline if p.score >= s.conf)
    c_g = group(p for p in candidate if p.score >= s.conf)
    per_img: dict[Any, dict[str, Any]] = {
        i: {
            "id": i,
            "file_name": m["file_name"],
            "width": m["width"],
            "height": m["height"],
            "stable": 0,
            "disappeared": 0,
            "appeared": 0,
            "class_changed": 0,
            "objects": [],
        }
        for i, m in ds.images.items()
    }
    per_cls: dict[Any, dict[str, int]] = defaultdict(
        lambda: {"base": 0, "cand": 0, "stable": 0, "disappeared": 0, "appeared": 0, "class_changed_from": 0}
    )
    score_deltas: list[float] = []
    iou_vals: list[float] = []
    for img in ds.images:
        left_b: list[Box] = []
        left_c: list[Box] = []
        for cat in ds.categories:
            bl, cl = b_g.get((img, cat), []), c_g.get((img, cat), [])
            per_cls[cat]["base"] += len(bl)
            per_cls[cat]["cand"] += len(cl)
            pairs, ub, uc = _pair_greedy(bl, cl, s.iou)
            for x, y, o in pairs:
                per_img[img]["stable"] += 1
                per_cls[cat]["stable"] += 1
                score_deltas.append(y.score - x.score)
                iou_vals.append(o)
                per_img[img]["objects"].append(
                    {"status": "stable", "base": _box_json(x), "cand": _box_json(y), "iou": round(o, 4)}
                )
            left_b += ub
            left_c += uc
        pairs, ub, uc = _pair_greedy(left_b, left_c, s.iou)
        for x, y, o in pairs:
            per_img[img]["class_changed"] += 1
            per_cls[x.category_id]["class_changed_from"] += 1
            per_img[img]["objects"].append(
                {"status": "class_changed", "base": _box_json(x), "cand": _box_json(y), "iou": round(o, 4)}
            )
        for x in ub:
            per_img[img]["disappeared"] += 1
            per_cls[x.category_id]["disappeared"] += 1
            per_img[img]["objects"].append({"status": "disappeared", "base": _box_json(x)})
        for y in uc:
            per_img[img]["appeared"] += 1
            per_cls[y.category_id]["appeared"] += 1
            per_img[img]["objects"].append({"status": "appeared", "cand": _box_json(y)})
    images = list(per_img.values())
    for im in images:
        im["severity"] = im["disappeared"] + im["appeared"] + im["class_changed"]
    images.sort(key=lambda r: (-r["severity"], str(r["id"])))
    classes = [{"id": c, "name": ds.categories.get(c, str(c)), **v} for c, v in per_cls.items()]
    overall = {k: sum(im[k] for im in images) for k in ("stable", "disappeared", "appeared", "class_changed")}
    overall["changed_images"] = sum(1 for im in images if im["severity"] > 0)
    overall["mean_score_delta"] = _mean(list(score_deltas))
    overall["mean_matched_iou"] = _mean(list(iou_vals))
    return {
        "tool": "detdiff",
        "version": __version__,
        "mode": "behaviour",
        "settings": {"iou": s.iou, "conf": s.conf, "max_dets": None},
        "counts": {
            "images": len(ds.images),
            "classes": len(ds.categories),
            "base_detections": len(baseline),
            "cand_detections": len(candidate),
        },
        "overall": overall,
        "classes": classes,
        "images": images,
        "warnings": [
            "No ground truth given: this report shows behaviour differences between the two models, "
            "not accuracy. Images where neither model produced a detection are not listed."
        ],
    }
