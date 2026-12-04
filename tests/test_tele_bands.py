#!/usr/bin/env python3
# The Gale Telegraph heading hunts' read-time pieces (tele_band_words and the per-reader picks): no recognition run.
#
#     python3 tests/test_tele_bands.py
import _path  # puts tools/ on sys.path
import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("CT_OCR_WORDS_CACHE", "0")
import file_archive_org_puzzles as fa

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


class Img:  # what the hunts take of a page image: its width
    width = fa.SCAN_WIDTH


def w(x0, y0, x1, y1, t):
    return (x0, y0, x1, y1, t)


# tele_over_pair: the one ACROSS with a DOWN TELE_OVER_PAIR right of it on its row; none for two pairs.
across, down = w(100, 500, 240, 535, "ACROSS"), w(480, 502, 600, 537, "DOWN")
check("over pair found", fa.tele_over_pair([across, down], 1.0, fa.SCAN_WIDTH) == (100, 500, 240, 535))
check("lone DOWN places its ACROSS", fa.tele_over_pair([down], 1.0, fa.SCAN_WIDTH)[0] == 480 - 376)
check("two pairs: none", fa.tele_over_pair([across, down, w(100, 900, 240, 935, "ACROSS"), w(480, 900, 600, 935, "DOWN")],
                                           1.0, fa.SCAN_WIDTH) is None)
check("no heading words: none", fa.tele_over_pair([w(0, 0, 300, 30, "a clue line (5)")], 1.0, fa.SCAN_WIDTH) is None)
# tele_head_pick: the same pair, or the one "No. N ACROSS" row.
check("head pair", fa.tele_head_pick([across, down], 1.0, False) == (100, 500, 240, 535))
check("head numbered row", fa.tele_head_pick([w(100, 500, 400, 535, "No.15,250 ACROSS")], 1.0, False) == (100, 500, 400, 535))
# tele_band_words: a band cached whole is cut to the lines the hunt keeps; a narrow cache is taken as it is.
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "x_over_0_0_100_100.ch.json"
    wide = w(0, 600, 1500, 635, "a long clue line across the page (6)")
    path.write_text(json.dumps({"box": [0, 0, 100, 100], "words": [across, down, wide]}))
    got = fa.tele_band_words(None, Img, (0, 0, 100, 100), "ch", path, "over")
    check("whole cache cut to the short lines", got == [across, down])
    check("a hunt with no cap reads whole", fa.tele_band_words(None, Img, (0, 0, 100, 100), "ch", path, "quick") == [across, down, wide])
    own = Path(tmp) / "x_over_0_0_100_100.ch.nr.json"
    own.write_text(json.dumps({"box": [0, 0, 100, 100], "words": [across]}))
    check("narrow cache first", fa.tele_band_words(None, Img, (0, 0, 100, 100), "ch", path, "over") == [across])
# tele_numbered_found: the heading over the box by more than its height.
head = w(100, 500, 400, 535, "No. 15,250 ACROSS")
check("numbered head over the box", fa.tele_numbered_found([head], 15250, (100, 900, 300, 940)) == [(100, 500, 400, 535)])
check("another number: none", fa.tele_numbered_found([head], 15251, (100, 900, 300, 940)) == [])
raise SystemExit(1 if fails else 0)
