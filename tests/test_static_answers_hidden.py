#!/usr/bin/env python3
# A static puzzle page (/puzzles/<id>/) keeps every answer in its HTML for
# search engines but shows none until tapped: the answer, "Why it fits", the
# wordplay pieces, "Put together" and "How it works" sit inside the clue's
# <details class="s-ans">, closed. Anything that spells the answer outside it
# fails here. Fixtures only: no corpus needed.
import _path  # puts tools/ on sys.path
import re

import build_seo_pages as B

fails = 0
def check(name, ok, got=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else got)

ANSWER = "ZEPHYRS"
entry = {
    "number": 7, "direction": "across", "clue": {"text": "Soft breezes, sort of, in a wild hurry (7)"},
    "solution": ANSWER,
    "annotation": {
        "answer": ANSWER,
        "definitions": [{"text": "Soft breezes"}],
        "type": ["anagram"],
        "indicators": [{"text": "wild", "note": "wild signals an anagram"}],
        "explanation": {"definitionFit": "ZEPHYRS are gentle winds.",
                        "surface": "A hurried walk in the park.",
                        "walkthrough": "Anagram of SORT OF gives ZEPHYRS."},
        "blocks": [{"clueFragment": "sort of", "gives": "ZEPHYRS"}],
        "assembly": {"pieces": ["ZEPH", "YRS"]},
    },
}
plain = {"number": 9, "direction": "down", "clue": {"text": "Pet (3)"}, "solution": "CAT"}

for e, ans in ((entry, ANSWER), (plain, "CAT")):
    html = B.clue_html(e, pid="x-1")
    m = re.search(r'<details class="s-ans"><summary>Reveal answer</summary>(.*?)</details>', html, re.S)
    check(f"{ans}: the answer sits behind one Reveal answer tap", bool(m) and f"<b>{ans}</b>" in m.group(1), html)
    outside = re.sub(r"<details.*?</details>", "", html, flags=re.S)
    check(f"{ans}: no <details> is open", "<details open" not in html)
    check(f"{ans}: the answer is nowhere outside the tap",
          ans not in re.sub(r"<h3>.*?</h3>", "", outside, flags=re.S), outside)
    check(f"{ans}: no bold answer outside the tap", "<b>" not in outside, outside)

outside = re.sub(r"<details.*?</details>", "", B.clue_html(entry, pid="x-1"), flags=re.S)
for label in ("Why it fits", "Put together", "Wordplay, piece by piece", "How it works"):
    check(f"'{label}' is behind the tap", label not in outside, outside)
check("the definition stays visible", "Soft breezes" in outside)

# The page-level text may not spell an answer in meta or og descriptions either.
puz = {"id": "x-1", "series": "everyman", "number": 4172, "setter": None, "date": "2026-10-04",
       "name": "x", "entries": [entry, plain], "dimensions": {"cols": 15, "rows": 15}}
B.site_card_alt = lambda: "A cryptic clue explained in three steps."  # the real one reads the corpus
page = B.puzzle_page(puz, None, None, None)
head = page.split("</head>")[0]
check("no answer in the page's head (meta, og, JSON-LD)", ANSWER not in head and "CAT" not in head)
body = re.sub(r"<details.*?</details>", "", page.split("</head>")[1], flags=re.S)
check("no answer in the visible page body", ANSWER not in re.sub(r"<h3>.*?</h3>", "", body, flags=re.S))

raise SystemExit(1 if fails else 0)
