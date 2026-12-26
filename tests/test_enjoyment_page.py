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

flat = " ".join(page.split())
got["RATED"] = "badge joy joy-" in page and "among the 3 puzzles solvers have rated" in flat
got["CUTS"] = all(f"top {round(100 * (1 - c))}%" in flat for c in B.enjoyment.CUTS)
got["CTC_LINK"] = f'href="{B.CTC_CHANNEL}"' in page
# Too few rated puzzles to compare a paper's thirds: no chart of them and no sentence.
got["THIN"] = "hardest third" not in page and "class=\"takeaway\"></p>" not in page
nice_clue.TIGHT = 0.25
solver_pick.MIN_NAMES = 3
B.enjoyment.CUTS = (0.8, 2 / 3, 1 / 3)
changed = " ".join(B.enjoyment_page(idx, []).split())
got["FOLLOWS_CODE"] = "0.25 or less" in changed and "3 different commenters" in changed and "The top 20% are loved" in changed

app = (Path(__file__).resolve().parent.parent / "web/app/app-teach.js").read_text(encoding="utf-8")
got["APP_WORDS"] = f'"{S.NICE_SENTENCE}"' in app and f'"{S.PICK_SENTENCE}"' in app

name = str.title
loved = Counter(loved=30, liked=30, average=20, mixed=20)
poor = Counter(loved=0, liked=10, average=50, mixed=40)
said = S.difficulty_takeaway([("aa", [poor, loved, loved]), ("bb", [loved, loved, poor]), ("cc", [poor, loved, poor])], name)
got["HARDER"] = said.startswith("Harder puzzles are enjoyed more on the Aa (loved or liked: 60% of the hardest third, 10% of the easiest).")
got["EASIER"] = "Easier puzzles are enjoyed more on the Bb (loved or liked: 10%" in said and "little difference on the Cc" in said
got["NO_PAPERS"] = S.difficulty_takeaway([], name) == "" and S.nice_takeaway((0, 0)) == ""
# A paper is split by its own difficulty, hardest last, and left out with too few.
rows = [{"series": "aa", "joy": "loved" if i >= 2 * S.MIN_THIRD else "mixed", "difficulty": {"index": i / 10}}
        for i in range(3 * S.MIN_THIRD)]
unrated = [{"series": "aa", "difficulty": {"index": 99}}, {"series": "aa", "joy": "loved"}]
got["THIRDS"] = S.by_difficulty(rows[::-1] + unrated) == [
    ("aa", [Counter(mixed=S.MIN_THIRD), Counter(mixed=S.MIN_THIRD), Counter(loved=S.MIN_THIRD)])]
got["THIRDS_THIN"] = S.by_difficulty(rows[1:]) == []
said = S.same_people_takeaway({"aa": (-1, -2, -.1), "bb": (-1, -2, -.5), "cc": (.5, -.1, 1), "dd": (1, .5, 2)}, "ee", name)
got["SAME_PEOPLE"] = said == ("People who comment on both praise the Aa and the Bb less often than the Ee, praise the Dd more "
                              "often than the Ee and show no clear preference between the Cc and the Ee.")
marks = [{"marks": {"clues": 30, "nice": 3}}, {"marks": {"clues": 10, "nice": 1}}, {}]
got["NICE_SHARE"] = S.nice_takeaway(S.nice_counts(marks)) == "10% of the 40 clues we have explained carry the mark."
got["JOY_WORDS"] = all(f'{w}: "{m}"' in (Path(__file__).resolve().parent.parent / "web/app/app-picker.js").read_text(encoding="utf-8")
                       for w, m in S.JOY_MEANING.items())
got["NAMED"] = "times as often" in S.named_takeaway((200, 100, 1000, 100)) and S.named_takeaway((10, 5, 1000, 100)) == ""

bad = [k for k, v in got.items() if v is not True]
for k in bad:
    print(f"FAIL: expected '{k} True'")
if bad:
    sys.exit(1)
print("enjoyment page: ok")
