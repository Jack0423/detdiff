"""Hand-checkable matching and AP cases, plus parity with pycocotools when it is installed."""

import json
import random

import pytest

from visiondiff.io import Box
from visiondiff.matching import IOU_THRS_COCO, average_precision, iou, match_image


def B(x, y, w, h, score=1.0, cls=1, img=1, crowd=False, uid=0):
    return Box(img, cls, x, y, w, h, score, crowd, uid)


def test_iou_hand_computed():
    # two 10x10 boxes overlapping in a 5x10 strip: 50 / (100 + 100 - 50) = 1/3
    assert iou(B(0, 0, 10, 10), B(5, 0, 10, 10)) == pytest.approx(1 / 3)
    assert iou(B(0, 0, 10, 10), B(20, 20, 5, 5)) == 0.0
    assert iou(B(0, 0, 0, 0), B(0, 0, 0, 0)) == 0.0  # degenerate boxes never match


def test_crowd_iou_is_intersection_over_detection_area():
    small_inside_crowd = B(10, 10, 5, 5)
    crowd = B(0, 0, 100, 100, crowd=True)
    assert iou(small_inside_crowd, crowd) == 1.0


def test_greedy_highest_score_first():
    gt = [B(0, 0, 10, 10, uid=0)]
    dets = [B(0, 0, 10, 10, 0.4, uid=0), B(1, 0, 10, 10, 0.9, uid=1)]
    m = match_image(gt, dets, 0.5)
    assert [x.kind for x in m] == ["tp", "fp"]
    assert m[0].det.uid == 1  # higher score wins even with lower IoU


def test_detection_takes_best_iou_gt():
    gts = [B(0, 0, 10, 10, uid=0), B(2, 0, 10, 10, uid=1)]
    m = match_image(gts, [B(2, 0, 10, 10, 0.9)], 0.5)
    assert m[0].gt.uid == 1 and m[0].iou == 1.0


def test_crowd_absorbs_many_detections_and_regular_preferred():
    gts = [B(0, 0, 10, 10, uid=0), B(0, 0, 100, 100, crowd=True, uid=1)]
    dets = [B(0, 0, 10, 10, 0.9), B(50, 50, 5, 5, 0.8), B(60, 60, 5, 5, 0.7), B(200, 200, 5, 5, 0.6)]
    kinds = [x.kind for x in match_image(gts, dets, 0.5)]
    assert kinds == ["tp", "ignored", "ignored", "fp"]


def test_threshold_is_inclusive():
    gt = [B(0, 0, 10, 10)]
    # IoU exactly 0.5: 10x10 vs 10x20 → 100/200
    assert match_image(gt, [B(0, 0, 10, 20)], 0.5)[0].kind == "tp"


def test_max_dets_truncates_lowest_scores():
    gt = [B(0, 0, 10, 10)]
    dets = [B(100, 100, 5, 5, 0.9), B(0, 0, 10, 10, 0.1)]
    assert [x.kind for x in match_image(gt, dets, 0.5, max_dets=1)] == ["fp"]


def test_ap_perfect_and_empty():
    gt = [B(0, 0, 10, 10, uid=0)]
    ap = average_precision(gt, [B(0, 0, 10, 10, 0.9)], [1], [1], [0.5])
    assert ap[1] == [pytest.approx(1.0)]
    assert average_precision(gt, [], [1], [1], [0.5])[1] == [0.0]
    assert average_precision([], [B(0, 0, 1, 1)], [1], [1], [0.5])[1] == [None]


def test_ap_hand_computed():
    # 2 GT; ranked dets: TP (0.9), FP (0.8), TP (0.7).
    # recall/precision: (0.5,1.0) (0.5,0.5) (1.0,0.667). Envelope: 1.0 for r<=0.5, 0.667 for r in (0.5,1].
    # 101 recall points: 51 points at 1.0 (0..0.50), 50 points at 2/3 → AP = (51 + 50*2/3)/101.
    gts = [B(0, 0, 10, 10, uid=0), B(50, 50, 10, 10, uid=1)]
    dets = [B(0, 0, 10, 10, 0.9), B(80, 80, 10, 10, 0.8), B(50, 50, 10, 10, 0.7)]
    ap = average_precision(gts, dets, [1], [1], [0.5])[1][0]
    assert ap == pytest.approx((51 + 50 * (2 / (3 + 2.220446049250313e-16))) / 101)


def _random_coco(seed, n_img=25, n_cls=3):
    rng = random.Random(seed)
    images, anns, dets = [], [], []
    for i in range(1, n_img + 1):
        images.append({"id": i, "width": 200, "height": 200, "file_name": f"{i}.jpg"})
        for _ in range(rng.randint(0, 6)):
            x, y, w, h = rng.uniform(0, 150), rng.uniform(0, 150), rng.uniform(4, 50), rng.uniform(4, 50)
            c = rng.randint(1, n_cls)
            crowd = int(rng.random() < 0.08)
            anns.append(
                {
                    "id": len(anns) + 1,
                    "image_id": i,
                    "category_id": c,
                    "bbox": [x, y, w, h],
                    "area": w * h,
                    "iscrowd": crowd,
                }
            )
            if rng.random() < 0.8:
                j = 0.15 * max(w, h)
                dets.append(
                    {
                        "image_id": i,
                        "category_id": c if rng.random() < 0.9 else rng.randint(1, n_cls),
                        "bbox": [x + rng.uniform(-j, j), y + rng.uniform(-j, j), w, h],
                        "score": round(rng.random(), 2),
                    }
                )  # rounded → ties exercise stable sorting
        for _ in range(rng.randint(0, 3)):
            dets.append(
                {
                    "image_id": i,
                    "category_id": rng.randint(1, n_cls),
                    "bbox": [rng.uniform(0, 150), rng.uniform(0, 150), rng.uniform(4, 50), rng.uniform(4, 50)],
                    "score": round(rng.random(), 2),
                }
            )
    cats = [{"id": c, "name": str(c)} for c in range(1, n_cls + 1)]
    return {"images": images, "annotations": anns, "categories": cats}, dets


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_ap_matches_pycocotools(seed, tmp_path, capsys):
    pycoco = pytest.importorskip("pycocotools.cocoeval")
    from pycocotools.coco import COCO

    gt_json, dets = _random_coco(seed)
    gp = tmp_path / "gt.json"
    gp.write_text(json.dumps(gt_json))
    coco_gt = COCO(str(gp))
    coco_dt = coco_gt.loadRes(dets) if dets else None
    ev = pycoco.COCOeval(coco_gt, coco_dt, "bbox")
    ev.evaluate()
    ev.accumulate()
    ev.summarize()
    capsys.readouterr()
    prec = ev.eval["precision"]  # [T, R, K, A, M]; A=0 is area "all", M=2 is maxDets=100

    gts = [
        Box(a["image_id"], a["category_id"], *a["bbox"], 1.0, bool(a["iscrowd"]), k)
        for k, a in enumerate(gt_json["annotations"])
    ]
    ds = [Box(d["image_id"], d["category_id"], *d["bbox"], d["score"], False, k) for k, d in enumerate(dets)]
    ours = average_precision(gts, ds, [1, 2, 3], [im["id"] for im in gt_json["images"]], IOU_THRS_COCO, 100)
    for k, cat in enumerate([1, 2, 3]):
        for t in range(10):
            p = prec[t, :, k, 0, 2]
            expected = None if (p == -1).all() else float(p.mean())
            got = ours[cat][t]
            if expected is None:
                assert got is None
            else:
                assert got == pytest.approx(expected, abs=1e-12), (cat, t)
    # overall mAP@50:95 equals COCO stats[0]
    vals = [v for c in ours.values() for v in c if v is not None]
    assert sum(vals) / len(vals) == pytest.approx(ev.stats[0], abs=1e-12)


# ---------- regressions from Codex review R3 ----------


def test_huge_unmatched_detection_is_ignored_like_cocoeval():
    gt = [B(0, 0, 10, 10, uid=0)]
    dets = [B(0, 0, 100001, 100001, 0.9), B(0, 0, 10, 10, 0.8)]
    assert average_precision(gt, dets, [1], [1], [0.5])[1] == [pytest.approx(1.0)]


def test_gt_area_out_of_range_is_ignored():
    gts = [Box(1, 1, 0, 0, 10, 10, 1.0, False, 0, ignore=True), B(50, 50, 10, 10, uid=1)]
    m = match_image(gts, [B(0, 0, 10, 10, 0.9)], 0.5)
    assert m[0].kind == "ignored"


def test_operating_point_iou_one_is_exact():
    gt = [B(0, 0, 12, 12)]
    d = [B(0, 0, 12, 12.0000000006)]
    assert match_image(gt, d, 1.0, coco_clamp=False)[0].kind == "fp"
    assert match_image(gt, d, 1.0)[0].kind == "tp"  # COCOeval clamps to 1 - 1e-10


def test_ap_parity_with_area_field_and_huge_boxes(tmp_path, capsys):
    pycoco = pytest.importorskip("pycocotools.cocoeval")
    from pycocotools.coco import COCO

    gt_json = {
        "images": [{"id": 1, "width": 10, "height": 10}],
        "categories": [{"id": 1, "name": "a"}],
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "area": 100, "iscrowd": 0},
            {"id": 2, "image_id": 1, "category_id": 1, "bbox": [50, 50, 10, 10], "area": 2e10, "iscrowd": 0},
        ],
    }
    dets = [
        {"image_id": 1, "category_id": 1, "bbox": [0, 0, 100001, 100001], "score": 0.9},
        {"image_id": 1, "category_id": 1, "bbox": [50, 50, 10, 10], "score": 0.85},
        {"image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.8},
    ]
    gp = tmp_path / "gt.json"
    gp.write_text(json.dumps(gt_json))
    from visiondiff.io import load_ground_truth

    coco_gt = COCO(str(gp))
    ev = pycoco.COCOeval(coco_gt, coco_gt.loadRes(dets), "bbox")
    ev.evaluate()
    ev.accumulate()
    ev.summarize()
    capsys.readouterr()
    ds = load_ground_truth(gp)
    ours_d = [Box(1, 1, *d["bbox"], d["score"], False, k) for k, d in enumerate(dets)]
    ours = average_precision(ds.annotations, ours_d, [1], [1], IOU_THRS_COCO)
    assert sum(ours[1]) / 10 == pytest.approx(ev.stats[0], abs=1e-12)


# ---------- regressions from Codex review T8-2 ----------


def test_ap_keeps_cocoeval_float_behaviour_for_identical_boxes(tmp_path, capsys):
    pycoco = pytest.importorskip("pycocotools.cocoeval")
    from pycocotools.coco import COCO

    gt_json = {
        "images": [{"id": 1}],
        "categories": [{"id": 1, "name": "a"}],
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 1, "bbox": [4000, 0, 1e-12, 1], "area": 1e-12, "iscrowd": 0}
        ],
    }
    dets = [{"image_id": 1, "category_id": 1, "bbox": [4000, 0, 1e-12, 1], "score": 0.9}]
    gp = tmp_path / "gt.json"
    gp.write_text(json.dumps(gt_json))
    coco_gt = COCO(str(gp))
    ev = pycoco.COCOeval(coco_gt, coco_gt.loadRes(dets), "bbox")
    ev.evaluate()
    ev.accumulate()
    ev.summarize()
    capsys.readouterr()
    gts = [B(4000, 0, 1e-12, 1, uid=0)]
    ours = average_precision(gts, [B(4000, 0, 1e-12, 1, 0.9)], [1], [1], IOU_THRS_COCO)
    assert sum(ours[1]) / 10 == pytest.approx(ev.stats[0], abs=1e-12)


def test_operating_point_never_matches_disjoint_boxes():
    gt = [B(0, 0, 10, 10)]
    assert match_image(gt, [B(50, 50, 10, 10)], 1e-13, coco_clamp=False)[0].kind == "fp"
    assert match_image(gt, [B(50, 50, 10, 10)], 0.0, coco_clamp=False)[0].kind == "fp"
