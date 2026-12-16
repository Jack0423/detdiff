#!/usr/bin/env python3
"""Turn the demo report into the public demo page (GitHub Pages only; reports users generate are unchanged).

usage: build_demo_page.py <report.html> <index.html>
Adds a title and description for search results and a banner that says what the page is and links to the repository.
"""

import sys
from pathlib import Path

REPO = "https://github.com/Jack0423/detdiff"
URL = "https://jack0423.github.io/detdiff/"
TITLE = "detdiff live demo: compare two object detection models"
DESCRIPTION = (
    "Example detdiff report (synthetic data): mAP improves while recall drops for two classes. See which images, objects and "
    "classes got worse between two versions of an object detection model."
)
OLD_TITLE = "<title>detdiff report</title>"
SET_TITLE = "document.title = D.title;\n"  # would replace TITLE when the page runs
HEAD = f"""<title>{TITLE}</title>
<meta name="description" content="{DESCRIPTION}">
<link rel="canonical" href="{URL}">
<meta property="og:title" content="{TITLE}">
<meta property="og:description" content="{DESCRIPTION}">
<meta property="og:url" content="{URL}">
<meta property="og:image" content="https://raw.githubusercontent.com/Jack0423/detdiff/main/docs/assets/report-summary.jpg">"""
BANNER = f"""<body>
<p style="margin:0;padding:10px 24px;border-bottom:1px solid var(--line)">Live demo of
<a style="color:var(--acc)" href="{REPO}">detdiff</a>, an open-source tool that shows what got worse between two
versions of an object detector. Synthetic data, no real model. Try it: <code>pip install detdiff</code>, then
<code>detdiff demo</code>.</p>"""


def build(html: str) -> str:
    for marker in (OLD_TITLE, "<body>", SET_TITLE):
        if html.count(marker) != 1:
            raise ValueError(f"expected exactly one {marker!r} in the report; was the template changed?")
    return html.replace(OLD_TITLE, HEAD).replace("<body>", BANNER).replace(SET_TITLE, "")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    Path(sys.argv[2]).write_text(build(Path(sys.argv[1]).read_text(encoding="utf-8")), encoding="utf-8")
