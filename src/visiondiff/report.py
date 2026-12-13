"""Self-contained, offline HTML report. All data is embedded as JSON and rendered with textContent / DOM APIs."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote


def _safe_json(obj: Any) -> str:
    s = json.dumps(obj, ensure_ascii=False, allow_nan=False, default=str)
    return (
        s.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def image_href(report_path: Path, images_dir: Path, file_name: str) -> str | None:
    """Relative, percent-encoded URL from the report to an image, or None if it would escape images_dir."""
    if not file_name:
        return None
    if "\x00" in file_name:
        return None
    try:
        target = (images_dir / file_name).resolve()
        target.relative_to(images_dir.resolve())
    except (ValueError, OSError):
        return None
    try:
        rel = os.path.relpath(target, report_path.resolve().parent)
    except ValueError:  # e.g. different drives on Windows: no relative path exists
        return target.as_uri()
    return "/".join(quote(part) for part in Path(rel).as_posix().split("/"))


def render(
    result: dict[str, Any],
    report_path: Path,
    images_dir: Path | None = None,
    gates: list[dict[str, Any]] | None = None,
    title: str = "VisionDiff report",
) -> str:
    data = dict(result)
    if images_dir is not None:
        data["images"] = [
            dict(im, href=image_href(report_path, images_dir, im.get("file_name") or "")) for im in result["images"]
        ]
    data["gates"] = gates or []
    data["title"] = title
    return _TEMPLATE.replace("/*__DATA__*/null", _safe_json(data))


def write(
    result: dict[str, Any],
    report_path: str | Path,
    images_dir: str | Path | None = None,
    gates: list[dict[str, Any]] | None = None,
    title: str = "VisionDiff report",
) -> Path:
    p = Path(report_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    html = render(result, p, Path(images_dir) if images_dir else None, gates, title)
    p.write_text(html, encoding="utf-8")
    return p


_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file: data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>VisionDiff report</title>
<style>
:root{--bg:#0f1115;--panel:#171a21;--line:#262b36;--fg:#e6e8ee;--mut:#8b93a7;--good:#3fb950;--bad:#f85149;--warn:#d29922;--acc:#58a6ff;--gt:#a5d6ff}
@media (prefers-color-scheme: light){:root{--bg:#f6f7f9;--panel:#fff;--line:#e1e4ea;--fg:#1f2328;--mut:#59636e;--good:#1a7f37;--bad:#cf222e;--warn:#9a6700;--acc:#0969da;--gt:#0550ae}}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
header{padding:18px 24px;border-bottom:1px solid var(--line);display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
h1{font-size:18px;margin:0}h2{font-size:15px;margin:0 0 10px}.mut{color:var(--mut)}.pill{padding:2px 8px;border-radius:99px;border:1px solid var(--line);font-size:12px}
main{padding:16px 24px;display:grid;grid-template-columns:minmax(0,1fr);gap:16px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px}.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card .k{color:var(--mut);font-size:12px}.card .v{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}.card .d{font-size:12px;font-variant-numeric:tabular-nums}
.good{color:var(--good)}.bad{color:var(--bad)}.warn{color:var(--warn)}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}
th{color:var(--mut);font-weight:500;cursor:pointer;user-select:none}tbody tr:hover{background:rgba(127,127,127,.08)}
.banner{padding:10px 14px;border-radius:10px;font-weight:600}.banner.ok{background:rgba(63,185,80,.12);color:var(--good)}.banner.fail{background:rgba(248,81,73,.12);color:var(--bad)}
.split{display:grid;grid-template-columns:minmax(220px,320px) minmax(0,1fr);gap:16px}@media (max-width:900px){.split{grid-template-columns:minmax(0,1fr)}.list{max-height:300px}}
.list{max-height:640px;overflow:auto}.item{padding:8px;border-radius:8px;cursor:pointer;display:flex;justify-content:space-between;gap:8px}.item:hover,.item.sel{background:rgba(88,166,255,.12)}
.item .n{overflow:hidden;text-overflow:ellipsis}.tags span{font-size:12px;margin-left:6px;font-variant-numeric:tabular-nums}
.views{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media (max-width:700px){.views{grid-template-columns:1fr}}
.view h3{font-size:13px;margin:0 0 6px}.view svg{width:100%;height:auto;background:repeating-conic-gradient(rgba(127,127,127,.08) 0 25%,transparent 0 50%) 0 0/16px 16px;border-radius:6px;border:1px solid var(--line)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--mut);margin:8px 0}.sw{display:inline-block;width:12px;height:3px;vertical-align:middle;margin-right:4px}
input,select{background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:5px 8px}
.controls{display:flex;gap:8px;margin-bottom:8px}.controls input{flex:1}ul.w{margin:0;padding-left:18px;color:var(--warn)}
.objs{font-size:12px;margin-top:10px}footer{padding:16px 24px;color:var(--mut);font-size:12px}
</style>
</head>
<body>
<header><h1 id="title"></h1><span class="pill" id="mode"></span><span class="mut" id="settings"></span></header>
<main>
  <div id="gates"></div>
  <div id="warnings"></div>
  <div class="cards" id="cards"></div>
  <section class="panel" id="sizes-panel" hidden><h2>By object size (COCO buckets)</h2><div style="overflow:auto"><table id="sizes"></table></div></section>
  <section class="panel"><h2>Per-class changes</h2><div style="overflow:auto"><table id="classes"></table></div></section>
  <section class="panel"><h2>Images ranked by regression</h2>
    <div class="split">
      <div><div class="controls"><input id="q" placeholder="Filter by file name or id"><select id="f"></select></div><div class="list" id="list"></div></div>
      <div id="detail"></div>
    </div>
  </section>
</main>
<footer id="foot"></footer>
<script id="vd-data" type="application/json">/*__DATA__*/null</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("vd-data").textContent);
const GT = D.mode === "ground_truth";
const $ = (id) => document.getElementById(id);
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) { if (k === "class") e.className = v; else e.setAttribute(k, v); }
  for (const k of kids) e.append(k instanceof Node ? k : document.createTextNode(k == null ? "" : String(k)));
  return e;
}
const pct = (v) => v == null ? "–" : (100 * v).toFixed(1) + "%";
const sgn = (v, digits = 1, scale = 100) => v == null ? "–" : (v > 0 ? "+" : "") + (scale * v).toFixed(digits) + (scale === 100 ? " pp" : "");
const cls = (v, higherIsBetter = true) => v == null || Math.abs(v) < 1e-12 ? "mut" : ((v > 0) === higherIsBetter ? "good" : "bad");
const catName = {}; for (const c of D.classes) catName[c.id] = c.name;

$("title").textContent = D.title;
document.title = D.title;
$("mode").textContent = GT ? "accuracy diff (ground truth)" : "behaviour diff (no ground truth)";
$("settings").textContent = `IoU ≥ ${D.settings.iou} · score ≥ ${D.settings.conf}` + (D.settings.max_dets ? ` · max ${D.settings.max_dets} dets/image/class` : "") + ` · ${D.counts.images} images`;
$("foot").textContent = `Generated by VisionDiff ${D.version}. Baseline = before, candidate = after. AP uses all detections (COCO 101-point); precision/recall/F1 use the score threshold.`;

if (D.gates.length) {
  const failed = D.gates.filter((g) => !g.passed);
  const b = el("div", { class: "banner " + (failed.length ? "fail" : "ok") }, failed.length ? `Regression gate FAILED (${failed.length}/${D.gates.length})` : `All ${D.gates.length} regression gates passed`);
  const ul = el("ul", { class: "mut", style: "margin:6px 0 0" });
  for (const g of D.gates) ul.append(el("li", {}, `${g.passed ? "✓" : "✗"} ${g.name}: ${g.value}${g.class ? " (" + g.class + ")" : ""} vs limit ${g.limit}`));
  $("gates").append(b, ul);
}
if (D.warnings.length) { const ul = el("ul", { class: "w" }); for (const w of D.warnings) ul.append(el("li", {}, w)); $("warnings").append(ul); }

function card(k, v, d, dc) { return el("div", { class: "card" }, el("div", { class: "k" }, k), el("div", { class: "v" }, v), el("div", { class: "d " + (dc || "mut") }, d)); }
const O = D.overall;
if (GT) {
  for (const [k, m] of [["Recall", "recall"], ["Precision", "precision"], ["F1", "f1"], ["mAP@50:95", "ap"], ["AP@50", "ap50"]])
    $("cards").append(card(k, pct(O["cand_" + m]), `${pct(O["base_" + m])} → ${sgn(O["delta_" + m])}`, cls(O["delta_" + m])));
  $("cards").append(card("Objects lost", O.regressed, "TP → FN", O.regressed ? "bad" : "mut"), card("Objects gained", O.fixed, "FN → TP", O.fixed ? "good" : "mut"),
    card("New false positives", O.new_fp, `${O.removed_fp} removed`, "mut"), card("Images regressed", O.regressed_images, `${O.improved_images} improved`, "mut"));
} else {
  $("cards").append(card("Stable detections", O.stable, "same class, IoU ≥ thr"), card("Disappeared", O.disappeared, "in baseline only", O.disappeared ? "warn" : "mut"),
    card("Appeared", O.appeared, "in candidate only", O.appeared ? "warn" : "mut"), card("Class changed", O.class_changed, "same box, other class", O.class_changed ? "warn" : "mut"),
    card("Images changed", O.changed_images, `of ${D.counts.images}`), card("Mean score shift", O.mean_score_delta == null ? "–" : (O.mean_score_delta > 0 ? "+" : "") + O.mean_score_delta.toFixed(3), "stable detections only"));
}

// Size buckets (ground-truth mode only)
if (GT && D.sizes) {
  $("sizes-panel").hidden = false;
  const area = (r) => r.max_area == null ? `≥ ${Math.sqrt(r.min_area)}²` : (r.min_area ? `${Math.sqrt(r.min_area)}²–${Math.sqrt(r.max_area)}²` : `< ${Math.sqrt(r.max_area)}²`);
  const t = $("sizes");
  t.append(el("thead", {}, el("tr", {}, ...["Size", "Area (px)", "GT", "Recall", "Δ recall", "Lost", "Gained", "FP", "New FP", "Removed FP"].map((h) => el("th", {}, h)))));
  const tb = el("tbody");
  for (const r of D.sizes) tb.append(el("tr", {}, el("td", {}, r.bucket), el("td", { class: "mut" }, area(r)), el("td", {}, r.gt), el("td", {}, pct(r.cand_recall)),
    el("td", { class: cls(r.delta_recall) }, sgn(r.delta_recall)), el("td", { class: r.regressed ? "bad" : "mut" }, r.regressed), el("td", { class: r.fixed ? "good" : "mut" }, r.fixed),
    el("td", {}, `${r.base_fp} → ${r.cand_fp}`), el("td", { class: r.new_fp ? "bad" : "mut" }, r.new_fp), el("td", { class: r.removed_fp ? "good" : "mut" }, r.removed_fp)));
  t.append(tb);
}

// Class table
const COLS = GT ? [
  ["Class", (r) => r.name, null], ["GT", (r) => r.gt, null],
  ["Recall", (r) => r.cand_recall, pct], ["Δ recall", (r) => r.delta_recall, "d"],
  ["Precision", (r) => r.cand_precision, pct], ["Δ precision", (r) => r.delta_precision, "d"],
  ["AP50:95", (r) => r.cand_ap, pct], ["Δ AP", (r) => r.delta_ap, "d"],
  ["Lost", (r) => r.regressed, "bad"], ["Gained", (r) => r.fixed, "good"], ["New FP", (r) => r.new_fp, "bad"], ["Removed FP", (r) => r.removed_fp, "good"],
] : [
  ["Class", (r) => r.name, null], ["Baseline", (r) => r.base, null], ["Candidate", (r) => r.cand, null], ["Stable", (r) => r.stable, null],
  ["Disappeared", (r) => r.disappeared, "warn"], ["Appeared", (r) => r.appeared, "warn"], ["Class changed (from)", (r) => r.class_changed_from, "warn"],
];
let sortCol = GT ? 3 : 4, sortAsc = GT;
function drawClasses() {
  const t = $("classes"); t.textContent = "";
  const hr = el("tr"); COLS.forEach(([h], i) => { const th = el("th", {}, h + (i === sortCol ? (sortAsc ? " ▲" : " ▼") : "")); th.onclick = () => { sortAsc = sortCol === i ? !sortAsc : false; sortCol = i; drawClasses(); }; hr.append(th); });
  t.append(el("thead", {}, hr));
  const rows = [...D.classes].sort((a, b) => { const x = COLS[sortCol][1](a), y = COLS[sortCol][1](b); if (x == null) return 1; if (y == null) return -1; return (x < y ? -1 : x > y ? 1 : 0) * (sortAsc ? 1 : -1); });
  const tb = el("tbody");
  for (const r of rows) {
    const tr = el("tr");
    for (const [, get, fmt] of COLS) {
      const v = get(r);
      if (fmt === "d") tr.append(el("td", { class: cls(v) }, sgn(v)));
      else if (typeof fmt === "function") tr.append(el("td", {}, fmt(v)));
      else if (fmt) tr.append(el("td", { class: v ? fmt : "mut" }, v));
      else tr.append(el("td", {}, v));
    }
    tb.append(tr);
  }
  t.append(tb);
}
drawClasses();

// Image list
const FILTERS = GT ? [["regressed", "Regressed images"], ["improved", "Improved images"], ["changed", "Any change"], ["all", "All images"]] : [["changed", "Changed images"], ["all", "All images"]];
for (const [v, t] of FILTERS) $("f").append(el("option", { value: v }, t));
function keep(im) {
  const f = $("f").value;
  if (GT) { if (f === "regressed") return im.severity > 0; if (f === "improved") return im.gained_tp + im.removed_fp > 0; if (f === "changed") return im.severity + im.gained_tp + im.removed_fp > 0; return true; }
  return f === "all" || im.severity > 0;
}
let selected = null;
function drawList() {
  const q = $("q").value.toLowerCase(), L = $("list"); L.textContent = "";
  const items = D.images.filter((im) => keep(im) && (String(im.id).toLowerCase().includes(q) || (im.file_name || "").toLowerCase().includes(q)));
  for (const im of items.slice(0, 2000)) {
    const tags = el("span", { class: "tags" });
    if (GT) { if (im.lost_tp) tags.append(el("span", { class: "bad" }, `−${im.lost_tp} TP`)); if (im.new_fp) tags.append(el("span", { class: "bad" }, `+${im.new_fp} FP`)); if (im.gained_tp) tags.append(el("span", { class: "good" }, `+${im.gained_tp} TP`)); if (im.removed_fp) tags.append(el("span", { class: "good" }, `−${im.removed_fp} FP`)); }
    else { for (const k of ["disappeared", "appeared", "class_changed"]) if (im[k]) tags.append(el("span", { class: "warn" }, `${im[k]} ${k.replace("_", " ")}`)); }
    const it = el("div", { class: "item" + (selected === im ? " sel" : "") }, el("span", { class: "n" }, im.file_name || String(im.id)), tags);
    it.onclick = () => { selected = im; drawList(); drawDetail(im); };
    L.append(it);
  }
  if (!items.length) L.append(el("div", { class: "mut" }, "No images match."));
  if (items.length > 2000) L.append(el("div", { class: "mut" }, `Showing first 2000 of ${items.length}. Use the filter.`));
  if (!selected && items.length) { selected = items[0]; drawDetail(selected); drawList(); }
}
$("q").oninput = drawList; $("f").onchange = drawList;

const NS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs) { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; }
const COLOR = { gt: "var(--gt)", tp: "var(--good)", fn: "var(--bad)", fp_new: "var(--bad)", fp: "var(--warn)", gone: "var(--bad)", appeared: "var(--acc)", changed: "var(--warn)", stable: "var(--good)" };
function extent(im) {
  let w = im.width || 0, h = im.height || 0;
  const grow = (b) => { if (b) { w = Math.max(w, b[0] + b[2]); h = Math.max(h, b[1] + b[3]); } };
  if (!im.width || !im.height) { for (const o of im.objects) { grow(o.bbox); grow(o.base && o.base.bbox); grow(o.cand && o.cand.bbox); } for (const f of (im.base_fp || []).concat(im.cand_fp || [])) grow(f.bbox); }
  return [Math.max(w, 1), Math.max(h, 1)];
}
function view(im, title, boxes) {
  const [w, h] = extent(im);
  const s = svgEl("svg", { viewBox: `0 0 ${w} ${h}`, role: "img" });
  s.append(svgEl("title", {})); s.firstChild.textContent = title;
  if (im.href) s.append(svgEl("image", { href: im.href, x: 0, y: 0, width: w, height: h, preserveAspectRatio: "none" }));
  const sw = Math.max(w, h) / 300;
  for (const b of boxes) {
    const r = svgEl("rect", { x: b.bbox[0], y: b.bbox[1], width: b.bbox[2], height: b.bbox[3], fill: "none", stroke: COLOR[b.kind], "stroke-width": sw * (b.thick ? 2.2 : 1.2) });
    if (b.dash) r.setAttribute("stroke-dasharray", `${4 * sw} ${3 * sw}`);
    const t = svgEl("title", {}); t.textContent = b.label; r.append(t); s.append(r);
  }
  return el("div", { class: "view" }, el("h3", {}, title), s);
}
function drawDetail(im) {
  const d = $("detail"); d.textContent = "";
  d.append(el("h2", {}, (im.file_name || "") + `  (id ${im.id})`));
  const B = [], C = [], rows = [];
  const nm = (c) => catName[c] != null ? catName[c] : c;
  if (GT) {
    for (const o of im.objects) {
      const gtl = `GT ${nm(o.cls)}`;
      const lost = o.status === "regressed", gained = o.status === "fixed";
      B.push({ bbox: o.bbox, kind: o.base ? "gt" : "fn", dash: true, thick: lost, label: gtl + (o.base ? "" : " (missed)") });
      C.push({ bbox: o.bbox, kind: o.cand ? "gt" : "fn", dash: true, thick: lost, label: gtl + (o.cand ? "" : " (missed)") });
      if (o.base) B.push({ bbox: o.base.bbox, kind: "tp", label: `TP ${nm(o.cls)} ${o.base.score}` });
      if (o.cand) C.push({ bbox: o.cand.bbox, kind: "tp", thick: gained, label: `TP ${nm(o.cls)} ${o.cand.score}` });
      if (o.status !== "both_hit" && o.status !== "both_miss") rows.push([lost ? "bad" : "good", `${lost ? "Lost" : "Gained"} ${nm(o.cls)} at [${o.bbox.map(Math.round)}]` + (o.base ? ` (baseline score ${o.base.score}, IoU ${o.base.iou})` : "") + (o.cand ? ` (candidate score ${o.cand.score}, IoU ${o.cand.iou})` : "")]);
    }
    for (const f of im.base_fp) { B.push({ bbox: f.bbox, kind: f.change === "removed" ? "fp" : "fp", label: `FP ${nm(f.cls)} ${f.score} (${f.type}, ${f.change})` }); if (f.change === "removed") rows.push(["good", `Removed FP ${nm(f.cls)} (${f.type}) score ${f.score}`]); }
    for (const f of im.cand_fp) { C.push({ bbox: f.bbox, kind: f.change === "new" ? "fp_new" : "fp", thick: f.change === "new", label: `FP ${nm(f.cls)} ${f.score} (${f.type}, ${f.change})` }); if (f.change === "new") rows.push(["bad", `New FP ${nm(f.cls)} (${f.type}) score ${f.score}`]); }
    d.append(el("div", { class: "legend" }, el("span", {}, el("span", { class: "sw", style: "background:var(--gt)" }), "ground truth (dashed)"), el("span", {}, el("span", { class: "sw", style: "background:var(--good)" }), "true positive"),
      el("span", {}, el("span", { class: "sw", style: "background:var(--bad)" }), "missed GT / new FP"), el("span", {}, el("span", { class: "sw", style: "background:var(--warn)" }), "false positive"), el("span", {}, "thick = changed")));
  } else {
    for (const o of im.objects) {
      if (o.base) B.push({ bbox: o.base.bbox, kind: o.status === "stable" ? "stable" : o.status === "class_changed" ? "changed" : "gone", thick: o.status !== "stable", label: `${nm(o.base.cls)} ${o.base.score}` });
      if (o.cand) C.push({ bbox: o.cand.bbox, kind: o.status === "stable" ? "stable" : o.status === "class_changed" ? "changed" : "appeared", thick: o.status !== "stable", label: `${nm(o.cand.cls)} ${o.cand.score}` });
      if (o.status === "disappeared") rows.push(["warn", `Disappeared: ${nm(o.base.cls)} score ${o.base.score}`]);
      if (o.status === "appeared") rows.push(["warn", `Appeared: ${nm(o.cand.cls)} score ${o.cand.score}`]);
      if (o.status === "class_changed") rows.push(["warn", `Class changed: ${nm(o.base.cls)} → ${nm(o.cand.cls)} (IoU ${o.iou})`]);
    }
    d.append(el("div", { class: "legend" }, el("span", {}, el("span", { class: "sw", style: "background:var(--good)" }), "stable"), el("span", {}, el("span", { class: "sw", style: "background:var(--bad)" }), "disappeared"),
      el("span", {}, el("span", { class: "sw", style: "background:var(--acc)" }), "appeared"), el("span", {}, el("span", { class: "sw", style: "background:var(--warn)" }), "class changed")));
  }
  d.append(el("div", { class: "views" }, view(im, "Baseline", B), view(im, "Candidate", C)));
  const ul = el("ul", { class: "objs" }); for (const [c, t] of rows) ul.append(el("li", { class: c }, t));
  if (!rows.length) ul.append(el("li", { class: "mut" }, "No changes in this image."));
  d.append(ul);
}
drawList();
if (!D.images.length) $("detail").append(el("div", { class: "mut" }, "No images."));
</script>
</body>
</html>
"""
