#!/usr/bin/env python3
# Does fetch_puzzle.convert() refuse a mis-filed Guardian page and accept a
# re-published one?
#
#     python3 tests/test_fetch_puzzle_misfiled.py
#
# Both arrive with a `date` far from `webPublicationDate`. /crosswords/cryptic/1183
# serves Quiptic 1,183 under 1934 and must be refused; cryptic 26,752 was
# re-published on 2016-01-25 with its own date intact between its neighbours
# and must be filed.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json, pathlib, sys, tempfile
import _path  # puts tools/ on sys.path
import fetch_puzzle as fp
import puzzle_write
import puzzle_paths
from _check import indented as check, fails

DAY = 86_400_000
puzzle_paths.PUZZLE_DIR = pathlib.Path(tempfile.mkdtemp())
for n, d in ((26751, "2015-12-10"), (26753, "2015-12-12")):
    held = {"id": f"cryptic-{n}", "date": d}
    puzzle_paths.file_for(held).parent.mkdir(parents=True, exist_ok=True)
    puzzle_paths.file_for(held).write_text(json.dumps(held))

def page(number, date, published):
    return {"id": f"crosswords/cryptic/{number}", "number": number, "name": "x",
            "date": date, "webPublicationDate": published,
            "creator": {"name": "Setter"}, "dimensions": {"cols": 3, "rows": 1},
            "entries": [{"number": 1, "direction": "across",
                         "position": {"x": 0, "y": 0}, "length": 3,
                         "clue": "Feline (3)", "solution": "CAT", "group": ["1-across"],
                         "separatorLocations": {}}]}

def refused(data):
    try:
        fp.convert(data)
    except ValueError:
        return True
    return False

check("a re-published page whose date fits its neighbours is filed",
      not refused(page(26752, 1449792000000, 1453680000000)))
check("a page far from any neighbour is refused",
      refused(page(1183, -1134086400000, 1657756800000)))
check("a page between neighbours but dated a year away is refused",
      refused(page(26752, 1449792000000 - 365 * DAY, 1453680000000)))
# The archive's islands far below the run (cryptic 591, 1932) carry a date
# their own webPublicationDate agrees with, so no neighbour is needed.
island = page(591, -1187485200000, -1187485200000)
check("an archive page whose two dates agree is filed with no neighbours",
      not refused(island))
island["creator"] = {"name": "a"}
check("a one-letter creator is an anonymous placeholder, not a setter",
      fp.convert(island)["setter"] is None)
def raises(fn, *args):
    try:
        fn(*args)
    except ValueError as err:
        return str(err)
    return None

served = page(591, -1187485200000, -1187485200000)
check("a page that is the one requested passes", raises(fp.check_served, 591, served) is None)
msg = raises(fp.check_served, 592, served)
check("a page whose id is another number is refused, saying both",
      msg is not None and "requested cryptic/prize 592" in msg and "crosswords/cryptic/591" in msg)
served["id"] = "crosswords/quiptic/591"
check("a page whose id is another series is refused",
      raises(fp.check_served, 591, served) is not None)
check("the same page passes when that series is the one asked for",
      raises(fp.check_served, 591, served, "quiptic") is None)
def clues(prefix, n=10):
    return [{"clue": {"text": f"{prefix} clue number {i} (5)"}} for i in range(n)]

def held_puzzle(pid, date, entries):
    held = {"id": pid, "date": date, "entries": entries}
    puzzle_paths.file_for(held).parent.mkdir(parents=True, exist_ok=True)
    puzzle_paths.file_for(held).write_text(json.dumps(held))

def served(number, entries):
    return {"id": f"cryptic-{number}", "number": number, "entries": entries}

held_puzzle("quiptic-591", "2011-03-14", clues("alpha"))
held_puzzle("cryptic-25545", "2011-03-15", clues("beta"))
puzzle_write._CLUE_INDEX = None  # rebuilt from the scratch tree

msg = raises(puzzle_write.check_not_copy, served(591, clues("alpha")))
check("cryptic 591 carrying quiptic 591's clues is refused, naming both",
      msg is not None and "requested cryptic-591" in msg and "quiptic-591" in msg
      and "10 of 10" in msg)
msg = raises(puzzle_write.check_not_copy, served(2545, clues("beta")))
check("cryptic 2545 carrying cryptic 25545's clues (another number) is refused",
      msg is not None and "requested cryptic-2545" in msg and "cryptic-25545" in msg)
nearly = clues("beta")
nearly[0] = {"clue": {"text": "Reworded entirely (4)"}}
msg = raises(puzzle_write.check_not_copy, served(2545, nearly))
check("a copy with one of ten clues changed is still refused, saying 9 of 10",
      msg is not None and "9 of 10" in msg)
half = clues("beta")[:5] + clues("gamma")[5:]
check("a puzzle sharing half its clues is filed",
      raises(puzzle_write.check_not_copy, served(2545, half)) is None)
check("a genuine new puzzle is filed", raises(puzzle_write.check_not_copy, served(2546, clues("delta"))) is None)
check("a puzzle is not a copy of itself on refresh",
      raises(puzzle_write.check_not_copy, served(25545, clues("beta"))) is None)
# A held file below the threshold that a solve's corrected clue text lifts over it
# (book-23005 at 23 of 30 became 24 of 30 of telegraph-19859) is refused as a copy.
below = clues("beta")[:7] + clues("eps")[7:]
rewritten = clues("beta")[:9] + clues("eps")[9:]
held_puzzle("book-23999", "2011-03-16", below)
puzzle_write._CLUE_INDEX = None
old = {"id": "book-23999", "entries": below}
msg = raises(puzzle_write.check_not_become_copy, old, {"id": "book-23999", "entries": rewritten})
check("a rewrite that lifts a held file over the threshold is refused, naming the other",
      msg is not None and "cryptic-25545" in msg and "9 of 10" in msg)
check("a rewrite that stays under the threshold is allowed",
      raises(puzzle_write.check_not_become_copy, old, {"id": "book-23999", "entries": below}) is None)
check("a file already over the threshold is not refused again on rewrite",
      raises(puzzle_write.check_not_become_copy, {"id": "book-23998", "entries": clues("beta")},
             {"id": "book-23998", "entries": clues("beta")}) is None)
# A book's scan loses the ends of clues (book-23045 kept 19 of telegraph-19762's 32 whole and cut 12), so
# a new book id is a copy at 80% of clues that are the newspaper's, whole or cut short.
CLUES = [("Wherein lawyers", "may feel at home in many words"), ("Gardener planted", "seven rows of beans behind us"),
         ("Old sailors drink", "too much rum on Sundays"), ("Quick brown fox", "jumped over it"),
         ("Bishop vexed by", "a choir singing flat"), ("Jazz club hosts", "tired trumpeters nightly"),
         ("Mighty empire fell", "through sheer neglect"), ("Dog chased a", "postman up the hill"),
         ("Unusual pets kept", "under royal warrant"), ("Fifth of November", "saw the plot undone")]
UNLIKE = ["Painter's blue study wrongly hung", "Trouble beside a river, we hear", "Monarch without crown returns"]

def long_clues(cut=0, unlike=0):
    """Ten clues: the first `cut` without their endings, the last `unlike` another puzzle's."""
    texts = [start if i < cut else f"{start} {end}" for i, (start, end) in enumerate(CLUES)]
    return [{"clue": {"text": t}} for t in texts[:10 - unlike] + UNLIKE[:unlike]]

def book_page(number, entries):
    return {"id": f"book-{number}", "number": number, "entries": entries}

held_puzzle("telegraph-19762", "1989-06-01", long_clues())
puzzle_write._CLUE_INDEX = None
msg = raises(puzzle_write.check_not_copy, book_page(23045, long_clues(cut=5)))
check("a book page with half its clues cut short is refused, naming the newspaper puzzle",
      msg is not None and "telegraph-19762" in msg and "10 of 10" in msg)
check("another newspaper id with half its clues reworded is filed",
      raises(puzzle_write.check_not_copy, served(2547, long_clues(cut=5))) is None)
check("a book page sharing seven openings, five of the clues whole, is filed",
      raises(puzzle_write.check_not_copy, book_page(23046, long_clues(cut=2, unlike=3))) is None)
print("FAILED: %d" % len(fails) if fails else "all ok")
sys.exit(1 if fails else 0)
