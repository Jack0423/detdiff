# Decisions

## D1 — 2026-12-13 — Keep the VisionDiff direction, narrow positioning
Evidence: docs/MARKET_RESEARCH.md. Alternatives considered: FiftyOne plugin (ties us to a heavy platform, smaller
reach outside its users), generic ML regression framework (too broad, crowded). Chosen: zero-dependency CLI on
prediction files + offline report + CI gates. Weakest point: no direct user-voice evidence yet → validate post-release.

## D2 — 2026-12-13 — Zero runtime dependencies, pure Python
Fast install in CI, no NumPy/ABI issues, easy audit. Cost: slower on very large datasets — revisit with a benchmark
if users report it. AP parity with pycocotools is enforced in tests.

## D3 — 2026-12-13 — Codex spec review (R2) outcomes
Accepted: one-to-one FP pairing, duplicate-first FP typing, COCO crowd semantics, max-dets cap + COCOeval parity,
strict `>` gates on absolute drops, exit 2 for unavailable metrics / GT-only gates. Deferred: `--embed-images`
(dropped from v0.1), exporter walkthroughs (v0.2). No disagreements.

## D4 — 2026-12-13 — Demo uses synthetic data
Avoids dataset/weight licensing issues (COCO images have mixed Flickr licenses; Ultralytics weights are AGPL).
Clearly labelled as simulated everywhere it appears.

## D5 — 2026-12-13 — Review round cap reached for v0.1 core
R5 (3rd round) found 3 P1 edge cases; fixed with tests, but no 4th round for this milestone. v0.1.0 is not released
until the separate mandatory pre-release review (T8) confirms no open P0/P1. If T8 finds more P1s in the same
area, pause the release and simplify (e.g. drop the conflicting COCO quirks from the operating point entirely).

## D6 — 2026-12-13 — Keep the v0.1.0 freeze despite the YOLO-txt gap
T10 shows Ultralytics users (largest pool) often have YOLO txt labels, which v0.1 cannot read. Options: (a) add
the importer to v0.1 (delays release, new unreviewed code), (b) ship v0.1 with COCO JSON + an honest guide and
make the importer the first post-release change (v0.1.1/v0.2) once real users confirm it. Chosen (b), per owner
Amendment A1 (no feature growth before market validation). Revisit immediately if early users ask for it.

## D7 — 2026-12-13 — Release supply chain: SHA-pinned actions + exact tool versions, no hash lock yet
Codex T8-1 asked for full hash locking. Done: SHA-pinned actions, exact versions, CI gate before publish, OIDC only in
the publish job (which runs only the pinned PyPA action on downloaded artifacts). Not done: `--require-hashes` lock
for build/test tools (needs a lock-file tool and maintenance; build isolation would still pull setuptools). Residual
risk accepted for v0.1; revisit when the project has users or a second maintainer.

## D8 — 2026-12-13 — Rename VisionDiff → detdiff before going public
1. Original: name "VisionDiff". 2. Evidence: PyPI `visiondiff` is owned by an unrelated project (Differential
Transformer for vision, https://pypi.org/project/VisionDiff/, release 0.1.0), and github.com/Aveygo/VisionDiff
uses the same name — `pip install visiondiff` would install the wrong package (found by Codex release-gate review).
3. `detdiff` is free on PyPI and has no GitHub name matches (checked 2026-12-13). 4. Alternatives: keep brand with
dist name `visiondiff-cli` (import/name confusion remains); `cvdiff` (free, but vaguer). 5. Cost: mechanical rename,
no users yet. 6. Expected gain: unambiguous install and search. 7. All code/docs reused. 8. No public users affected
(repo still private). Historical docs (DIRECTIVE, REVIEWS, DECISIONS, MARKET_RESEARCH) keep the old name.
Positioning unchanged; tagline narrowed to "Git diff for object detection models".

## D9 — 2026-12-13 — Amendment A2 adopted: freeze lifted with an evidence bar
Order: C1 real-model case study → C2 verify Ultralytics guide → E1 evidence review (YOLO txt, exporters, Action) →
U1 listing/UX → R1 research. PyPI 0.1.0 shows no project URLs and an older summary; fixed in pyproject, shipped
with the next release that carries user-visible changes (no metadata-only release). Growth "decision rule" replaced
by a seen/understood/tried/valued funnel (GROWTH.md); USER_RESEARCH #22457 corrected (size buckets ≠ AP by size).

## D10 — 2026-12-13 — Release 0.2.0 paused after release-review round 3
The 0.2.0 code (PR #1) passed its own 3-round review (no P0/P1) and is merged on `main`. The separate 0.2.0
release-gate review reached round 3 with one P1 left: the Ultralytics guide's quick steps still made remapping
conditional on detdiff's heuristic warning (a single-image counterexample: wrong ids, no warning, mAP 100% → 0%).
Per AGENTS.md the release is paused: no `v0.2.0` tag, PyPI stays at 0.1.0. The docs-only fix (rule-based remapping
in the quick steps; "resolved path" wording) was applied on `main` after round 3 and has **not** been reviewed.
Resume condition: a new, independent release-review batch for the fixed docs (scheduled run), then the normal
release procedure with the owner's PyPI approval.

## D11 — 2026-12-14 — 0.2.0 release still paused after REL020b round 3
REL020b (new batch for the D10 docs fix) confirmed every round-1/2 fix, including a replay of 82,623 real
predictions (mAP 38.8% unchanged), and found no P0/P1 in README.md, CHANGELOG.md or code. Round 3 still raised two P1
edge cases in docs/guides/ultralytics.md (duplicate GT category names; colliding numeric stems in no-GT mode). Per
AGENTS.md the cap is not bypassed: no tag, PyPI stays at 0.1.0. Guards for both were added afterwards and are
unreviewed. Observation for the owner: every batch so far found new P1s only in the guide (docs on GitHub, not in
the package), never in the shipped code; whether the guide should stay inside the package release gate is an owner
decision, not something the agent changes on its own.

## D12 — 2026-12-14 — Owner chose option A: package release gate separated from external-doc review (Amendment A3)
Resolves D11. Package scope (src, pyproject, tests, CI, Makefile, README/PyPI description, CHANGELOG, LICENSE) keeps the
P0/P1 gate; `docs/guides/`, `docs/case-studies/`, `examples/` get their own review track. Applied to the Ultralytics
guide: its two unreviewed guards fail loudly (assert) rather than producing wrong numbers, so they are not a
misleading-results risk; the guide is marked "review pending" for them and task DG1 tracks the review. 0.2.0 gets one
package-scoped release review (REL020c).

## D13 — 2026-12-15 — E1: build YOLO txt input; defer GitHub Action and exporters
Evidence (issues read directly, a small qualitative sample, not a demand estimate): users hand-convert YOLO labels to COCO
JSON and get AP 0 from off-by-one ids (ultralytics#19456, #18251); a custom-data user was told to supply COCO JSON
(#24637); users ask which objects are FP/FN (#3342, #5296, #24859). Our own run hit the same id trap (6.2% vs 38.6%).
Counter-evidence: Ultralytics 8.4.40 added per-image precision/recall (#18428), so the differentiator is the *per-object diff
between two models*, not per-image metrics; nothing found shows demand for two-model comparison of txt files as such.
Searches for a CI/mAP-gate Action and for prediction exporters found no on-topic request; exit codes and `--markdown`
already cover CI. Both deferred.
Codex challenge (conditional go) accepted: plain-text names instead of a YAML parser, no behaviour-only mode for txt,
JPEG/PNG only, mirrored paths for GT, error when a directory matches nothing, coverage/floor/duplicate warnings, real
paired acceptance run. Partly accepted: zero-size *predictions* are allowed (clipping can produce them and the JSON route
accepts them); EXIF rotation is supported rather than rejected (phone photos are common, Ultralytics applies it);
no opt-in for a model with no detections at all (exit 2 is the safe result in CI).

## D14 — 2026-12-29 — Active development stopped; maintenance only (owner)
The owner asked to stop the automated work after the 2026-12-29 run and move on to another project. Evidence at that point: 0 stars,
0 issues, 4 unique visitors in 14 days, no confirmed outside user; the tool does what it was built for, but demand is unproven.
- The scheduled task `visiondiff-autopilot` is disabled. Do not re-enable it, or start new features, research or growth work, unless the owner asks.
- Still in scope when the owner opens a session: finishing 0.3.1, reproduced bugs, security issues. All review, licensing and safety rules stay.
- The repository, PyPI package and demo stay available. Paused tasks are kept in TASKS.md.
