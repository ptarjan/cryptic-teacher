#!/usr/bin/env python3
# Can /enjoyment/ describe a rule other than the code's? Its prose holds no
# figure (every number is a {{placeholder}} filled from the code), it quotes the
# thresholds in force, it uses the app's own wording for the two marks, and its
# takeaways follow the counts under them.
#
#     python3 tests/test_enjoyment_page.py
import re
import sys
from collections import Counter
from pathlib import Path

import _path  # puts tools/ on sys.path
import build_seo_pages as B
import enjoyment_stats as S
import nice_clue
import solver_pick

got = {}
tpl = B.ENJOYMENT_TEMPLATE.read_text(encoding="utf-8")
prose = re.sub(r"<!--.*?-->", "", tpl, flags=re.S)
prose = re.sub(r"<[^>]*>", "", prose)               # tags: an h2 is not a figure
prose = re.sub(r'"[^"]*"', "", prose)               # quoted namings ("9d, 24a")
got["NO_FIGURES"] = not re.search(r"\d", re.sub(r"\{\{\w+\}\}", "", prose))

idx = {"puzzles": [{"series": "toughie", "joy": j, "difficulty": {"band": "Tough"}} for j in ("loved", "loved", "mixed")]}
page = B.enjoyment_page(idx, [])
got["FILLED"] = "{{" not in page and 'id="nice-clue"' in page and 'id="solvers-pick"' in page and 'id="enjoyment"' in page
got["TIGHT"] = f"needs {nice_clue.TIGHT:g} or less" in page.replace("\n", " ") or f"{nice_clue.TIGHT:g} or less" in page
got["MIN_NAMES"] = f"A clue named by\n{solver_pick.MIN_NAMES} different" in page or f"{solver_pick.MIN_NAMES} different commenters" in page.replace("\n", " ")

got["UNRATED"] = "badge joy joy-" in page and "<td>" not in B.enjoyment_page({"puzzles": []}, [])
got["RATED"] = "<td>2</td><td>0</td><td>0</td><td>1</td>" in page
nice_clue.TIGHT = 0.25
solver_pick.MIN_NAMES = 3
changed = B.enjoyment_page(idx, [])
got["FOLLOWS_CODE"] = "0.25 or less" in changed.replace("\n", " ") and "3 different commenters" in changed.replace("\n", " ")

app = (Path(__file__).resolve().parent.parent / "app-teach.js").read_text(encoding="utf-8")
got["APP_WORDS"] = f'"{S.NICE_SENTENCE}"' in app and f'"{S.PICK_SENTENCE}"' in app

name = str.title
loved = Counter(loved=30, liked=30, average=20, mixed=20)
poor = Counter(loved=0, liked=10, average=50, mixed=40)
said = S.paper_takeaway({"aa": loved, "bb": poor}, name)
got["PAPER"] = "60% of the Aa's" in said and "10% of the Bb's" in said
got["BAND_UP"] = "praised more often" in S.band_takeaway({"Easy": poor, "Hard": loved}, ["Easy", "Hard"])
got["BAND_THIN"] = S.band_takeaway({"Easy": Counter(loved=1), "Hard": Counter(loved=1)}, ["Easy", "Hard"]) == ""
got["NAMED"] = "times as often" in S.named_takeaway((200, 100, 1000, 100)) and S.named_takeaway((10, 5, 1000, 100)) == ""

bad = [k for k, v in got.items() if v is not True]
for k in bad:
    print(f"FAIL: expected '{k} True'")
if bad:
    sys.exit(1)
print("enjoyment page: ok")
