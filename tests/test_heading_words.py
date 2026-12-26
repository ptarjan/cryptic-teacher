#!/usr/bin/env python3
# heading_words: a list heading ("DOWN") the page prints on a line of its own and a reader joined onto a clue is
# cut on the readers' cached words; a clue whose own line holds the word ("Down Under's a gas!") keeps it. The
# scan filer's read_puzzle applies it, and a correction that only drops such a head is no reworded clue.
#
#     python3 tests/test_heading_words.py
import _path  # puts tools/ on sys.path
import json
import tempfile
from pathlib import Path
from unittest import mock

import heading_words as H
import validate_committed as V
from _check import indented as check, fails


def box(x0, y0, x1, y1, text):
    return (x0, y0, x1, y1, text)


# Independent 1994: "DOWN" centred over the list, the clue's own line under it with its number glued on.
UNDER = [[box(352, 5097, 434, 5123, "DOWN"), box(251, 5121, 545, 5152, "2 Standing by with a plateful?"),
          box(255, 5149, 285, 5173, "(7)")]]
check("a heading over the clue's line is cut", H.cut("Down Standing by with a plateful?", UNDER) == "Standing by with a plateful?")
check("the label is any case, with a colon", H.cut("Down: Standing by with a plateful?", UNDER) == "Standing by with a plateful?")
check("another label word is not this heading", H.cut("Across Standing by with a plateful?", UNDER) is None)
check("no cached words, nothing cut", H.cut("Down Standing by with a plateful?", []) is None)
check("a clue with no label is left", H.cut("Standing by with a plateful?", UNDER) is None)
check("a clue whose line is not in the words is left", H.cut("Down Something else entirely here", UNDER) is None)

# The neighbouring column's heading stands on the row above the clue's line (ftcryptic-4713, times-5065).
BESIDE = [[box(2276, 3476, 2360, 3505, "DOWN"), box(1780, 3500, 2117, 3530, "8 Counter-revolutionary thrash"),
           box(1769, 3440, 2118, 3474, "4 Wither female pet within")]]
check("a heading in the next column is cut", H.cut("Down Counter-revolutionary thrash", BESIDE) == "Counter-revolutionary thrash")

# A genuine first word: the clue's own line holds it.
OWN = [[box(1991, 5014, 2522, 5062, "Down Under's a gas! (5)")]]
check("a genuine first word stays", H.cut("Down Under's a gas!", OWN) is None)
HEADED_OWN = [[box(1900, 4960, 2000, 4990, "DOWN"), box(1991, 5014, 2522, 5062, "1 Down Under's a gas! (5)")]]
check("a genuine first clue under a heading stays", H.cut("Down Under's a gas!", HEADED_OWN) is None)
check("the heading cut from before it", H.cut("Down Down Under's a gas!", HEADED_OWN) == "Down Under's a gas!")
WORDS = [[box(547, 4998, 600, 5020, "Down,"), box(635, 5000, 704, 5021, "Fido"), box(720, 5000, 800, 5021, "off"),
          box(500, 4960, 580, 4985, "DOWN")]]
check("a word box left of the clue's words on their row is the label", H.cut("Down, Fido off with you", WORDS) is None)
LOWER = [[box(2254, 3315, 2303, 3336, "down."), box(2065, 3331, 2224, 3356, "12 Boisterous garments.")]]
check("a lower-case 'down.' above is no heading", H.cut("Down Boisterous garments.", LOWER) is None)
HYPHEN = [[box(591, 4281, 674, 4306, "DOWN"), box(600, 4306, 949, 4337, "2 Down-to-earth person respect-")]]
check("the clue's own hyphened Down-to-earth stays when the label is cut",
      H.cut("Down Down-to earth person respecting a heel", HYPHEN) == "Down-to earth person respecting a heel")
check("a clue opening Down-to-earth has no label", H.cut("Down-to-earth person respecting a heel", HYPHEN) is None)
FAR = [[box(100, 100, 180, 126, "DOWN"), box(251, 5121, 545, 5152, "2 Standing by with a plateful?")]]
check("a heading far above is not this clue's", H.cut("Down Standing by with a plateful?", FAR) is None)
BELOW = [[box(251, 5121, 545, 5152, "2 Standing by with a plateful?"), box(352, 5160, 434, 5186, "DOWN")]]
check("a heading below the line is not over it", H.cut("Down Standing by with a plateful?", BELOW) is None)
SPLIT = [[box(352, 5097, 434, 5123, "DOWN"), box(251, 5121, 340, 5152, "Standing"), box(350, 5121, 545, 5152, "by with")]]
check("a word-level reading's first word opens the line", H.cut("Down Standing by with a plateful?", SPLIT) == "Standing by with a plateful?")
MERGED = [[box(708, 2710, 784, 2732, "DOWN"), box(215, 2735, 769, 2766, "1 Earn high pay as a croupier?| 1 A duplicate")]]
check("a line that runs two columns together holds the clue's words after the other's",
      H.cut("Down A duplicate parcel unwrapped", MERGED) == "A duplicate parcel unwrapped")
check("a line that runs the label in before the words holds it",
      H.cut("Down A duplicate parcel unwrapped", [[box(708, 2710, 784, 2732, "DOWN"),
                                                   box(215, 2735, 769, 2766, "1 Earn high pay | 1 Down A duplicate")]]) is None)

# A puzzle: the cut moves the hint offsets, other clues stay, the same object comes back when nothing is cut.
entry = {"number": 2, "direction": "down", "clue": {"text": "Down Standing by with a plateful?", "enumeration": "7"},
         "annotation": {"definitions": [{"text": "Standing by with a plateful?", "at": 5}]}}
other = {"number": 3, "direction": "down", "clue": {"text": "Down Under's a gas!", "enumeration": "5"}}
puzzle = {"entries": [entry, other]}
out = H.mended(puzzle, UNDER)
check("mended cuts the clue", out["entries"][0]["clue"]["text"] == "Standing by with a plateful?")
check("mended moves the hint offset", out["entries"][0]["annotation"]["definitions"][0]["at"] == 0)
check("mended leaves the other clue", out["entries"][1] is other)
check("mended keeps the input", entry["clue"]["text"].startswith("Down "))
check("mended returns the puzzle when nothing is cut", H.mended({"entries": [other]}, UNDER) is not None
      and H.mended(puzzle, []) is puzzle)

# The cached readings: a reader's window and the earlier ones it holds, a missing reader skipped.
with tempfile.TemporaryDirectory() as tmp:
    held = {"box": [0, 0, 9, 9], "words": [list(w) for w in UNDER[0]],
            "more": [{"box": [0, 0, 5, 5], "words": [list(w) for w in BESIDE[0]]}]}
    Path(tmp, "1994-12-28_2556.ch.json").write_text(json.dumps(held))
    Path(tmp, "1994-12-28_2556.en5.json").write_text("[]")
    got = H.readings(tmp, "1994-12-28_2556", ["ch", "en5", "times-x"])
    check("readings gives each window of a reader that has one", len(got) == 2 and got[0][0] == UNDER[0][0])

# A correction that only drops the head is no reworded clue (annotated clues take it without a crop).
check("a dropped heading costs no edits", V.ocr_misread_edits("Down Standing by with a plateful?", "Standing by with a plateful?") == 0)
check("the clue's own hyphened word costs none", V.ocr_misread_edits("Down Down-to earth person", "Down-to-earth person") == 0)
check("another rewording still counts", V.ocr_misread_edits("Down Standing by with a plateful?", "Falling by with a plateful?") > V.OCR_MISREAD_EDITS)

# The scan filer's read puts it to work on what it read, and the scan key's code is not where it lives.
import file_archive_org_puzzles as fa


def filed(puzzle, windows):
    """The puzzle read_puzzle files where the page's read gave `puzzle` and the readers' cached words are `windows`."""
    with mock.patch.object(fa, "_read_puzzle", lambda *a, **k: ({"number": 1}, puzzle)), \
            mock.patch.object(fa.heading_words, "readings", lambda *a, **k: windows):
        return fa.read_puzzle(Path("GaleTimes1994UKEnglish/1994-12-28"), {}, {"number": 1, "leaf": 1}, {})[1]


check("read_puzzle cuts the heading from the puzzle it read",
      [e["clue"]["text"] for e in filed(puzzle, UNDER)["entries"]] == ["Standing by with a plateful?", "Down Under's a gas!"])
raise SystemExit(1 if fails else 0)
