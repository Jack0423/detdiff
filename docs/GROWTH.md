# Growth

Goal: 1,000 organic stars through real usefulness. Forbidden: buying/swapping stars, bots, impersonation,
fake testimonials, unsolicited DMs, spam. Only post on authorized accounts and follow each community's rules.

## Metrics log (only verified numbers, from the GitHub API)
| Date | Stars | Forks | Views 14d (uniq) | Clones 14d (uniq) | Issues | Note |
|---|---|---|---|---|---|---|
| 2026-12-13 | 0 | 0 | 0 (0) | n/a | 0 | repo made public, v0.1.0 GitHub release; PyPI 0.1.0 published |

## Experiments
| # | Hypothesis | Action | Measure | Status |
|---|---|---|---|---|
| G1 | A real report screenshot + live demo make the value clear in seconds | README hero image, live demo on Pages | star/unique-visitor ratio | running since 2026-12-13 |
| G2 | Searchers for detector regression / INT8 drop find the repo | description + 10 topics, clear repo name | referrers (search, topics) | running since 2026-12-13 |
| G8 | A low-effort feedback form yields real use cases | "I tried it" issue form, README link | feedback issues; formats requested | running since 2026-12-13 |
| G5 | Show HN / r/computervision (owner posts, disclosed as author) | owner task B3 | 7-day stars delta, referrers | waiting for owner |
| G3 | A GitHub Action lowers CI adoption cost | deferred (v0.2, needs user evidence) | — | not started |
| G4 | Exporter walkthroughs bring Ultralytics/torchvision users | deferred (needs YOLO txt, D6) | — | not started |

Decision rule: after 4 weeks of G1/G2/G8, if fewer than 3 feedback issues and no organic referrers, the
problem is distribution, not features — prioritise B3 posts and one real-model tutorial over new code.

## Prepared but not posted
Nothing posted outside the repository. The agent does not post to Show HN, Reddit or other projects' issues
(AI-content and self-promotion rules; owner task B3). Evidence and channel rules: docs/USER_RESEARCH.md.

### Launch notes (talking points, not final copy — Show HN text should be written by the owner)
- Problem in one line: "mAP went up, but did anything break?" — retraining/INT8/ONNX can silently drop a class.
- Two scenarios: (1) with ground truth → which objects were lost/gained, per class and size, CI gate;
  (2) without ground truth → what an export or library upgrade changed (cf. ultralytics#26269, where a user wrote a script for exactly this).
- Proof points (all verifiable): zero dependencies; AP equals pycocotools in tests; 5k images / 1M detections in ~30 s on a laptop CPU; one offline HTML file.
- Honest limits: COCO JSON input only (YOLO txt planned); boxes only; synthetic demo data.
- Ask for feedback, never for stars or votes.
