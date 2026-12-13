# Growth

Goal: 1,000 organic stars through real usefulness. Forbidden: buying/swapping stars, bots, impersonation,
fake testimonials, unsolicited DMs, spam. Only post on authorized accounts and follow each community's rules.

## Stars log (only verified numbers)
| Date | Stars | Source |
|---|---|---|
| 2026-12-13 | n/a — repository not yet published | — |

## Planned experiments (run only after v0.1.0 is public)
| # | Hypothesis | Audience | Action | Measure |
|---|---|---|---|---|
| G1 | A real before/after screenshot + 3-line example makes value clear in 10 s | GitHub visitors | README hero image from the real demo | star/visit ratio (GitHub traffic) |
| G2 | People searching for "compare yolo models" / "int8 accuracy drop per class" find us | CV engineers | GitHub topics, PyPI keywords, one honest tutorial "Find what INT8 broke" | referrers, PyPI downloads |
| G3 | A GitHub Action lowers CI adoption cost | MLOps teams | `visiondiff-action` wrapper | Action usage, issues |
| G4 | Integrations bring users from bigger ecosystems | Ultralytics/torchvision users | exporter walkthroughs (no AGPL code vendored) | referrers |
| G5 | Show HN / r/computervision (rules permitting, disclosed as author) | practitioners | one post per channel, no repeats | stars delta 7 days |

## Prepared but not posted
Nothing posted anywhere yet. Posting requires an authorized account. Evidence and channel rules: docs/USER_RESEARCH.md.

### Launch notes (talking points, not final copy — Show HN text should be written by the owner)
- Problem in one line: "mAP went up, but did anything break?" — retraining/INT8/ONNX can silently drop a class.
- Two scenarios: (1) with ground truth → which objects were lost/gained, per class and size, CI gate;
  (2) without ground truth → what an export or library upgrade changed (cf. ultralytics#26269, where a user wrote a script for exactly this).
- Proof points (all verifiable): zero dependencies; AP equals pycocotools in tests; 5k images / 1M detections in ~30 s on a laptop CPU; one offline HTML file.
- Honest limits: COCO JSON input only (YOLO txt planned); boxes only; synthetic demo data.
- Ask for feedback, never for stars or votes.
