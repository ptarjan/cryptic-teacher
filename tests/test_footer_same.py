#!/usr/bin/env python3
# The homepage's footer is the footer of every generated page: one source
# (build_seo_pages.FOOTER_BLOCK), emitted by the page template and inside the
# homepage's generated nav block, and the committed index.html carries it
# (and no second, hand-written footer). While the app shows a puzzle, the crawl
# links and all but the footer's short line are not shown.
#
#     python3 tests/test_footer_same.py
import re
import sys
from datetime import date

import _path  # puts tools/ on sys.path
import build_seo_pages as B

idx = {"puzzles": [{"series": "cryptic", "number": 1, "id": "cryptic-1", "date": "2026-09-30",
                    "hasSolutions": True}]}
home = B.homepage_nav(idx, date(2026, 9, 30))
committed = B.ROOT.joinpath("index.html").read_text(encoding="utf-8")
checks = {
    "PAGES": B.FOOTER.startswith(B.FOOTER_BLOCK),
    "HOME": home.rstrip().endswith(B.FOOTER_BLOCK + "\n" + B.NAV_END),
    "COMMITTED": B.FOOTER_BLOCK in committed and len(re.findall(r"<footer>", committed)) == 1,
    "QUIET_APP": "html.ct-solve .seo-nav, html.ct-solve .foot-more { display: none; }"
                 in B.ROOT.joinpath("web/app.css").read_text(encoding="utf-8"),
}
for k, v in checks.items():
    print(k, v)
    if not v:
        print(f"FAIL: {k}")
        sys.exit(1)
print("PASS")
