"""Markdown summary of a comparison, for pull-request comments and CI job summaries (GitHub-flavoured)."""

from __future__ import annotations

import re
from typing import Any

from .diff import MIN_RANK_GT, ranked_class_drops

# Escaped text never starts a line, so line-start syntax (#, -, +, 1.) needs no escaping.
_SPECIAL = set("\\`*_{}[]()|<>~&")


def esc(text: Any) -> str:
    """Make user text (class names, file names) inert in Markdown: no markup, links, HTML, tables or @mentions."""
    s = " ".join(str(text).split())
    s = "".join("\\" + ch if ch in _SPECIAL else ch for ch in s)
    # GFM's autolink extension links bare www./http(s):// URLs and e-mail addresses: break them with a zero-width
    # space (as an entity, so the source stays ASCII). "@" also covers @mentions.
    s = re.sub(r"(?i)(www)\.", "\\1&#8203;.", s)
    s = s.replace("://", ":&#8203;//")
    return s.replace("@", "@&#8203;")


def _pct(v: float | None) -> str:
    return "–" if v is None else f"{100 * v:.1f}%"


def _pp(v: float | None) -> str:
    if v is None:
        return "–"
    mark = " 🔻" if v < -1e-12 else ""
    return f"{100 * v:+.1f} pp{mark}"


def _row(*cells: Any) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def render_markdown(
    result: dict[str, Any], top: int = 10, title: str = "detdiff report", min_gt: int = MIN_RANK_GT
) -> str:
    r, o = result, result["overall"]
    gates = r.get("gates") or []
    failed = [g for g in gates if not g["passed"]]
    lines = [f"### {esc(title)}", ""]
    if gates:
        lines.append(
            f"**❌ Regression gate failed ({len(failed)}/{len(gates)})**"
            if failed
            else f"**✅ All {len(gates)} regression gates passed**"
        )
        lines.append("")
    s = r["settings"]
    lines.append(f"{r['counts']['images']} images · IoU ≥ {s['iou']} · score ≥ {s['conf']} · baseline → candidate")
    lines.append("")

    if r["mode"] == "ground_truth":
        lines += [_row("Metric", "Baseline", "Candidate", "Δ"), _row("---", "---:", "---:", "---:")]
        for name, m in (
            ("Recall", "recall"),
            ("Precision", "precision"),
            ("F1", "f1"),
            ("mAP@50:95", "ap"),
            ("AP@50", "ap50"),
        ):
            lines.append(_row(name, _pct(o[f"base_{m}"]), _pct(o[f"cand_{m}"]), _pp(o[f"delta_{m}"])))
        lines += [
            "",
            f"Objects lost **{o['regressed']}** · gained {o['fixed']} · new FP **{o['new_fp']}** · removed FP "
            f"{o['removed_fp']} · images regressed **{o['regressed_images']}**/{r['counts']['images']}",
            "",
        ]
        if r.get("sizes"):
            lines += [
                "**By object size**",
                "",
                _row("Size", "GT", "Recall Δ", "Lost", "Gained", "New FP", "Removed FP"),
            ]
            lines.append(_row("---", "---:", "---:", "---:", "---:", "---:", "---:"))
            for b in r["sizes"]:
                lines.append(
                    _row(
                        b["bucket"],
                        b["gt"],
                        _pp(b["delta_recall"]),
                        b["regressed"],
                        b["fixed"],
                        b["new_fp"],
                        b["removed_fp"],
                    )
                )
            lines.append("")
        worst, skipped = ranked_class_drops(r, min_gt)
        if worst:
            lines += [
                f"**Largest per-class recall drops** (classes with ≥ {min_gt} GT objects)",
                "",
                _row("Class", "GT", "Recall Δ", "Lost", "Gained", "New FP"),
            ]
            lines.append(_row("---", "---:", "---:", "---:", "---:", "---:"))
            for c in worst:
                lines.append(
                    _row(esc(c["name"]), c["gt"], _pp(c["delta_recall"]), c["regressed"], c["fixed"], c["new_fp"])
                )
            lines.append("")
        if skipped:
            names = ", ".join(f"{esc(c['name'])} ({_pp(c['delta_recall'])}, GT {c['gt']})" for c in skipped[:3])
            more = f" and {len(skipped) - 3} more" if len(skipped) > 3 else ""
            lines += [
                f"Also dropped, fewer than {min_gt} GT objects (noisy): {names}{more} (`--min-class-gt 0` removes the minimum; top 5 shown).",
                "",
            ]
        imgs = [i for i in r["images"] if i["severity"] > 0][:top]
        if imgs:
            lines += [
                f"<details><summary>Most regressed images (top {len(imgs)})</summary>",
                "",
                _row("Image", "Lost TP", "New FP", "Gained TP", "Removed FP"),
                _row("---", "---:", "---:", "---:", "---:"),
            ]
            for i in imgs:
                lines.append(
                    _row(esc(i["file_name"] or i["id"]), i["lost_tp"], i["new_fp"], i["gained_tp"], i["removed_fp"])
                )
            lines += ["", "</details>", ""]
    else:
        lines += [
            "_Behaviour diff (no ground truth): shows what changed, not whether it is better._",
            "",
            f"Stable {o['stable']} · disappeared **{o['disappeared']}** · appeared **{o['appeared']}** · "
            f"class changed {o['class_changed']} · images changed {o['changed_images']}/{r['counts']['images']}",
            "",
        ]
    if gates:
        lines += ["**Regression gates**", ""]
        for g in gates:
            extra = f" ({esc(g['class'])})" if g.get("class") else ""
            lines.append(f"- {'✅' if g['passed'] else '❌'} `{g['name']}`: {g['value']}{extra} (limit {g['limit']})")
        lines.append("")
    for w in r["warnings"]:
        lines += [f"> ⚠️ {esc(w)}", ""]
    note = " AP uses all detections; other metrics use the score threshold." if r["mode"] == "ground_truth" else ""
    lines.append(f"<sub>Generated by detdiff {esc(r['version'])}.{note}</sub>")
    return "\n".join(lines) + "\n"
