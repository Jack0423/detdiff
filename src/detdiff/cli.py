"""Command line interface. Exit codes: 0 pass, 1 regression gate failed, 2 usage or input error."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import __version__, report
from .diff import MIN_RANK_GT, Settings, compare, ranked_class_drops
from .io import InputError, dataset_from_predictions, load_ground_truth, load_predictions
from .markdown import render_markdown
from .policy import Gates, evaluate
from .yolo import load_names, load_yolo

EXIT_OK, EXIT_GATE, EXIT_INPUT = 0, 1, 2


def _unit(v: str) -> float:
    f = float(v)
    if not 0.0 <= f <= 1.0:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return f


def _nonneg_int(v: str) -> int:
    i = int(v)
    if i < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return i


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="detdiff",
        description="Git diff for object detection models: see what got worse between two model versions.",
        epilog="New here? `detdiff demo` writes an example report. Then run `detdiff compare --help`.",
    )
    p.add_argument("--version", action="version", version=f"detdiff {__version__}")
    sub = p.add_subparsers(dest="cmd")

    c = sub.add_parser(
        "compare",
        help="compare baseline vs candidate predictions",
        description="Compare two detection results on the same images: COCO JSON files, or directories of YOLO txt files.",
    )
    c.add_argument("--gt", help="COCO ground truth JSON (omit for a behaviour-only diff), or a YOLO labels directory")
    c.add_argument(
        "--baseline",
        "-b",
        required=True,
        help="baseline predictions (COCO results JSON, or a directory of YOLO txt files with confidence)",
    )
    c.add_argument("--candidate", "-c", required=True, help="candidate predictions (same format as the baseline)")
    c.add_argument("--iou", type=_unit, default=0.5, help="IoU threshold for matching (default 0.5)")
    c.add_argument(
        "--conf",
        type=_unit,
        default=0.25,
        help="score threshold for the operating point (default 0.25; AP always uses all scores)",
    )
    c.add_argument("--max-dets", type=_nonneg_int, default=100, help="max detections per image per class (default 100)")
    c.add_argument("--report", "-o", default="detdiff_report.html", help="HTML report path ('' to skip)")
    c.add_argument("--json", dest="json_out", help="write machine-readable results to this path")
    c.add_argument("--markdown", dest="markdown_out", help="write a Markdown summary (PR comment / CI job summary)")
    c.add_argument("--images", help="image directory; boxes are drawn over the images (required for YOLO txt input)")
    c.add_argument("--names", help="YOLO txt input: text file with one class name per line, in class-index order")
    c.add_argument("--title", default="detdiff report", help="report title")
    c.add_argument("--top", type=_nonneg_int, default=10, help="regressed images to print (default 10)")
    c.add_argument(
        "--min-class-gt",
        type=_nonneg_int,
        default=MIN_RANK_GT,
        help=f"only rank classes with at least this many GT objects in the terminal/Markdown summary (default "
        f"{MIN_RANK_GT}); JSON, HTML and gates always include every class",
    )
    g = c.add_argument_group("regression gates (absolute drops on a 0-1 scale; fail when drop > limit)")
    g.add_argument("--max-recall-drop", type=_unit)
    g.add_argument("--max-precision-drop", type=_unit)
    g.add_argument("--max-ap-drop", type=_unit, help="limit on mAP@50:95 drop")
    g.add_argument("--max-class-recall-drop", type=_unit, help="limit for the worst class with ground truth")
    g.add_argument("--max-regressed-images", type=_nonneg_int, help="images with any lost TP or new FP")

    d = sub.add_parser("demo", help="generate a synthetic demo dataset and report")
    d.add_argument("--out", default="detdiff_demo", help="output directory (default ./detdiff_demo)")
    return p


def _f(v: float | None) -> str:
    return "  n/a " if v is None else f"{100 * v:5.1f}%"


def _d(v: float | None) -> str:
    return "   n/a" if v is None else f"{100 * v:+6.1f}"


def _print_summary(
    r: dict[str, Any], gates: list[dict[str, Any]], top: int, out: Any, min_gt: int = MIN_RANK_GT
) -> None:
    o = r["overall"]
    w = out.write
    if r["mode"] == "ground_truth":
        w(
            f"detdiff {r['version']} · {r['counts']['images']} images · IoU≥{r['settings']['iou']} "
            f"· score≥{r['settings']['conf']}\n\n"
        )
        w(f"{'metric':<12}{'baseline':>10}{'candidate':>11}{'Δ (pp)':>9}\n")
        for name, m in (
            ("recall", "recall"),
            ("precision", "precision"),
            ("F1", "f1"),
            ("mAP@50:95", "ap"),
            ("AP@50", "ap50"),
        ):
            w(f"{name:<12}{_f(o['base_' + m]):>10}{_f(o['cand_' + m]):>11}{_d(o['delta_' + m]):>9}\n")
        w(
            f"\nobjects lost {o['regressed']} · gained {o['fixed']} · new FP {o['new_fp']} · removed FP "
            f"{o['removed_fp']} · images regressed {o['regressed_images']}/{r['counts']['images']}\n"
        )
        worst, skipped = ranked_class_drops(r, min_gt)
        if worst or skipped:
            w(f"\nlargest per-class recall drops (classes with >= {min_gt} GT objects):\n")
            for c in worst:
                w(
                    f"  {str(c['name'])[:30]:<30}{_d(c['delta_recall'])} pp  "
                    f"(GT {c['gt']}, lost {c['regressed']}, gained {c['fixed']})\n"
                )
            if skipped:
                names = ", ".join(
                    f"{str(c['name'])[:30]} ({_d(c['delta_recall']).strip()} pp, GT {c['gt']})" for c in skipped[:3]
                )
                more = f" and {len(skipped) - 3} more" if len(skipped) > 3 else ""
                w(
                    f"  also dropped, fewer than {min_gt} GT objects (noisy): {names}{more}; --min-class-gt 0 removes the minimum (top 5 shown)\n"
                )
        imgs = [i for i in r["images"] if i["severity"] > 0][:top]
        if imgs:
            w("\nmost regressed images:\n")
            for i in imgs:
                w(
                    f"  {str(i['file_name'] or i['id'])[:40]:<40} lost TP {i['lost_tp']}  new FP {i['new_fp']}  "
                    f"(gained {i['gained_tp']}, removed FP {i['removed_fp']})\n"
                )
    else:
        w(f"detdiff {r['version']} · behaviour diff (no ground truth: says nothing about accuracy)\n")
        w(
            f"stable {o['stable']} · disappeared {o['disappeared']} · appeared {o['appeared']} · "
            f"class changed {o['class_changed']} · images changed {o['changed_images']}/{r['counts']['images']}\n"
        )
    for warn in r["warnings"]:
        w(f"\nwarning: {warn}\n")
    if gates:
        w("\nregression gates:\n")
        for g in gates:
            extra = f" ({g['class']})" if g.get("class") else ""
            w(f"  [{'PASS' if g['passed'] else 'FAIL'}] {g['name']}: {g['value']}{extra} (limit {g['limit']})\n")


def run_compare(a: argparse.Namespace) -> int:
    gates_cfg = Gates(
        a.max_recall_drop, a.max_precision_drop, a.max_ap_drop, a.max_class_recall_drop, a.max_regressed_images
    )
    input_warnings: list[str] = []
    paths = [p for p in (a.gt, a.baseline, a.candidate) if p]
    if any(Path(p).is_dir() for p in paths):
        for p in paths:
            if not Path(p).exists():
                raise InputError(f"directory not found: {p}")
            if not Path(p).is_dir():
                raise InputError(
                    f"{p}: not a directory; --gt, --baseline and --candidate must all be YOLO txt directories or all COCO JSON"
                )
        if not a.gt or not a.images:
            raise InputError("YOLO txt input needs --gt and --images (box and image sizes come from the image files)")
        ds, (base, cand), input_warnings = load_yolo(
            a.gt,
            [("baseline", a.baseline), ("candidate", a.candidate)],
            a.images,
            load_names(a.names) if a.names else None,
        )
    elif a.names:
        raise InputError("--names only applies to YOLO txt directories; COCO JSON has its own category names")
    elif a.gt:
        ds = load_ground_truth(a.gt)
        base = load_predictions(a.baseline, ds, "baseline")
        cand = load_predictions(a.candidate, ds, "candidate")
    else:
        if gates_cfg.any():
            raise InputError("regression gates need ground truth (--gt)")
        base = load_predictions(a.baseline, None, "baseline")
        cand = load_predictions(a.candidate, None, "candidate")
        ds = dataset_from_predictions(base, cand)
    result = compare(ds, base, cand, Settings(iou=a.iou, conf=a.conf, max_dets=a.max_dets))
    result["warnings"] = input_warnings + result["warnings"]
    gates = evaluate(result, gates_cfg)
    result["gates"] = gates
    result["passed"] = all(g["passed"] for g in gates)
    _print_summary(result, gates, a.top, sys.stdout, a.min_class_gt)
    if a.json_out:
        Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json_out).write_text(json.dumps(result, indent=1, default=str, allow_nan=False), encoding="utf-8")
        print(f"\njson:   {a.json_out}")
    if a.markdown_out:
        Path(a.markdown_out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.markdown_out).write_text(render_markdown(result, a.top, a.title, a.min_class_gt), encoding="utf-8")
        print(f"markdown: {a.markdown_out}")
    if a.report:
        p = report.write(result, a.report, a.images, gates, a.title)
        print(f"report: {p}")
    return EXIT_OK if result["passed"] else EXIT_GATE


def run_demo(a: argparse.Namespace) -> int:
    from .demo import build

    paths = build(a.out)
    print(f"Synthetic demo data written to {a.out}/ (simulated predictions, not a real model).\n")
    ns = build_parser().parse_args(
        [
            "compare",
            "--gt",
            str(paths["gt"]),
            "--baseline",
            str(paths["baseline"]),
            "--candidate",
            str(paths["candidate"]),
            "--images",
            str(paths["images"]),
            "--report",
            str(Path(a.out) / "report.html"),
            "--json",
            str(Path(a.out) / "result.json"),
            "--title",
            "detdiff demo: baseline vs simulated INT8 candidate",
            "--max-class-recall-drop",
            "0.05",
        ]
    )
    code = run_compare(ns)
    print("\nThe demo gate is expected to fail: that is what a regression looks like in CI (exit code 1).")
    print(f"Open {Path(a.out) / 'report.html'} in a browser.")
    return EXIT_OK if code in (EXIT_OK, EXIT_GATE) else code


# Terminal output uses a few non-ASCII symbols; legacy consoles (e.g. Windows cp1252) cannot encode them.
_ASCII = str.maketrans({"≥": ">=", "·": "|", "Δ": "d", "→": "->", "–": "-", "—": "-", "…": "..."})


class _SafeStream:
    """Wraps a text stream; replaces only the characters its encoding cannot represent (ASCII fallback, else '?')."""

    def __init__(self, stream: Any) -> None:
        self._s = stream

    def write(self, text: str) -> Any:
        try:
            return self._s.write(text)
        except UnicodeEncodeError:
            enc = getattr(self._s, "encoding", None) or "ascii"
            out = []
            for ch in text:
                try:
                    ch.encode(enc)
                    out.append(ch)
                except UnicodeEncodeError:
                    alt = ch.translate(_ASCII)
                    out.append(alt if alt != ch else "?")
            return self._s.write("".join(out))

    def __getattr__(self, name: str) -> Any:
        return getattr(self._s, name)


def main(argv: Sequence[str] | None = None) -> int:
    out, err = sys.stdout, sys.stderr
    sys.stdout = out if isinstance(out, _SafeStream) else _SafeStream(out)
    sys.stderr = err if isinstance(err, _SafeStream) else _SafeStream(err)
    try:
        return _main(argv)
    finally:
        sys.stdout, sys.stderr = out, err


def _main(argv: Sequence[str] | None) -> int:
    parser = build_parser()
    try:
        a = parser.parse_args(argv)
    except SystemExit as e:
        return EXIT_INPUT if e.code not in (0, None) else EXIT_OK
    if a.cmd is None:  # bare `detdiff`: show the commands, but still exit 2 so a broken CI step does not pass
        parser.print_help(sys.stderr)
        return EXIT_INPUT
    try:
        return run_compare(a) if a.cmd == "compare" else run_demo(a)
    except InputError as e:
        print(f"detdiff: error: {e}", file=sys.stderr)
        return EXIT_INPUT
