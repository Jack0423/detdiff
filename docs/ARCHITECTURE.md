# Architecture (as built, v0.1)

Pure Python ≥3.9, no runtime dependencies. Data flows one way:

```
io.py / yolo.py ──► matching.py ──► diff.py ──► policy.py ──► cli.py
 load+validate   COCO matching, AP   per-object diff   CI gates      exit codes, terminal summary
                                            └──────────► report.py (offline HTML, embedded JSON)
demo.py: synthetic dataset + simulated predictions (CC0, seeded)
```

| Module | Responsibility |
|---|---|
| `io.py` | Parse COCO GT / results JSON; validate ids, numbers (finite), box sizes (≥0); `InputError` → exit 2 |
| `yolo.py` | YOLO txt directories → the same `Dataset`/`Box` model; JPEG (with EXIF rotation)/PNG size from headers; images keyed by unique file stem; ambiguous input → `InputError` |
| `matching.py` | `match_image` replicates `COCOeval.evaluateImg` (bbox, area "all"); `average_precision` replicates `accumulate` (101-pt) |
| `diff.py` | Operating-point matching for both models, GT status transitions, FP pairing/typing, per-class, per-size-bucket & per-image stats, no-GT behaviour diff |
| `policy.py` | Gates: absolute 0–1 drops, fail iff `drop > limit`; GT required |
| `markdown.py` | Markdown summary for PR comments / job summaries; user text backslash-escaped, `@` mentions defused |
| `report.py` | HTML template; data JSON-escaped (`<`,`>`,`&`,U+2028/9); DOM built with `textContent`; CSP blocks network; image hrefs relative, percent-encoded, confined to `--images` dir |
| `cli.py` | `compare`, `demo`; exit 0/1/2 |

## Matching rules (normative)
1. Operating point: drop detections with `score < conf`. AP ignores `conf` (uses all detections).
2. Per (image, class): detections sorted by descending score, stable on input order; keep top `max_dets`.
3. GT ordered regular first, crowd last (stable). For each detection, scan GT: skip matched regular GT; stop at the
   first crowd GT if a regular one already matched; accept a GT if IoU ≥ current best (starting at `thr`), so ties
   go to the later GT (COCO behaviour).
4. IoU vs crowd = intersection / detection area. Crowd matches → detection ignored. Crowd GT never FN.
5. Unmatched detection = FP, unmatched regular GT = FN. Detections with category ids not in GT count as FP at the
   operating point and are excluded from AP (COCOeval only evaluates GT categories).
6. AP vs operating point: AP reproduces COCOeval exactly (threshold capped at 1−1e−10; GT with `area` outside
   [0, 1e10] and unmatched detections with area > 1e10 ignored). The operating point uses the user threshold with
   a 1e−12 float tolerance, ignores only crowd GT, and counts every unmatched detection as FP.
7. Greedy score order is order-dependent by design (like COCO): a lower-scored detection can lose its GT to a
   higher-scored one; such "assignment-driven" changes appear as lost/gained objects.

## Diff rules
- GT status: `both_hit`, `fixed` (FN→TP), `regressed` (TP→FN), `both_miss`; `iou_delta` for `both_hit`.
- FP pairing: per (image, class) one-to-one greedy by descending plain IoU ≥ `thr` (ties by input order).
  Unpaired candidate FP = `new`, unpaired baseline FP = `removed`, pairs = `persisting`.
- FP type (first match wins): `duplicate` (same-class GT IoU ≥ thr already matched) → `class_confusion` (other-class
  GT IoU ≥ thr) → `localization` (same-class GT 0.1 ≤ IoU < thr) → `background`. Crowd GT excluded.
- Image severity = lost TP + new FP; net = gained TP + removed FP − severity. Sort: severity desc, net asc, id.
- No-GT mode: per image, same-class one-to-one pairing → `stable`; leftover cross-class pairing → `class_changed`;
  rest `disappeared` / `appeared`. No `max_dets` cap.

## Known limitations
See README "Limitations". Performance: O(dets × GT) per (image, class); AP rematches per threshold.
