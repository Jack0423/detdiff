"""The real-model case study (docs/case-studies/torchvision-mobilenet-800-vs-320.md) must stay reproducible:
re-run detdiff on the committed predictions and check every number the document quotes."""

from __future__ import annotations

import gzip
import json
import shutil
from pathlib import Path

import pytest

from detdiff.cli import main

FIX = Path(__file__).parent / "fixtures" / "coco_val2017_500"
pytestmark = pytest.mark.skipif(not FIX.is_dir(), reason="case-study fixture not shipped in the sdist")


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("coco500")
    for name in ("gt.json", "baseline_800.json", "candidate_320.json"):
        with gzip.open(FIX / f"{name}.gz", "rb") as src, open(d / name, "wb") as dst:
            shutil.copyfileobj(src, dst)
    return d


def _run(data: Path, conf: float) -> dict:
    out = data / f"r{conf}.json"
    code = main(
        [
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
            str(out),
            "--report",
            "",
        ]
    )
    assert code == 0
    return json.loads(out.read_text())


def test_published_numbers(data: Path) -> None:
    r = _run(data, 0.5)
    o = r["overall"]
    assert r["counts"]["images"] == 500 and o["gt"] == 3778
    assert (round(o["base_ap"], 4), round(o["cand_ap"], 4)) == (0.3279, 0.2205)
    assert (round(o["base_ap50"], 4), round(o["cand_ap50"], 4)) == (0.5315, 0.3720)
    assert (round(o["base_recall"], 3), round(o["cand_recall"], 3)) == (0.522, 0.336)
    assert (o["regressed"], o["fixed"], o["new_fp"], o["removed_fp"]) == (761, 56, 252, 901)
    sizes = {b["bucket"]: (b["gt"], b["regressed"], b["fixed"]) for b in r["sizes"]}
    assert sizes == {"small": (1524, 305, 4), "medium": (1429, 378, 26), "large": (825, 78, 26)}
    recalls = {b["bucket"]: (round(b["base_recall"], 3), round(b["cand_recall"], 3)) for b in r["sizes"]}
    assert recalls == {"small": (0.236, 0.039), "medium": (0.650, 0.404), "large": (0.829, 0.766)}
    assert (round(o["base_precision"], 3), round(o["cand_precision"], 3)) == (0.645, 0.743)
    assert (r["overall"]["regressed_images"], r["counts"]["images"]) == (314, 500)
    cls = {c["name"]: (c["gt"], c["base_tp"], c["cand_tp"]) for c in r["classes"]}
    assert cls["person"][0] == 1094 and cls["car"] == (189, 115, 53) and cls["cow"] == (71, 56, 31)


def test_matches_pycocotools(data: Path) -> None:
    pytest.importorskip("pycocotools")
    import contextlib
    import io

    from pycocotools.coco import COCO
    from pycocotools.cocoeval import COCOeval

    r = _run(data, 0.5)["overall"]
    with contextlib.redirect_stdout(io.StringIO()):
        gt = COCO(str(data / "gt.json"))
        for key, name in (("base", "baseline_800.json"), ("cand", "candidate_320.json")):
            e = COCOeval(gt, gt.loadRes(str(data / name)), "bbox")
            e.evaluate()
            e.accumulate()
            e.summarize()
            assert r[f"{key}_ap"] == pytest.approx(e.stats[0], abs=1e-12)
            assert r[f"{key}_ap50"] == pytest.approx(e.stats[1], abs=1e-12)
            # AP_S quoted in the doc: 14.3% -> 2.5%
            assert round(e.stats[3], 3) == {"base": 0.143, "cand": 0.025}[key]


def test_class_rows_quoted_in_doc(data: Path) -> None:
    rows = {
        c["name"]: (c["gt"], c["regressed"], round(c["base_ap"], 3), round(c["cand_ap"], 3))
        for c in _run(data, 0.5)["classes"]
    }
    assert rows["car"] == (189, 63, 0.367, 0.166)
    assert rows["cow"] == (71, 25, 0.532, 0.234)
    assert rows["motorcycle"] == (65, 22, 0.338, 0.217)
    assert rows["vase"] == (51, 17, 0.34, 0.137)
    assert rows["zebra"] == (32, 3, 0.575, 0.547)
    assert rows["elephant"] == (34, 1, 0.499, 0.402)
    assert rows["person"][:2] == (1094, 243)


@pytest.mark.parametrize(
    ("conf", "expected"),
    [(0.25, (0.604, 0.400, 0.435, 0.558)), (0.7, (0.447, 0.281, 0.784, 0.847))],
)
def test_threshold_sensitivity_quoted_in_doc(data: Path, conf: float, expected: tuple) -> None:
    o = _run(data, conf)["overall"]
    got = (o["base_recall"], o["cand_recall"], o["base_precision"], o["cand_precision"])
    assert tuple(round(x, 3) for x in got) == expected


def _remap(data: Path, src: str, mapping) -> Path:  # type: ignore[no-untyped-def]
    preds = json.loads((data / src).read_text())
    for p in preds:
        p["category_id"] = mapping(p["category_id"])
    out = data / f"remapped_{src}"
    out.write_text(json.dumps(preds))
    return out


def test_aligned_ids_give_no_alignment_warning(data: Path) -> None:
    r = _run(data, 0.5)
    a = r["diagnostics"]["category_agreement"]["baseline"]
    assert a["matched_pairs"] > 1000 and a["agreement"] > 0.8
    assert not any("misaligned" in w for w in r["warnings"])
    assert a["agreement_if_1_based_index"] is None  # predicted COCO ids go up to 90 > 80 classes: not index-like


def test_shifted_ids_are_detected(data: Path) -> None:
    """Real failure mode from the Ultralytics guide: ids written as 1-based class indices instead of COCO ids."""
    gt = json.loads((data / "gt.json").read_text())
    index_of = {c["id"]: i + 1 for i, c in enumerate(sorted(gt["categories"], key=lambda c: c["id"]))}
    path = _remap(data, "baseline_800.json", lambda cid: index_of[cid])
    out = data / "shifted.json"
    assert (
        main(
            [
                "compare",
                "--gt",
                str(data / "gt.json"),
                "--baseline",
                str(path),
                "--candidate",
                str(data / "candidate_320.json"),
                "--json",
                str(out),
                "--report",
                "",
            ]
        )
        == 0
    )
    r = json.loads(out.read_text())
    a = r["diagnostics"]["category_agreement"]
    # person (id 1) and ids 1-11 coincide under the shift, so raw agreement stays near 0.43; the index reading wins
    assert a["baseline"]["agreement"] < 0.5 and a["baseline"]["agreement_if_1_based_index"] > 0.8
    assert a["candidate"]["agreement"] > 0.8
    warn = r["warnings"][0]
    assert "baseline may be misaligned" in warn and "1-based class indices" in warn
    assert not any("candidate may be misaligned" in w for w in r["warnings"])


def test_class_ranking_skips_tiny_classes(data: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main(
            [
                "compare",
                "--gt",
                str(data / "gt.json"),
                "--baseline",
                str(data / "baseline_800.json"),
                "--candidate",
                str(data / "candidate_320.json"),
                "--conf",
                "0.5",
                "--report",
                "",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    ranked = out.split("largest per-class recall drops")[1].split("most regressed images")[0]
    head, tail = ranked.split("also dropped, fewer than 10 GT objects")
    assert "toothbrush" not in head and "scissors" not in head  # 7 and 4 GT objects: not ranked
    assert "(GT " in head
    assert "toothbrush" in tail and "--min-class-gt 0" in tail


def test_sparse_class_count_quoted_in_doc(data: Path) -> None:
    classes = _run(data, 0.5)["classes"]
    assert (sum(1 for c in classes if c["gt"] < 20), len(classes)) == (26, 80)
