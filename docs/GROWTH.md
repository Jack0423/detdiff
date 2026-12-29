# Growth

Goal: 1,000 organic stars through real usefulness. Forbidden: buying/swapping stars, bots, impersonation,
fake testimonials, unsolicited DMs, spam. Only post on authorized accounts and follow each community's rules.

## Metrics log (only verified numbers, from the GitHub API)
| Date | Stars | Forks | Views 14d (uniq) | Clones 14d (uniq) | Issues | Note |
|---|---|---|---|---|---|---|
| 2026-12-13 | 0 | 0 | 0 (0) | n/a | 0 | repo made public, v0.1.0 GitHub release; PyPI 0.1.0 published |
| 2026-12-13 (late) | 0 | 0 | 0 (0) | 0 (0) | 0 | traffic API not yet populated; pypistats 404 (package too new); C1/C2 case studies published |
| 2026-12-14 | 0 | 0 | 0 (0) | 0 (0) | 0 | pypistats: 84 downloads (day = week = month; first data, likely mostly mirrors/bots — not user evidence); no referrers |
| 2026-12-15 | 0 | 0 | 18 (7) | 290 (47) | 0 | all on 2026-12-13, when CI ran often (clones are mostly CI); 13 of the 18 views are Actions pages, 5 (4 uniq) the repo page; only referrer github.com 2 (1); pypistats day 100, month 184. Still "not seen": no evidence about value |
| 2026-12-16 | 0 | 0 | 18 (7) | 290 (47) | 0 | traffic API shows no change since 2026-12-15; referrer github.com 2 (1); pypistats day 74, week = month 258 (mirrors/CI included). Still "not seen" |
| 2026-12-22 | 0 | 0 | 42 (12) | 781 (196) | 0 | page views (42) and clones stop with our own work: views on 12-13 to 12-16 only, 0 on 12-17 to 12-20; clones fell from 129 on 12-16 to 0-7 a day once CI was idle, which fits clones being mostly CI (not proven). Repo page 12 views (5 uniq), other listed paths are Actions pages; only referrer github.com 6 (2), no search engine. pypistats day 3, week 130, month 314: no release since 12-15; why downloads vary is unknown. Still "not seen"; no evidence about value |
| 2026-12-29 | 0 | 0 | 18 (4) | 416 (132) | 0 | window 12-15 to 12-28: 17 of the 18 views fall on 12-15/16, one on 12-24, none on the other days; repo page 4 views (1 uniq), nearly all other listed paths are Actions pages; only referrer github.com 3 (1). Clones 153, 129 and 103 on our work days 12-15, 12-16 and 12-22, else 0-7 a day. pypistats day 0, week 32, month 346. The C3 page (12-22) is not in the top paths and no search referrer appears after one week. Still "not seen"; no evidence about value |

## Experiments
| # | Hypothesis | Action | Measure | Status |
|---|---|---|---|---|
| G1 | A real report screenshot + live demo make the value clear in seconds | README hero image, live demo on Pages | star/unique-visitor ratio | running since 2026-12-13 |
| G2 | Searchers for detector regression / INT8 drop find the repo | description + 10 topics, clear repo name | referrers (search, topics) | running since 2026-12-13 |
| G8 | A low-effort feedback form yields real use cases | "I tried it" issue form, README link | feedback issues; formats requested | running since 2026-12-13 |
| G5 | Show HN / r/computervision (owner posts, disclosed as author) | optional owner action B3 — not a dependency | 7-day stars delta, referrers | optional |
| G3 | A GitHub Action lowers CI adoption cost | deferred (v0.2, needs user evidence) | — | not started |
| G4 | Exporter walkthroughs bring Ultralytics/torchvision users | C1 torchvision case study, C2 verified Ultralytics guide | referrers to docs pages | in progress (A2) |
| G10 | Accepting YOLO txt directly removes the conversion step that blocks Ultralytics users | 0.3.0 YOLO txt input, guide Option B (D13) | feedback issues mentioning YOLO txt, views of the guide page | running since 2026-12-15 (0.3.0) |
| G11 | Visitors to the demo page had no way to reach the project, and the repo had no homepage link | 2026-12-16: demo page banner + search description, repo homepage, topics yolo/onnx/quantization | referrer jack0423.github.io, repo unique views (conversion itself is not measurable) | running |
| G9 | Real-model comparison case studies are indexable and get linked | C1, C2 and, with PR #5, C3 (INT8; answers "INT8 model detects nothing", a publicly reported problem) published as docs pages + README links | views of the page, search referrers | in progress (A2) |

### Interpreting low feedback (corrected per Amendment A2 §3/§4)
Low stars/feedback alone cannot tell "not seen" from "seen but not valuable". The funnel separates them:
| Stage | Measure (verified source) | If weak, it suggests |
|---|---|---|
| Seen | repo views/uniques, referrers, search impressions of docs pages, PyPI downloads | visibility problem |
| Understood | star-or-click-through ratio per unique visitor; demo-page visits from README | README/positioning problem |
| Tried | PyPI downloads net of CI mirrors; `detdiff demo` mentions; issues | first-run friction |
| Valued | repeat use, feedback forms, issues asking for more, stars after trying | product value |
Experiments are chosen to move one stage at a time (e.g. a new indexable case study raises "seen" without changing the
product; a README rewrite targets "understood" with constant traffic).
Measurement limits (Codex A2-1): GitHub traffic keeps only 14 days and top-10 paths/referrers → snapshot weekly into
the table below; it cannot attribute README→demo conversion. PyPI downloads include mirrors and CI and say nothing
about humans or repeat use. No page analytics or Search Console (would need owner accounts / third-party tracking).
So "valued" is judged only from explicit signals: feedback-form reports, issues, stars after a tried run, external
links. Sparse observations leave "value" unresolved rather than proving either hypothesis.

## Prepared but not posted
Nothing posted outside the repository. The agent does not post to Show HN, Reddit or other projects' issues
(AI-content and self-promotion rules; owner task B3). Evidence and channel rules: docs/USER_RESEARCH.md.

### Launch notes (talking points, not final copy — Show HN text should be written by the owner)
- Problem in one line: "mAP went up, but did anything break?" — retraining/INT8/ONNX can silently drop a class.
- Two scenarios: (1) with ground truth → which objects were lost/gained, per class and size, CI gate;
  (2) without ground truth → what an export or library upgrade changed (cf. ultralytics#26269, where a user wrote a script for exactly this).
- Proof points (all verifiable): zero dependencies; AP equals pycocotools in tests; 5k images / 1M detections in ~30 s on a laptop CPU; one offline HTML file.
- Honest limits: COCO JSON or YOLO txt input; boxes only; synthetic demo data.
- Ask for feedback, never for stars or votes.
