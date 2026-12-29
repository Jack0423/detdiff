import json
from pathlib import Path

import pytest

from detdiff.cli import main
from detdiff.diff import Settings, compare
from detdiff.io import Box, Dataset, InputError, dataset_from_predictions, load_ground_truth, load_predictions
from detdiff.policy import Gates, evaluate
from detdiff.report import image_href, render


def ds_with(gts, cats=(1, 2), imgs=(1, 2)):
    ds = Dataset()
    for i in imgs:
        ds.images[i] = {"file_name": f"{i}.jpg", "width": 100, "height": 100}
    for c in cats:
        ds.categories[c] = f"c{c}"
    ds.annotations = gts
    return ds


def G(img, cls, x, y, w=10, h=10, uid=0, crowd=False):
    return Box(img, cls, x, y, w, h, 1.0, crowd, uid)


def P(img, cls, x, y, score=0.9, w=10, h=10, uid=0):
    return Box(img, cls, x, y, w, h, score, False, uid)


def statuses(r):
    return sorted(o["status"] for im in r["images"] for o in im["objects"])


def test_gt_status_transitions():
    gts = [G(1, 1, 0, 0, uid=0), G(1, 1, 50, 50, uid=1), G(2, 2, 0, 0, uid=2), G(2, 2, 50, 50, uid=3)]
    base = [P(1, 1, 0, 0), P(1, 1, 50, 50), P(2, 2, 0, 0)]  # hits 0,1,2
    cand = [P(1, 1, 0, 0), P(2, 2, 0, 0), P(2, 2, 50, 50)]  # hits 0,2,3
    r = compare(ds_with(gts), base, cand)
    assert statuses(r) == ["both_hit", "both_hit", "fixed", "regressed"]
    o = r["overall"]
    assert (o["regressed"], o["fixed"]) == (1, 1)
    assert o["base_recall"] == o["cand_recall"] == 0.75
    assert o["delta_recall"] == 0
    img1 = next(i for i in r["images"] if i["id"] == 1)
    assert img1["lost_tp"] == 1 and img1["severity"] == 1
    assert r["images"][0]["severity"] >= r["images"][-1]["severity"]


def test_conf_threshold_drops_low_scores_but_ap_uses_all():
    gts = [G(1, 1, 0, 0)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 0, 0, 0.9)], [P(1, 1, 0, 0, 0.1)], Settings(conf=0.25))
    o = r["overall"]
    assert o["base_recall"] == 1.0 and o["cand_recall"] == 0.0
    assert o["cand_precision"] is None  # no detections kept
    assert o["base_ap50"] == pytest.approx(1.0) and o["cand_ap50"] == pytest.approx(1.0)


def test_fp_pairing_is_one_to_one():
    # baseline has one FP; candidate has two identical FPs at the same place → one persisting, one new
    gts = [G(1, 1, 0, 0)]
    base = [P(1, 1, 0, 0), P(1, 1, 60, 60, uid=1)]
    cand = [P(1, 1, 0, 0), P(1, 1, 60, 60, uid=1), P(1, 1, 60, 60, uid=2)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), base, cand)
    im = r["images"][0]
    assert (im["new_fp"], im["removed_fp"]) == (1, 0)
    assert sorted(f["change"] for f in im["cand_fp"]) == ["new", "persisting"]


def test_fp_types():
    gts = [G(1, 1, 0, 0, uid=0), G(1, 2, 50, 50, uid=1)]
    cand = [
        P(1, 1, 0, 0, 0.9),  # TP
        P(1, 1, 0, 0, 0.8, uid=1),  # duplicate of matched GT
        P(1, 1, 50, 50, 0.7, uid=2),  # wrong class over GT of class 2
        P(1, 1, 6, 0, 0.6, uid=3),  # same-class IoU 0.25 with GT 0 → localization
        P(1, 1, 90, 0, 0.5, uid=4, w=5, h=5),  # background
    ]
    r = compare(ds_with(gts, imgs=(1,)), [], cand)
    types = sorted(f["type"] for f in r["images"][0]["cand_fp"])
    assert types == ["background", "class_confusion", "duplicate", "localization"]


def test_unknown_category_counts_as_fp_and_warns():
    gts = [G(1, 1, 0, 0)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 0, 0)], [P(1, 1, 0, 0), P(1, 99, 50, 50, uid=1)])
    assert r["overall"]["cand_fp"] == 1
    assert any("not in ground truth" in w for w in r["warnings"])
    assert any(c["id"] == 99 and not c["in_gt"] for c in r["classes"])


def test_empty_everything():
    r = compare(ds_with([], cats=(1,), imgs=(1,)), [], [])
    assert r["overall"]["base_recall"] is None and r["overall"]["cand_ap"] is None
    assert r["overall"]["regressed_images"] == 0


def test_no_gt_behaviour_diff():
    base = [P(1, 1, 0, 0, 0.8), P(1, 1, 50, 50, 0.8, uid=1), P(1, 2, 80, 80, 0.8, uid=2)]
    cand = [P(1, 1, 0, 0, 0.9), P(1, 2, 50, 50, 0.7, uid=1), P(1, 1, 20, 80, 0.7, uid=2)]
    ds = dataset_from_predictions(base, cand)
    r = compare(ds, base, cand)
    assert r["mode"] == "behaviour"
    o = r["overall"]
    assert (o["stable"], o["class_changed"], o["disappeared"], o["appeared"]) == (1, 1, 1, 1)
    assert o["mean_score_delta"] == pytest.approx(0.1)
    with pytest.raises(InputError):
        evaluate(r, Gates(max_recall_drop=0.1))


def test_gates_strict_boundary():
    gts = [G(1, 1, 0, 0, uid=0), G(1, 1, 50, 50, uid=1)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 0, 0), P(1, 1, 50, 50, uid=1)], [P(1, 1, 0, 0)])
    res = evaluate(r, Gates(max_recall_drop=0.5, max_class_recall_drop=0.49, max_regressed_images=0))
    by = {g["name"]: g for g in res}
    assert by["max_recall_drop"]["passed"]  # drop 0.5 is not > 0.5
    assert not by["max_class_recall_drop"]["passed"]
    assert not by["max_regressed_images"]["passed"]


# ---------- I/O validation ----------


def write(tmp_path, name, obj):
    p = tmp_path / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj))
    return p


GT = {
    "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 100}],
    "annotations": [{"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "iscrowd": 0}],
    "categories": [{"id": 1, "name": "cat"}],
}


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        [],
        {"images": []},
        {**GT, "annotations": [{"image_id": 2, "category_id": 1, "bbox": [0, 0, 1, 1]}]},
        {**GT, "annotations": [{"image_id": 1, "category_id": 1, "bbox": [0, 0, -1, 1]}]},
        {**GT, "annotations": [{"image_id": 1, "category_id": 7, "bbox": [0, 0, 1, 1]}]},
        {**GT, "annotations": [{"image_id": 1, "category_id": 1, "bbox": [0, 0, 1]}]},
        {**GT, "images": GT["images"] * 2},
    ],
)
def test_invalid_gt(tmp_path, bad):
    with pytest.raises(InputError):
        load_ground_truth(write(tmp_path, "gt.json", bad))


def test_invalid_predictions(tmp_path):
    ds = load_ground_truth(write(tmp_path, "gt.json", GT))
    for bad in (
        {"x": 1},
        [{"image_id": 5, "category_id": 1, "bbox": [0, 0, 1, 1], "score": 1}],
        [{"image_id": 1, "category_id": 1, "bbox": [0, 0, 1, 1], "score": "high"}],
        '[{"image_id": 1, "category_id": 1, "bbox": [0, 0, 1, 1], "score": NaN}]',
    ):
        with pytest.raises(InputError):
            load_predictions(write(tmp_path, "p.json", bad), ds, "baseline")
    with pytest.raises(InputError):
        load_predictions(tmp_path / "missing.json", ds, "baseline")


# ---------- CLI ----------


def test_cli_exit_codes(tmp_path, capsys):
    gt = write(tmp_path, "gt.json", GT)
    good = write(tmp_path, "good.json", [{"image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.9}])
    empty = write(tmp_path, "empty.json", [])
    rep, js = tmp_path / "r.html", tmp_path / "r.json"
    base_args = ["compare", "--gt", str(gt), "-b", str(good), "--report", str(rep), "--json", str(js)]
    assert main(base_args + ["-c", str(good), "--max-recall-drop", "0"]) == 0
    assert main(base_args + ["-c", str(empty), "--max-recall-drop", "0.5"]) == 1
    assert json.loads(js.read_text())["passed"] is False
    assert rep.read_text().startswith("<!DOCTYPE html>")
    assert main(["compare", "-b", str(good), "-c", str(empty), "--max-recall-drop", "0.1"]) == 2
    assert main(base_args + ["-c", str(tmp_path / "nope.json")]) == 2
    assert main(["compare", "--iou", "2", "-b", "x", "-c", "y"]) == 2
    assert main(base_args + ["-c", str(empty), "--max-precision-drop", "0.1"]) == 2  # precision unavailable
    capsys.readouterr()


def test_cli_no_gt_runs(tmp_path, capsys):
    a = write(tmp_path, "a.json", [{"image_id": "x", "category_id": 1, "bbox": [0, 0, 10, 10], "score": 0.9}])
    b = write(tmp_path, "b.json", [])
    assert main(["compare", "-b", str(a), "-c", str(b), "--report", ""]) == 0
    assert "behaviour diff" in capsys.readouterr().out


def test_bare_command_shows_help_and_fails(capsys):
    assert main([]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "detdiff demo" in captured.err and "compare" in captured.err


def test_demo_end_to_end(tmp_path, capsys):
    assert main(["demo", "--out", str(tmp_path / "d")]) == 0
    out = capsys.readouterr().out
    assert "[FAIL] max_class_recall_drop" in out
    res = json.loads((tmp_path / "d" / "result.json").read_text())
    assert res["overall"]["delta_ap"] > 0  # the demo's point: mAP improves...
    assert min(c["delta_recall"] for c in res["classes"]) < -0.1  # ...while a class regresses
    html = (tmp_path / "d" / "report.html").read_text()
    assert "images/scene_001.svg" in html


# ---------- report safety ----------


def test_report_escapes_user_text():
    ds = ds_with([G(1, 1, 0, 0)], cats=(1,), imgs=(1,))
    ds.categories[1] = "</script><script>alert(1)</script>"
    ds.images[1]["file_name"] = "<img src=x onerror=alert(1)>.jpg"
    r = compare(ds, [], [])
    html = render(r, Path("report.html"), title="<b>t</b>")
    data = html.split('<script id="vd-data" type="application/json">')[1].split("</script>")[0]
    assert "<" not in data and ">" not in data
    assert "alert(1)" in data  # present, but only as escaped JSON


def test_image_href_cannot_escape_dir(tmp_path):
    imgs = tmp_path / "imgs"
    imgs.mkdir()
    rep = tmp_path / "out" / "r.html"
    assert image_href(rep, imgs, "../secret.png") is None
    assert image_href(rep, imgs, "a b#c.jpg") == "../imgs/a%20b%23c.jpg"
    assert image_href(rep, imgs, "javascript:alert(1)") == "../imgs/javascript%3Aalert%281%29"


# ---------- regressions from Codex review R3 ----------


def test_fp_pairing_maximizes_pairs():
    # 12x12 FPs. baseline x=[4, 8], candidate x=[4, 0]. IoU(4,4)=1, IoU(8,4)=0.5, IoU(4,0)=0.5, IoU(8,0)=0.2.
    # Greedy takes (4,4) and strands the rest; the maximum matching (4,0)+(8,4) pairs everything.
    base = [P(1, 1, 4, 50, w=12, h=12, uid=0), P(1, 1, 8, 50, w=12, h=12, uid=1)]
    cand = [P(1, 1, 4, 50, w=12, h=12, uid=0), P(1, 1, 0, 50, w=12, h=12, uid=1)]
    r = compare(ds_with([], cats=(1,), imgs=(1,)), base, cand)
    im = r["images"][0]
    assert (im["new_fp"], im["removed_fp"]) == (0, 0)
    assert r["overall"]["regressed_images"] == 0
    nogt = compare(dataset_from_predictions(base, cand), base, cand)
    assert nogt["overall"]["stable"] == 2 and nogt["overall"]["appeared"] == 0


def test_gate_exactly_at_limit_passes_despite_float_error():
    gts = [G(1, 1, 20 * k, 0, uid=k) for k in range(10)]
    base = [P(1, 1, 20 * k, 0, uid=k) for k in range(8)]
    cand = [P(1, 1, 20 * k, 0, uid=k) for k in range(7)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), base, cand)
    res = evaluate(r, Gates(max_recall_drop=0.1, max_class_recall_drop=0.1))
    assert all(g["passed"] for g in res)


def test_class_gate_without_evaluable_classes_is_an_error():
    r = compare(ds_with([], cats=(1,), imgs=(1,)), [], [])
    with pytest.raises(InputError):
        evaluate(r, Gates(max_class_recall_drop=0.0))


def test_duplicate_uids_from_python_api_do_not_double_count():
    gts = [Box(1, 1, 0, 0, 10, 10), Box(1, 1, 50, 50, 10, 10)]  # both uid=-1
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 0, 0)], [])
    assert (r["overall"]["base_tp"], r["overall"]["regressed"]) == (1, 1)


@pytest.mark.parametrize(
    "ann_patch",
    [{"iscrowd": "0"}, {"iscrowd": 2}, {"bbox": [0, 0, 10**400, 1]}],
)
def test_more_invalid_gt(tmp_path, ann_patch):
    bad = {**GT, "annotations": [{**GT["annotations"][0], **ann_patch}]}
    with pytest.raises(InputError):
        load_ground_truth(write(tmp_path, "gt.json", bad))


def test_nan_width_and_missing_score(tmp_path):
    with pytest.raises(InputError):
        load_ground_truth(
            write(tmp_path, "gt.json", '{"images":[{"id":1,"width":NaN}],"annotations":[],"categories":[]}')
        )
    ds = load_ground_truth(write(tmp_path, "gt.json", GT))
    with pytest.raises(InputError):
        load_predictions(write(tmp_path, "p.json", [{"image_id": 1, "category_id": 1, "bbox": [0, 0, 1, 1]}]), ds, "b")


def test_image_href_rejects_nul(tmp_path):
    assert image_href(tmp_path / "r.html", tmp_path, "a\x00b.jpg") is None


# ---------- regressions from Codex review R4 ----------


def test_long_augmenting_path_does_not_recurse():
    n = 1100  # longer than the default recursion limit (1000)
    base = [P(1, 1, 4 * i, 0, w=12, h=12, uid=i) for i in range(n)]
    cand = [P(1, 1, 4 * (i + 1), 0, w=12, h=12, uid=i) for i in range(n)]
    r = compare(dataset_from_predictions(base, cand), base, cand)
    assert r["overall"]["stable"] == n


def test_operating_point_counts_huge_unmatched_box_as_fp():
    gts = [G(1, 1, 0, 0)]
    r = compare(
        ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 0, 0)], [P(1, 1, 0, 0), P(1, 1, 0, 0, 0.8, 100001, 100001, 1)]
    )
    assert r["overall"]["cand_fp"] == 1
    assert not evaluate(r, Gates(max_regressed_images=0))[0]["passed"]


def test_tolerance_does_not_hide_real_excess():
    gts = [G(1, 1, 20 * k, 0, uid=k) for k in range(10)]
    r = compare(
        ds_with(gts, cats=(1,), imgs=(1,)),
        [P(1, 1, 20 * k, 0, uid=k) for k in range(8)],
        [P(1, 1, 20 * k, 0, uid=k) for k in range(7)],
    )
    assert not evaluate(r, Gates(max_recall_drop=0.0999999995))[0]["passed"]


def test_pairing_is_maximum_on_random_graphs():
    import itertools
    import random

    from detdiff.diff import _pair_greedy
    from detdiff.matching import plain_iou

    rng = random.Random(0)
    for _ in range(300):
        a = [P(1, 1, rng.randint(0, 12), 0, w=12, h=12, uid=i) for i in range(rng.randint(0, 5))]
        b = [P(1, 1, rng.randint(0, 12), 0, w=12, h=12, uid=i) for i in range(rng.randint(0, 5))]
        pairs, ua, ub = _pair_greedy(a, b, 0.5)
        best = 0
        for k in range(min(len(a), len(b)), 0, -1):
            if any(
                all(plain_iou(a[i], b[j]) >= 0.5 for i, j in zip(ia, jb))
                for ia in itertools.combinations(range(len(a)), k)
                for jb in itertools.permutations(range(len(b)), k)
            ):
                best = k
                break
        assert len(pairs) == best
        assert len(pairs) + len(ua) == len(a) and len(pairs) + len(ub) == len(b)
        assert all(o >= 0.5 for _, _, o in pairs)


# ---------- regressions from Codex review R5 ----------


def test_huge_gt_still_counts_at_operating_point():
    gts = [Box(1, 1, 0, 0, 100001, 100001, 1.0, False, 0, ignore=True)]  # area > COCO range
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 0, 0, w=100001, h=100001)], [])
    assert r["overall"]["regressed"] == 1
    assert not evaluate(r, Gates(max_regressed_images=0))[0]["passed"]


def test_iou_one_identical_decimal_boxes_match():
    gts = [G(1, 1, 100, 100, w=5.3, h=5.3)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 100, 100, w=5.3, h=5.3)], [], Settings(iou=1.0))
    assert r["overall"]["base_recall"] == 1.0


def test_image_href_falls_back_to_file_uri(monkeypatch, tmp_path):
    import detdiff.report as rep

    def boom(*a, **k):
        raise ValueError("path is on mount 'D:', start on mount 'C:'")

    monkeypatch.setattr(rep.os.path, "relpath", boom)
    href = image_href(tmp_path / "r.html", tmp_path, "a.jpg")
    assert href is not None and href.startswith("file://")


def test_size_buckets_hand_checked():
    from detdiff.diff import size_bucket

    assert [size_bucket(a) for a in (0, 1023.9, 1024, 9215.9, 9216, 1e12)] == [
        "small",
        "small",
        "medium",
        "medium",
        "large",
        "large",
    ]
    gts = [
        G(1, 1, 0, 0, 10, 10, uid=0),  # small (100 px^2): baseline hit, candidate miss -> regressed
        G(1, 1, 200, 200, 40, 40, uid=1),  # medium (1600): missed by both
        Box(1, 1, 400, 400, 100, 100, 1.0, False, 2, False, 500.0),  # box is large, but area field 500 -> small
        G(2, 1, 0, 0, 100, 100, uid=3),  # large: fixed by candidate
    ]
    base = [P(1, 1, 0, 0), P(1, 1, 400, 400, w=100, h=100), P(2, 1, 600, 600, w=50, h=50)]  # last: medium FP
    cand = [P(1, 1, 400, 400, w=100, h=100), P(2, 1, 0, 0, w=100, h=100), P(1, 1, 700, 700, w=5, h=5)]  # small FP
    r = compare(ds_with(gts, cats=(1,)), base, cand)
    sz = {row["bucket"]: row for row in r["sizes"]}
    assert (sz["small"]["gt"], sz["small"]["base_tp"], sz["small"]["cand_tp"]) == (2, 2, 1)
    assert (sz["small"]["regressed"], sz["small"]["fixed"], sz["small"]["delta_recall"]) == (1, 0, -0.5)
    assert (sz["small"]["cand_fp"], sz["small"]["new_fp"]) == (1, 1)
    assert (sz["medium"]["gt"], sz["medium"]["base_recall"], sz["medium"]["base_fp"]) == (1, 0.0, 1)
    assert (sz["medium"]["removed_fp"], sz["medium"]["max_area"]) == (1, 96.0**2)
    assert (sz["large"]["gt"], sz["large"]["fixed"], sz["large"]["max_area"]) == (1, 1, None)
    # Buckets partition the totals, and per-class rows carry the same breakdown.
    for k in ("gt", "base_tp", "cand_tp", "fixed", "regressed", "base_fp", "cand_fp", "new_fp", "removed_fp"):
        assert sum(row[k] for row in r["sizes"]) == r["overall"][k]
    assert r["classes"][0]["sizes"] == r["sizes"]
    assert "sizes-panel" in render(r, Path("r.html"))


def test_gt_area_field_is_kept_from_file(tmp_path):
    gt = {
        "images": [{"id": 1, "file_name": "a.jpg", "width": 10, "height": 10}],
        "categories": [{"id": 1, "name": "x"}],
        "annotations": [{"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 100, 100], "area": 50}],
    }
    p = tmp_path / "gt.json"
    p.write_text(json.dumps(gt))
    (g,) = load_ground_truth(p).annotations
    assert g.size_area == 50 and g.area == 10000


def test_gt_with_boxes_only_is_enough(tmp_path):
    ann = {"image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10]}  # no segmentation, area or iscrowd (README)
    (g,) = load_ground_truth(write(tmp_path, "gt.json", {**GT, "annotations": [ann]})).annotations
    assert (g.size_area, g.iscrowd, g.ignore) == (100, False, False)


def test_markdown_escapes_user_text():
    from detdiff.markdown import esc

    assert esc("a|b") == "a\\|b"
    assert esc("<img src=x>") == "\\<img src=x\\>"
    assert esc("[x](http://e)") == "\\[x\\]\\(http:&#8203;//e\\)"
    assert esc("hi @team\nnext") == "hi @&#8203;team next"
    assert esc("`*_~&") == "\\`\\*\\_\\~\\&"


def test_markdown_summary_content():
    from detdiff.markdown import render_markdown

    gts = [G(1, 1, 0, 0, uid=0), G(1, 2, 50, 50, uid=1)]
    ds = ds_with(gts)
    ds.categories[1] = "cat|<b>@x</b>"
    base = [P(1, 1, 0, 0), P(1, 2, 50, 50)]
    cand = [P(1, 2, 50, 50), P(2, 1, 30, 30)]
    r = compare(ds, base, cand)
    r["gates"] = evaluate(r, Gates(max_class_recall_drop=0.1))
    md = render_markdown(r, top=5, title="PR #1", min_gt=1)
    assert "**❌ Regression gate failed (1/1)**" in md
    assert "| Recall | 100.0% | 50.0% | -50.0 pp 🔻 |" in md
    assert "| small | 2 | -50.0 pp 🔻 | 1 | 0 | 1 | 0 |" in md
    assert "| cat\\|\\<b\\>@&#8203;x\\</b\\> | 1 | -100.0 pp 🔻 | 1 | 0 | 1 |" in md
    assert "| 1.jpg | 1 | 0 | 0 | 0 |" in md and "| 2.jpg | 0 | 1 | 0 | 0 |" in md
    assert "<b>" not in md
    r["gates"] = []
    assert "gate" not in render_markdown(r).lower()


def test_cli_writes_markdown(tmp_path, capsys):
    from detdiff.demo import build

    paths = build(tmp_path / "d")
    md = tmp_path / "out" / "s.md"
    args = ["compare", "--gt", str(paths["gt"]), "-b", str(paths["baseline"]), "-c", str(paths["candidate"])]
    assert main([*args, "--report", "", "--markdown", str(md), "--max-recall-drop", "0.5"]) == 0
    text = md.read_text(encoding="utf-8")
    assert "✅ All 1 regression gates passed" in text and "By object size" in text
    nogt = tmp_path / "n.md"
    assert (
        main(
            [
                "compare",
                "-b",
                str(paths["baseline"]),
                "-c",
                str(paths["candidate"]),
                "--report",
                "",
                "--markdown",
                str(nogt),
            ]
        )
        == 0
    )
    assert "Behaviour diff" in nogt.read_text(encoding="utf-8")


# ---------- regressions from Codex review T8 ----------


def test_iou_one_tiny_box_at_large_coordinates():
    gts = [G(1, 1, 4000, 4000, w=0.1, h=0.1)]
    r = compare(ds_with(gts, cats=(1,), imgs=(1,)), [P(1, 1, 4000, 4000, w=0.1, h=0.1)], [], Settings(iou=1.0))
    assert r["overall"]["regressed"] == 1
    assert not evaluate(r, Gates(max_regressed_images=0))[0]["passed"]


def test_identical_fps_pair_at_iou_one():
    base = [P(1, 1, 100, 100, w=5.3, h=5.3)]
    cand = [P(1, 1, 100, 100, w=5.3, h=5.3)]
    r = compare(ds_with([], cats=(1,), imgs=(1,)), base, cand, Settings(iou=1.0))
    assert (r["images"][0]["new_fp"], r["images"][0]["removed_fp"]) == (0, 0)


def test_markdown_breaks_autolinks():
    from detdiff.markdown import esc

    out = esc("see www.example.com or https://evil.test and a@b.co")
    assert "www." not in out and "://" not in out and "a@b" not in out


def test_negative_gt_area_rejected(tmp_path):
    bad = {**GT, "annotations": [{**GT["annotations"][0], "area": -1}]}
    with pytest.raises(InputError):
        load_ground_truth(write(tmp_path, "gt.json", bad))


def test_no_gt_pairing_requires_overlap():
    base = [P(1, 1, 0, 0)]
    cand = [P(1, 1, 50, 50)]
    r = compare(dataset_from_predictions(base, cand), base, cand, Settings(iou=1e-13))
    o = r["overall"]
    assert (o["stable"], o["disappeared"], o["appeared"]) == (0, 1, 1)


def test_cli_survives_legacy_console_encoding(tmp_path, monkeypatch):
    """Windows cp1252 consoles cannot encode '≥', '·', 'Δ' (found by CI on windows-latest)."""
    import io
    import sys

    buf = io.BytesIO()
    stream = io.TextIOWrapper(buf, encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(["demo", "--out", str(tmp_path / "d")]) == 0
    sys.stdout.flush()
    out = buf.getvalue().decode("cp1252")
    assert "IoU>=0.5" in out and "[FAIL] max_class_recall_drop" in out


def test_safe_stream_replaces_only_unencodable_chars():
    import io

    from detdiff.cli import _SafeStream

    buf = io.BytesIO()
    w = io.TextIOWrapper(buf, encoding="cp1252", errors="strict", newline="\n")
    _SafeStream(w).write("é ≥ ☃\n")
    w.flush()
    assert buf.getvalue().decode("cp1252") == "é >= ?\n"

    class NoneSink:
        encoding = "ascii"

        def write(self, text):
            if any(ord(c) > 127 for c in text):
                raise UnicodeEncodeError("ascii", text, 0, 1, "x")
            return None

    assert _SafeStream(NoneSink()).write("≥") is None  # no int() coercion of a None return


def _align(agree, one=None, zero=None, n=500):
    return {
        "matched_pairs": n,
        "agreement": agree,
        "agreement_if_1_based_index": one,
        "agreement_if_0_based_index": zero,
    }


def test_alignment_warning_rules():
    from detdiff.diff import _alignment_warning as warn

    assert warn("baseline", _align(0.9)) is None  # healthy, no index reading possible
    assert warn("baseline", _align(0.0, n=29)) is None  # too little evidence
    w = warn("baseline", _align(0.3, one=0.35))  # low agreement, index reading does not explain it
    assert w and "may be misaligned" in w and "class indices" not in w
    w = warn("candidate", _align(0.6, one=0.9))  # dominant class hides a shift: disagreement drops 0.4 -> 0.1
    assert w and "candidate may be misaligned" in w and "1-based class indices" in w
    assert warn("baseline", _align(0.9, one=1.0)) is not None  # 90% -> 100% halves the disagreement
    assert warn("baseline", _align(0.9, one=0.93)) is None  # small gain: no claim
    w = warn("baseline", _align(0.2, one=0.8, zero=0.8))  # tie between readings: no hint
    assert w and "class indices" not in w
    w = warn("baseline", _align(0.4, one=0.7))  # exact halving 0.6 -> 0.3 (float-safe)
    assert w and "1-based" in w


def _gt_ds(cat_ids, objs):
    """objs: list of (image_id, category_id, x) with 10x10 boxes; categories named c<id>."""
    from detdiff.io import Box, Dataset

    images = {i: {"file_name": f"{i}.jpg", "width": 100, "height": 100} for i, _, _ in objs}
    anns = [Box(i, c, x, 0, 10, 10, uid=k) for k, (i, c, x) in enumerate(objs)]
    return Dataset(images, {c: f"c{c}" for c in cat_ids}, anns, True)


def test_alignment_real_confusion_with_contiguous_ids_gets_no_index_hint():
    """Codex PR#1 P1: GT ids 1..K, model predicts class 1 for class-2 objects -> symptom warning, no remap advice."""
    from detdiff.diff import Settings, category_agreement, compare
    from detdiff.io import Box

    ds = _gt_ds([1, 2, 3], [(i, 2, 0) for i in range(40)])
    preds = [Box(i, 1, 0, 0, 10, 10, score=0.9) for i in range(40)]
    a = category_agreement(ds, preds, Settings())
    assert a["agreement"] == 0.0 and a["agreement_if_1_based_index"] is None and a["agreement_if_0_based_index"] is None
    w = compare(ds, preds, preds)["warnings"][0]
    assert "may be misaligned" in w and "class indices" not in w


def test_alignment_string_ids_and_zero_based_and_crowd_and_duplicates():
    from detdiff.diff import Settings, category_agreement
    from detdiff.io import Box

    # string ids: no index readings
    ds = _gt_ds(["cat", "dog"], [(i, "cat", 0) for i in range(30)])
    a = category_agreement(ds, [Box(i, "cat", 0, 0, 10, 10, score=0.9) for i in range(30)], Settings())
    assert a["agreement"] == 1.0 and a["agreement_if_1_based_index"] is None
    # 0-based indices vs ids 1..K: the 0-based reading is computed and explains everything
    ds = _gt_ds([1, 2], [(i, 1 + i % 2, 0) for i in range(30)])
    a = category_agreement(ds, [Box(i, i % 2, 0, 0, 10, 10, score=0.9) for i in range(30)], Settings())
    assert a["agreement_if_0_based_index"] == 1.0 and a["agreement_if_1_based_index"] is None
    # duplicates on one object count once (one-to-one), crowd GT never votes
    ds = _gt_ds([1, 2], [(0, 1, 0)])
    crowd = Box(0, 2, 50, 0, 10, 10, iscrowd=True, uid=1)
    ds.annotations.append(crowd)
    dups = [Box(0, 1, 0, 0, 10, 10, score=0.9 - k / 100) for k in range(40)] + [Box(0, 1, 50, 0, 10, 10, score=0.95)]
    a = category_agreement(ds, dups, Settings())
    assert a["matched_pairs"] == 1 and a["agreement"] == 1.0


def test_markdown_names_low_support_drops_and_override():
    from detdiff.diff import compare
    from detdiff.io import Box
    from detdiff.markdown import render_markdown

    ds = _gt_ds([1, 2], [(i, 1, 0) for i in range(12)] + [(i, 2, 30) for i in range(3)])
    base = [Box(g.image_id, g.category_id, g.x, g.y, g.w, g.h, score=0.9) for g in ds.annotations]
    cand = base[:10] + base[12:13]  # class 1 loses 2 of 12, class 2 loses 2 of 3
    r = compare(ds, base, cand)
    md = render_markdown(r)
    assert "| c1 | 12 |" in md and "| c2 | 3 |" not in md
    assert (
        "Also dropped, fewer than 10 GT objects (noisy): c2 (-66.7 pp" in md
        and "`--min-class-gt 0` removes the minimum; top 5 shown" in md
    )
    md_all = render_markdown(r, min_gt=0)
    assert "| c2 | 3 |" in md_all and "Also dropped" not in md_all


def test_alignment_no_hint_without_improvement_and_no_disjoint_evidence():
    """Codex PR#1 round 2: identical agreement must not suggest a remap; IoU 0 pairs are not evidence."""
    from detdiff.diff import Settings, _alignment_warning, category_agreement, compare
    from detdiff.io import Box

    assert _alignment_warning("baseline", _align(1.0, one=1.0)) is None
    ds = _gt_ds([1, 3], [(i, 1, 0) for i in range(30)])
    preds = [Box(i, 1, 0, 0, 10, 10, score=0.9) for i in range(30)]
    a = category_agreement(ds, preds, Settings())
    assert a["agreement"] == 1.0 and a["agreement_if_1_based_index"] == 1.0
    assert not compare(ds, preds, preds)["warnings"]
    disjoint = [Box(i, 3, 80, 80, 10, 10, score=0.9) for i in range(30)]
    a = category_agreement(ds, disjoint, Settings(iou=0.0))
    assert a["matched_pairs"] == 0 and a["agreement"] is None
    assert not any("misaligned" in w for w in compare(ds, disjoint, disjoint, Settings(iou=0.0))["warnings"])


def test_alignment_uses_operating_point_detections_and_sparse_zero_ids():
    """Codex PR#1 round 3 (P2): same max_dets rule as the metrics; 0-based reading with sparse GT ids incl. 0."""
    from detdiff.diff import Settings, category_agreement
    from detdiff.io import Box

    ds = _gt_ds([1, 3, 4], [(i, 4, 0) for i in range(40)])
    preds = [Box(i, 3, 0, 0, 10, 10, score=0.9) for i in range(40)] + [
        Box(i, 1, 60, 60, 10, 10, score=0.99) for i in range(40)
    ]
    a = category_agreement(ds, preds, Settings(max_dets=1))  # per (image, class): both predictions are kept
    assert a["matched_pairs"] == 40 and a["agreement"] == 0.0
    ds = _gt_ds([0, 2, 3], [(i, 0, 0) for i in range(32)] + [(100 + i, 3, 0) for i in range(8)])
    preds = [Box(i, 0, 0, 0, 10, 10, score=0.9) for i in range(32)] + [
        Box(100 + i, 2, 0, 0, 10, 10, score=0.9) for i in range(8)
    ]
    a = category_agreement(ds, preds, Settings())
    assert a["agreement"] == 0.8 and a["agreement_if_0_based_index"] == 1.0
