#!/usr/bin/env python3
# The Nation's heading "Cross-Word Puzzle No. 28" (1943-44 issues) is a title: NATION_TITLE allows a hyphen between the halves.
#
#     python3 tests/test_nation_hyphen_title.py
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r:.200}, got {got!r:.200})"))
    fails += not ok


def numbers(*texts):
    return sorted(fa.nation_hyphen_numbers([[(0, 0, 9, 5, " ".join(texts))]]))


check("hyphenated heading (1943-09-04)", [28], numbers("Cross-Word", "Puzzle", "No. 28"))
check("glued number", [28], numbers("Cross-Word", "Puzzle", "No.28"))
check("spaced heading", [187], numbers("Crossword", "Puzzle", "No.", "187"))
check("two words", [5], numbers("CROSS", "WORD", "PUZZLE", "No", "5"))
check("a plural is no figure", [], numbers("Crossword", "Puzzles"))
check("solution heading is no title", [], numbers("SOLUTION", "TO", "PUZZLE", "No.", "1152"))
check("running text is no title", [], numbers("The", "Crossword", "Puzzle", "will", "appear"))
check("a word of figure letters is no number", [], numbers("Crossword", "Puzzle", "solved", "in"))
check("a word after it is no number", [], numbers("Crossword", "Puzzle", "in", "5"))
check("no number is no title", [], numbers("Cross-Word", "Puzzle", "RECENTLY"))
check("glued, with the setter", [45], numbers("Cross-WordPuzzleNo.45by", "JAcK", "BARRETT"))
check("figures misread", [1150], numbers("Crossword", "Puzzle", "No.", "1i50"))
check("zero as o", [800], numbers("Crossword", "Puzzle", "No.8o0"))
check("a neighbour's words before it", [1274], numbers("piece", "Crossword", "Puzzle", "No.1274"))
check("scan's NATION_TITLE is as it was", None, fa.NATION_TITLE.match("Cross-Word Puzzle No. 28"))

# nation_hyphen_titled on a made edition directory with the page reads stubbed.
import datetime, json, tempfile
from pathlib import Path
root = Path(tempfile.mkdtemp()) / "NationScans1943" / "1943-09-04"
root.mkdir(parents=True)
(root / "pages.json").write_text(json.dumps({"crossword_pages": [{"leaf": 29}]}))
scan = {"date": "1943-09-04", "puzzles": [], "solutions": [], fa.WHOLE_UNTITLED: True}


def page(*texts):
    return [(10 * i, 100 * i, 10 * i + 9, 100 * i + 20, t) for i, t in enumerate(texts)]


def titled(reads):
    real = fa.nation_page_reads
    fa.nation_page_reads = lambda key: reads
    try:
        return fa.nation_hyphen_titled(root, dict(scan))
    finally:
        fa.nation_page_reads = real


both = {"ch": page("Cross-Word Puzzle No. 28"), "en5": page("Cross-Word Puzzle No. 28")}
out = titled(both)
check("two readers agree: titled", [28], [p["number"] for p in out["puzzles"]])
check("stamped", True, bool(out.get(fa.NATION_HYPHEN_READ)))
check("one reader: no title", [], titled({"ch": both["ch"], "en5": page("nothing here")})["puzzles"])
check("number off its date: no title", [], titled({"ch": page("Cross-Word Puzzle No. 4217"), "en5": page("Cross-Word Puzzle No. 4217")})["puzzles"])
check("d None is given back", scan, fa.nation_hyphen_titled(None, scan))

# due(): a Nation page read with no title (wholeUntitled, no verdict) before the cutoff is due; a titled, a verdict-bearing and another paper's are not.
import fix_reasons
reason = next(r for r in fix_reasons.registered().values() if r.text.startswith("Nation page read with no title found"))
row = {"edition": "NationScans1943/1943-09-04", "inputs": "x", "scanKey": fa.scan_key(fa.NATION), "readAt": "2026-12-08T17:55:55+00:00", "verdicts": [],
       "scan": {"date": "1943-09-04", "puzzles": [], "solutions": [], fa.WHOLE_UNTITLED: True}}
check("untitled Nation page due", True, bool(reason.due(row)))
check("page with a puzzle not due", False, bool(reason.due({**row, "scan": {**row["scan"], "puzzles": [{"number": 28}]}})))
check("page with a verdict not due", False, bool(reason.due({**row, "verdicts": [{"number": 28}]})))
check("another paper's page not due", False, bool(reason.due({**row, "edition": "GaleSundayTimes1933UKEnglish/1933-10-22"})))
check("read after the push not due", False, bool(reason.due({**row, "readAt": "2999-01-01T00:00:00+00:00"})))
sys.exit(1 if fails else 0)
