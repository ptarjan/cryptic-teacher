#!/usr/bin/env python3
# A difficulty or enjoyment label is drawn by ONE helper per language (rating_badge()
# in tools/page_badges.py, ratingBadge() in badges.js) and nowhere else, so the
# pages and the app cannot drift; each label has one colour variable in the stylesheets that
# the badge, the charts' bars and their keys all read; and every label has a page.
#
#     python3 tests/test_rating_badges.py
import re
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import build_seo_pages as B
import builder_src
import difficulty as D
import enjoyment as E

root = Path(__file__).resolve().parent.parent
got = {}
literal = re.compile(r'class="[^"]*\bbadge (?:diff|joy)\b|badge (?:diff|joy)\b[^"]*"')

got["PY_ONE_HELPER"] = not literal.search(builder_src.read(root))
got["PAGES_USE_HELPER"] = not any(literal.search((root / "tools" / f).read_text(encoding="utf-8"))
                                  for f in ("enjoyment_page.html", "difficulty_page.html"))
apps = {f.name: f.read_text(encoding="utf-8") for f in root.glob("web/app/*.js")}
got["JS_ONE_HELPER"] = [n for n, t in apps.items() if literal.search(t)] == [] and \
    "badge ${kind} ${kind}-${w}" in apps["badges.js"]

for kind, words in (("diff", [b.lower() for _, b in D.BANDS]), ("joy", list(E.BANDS))):
    for w in words:
        a, plain = B.rating_badge(kind, w), B.rating_badge(kind, w, False)
        got[f"SAYS_{kind}_{w}"] = ' title="' in (B.joy_badge(w) if kind == "joy" else B.diff_badge(w, pct=40))
        got[f"BADGE_{kind}_{w}"] = (a.startswith(f'<a class="badge {kind} {kind}-{w}" href="')
                                    and a.endswith(f"/{w}/\">{w}</a>")
                                    and plain == f'<span class="badge {kind} {kind}-{w}">{w}</span>')
got["NO_LABEL_NO_BADGE"] = B.rating_badge("joy", None) == "" and B.joy_badge(None) == ""

css = "".join((root / "web" / f"{n}.css").read_text(encoding="utf-8") for n in ("shared", "app", "site"))
for kind, words in (("diff", [b.lower() for _, b in D.BANDS]), ("joy", list(E.BANDS))):
    for w in words:
        var = f"--{kind}-{w}"
        got[f"CSS_{kind}_{w}"] = (css.count(f"{var}:") >= 2                       # light and dark
                                  and f".badge.{kind}-{w}" in css
                                  and f"color: var({var})" in css
                                  and f".hbars .seg.{kind}-{w} {{ background: var({var}); }}" in css)

idx = {"puzzles": [{"id": "times-1", "number": 1, "series": "times", "date": "2026-01-01", "joy": "loved",
                    "difficulty": {"band": "Tough"}}]}
page = B.label_page("diff", "tough", idx)
got["LABEL_PAGE"] = "/difficulty/\">How difficulty is rated" in page and "times-1" in page
page = B.label_page("joy", "loved", idx)
got["LABEL_PAGE_JOY"] = "/enjoyment/\">How enjoyment is rated" in page and "times-1" in page
got["LABEL_PATHS"] = sorted(str(p.relative_to(B.ROOT)) for p, _ in B.label_pages(idx))[:2] == \
    ["difficulty/brutal/index.html", "difficulty/gentle/index.html"]
got["SPACED"] = B.spaced("TAXIRANK", "4,4") == "TAXI RANK" and B.spaced("ABC", "3") == "ABC" \
    and B.spaced("ABCD", "2-2") == "ABCD"

bad = [k for k, v in got.items() if v is not True]
for k in bad:
    print(f"FAIL: expected '{k} True'")
if bad:
    sys.exit(1)
print("rating badges: ok")
