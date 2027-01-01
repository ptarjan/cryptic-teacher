#!/usr/bin/env python3
# Does /puzzles/ describe each series without counting it?
# The hub must not print a series' puzzle total, and each series with enough rated puzzles
# gets a difficulty strip whose median sits where its middle puzzle is.
# Each series has a landing page at /puzzles/series/<series>/ that leads with
# its newest puzzle ("today's No 29" only when it is dated today, else
# "latest"), and the hub and the year listings link to it; and the site
# stages with /puzzles/series/ in it. A reprinting paper is listed by its
# reprint rows, which link to the originals.
#
#     python3 tests/test_series_hub.py
#
# A synthetic index, so nothing here reads the corpus or writes to the tree.
import sys

import _path  # puts tools/ on sys.path

fails = []


def result(key, ok):
    if ok is True:
        print(f"ok   {key}")
    else:
        fails.append(key)
        print(f"FAIL: {key}")


import re
import build_seo_pages as B

ps = [{"series": "times", "number": i, "id": f"times-{i}", "date": "2025-01-01",
       "hasSolutions": True,
       "difficulty": {"percentile": 10 * (i % 10), "band": "Tough" if i % 10 >= 5 else "Gentle"}}
      for i in range(30)]
page = B.hub_page({"puzzles": ps})
section = page.split('<section class="s-series"', 1)[1].split("</section>", 1)[0]
desc = lambda pg: re.search(r'<meta name="description" content="([^"]*)"', pg).group(1)
result("NOTOTAL", "30 puzzle" not in section and not re.search(r"\d", desc(page)))
result("STRIP", page.count('class="chart strip"') == 1 and "harder than 50%" in page
      and "diff-tough" in page and 'class="median"' in page)
result("FEW", B.difficulty_strip("x", ps[:B.STRIP_MIN - 1]) == "")

from datetime import date
for p in ps:
    p["date"] = f"2025-01-{1 + p['number'] % 28:02d}"
    p["setter"] = "Brummie"
ps.sort(key=lambda p: p["date"], reverse=True)
idx = {"puzzles": ps}
years = B.listings(idx)["times"]
newest = ps[0]
title = lambda pg: re.search(r"<title>(.*?)</title>", pg).group(1)
today = B.series_page("times", years, date.fromisoformat(newest["date"]))
other = B.series_page("times", years, date(2030, 1, 1))
result("TODAY", title(today) == f"Times Cryptic crossword answers – today's No {newest['number']} by Brummie")
result("LATEST", "– latest No" in title(other) and "today" not in title(other))
result("LEADS", today.index(f'puzzles/{newest["id"]}/') < today.index("Recent puzzles"))
result("NOCOUNT", "30 puzzle" not in today and "30 crossword" not in today)
years = today.split('class="s-years">', 1)[1].split("</p>", 1)[0]
result("YEARS", years.count("<a ") == 1 and ">2025</a>" in years and "(" not in years)
out = dict(B.series_pages(idx, date(2030, 1, 1)))
result("PATHS", B.ROOT / "puzzles/series/times/index.html" in out
      and "refresh" in out[B.ROOT / "puzzles/series/index.html"])
import tempfile, pathlib, stage_site
with tempfile.TemporaryDirectory() as tmp:
    src = pathlib.Path(tmp, "src")
    for rel in ("puzzles/series/index.html", "puzzles/series/times/index.html",
                "puzzles/series/times/2025/index.html"):
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(rel)
    # Two PUBLISH globs match puzzles/series/index.html; staging must take it once.
    result("STAGE", len(stage_site.stage(src, pathlib.Path(tmp, "out"))) == 3)
result("LINKED", f'{B.BASE}/puzzles/series/times/"' in page
      and f'{B.BASE}/puzzles/series/times/"' in B.listing_page("times", "2025", ps, None, None))
# One way to say each thing. A badge says what it means itself, so no page that lists
# puzzles explains the labels in a paragraph; each links back to /puzzles/; the badges and the percentile sentence are built by one
# helper each, and the app's chips and tooltip say what the pages say.
listing = B.listing_page("times", "2025", ps, None, None)
result("YEARDESC", not re.search(r"\d+ Times", desc(listing)) and "30" not in desc(listing))
rows = (today, listing)
result("LEGEND", all('title="You can check and reveal answers. There are no hints yet."' in pg for pg in rows)
      and all('title="It is harder than ' in pg for pg in rows)
      and not any(w in pg for pg in (page, *rows) for w in ("how difficulty is rated", "how enjoyment is rated", "Gentle, Moderate")))
result("YEARSTRIP", listing.count('class="chart strip"') == 1)
result("HUBLINK", all(f'href="{B.BASE}/puzzles/"' in pg and "All papers" not in pg for pg in rows))
import pathlib
src = __import__("builder_src").read(pathlib.Path(B.__file__).parent.parent)
app = __import__("app_src").read(pathlib.Path(B.__file__).parent.parent)
result("ONEWAY", src.count("def rating_badge(") == 1 and src.count('class="badge series"') == 1
      and src.count("harder than ") == 1
      and B.harder_than("${d.percentile}") in app and app.count("function ratingBadge(") == 1)
# Clue counts beside words (/learn/, /indicators/, /abbreviations/) come from
# build_abbreviations.count_html() alone; a showcase note wears the app's
# feature-tag look, not the coverage badge's.
result("COUNTS", not re.search(r'class="muted[^"]*">\{[^}]*:,\}', src))
result("NOTE", '<span class="badge feature">65 letters</span>' in B.hub_row(ps[0], "65 letters")
      and 'class="badge feature"' in app)
# A reprinting paper keeps its series page, listed by its reprint rows, each
# linking to the original's answer page; a reprint of a puzzle without answers
# is not listed.
rp = {"puzzles": ps, "reprints": [
    {"id": "globeandmail-3146", "series": "globeandmail", "number": 3146, "date": "2025-03-01",
     "name": "Globe and Mail cryptic crossword No 3,146", "reprintOf": ps[0]["id"]},
    {"id": "globeandmail-3147", "series": "globeandmail", "number": 3147, "date": "2025-03-02",
     "name": "x", "reprintOf": "times-999"}]}
gm = B.listings(rp).get("globeandmail", {})
gpage = B.listing_page("globeandmail", "2025", gm.get("2025", []), None, None)
result("REPRINT", [p["number"] for ps_ in gm.values() for p in ps_] == [3146]
      and f'{B.BASE}/puzzles/{ps[0]["id"]}/' in gpage and "No 3,146" in gpage
      and sum(map(len, B.listings(rp)["times"].values())) == len(ps))

print("PASS" if not fails else f"FAIL: {', '.join(fails)}")
sys.exit(1 if fails else 0)
