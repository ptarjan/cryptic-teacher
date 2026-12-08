#!/usr/bin/env python3
# Every top-level page build_seo_pages writes (yield ROOT / "<dir>" / "index.html")
# must be published by tools/stage_site.py's PUBLISH list and ignored by
# .gitignore, or every page that links to it fails the Pages link check.
#
#     python3 tests/test_stage_lists_pages.py
import fnmatch
import re
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import stage_site

root = Path(__file__).resolve().parent.parent
src = (root / "tools" / "build_seo_pages.py").read_text(encoding="utf-8")
pages = sorted(set(re.findall(r'yield ROOT / "(\w+)" / "index\.html"', src)))
ignored = (root / ".gitignore").read_text(encoding="utf-8").split()
bad = []
for d in pages:
    rel = f"{d}/index.html"
    if not any(fnmatch.fnmatch(rel, g) for g in stage_site.PUBLISH):
        bad.append(f"{rel} is not in stage_site.PUBLISH")
    if f"/{rel}" not in ignored:
        bad.append(f"/{rel} is not in .gitignore")
# The label pages, /difficulty/<band>/ and /enjoyment/<word>/, one level down.
for sample in ("difficulty/gentle/index.html", "enjoyment/loved/index.html", "setters/azed/index.html"):
    if not any(fnmatch.fnmatch(sample, g) for g in stage_site.PUBLISH):
        bad.append(f"{sample} is not in stage_site.PUBLISH")
    if f"/{sample.split('/')[0]}/*/index.html" not in ignored:
        bad.append(f"/{sample.split('/')[0]}/*/index.html is not in .gitignore")
if len(pages) < 6:
    bad.append(f"found only {pages}: the pattern no longer matches how pages are yielded")
for b in bad:
    print("FAIL:", b)
if bad:
    sys.exit(1)
print(f"stage lists: ok ({', '.join(pages)})")
