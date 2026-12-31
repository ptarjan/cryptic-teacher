#!/usr/bin/env python3
# Does tools/gale_mephisto_read.py take a Sunday Times Mephisto page's number from its citation (checked
# against the weekly count), find the 12x12 barred grid by its broken rules and thick bars, plan the saved pages
# afresh each call (the fetch is still adding them), and bring a crashed page back as due?
#
#     python3 tests/test_gale_mephisto_read.py
#
# A fake HOME and temp folders: no OCR, no ~/.cache, no tools/data, nothing waited on.
import _path  # puts tools/ on sys.path
import atexit
import json
import os
import shutil
import sys
import tempfile
tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
os.environ["HOME"] = tmp
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import datetime
from pathlib import Path
import numpy as np
import gale_mephisto_read as gm
import puzzle_paths
from _check import want_got_expected as check, fails
puzzle_paths.puzzle_files = lambda *series: []  # a plan lists the filed puzzles (gale_read.filed_whole); none are here

D = datetime.date

# --- citations and numbers
cite = '"Mephisto 2250." Sunday Times, 5 Oct. 2003, p. 382. The Sunday Times Historical Archive'
check("the citation's number and date", (2250, D(2003, 10, 5)), gm.cite_of(cite))
check("a bare title has no number", (None, D(2003, 10, 12)), gm.cite_of('"Mephisto." Sunday Times, 12 Oct. 2003, p. 394.'))
check("the weekly count", 2264, gm.estimate(D(2004, 1, 11)))
check("a typo'd number is refused", None, gm.checked(2239, D(2005, 4, 10)))
check("citation number taken", (2250, "citation"), gm.number_of((2250, D(2003, 10, 5)), ""))
check("a typo'd citation falls to the solution printed (two back)", (2329, "solution printed"),
      gm.number_of((2239, D(2005, 4, 10)), "Solution to Mephisto 2327: Across"))
check("a page with none falls to the weekly count", (2251, "weekly count"), gm.number_of((None, D(2003, 10, 12)), "nothing here"))

# --- numbering before 1995: Gale's misread titles, the neighbours' bounds, the page's own printed number
off = 1253 - gm.week(D(1986, 1, 5))
titles = [(d, gm.week(d) + off) for d in (D(1986, 1, 5), D(1986, 1, 12), D(1986, 2, 2))]
check("a title between two agreeing offsets gives the missing week", gm.week(D(1986, 1, 19)) + off, gm.docs_number(D(1986, 1, 19), None, titles))
bad = [(D(1990, 1, 7), gm.week(D(1990, 1, 7)) - 188), (D(1990, 1, 14), 1601), (D(1990, 1, 21), gm.week(D(1990, 1, 21)) - 188)]
check("a misread title (one rising 100 over its neighbours) is dropped", [bad[0], bad[2]], gm.sane_titles(bad))
check("a title falling 90 under the next is dropped", 2, len(gm.sane_titles([(D(2005, 4, 3), gm.week(D(2005, 4, 3)) - 189),
                                                                            (D(2005, 4, 10), 2239), (D(2005, 4, 17), gm.week(D(2005, 4, 17)) - 189)])))
gap = [(D(1965, 9, 26), gm.week(D(1965, 9, 26)) - 110), (D(1985, 12, 1), gm.week(D(1985, 12, 1)) - 187)]
check("20 years with no title: neighbours differ, no number", None, gm.docs_number(D(1975, 3, 9), None, gap))
d75 = D(1975, 3, 9)
check("bounds of the gap", (-188, -109), gm.offset_bounds(d75, gap))
check("printed title number", [826], gm.printed_numbers("Mophisto Crosaword No 826 Across"))
check("last week's solution plus one, the entry form's own", [1122, 1122],
      gm.printed_numbers("SOLUTION TO MEPHISTO 1121 -Selenic and solutions to Mophiste 1122, The Times"))
check("a Times crossword number is not a Mephisto's", [], gm.printed_numbers("CROSSWORD 2907 SOLUTION TO CROSSWORD 2907"))
# ANSWERS_FIX: a "Mephisto Crossword No N Across" heading over wordplay answers is last week's solutions (1973-01-28
# printed "No 720 Across 1 NO-anag.-SCRIPT 10 EGO-S-T" over the entry form for 721): own is one more.
check("a title over the answers is last week's: own is one more", [721],
      gm.printed_numbers("Mephisto Crosaword No 720 Across ni pT | 1 NO-anag.-SCRIPT 10 EGO-S-T 11 RAM.ROD"))
check("a title over its clues is the page's own", [826],
      gm.printed_numbers("Mophisto Crosaword No 826 Across 1 Device to prevent a vehicle running backward (5) 9 Cover (4)"))
check("the answers' title and the entry form agree", [720, 720],
      gm.printed_numbers("Mephisto Crossword No 719 Across 1 PROPER. TIES 10 Two mngs. Solutions addressed to Mephisto Crossword No 720"))
check("answers_follow sees hyphenated caps", True, gm.answers_follow(" Across THOROUGH AS'S 1 THOROUGH-BASS 9 LEVER rev."))
check("answers_follow is not fooled by a clue list", False, gm.answers_follow(" Across 1 Judges come and go (4) 29 Cover for the return of currency (4)"))
check("the narrow stamp names the changed pages", True, "GALE_FP1802194031.pdf" in gm.answers_names())
check("a named page read before ANSWERS_FIX is due", False,
      gm.read_done({"file": "GALE_FP1802194031.pdf", "number": 720, "version": gm.VERSION, "whole": True}))
check("a named page at ANSWERS_FIX stands", True,
      gm.read_done({"file": "GALE_FP1802194031.pdf", "number": 721, "version": gm.VERSION, "whole": True, "answersFix": gm.ANSWERS_FIX}))
check("an unnamed page is not due for ANSWERS_FIX", True,
      gm.read_done({"file": "GALE_FP0000000000.pdf", "number": 720, "version": gm.VERSION, "whole": True}))
# RUN_FIRST_FIX: a sure lone printed offset one under the run's (title over last week's answers) yields to the run.
_pp = gm.printed_offset
gm.printed_offset = lambda day, text, titled=None, near=(): (-181, True)
_d = D(1980, 4, 13)
check("a lone printed -181 inside the -180 run is the run's number", (gm.week(_d) - 180, "offset run"),
      gm.number_of((None, _d), "Mephisto Crossword No %d" % (gm.week(_d) - 181), None))
gm.printed_offset = lambda day, text, titled=None, near=(): (-180, True)
check("a printed offset agreeing with the run stays 'page printed'", (gm.week(_d) - 180, "page printed"),
      gm.number_of((None, _d), "Mephisto Crossword No %d" % (gm.week(_d) - 180), None))
gm.printed_offset = _pp
check("a run_first page read before RUN_FIRST_FIX is due", False,
      gm.read_done({"file": sorted(gm.run_first_names())[0], "number": 1, "version": gm.VERSION, "whole": True}))
check("1980-04-06 (entry form 1033) is at -180", 1033 - gm.week(D(1980, 4, 6)), gm.run_offset(D(1980, 4, 6)))
check("1981-05-03 falls to -181 after the missing 1981-04-26", -181, gm.run_offset(D(1981, 5, 3)))
o = 826 - gm.week(d75)
check("one printed number alone is not sure", (o, False), gm.printed_offset(d75, "Mophisto Crosaword No 826", gap))
check("a near page with the same offset makes it sure", (o, True), gm.printed_offset(d75, "Mophisto Crosaword No 826", gap, {o}))
check("two numbers that agree are sure", (o, True),
      gm.printed_offset(d75, "Mephisto Crossword No 826 solutions to Mephisto 826", gap))
check("a number outside the neighbours' offsets is refused", None, gm.printed_offset(d75, "Mephisto Crossword No 2826", gap))
check("no titled neighbour after: no bounds", None, gm.offset_bounds(D(1999, 1, 3), gap))
near_rows = [{"file": "a", "date": "1975-03-16", "number": 827, "numberFrom": "page printed"},
             {"file": "b", "date": "1975-03-23", "seen": o}, {"file": "c", "date": "1976-03-23", "seen": 5}]
check("near offsets from the ledger", {827 - gm.week(D(1975, 3, 16)), o}, gm.near_offsets(d75, near_rows))
unconf = {"file": "p", "date": "1975-03-09", "version": gm.VERSION, "refused": gm.UNCONFIRMED, "seen": o}
check("an unconfirmed page stays until a neighbour agrees", True, gm.read_done(unconf, {"p": unconf}))
check("it is due once a neighbour has its offset", False, gm.read_done(unconf, {"p": unconf, "b": near_rows[1]}))
stale = {"file": "p", "date": "1975-03-09", "version": gm.VERSION, "refused": gm.UNNUMBERED}
check("a number refusal before NUMBER_FIX is due", False, gm.read_done(stale))
check("a number refusal at NUMBER_FIX inside an offset run is due for RUN_FIX", False,
      gm.read_done({**stale, "numberFix": gm.NUMBER_FIX}))
check("a number refusal at NUMBER_FIX and RUN_FIX stands", True,
      gm.read_done({**stale, "numberFix": gm.NUMBER_FIX, "runFix": gm.RUN_FIX}))
check("outside any run it stands at NUMBER_FIX", True,
      gm.read_done({**stale, "date": "1979-03-09", "numberFix": gm.NUMBER_FIX}))
fixed = {**stale, "numberFix": gm.NUMBER_FIX, "runFix": gm.RUN_FIX}
check("a bridged gap's refusal before BRIDGE_FIX is due", False, gm.read_done({**fixed, "date": "1963-05-05"}))
check("a bridged gap's refusal at BRIDGE_FIX stands", True, gm.read_done({**fixed, "date": "1963-05-05", "bridgeFix": gm.BRIDGE_FIX}))
check("an unbridged gap (1976-02..1977-01-09, before the 1977 headings) is not re-due", True, gm.read_done({**fixed, "date": "1976-07-04"}))
check("an anchored week's refusal before ANCHOR_FIX is due", False, gm.read_done({**fixed, "date": "1966-03-06"}))
check("an anchored week's refusal at ANCHOR_FIX stands", True,
      gm.read_done({**fixed, "date": "1966-03-06", "anchorFix": gm.ANCHOR_FIX}))
check("an anchored week takes the weekly count", -111, gm.run_offset(D(1966, 3, 6)))
check("the week after a missing Sunday (1979-12-23) is not anchored", None, gm.run_offset(D(1979, 12, 30)))
check("a gap between different offsets is not bridged", None, gm.run_offset(D(1977, 12, 18)))
check("the gap 1961-02-26..1965-07-04 (both ends -110) is bridged", -110, gm.run_offset(D(1963, 5, 5)))
check("1977-02-13..06-19 (the -125 stretch) is anchored", -125, gm.run_offset(D(1977, 5, 1)))
check("a -125 week with a number above its offset is refused", None, gm.run_number(D(1977, 5, 1), f"Mephisto Crossword No {gm.week(D(1977, 5, 1)) - 124}"))
check("a -125 week with no number takes the count", gm.week(D(1977, 5, 1)) - 125, gm.run_number(D(1977, 5, 1), "nothing"))
check("the weeks before the first anchor are not", None, gm.run_offset(D(1960, 12, 18)))
check("a bridged page takes the weekly count", gm.week(D(1963, 5, 5)) - 110, gm.run_number(D(1963, 5, 5), ""))
check("a bridged page whose printed number disagrees is refused", None,
      gm.run_number(D(1963, 5, 5), f"Mephisto Crossword No {gm.week(D(1963, 5, 5)) - 100}"))
# offset runs: a page inside one takes the week count plus the run's offset when its printed numbers sit at it or just below
w = gm.week(D(1975, 3, 9))
check("a run holds its dates", -121, gm.run_offset(D(1975, 3, 9)))
check("the weeks the offset fell in have no run", None, gm.run_offset(D(1976, 6, 6)))
check("a page with nothing printed takes the run's number", w - 121, gm.run_number(D(1975, 3, 9), "no number here"))
check("last week's number alone sits one below: taken", w - 121, gm.run_number(D(1975, 3, 9), f"Mephisto Crossword No {w - 122}"))
check("a printed number far off the run refuses", None, gm.run_number(D(1975, 3, 9), f"Mephisto Crossword No {w - 130}"))
check("a number above the run's refuses", None, gm.run_number(D(1975, 3, 9), f"Mephisto Crossword No {w - 120}"))
check("a misread far off the run is ignored beside a number at its offset", w - 121,
      gm.run_number(D(1975, 3, 9), f"Mephisto Crossword No {w - 127} Solution to Mephisto {w - 122}"))
check("only misreads far off, none at the offset: refused", None,
      gm.run_number(D(1975, 3, 9), f"Mephisto Crossword No {w - 127}"))
check("NUMBER_FIX 3 re-dues a number refusal inside a run", False,
      gm.read_done({**stale, "numberFix": 2, "runFix": gm.RUN_FIX}))
check("NUMBER_FIX 3 leaves a gap page (no run) as it was", True,
      gm.read_done({**stale, "date": "1976-07-04", "numberFix": 2, "runFix": gm.RUN_FIX}))
check("a one-page run needs its own number printed", None, gm.run_number(D(1980, 3, 23), "nothing"))
# 1978-02-26 prints only the solution to the week before (one below its own) and the winners (two below): the
# -127 bridge numbers it; a one-page run there had asked for its own number and refused it.
_w = gm.week(D(1978, 2, 26))
check("last week's solution and the winners two back number the page one above the solution", (_w - 127, "offset run"),
      gm.number_of((None, D(1978, 2, 26)), f"awarded Mephisto {_w - 128} Across. Mephisto {_w - 129}: A. Winner", None))
check("number_of takes the run's number before 1995", (w - 121, "offset run"),
      gm.number_of((None, D(1975, 3, 9)), "Mephisto Crossword No %d" % (w - 121), None))
part = {"file": "x.pdf", "number": 2055, "whole": False, "blank": ["1-down", "2-down"], "version": gm.VERSION}
check("a page read with 1-down blank before TAIL_FIX is due", False, gm.read_done(part))
check("a page read with 1-down blank at TAIL_FIX stands", True, gm.read_done({**part, "tailFix": gm.TAIL_FIX, "columnFix": gm.COLUMN_FIX}))
check("a page blank elsewhere is not due for TAIL_FIX", True, gm.read_done({**part, "blank": ["5-down"], "columnFix": gm.COLUMN_FIX}))
check("a page blank before COLUMN_FIX is due", False, gm.read_done({**part, "blank": ["5-down"], "tailFix": gm.TAIL_FIX}))
many = {**part, "date": "1972-03-19", "blank": ["%d-down" % k for k in range(2, 8)], "tailFix": gm.TAIL_FIX, "columnFix": gm.COLUMN_FIX, "solutionFix": gm.SOLUTION_FIX, "vlmMissFix": gm.VLM_MISS_FIX, "stripFix": gm.STRIP_FIX, "strayFix": gm.STRAY_FIX, "gapFix": gm.GAP_FIX, "aboveFix": gm.ABOVE_FIX, "riseFix": gm.RISE_FIX}
check("a 1970s page with 4+ blanks before MID_FIX is due", False, gm.read_done(many))
check("a 1970s page with 4+ blanks at MID_FIX stands", True, gm.read_done({**many, "midFix": gm.MID_FIX}))
check("a 1970s page with 4+ blanks before STRAY_FIX is due", False, gm.read_done({**many, "midFix": gm.MID_FIX, "strayFix": 0}))
check("a 1990s page with 4+ blanks is not due for STRAY_FIX", True, gm.read_done({**many, "date": "1993-10-05", "strayFix": 0}))
check("a 2000s page with 4+ blanks is not due for MID_FIX", True, gm.read_done({**many, "date": "2003-10-05"}))
_unasked = {k: v for k, v in many.items() if k != "vlmMissFix"}
check("a page with 4+ blanks and no VLM column asked before VLM_MISS_FIX is due", False, gm.read_done({**_unasked, "midFix": gm.MID_FIX}))
check("the same page that asked the VLM stands", True, gm.read_done({**_unasked, "midFix": gm.MID_FIX, "vlmColumns": 2, "stripFix": gm.STRIP_FIX}))
_nostrip = {k: v for k, v in many.items() if k != "stripFix"}
check("a page 4+ blank after VLM columns, before STRIP_FIX, is due", False, gm.read_done({**_nostrip, "midFix": gm.MID_FIX, "vlmColumns": 2}))
check("a page with 3 blank after VLM columns is not due for STRIP_FIX", True, gm.read_done({**_nostrip, "midFix": gm.MID_FIX, "vlmColumns": 2, "blank": ["2-down", "3-down", "4-down"]}))
check("a whole page is not due for STRIP_FIX", True, gm.read_done({**_nostrip, "midFix": gm.MID_FIX, "vlmColumns": 2, "whole": True}))
_prior = {**many, "midFix": gm.MID_FIX, "headingGap": gm.HEADING_GAP, "vlmColumns": 2, "stripFix": gm.STRIP_FIX, "why": {"2-down": "no clue read for it"}}
check("a 1970s page 4+ blank with a clue never read, before PRIOR_FIX, is due", False, gm.read_done(_prior))
check("the same page at PRIOR_FIX stands", True, gm.read_done({**_prior, "priorFix": gm.PRIOR_FIX}))
check("a 1970s page 4+ blank, none unread, is not due for PRIOR_FIX", True, gm.read_done({**_prior, "why": {"2-down": "both read 'Zt', not a word"}}))
check("a 1980s page is not due for PRIOR_FIX", True, gm.read_done({**_prior, "date": "1985-03-03"}))
_gap = {**_prior, "priorFix": gm.PRIOR_FIX, "aboveFix": gm.ABOVE_FIX}
check("a 1970s page 4+ blank with a clue never read, before GAP_FIX, is due", False, gm.read_done({**_gap, "gapFix": 0}))
check("the same page at GAP_FIX stands", True, gm.read_done({**_gap, "gapFix": gm.GAP_FIX}))
check("a 1980s page is not due for GAP_FIX", True, gm.read_done({**_gap, "date": "1985-03-03", "gapFix": 0}))
_above = {**_gap, "gapFix": gm.GAP_FIX, "aboveFix": 0}
check("a 1970s page 4+ blank with a clue never read, before ABOVE_FIX, is due", False, gm.read_done(_above))
check("the same page at ABOVE_FIX stands", True, gm.read_done({**_above, "aboveFix": gm.ABOVE_FIX}))
check("a 1980s page is not due for ABOVE_FIX", True, gm.read_done({**_above, "date": "1985-03-03"}))
check("a whole page is not due for ABOVE_FIX", True, gm.read_done({**_above, "whole": True}))
# ABOVE_FIX: the lists printed above the grid, their title and headings above them, are cut down to the grid's top.
_abox = (1000, 1500, 1900, 2400)
_aw = [(1005, 100, 1200, 124, "Mephisto"), (1005, 200, 1100, 224, "Across"), (1005, 900, 1090, 924, "Down")]
_aw += [(1005, 260 + 40 * k, 1030, 280 + 40 * k, str(k + 1)) for k in range(30)]
_aw += [(1040, 1470, 1300, 1492, "last clue (5)")]
_ac = gm.above_cut(_aw, _abox)
check("above_cut takes the lists from the title down to the grid", True, _ac is not None and _ac[0][1] < 100 and 1480 <= _ac[0][3] <= 1500 + 22)
check("above_cut masks the grid", [_abox], _ac[1] if _ac else None)
check("above_cut needs the Down heading", None, gm.above_cut([w for w in _aw if w[4] != "Down"], _abox))
check("above_cut needs the clue numbers", None, gm.above_cut(_aw[:3] + _aw[-1:], _abox))
check("above_cut leaves lists under the grid alone", None, gm.above_cut([(1005, 2500, 1100, 2524, "Across"), (1005, 2900, 1090, 2924, "Down")] + _aw[3:], _abox))
# SIDE_FIX: the Down list right of the grid (the Across list under it) is stitched to the lists' block.
_side = {**_above, "aboveFix": gm.ABOVE_FIX, "date": "1990-02-25", "why": {"2-down": "no clue read for it"}, "sideFix": 0}
check("a 1990s page 4+ blank with a clue never read, before SIDE_FIX, is due", False, gm.read_done(_side))
check("the same page at SIDE_FIX stands", True, gm.read_done({**_side, "sideFix": gm.SIDE_FIX}))
check("a 1970s page is not due for SIDE_FIX", True, gm.read_done({**_side, "date": "1975-03-03"}))
check("a 1990s page with no clue unread is not due for SIDE_FIX", True, gm.read_done({**_side, "why": {"2-down": "both read 'Zt'"}}))
# HEADING_GAP: the wrapped cut goes on over the gap before the Across heading under the grid.
gm._HEADING_GAP_NAMES = frozenset({"x.pdf"})
_hg = {**_side, "sideFix": gm.SIDE_FIX, "date": "1988-12-11", "headingGap": 0}
check("a 1988 page 4+ blank with a clue never read, before HEADING_GAP, is due", False, gm.read_done(_hg))
check("the same page at HEADING_GAP stands", True, gm.read_done({**_hg, "headingGap": gm.HEADING_GAP}))
check("a page whose cut does not change is not due for HEADING_GAP", True, gm.read_done({**_hg, "file": "y.pdf"}))
# LEFT_TITLE: the lists left of the grid with no Across heading read are cut from the title.
gm._LEFT_TITLE_NAMES = frozenset({"lt.pdf"})
_lt = {**_prior, "priorFix": gm.PRIOR_FIX, "leftTitle": 0}
check("a page refused no clue list, before LEFT_TITLE, in its list is due", False, gm.read_done({**_lt, "file": "lt.pdf"}))
check("the same page at LEFT_TITLE stands", True, gm.read_done({**_lt, "file": "lt.pdf", "leftTitle": gm.LEFT_TITLE}))
check("a page the fix does not change is not due for LEFT_TITLE", True, gm.read_done({**_lt, "file": "y.pdf"}))
_tb = (700, 100, 900, 300)
_tw = [(500, 60, 580, 80, "MEPHISTO"), (450, 100, 470, 118, "1"), (450, 130, 470, 148, "2"), (450, 160, 470, 178, "3")]
check("title_head sets an Across heading under the title left of the grid", True, gm.title_head(_tw, _tb, 20, 200) is not None)
check("title_head needs the column's numbers", True, gm.title_head(_tw[:2], _tb, 20, 200) is None)
_gbox = (100, 100, 1000, 1000)
_gw = [(100, 1030, 160, 1050, "Across"), (110, 1060, 140, 1080, "2"), (1100, 300, 1160, 320, "Down"), (1110, 330, 1130, 350, "1"),
       (1110, 1130, 1140, 1150, "9")]
check("wrapped_cut reaches an Across heading below a gap of five lines", True, gm.wrapped_cut(_gw, _gbox)[0][3] > 1070)
# RISE_FIX: the wrapped lists' right column's first Across clues above the grid's top are cut in.
_rise = {**_above, "aboveFix": gm.ABOVE_FIX, "riseFix": 0, "date": "1973-10-28", "why": {"16-across": "no clue read for it"}}
check("a 1970s page with a clue never read, before RISE_FIX, is due", False, gm.read_done(_rise))
check("the same page at RISE_FIX stands", True, gm.read_done({**_rise, "riseFix": gm.RISE_FIX}))
check("a 1990s page is not due for RISE_FIX", True, gm.read_done({**_rise, "date": "1993-03-03", "sideFix": gm.SIDE_FIX}))
check("a page with no clue unread is not due for RISE_FIX", True, gm.read_done({**_rise, "why": {"16-across": "both read 'Zt'"}}))
_rbox = (144, 1561, 966, 2396)
_rw = [(983, 1470 + 26 * k, 1006, 1489 + 26 * k, n) for k, n in enumerate(["16", "18", "20"])]
_rw += [(983, 1572, 1007, 1591, "24"), (983, 1598, 1007, 1617, "25"), (985, 1826, 1056, 1845, "Down")]
_rw += [(1305, 1393, 1316, 1412, "2"), (1305, 1300, 1316, 1319, "3")]
_rdown = (985, 1826, 1056, 1845, "Down")
check("rise_top lifts the cut to the first clue number above the grid in the Down column", 1457, int(gm.rise_top(_rw, _rbox, 25, 1561 - 12, _rdown)))
check("rise_top leaves the top when no number stands above it", 1549, int(gm.rise_top([w for w in _rw if w[4] not in ("16", "18", "20")], _rbox, 25, 1549, _rdown)))
import gale_listener as _gl
_sbox = (500, 100, 1400, 1000)
_sw = [(1450, 150, 1530, 174, "Down")] + [(1450, 200 + 60 * k, 1475, 222 + 60 * k, str(k + 1)) for k in range(12)]
_sw += [(1460, 1000, 1500, 1022, "Across")]
_sw += [(520 + 480 * c, 1100 + 60 * k, 545 + 480 * c, 1122 + 60 * k, str(k + 1 + 8 * c)) for c in range(2) for k in range(8)]
_sw += [(600, 1100, 900, 1122, "Across")]
_scut = ((480, 1050, 1420, 2000), [])
_ss = gm.side_strip(_sw, _sbox, _scut, _gl)
check("side_strip takes the Down column from its heading down to the last clue number", True,
      _ss is not None and _ss[1] < 150 and 900 <= _ss[3] <= 990 and 1430 <= _ss[0] and _ss[2] - _ss[0] > 400)
check("side_strip needs the Down heading beside the grid", None, gm.side_strip([w for w in _sw if w[4] != "Down"], _sbox, _scut, _gl))
# GAP_FIX: the entry rules that open the Across list stand more than three lines under last week's answers beside the grid.
_gbox = (100, 100, 500, 500)
_gw = [(110, 520 + 24 * i, 180, 540 + 24 * i, "word") for i in range(2)]
_gw += [(110 + 40 * i, 2000, 150 + 40 * i, 2020, "x") for i in range(3)]
_gw = [(w[0], w[1] - 1400 if w[1] >= 1000 else w[1], w[2], w[3] - 1400 if w[3] >= 1000 else w[3], w[4]) for w in _gw]
_rules = [(110, 840, 200, 860, "Solutions"), (210, 840, 300, 860, "addressed"),
          (110, 900, 200, 920, "Across"), (110, 930, 130, 950, "1"), (140, 930, 300, 950, "Clue")]
_cut = gm.wrapped_cut(_gw + _rules + [(520, 160, 560, 180, "Down")], _gbox)
check("wrapped_cut runs on over the gap to the entry rules that open the Across list", True, _cut is not None and _cut[0][3] >= 950)
_cut2 = gm.wrapped_cut(_gw + [(110, 840, 200, 860, "Solutions"), (210, 840, 300, 860, "addressed")] + [(520, 160, 560, 180, "Down")], _gbox)
check("wrapped_cut still stops at entry rules that open nothing", True, _cut2 is not None and _cut2[0][3] < 700)
check("last week's answers heading stops the lists", True, bool(gm.STOP_PRIOR.match("Mephisto Crossword No 545 Across")))
check("the puzzle's own title does not", False, bool(gm.STOP_PRIOR.match("Mephisto Crossword Mo 546, THE SUNDAY TIMES,")))
noparse = {"file": "x.pdf", "refused": "no reading parses", "date": "2003-04-06", "version": gm.VERSION, "listsFix": gm.LISTS_FIX,
           "leftFix": gm.LEFT_FIX, "midFix": gm.MID_FIX, "solutionFix": gm.SOLUTION_FIX, "enumFix": gm.ENUM_FIX, "downGap": gm.DOWN_GAP, "windowRead": gm.WINDOW_READ}
check("a 2000s no-parse refusal before HEAD_FIX is due", False, gm.read_done(noparse))
check("a 2000s no-parse refusal at HEAD_FIX stands", True, gm.read_done({**noparse, "headFix": gm.HEAD_FIX}))
check("a 1970s no-parse refusal is not due for HEAD_FIX", True, gm.read_done({**noparse, "date": "1972-03-19", "hangFix": gm.HANG_FIX}))
box = (180, 1729, 1044, 2630)
ws =[(1057, 1650 + 28 * k, 1090, 1670 + 28 * k, str(20 + k)) for k in range(6)] + [(200, 2700, 260, 2720, "1")]
check("the right column's split is its numbers' left edge", 1049, gm.column_split(ws, box, 1068, 1700, 2600, 24))
check("numbers right of the half way line leave it", 1068, gm.column_split([(1090, 1700 + 28 * k, 1100, 1720, "5") for k in range(6)], box, 1068, 1700, 2600, 24))

# --- the grid: 13 broken horizontal rules and thick bars on a 12x12 lattice of pitch 40
pitch, x0, y0 = 40, 30, 20
ink = np.zeros((600, 700), bool)
for k in range(13):
    y = y0 + k * pitch
    for a in range(x0 + 5, x0 + 12 * pitch, 110):  # a rule broken every 110 px
        ink[y - 1:y + 2, a:a + 100] = True
    ink[y0:y0 + 12 * pitch + 3, x0 - 1:x0 + 2] = True if k == 0 else ink[y0:y0 + 12 * pitch + 3, x0 - 1:x0 + 2]
for c in (3, 5, 8):  # thick vertical bars one cell tall in different rows
    for r in (1, 4, 7):
        ink[y0 + r * pitch:y0 + (r + 1) * pitch, x0 + c * pitch - 5:x0 + c * pitch + 5] = True
rules = gm.long_rules(ink)
got = gm.lattice_1d([r[0] for r in rules], 20, 100)
check("13 evenly spaced rules found", 13, got and len(got[0]))
check("their spacing", pitch, got and round(got[0][1] - got[0][0]))
found = gm.find_lattice(ink)
check("the lattice found", True, bool(found) and len(found[0]) == 13 and len(found[1]) == 13)
check("its x pitch", True, bool(found) and abs((found[1][12] - found[1][0]) / 12 - pitch) <= 2)
check("no lattice on a blank page", None, gm.find_lattice(np.zeros((300, 300), bool)))

# --- the plan lists the folder each time and skips a page read at VERSION
saved, store = Path(tmp) / "Fetched", Path(tmp) / "store"
saved.mkdir()
(saved / "GALE_FP1.pdf").write_bytes(b"%PDF")
check("one unread page planned", ["mephisto:GALE_FP1.pdf"], [u["rel"] for u in gm.plan(saved, store)])
(saved / "GALE_FP2.pdf").write_bytes(b"%PDF")
check("a page the fetch added is planned too", 2, len(gm.plan(saved, store)))
gm.append_row({"file": "GALE_FP1.pdf", "version": gm.VERSION}, store)
check("a page read at VERSION is not due", ["mephisto:GALE_FP2.pdf"], [u["rel"] for u in gm.plan(saved, store)])
gm.append_row({"file": "GALE_FP2.pdf", "failed": "crashed: X", "attempts": 1, "version": None}, store)
check("a crashed page stays due", ["mephisto:GALE_FP2.pdf"], [u["rel"] for u in gm.plan(saved, store)])
gm.append_row({"file": "GALE_FP1.pdf", "version": gm.VERSION - 1}, store)
check("an older version is read again", 2, len(gm.plan(saved, store)))
check("never-read and older-version pages plan as never read", ["never read (Gale fetch)"] * 2,
      [u["reason"] for u in gm.plan(saved, store)])
check("a page read at VERSION that a fix stamp re-dues plans as a fix reread", gm.gale_read.STAMP_REREAD,
      gm.due_reason({"file": "GALE_FP1.pdf", "version": gm.VERSION, "blank": [1, 2]}))
check("a crashed page at VERSION plans as never read", "never read (Gale fetch)",
      gm.due_reason({"file": "GALE_FP1.pdf", "version": gm.VERSION, "failed": "crashed: X", "crashFix": gm.gale_read.CRASH_FIX}))
refused = {"file": "GALE_FP1.pdf", "version": gm.VERSION, "refused": "grid unread: the bars are 0.10 symmetric"}
check("a grid refusal before the comb search is due", False, gm.read_done(refused))
import numpy as _np
_ink = _np.zeros((700, 800), bool)
for _k in range(13):
    _ink[100 + 40 * _k:103 + 40 * _k, 150:633] = True
    _ink[100:583, 150 + 40 * _k:153 + 40 * _k] = True
_box = gm.box_lattices(_ink)
check("box_lattices finds the ruled block", True, bool(_box) and abs(_box[0][1][0] - 150) <= 2 and abs(_box[0][0][-1] - 582) <= 3)
check("a grid refusal at GRID_FIX stands", True, gm.read_done({**refused, "gridFix": gm.GRID_FIX}))
check("a grid refusal at GRID_FIX 3 is due", False, gm.read_done({**refused, "gridFix": 3}))
check("a grid refusal at GRID_FIX 4 is due", False, gm.read_done({**refused, "gridFix": 4}))
check("a grid refusal at GRID_FIX 2 is due", False, gm.read_done({**refused, "gridFix": 2}))
_page = np.zeros((600, 600), bool)
check("a page with no solid black area is left as it is", None, gm.unblobbed(_page))
_page[100:400, 100:400] = True
_solid = gm.unblobbed(_page)
check("a solid black area is taken out of the ink", True, _solid is not None and not _solid[250, 250])
bare = {"file": "GALE_FP1.pdf", "version": gm.VERSION, "refused": "no clue list on the page", "bareFix": gm.BARE_FIX,
        "downFix": gm.DOWN_FIX, "date": "1960-01-03", "windowRead": gm.WINDOW_READ}
check("a no-clue-list refusal before the wrapped lists is due", False, gm.read_done(bare))
check("a no-clue-list refusal at WRAP_FIX but before LEFT_FIX is due", False, gm.read_done({**bare, "wrapFix": gm.WRAP_FIX}))
_stamped = {**bare, "wrapFix": gm.WRAP_FIX, "leftFix": gm.LEFT_FIX, "downFix": gm.DOWN_FIX, "headRowFix": gm.HEAD_ROW_FIX, "enumFix": gm.ENUM_FIX, "downGap": gm.DOWN_GAP, "hangFix": gm.HANG_FIX, "leftGap": gm.LEFT_GAP, "gapFix": gm.GAP_FIX, "aboveFix": gm.ABOVE_FIX}
check("a 1960s no-clue-list refusal before LATTICE_FIX is due", False, gm.read_done(_stamped))
check("a 1960 no-clue-list refusal before LEFT_GAP is due", False, gm.read_done({**_stamped, "latticeFix": gm.LATTICE_FIX, "leftGap": 0}))
check("a no-clue-list refusal at LEFT_FIX stands", True, gm.read_done({**_stamped, "latticeFix": gm.LATTICE_FIX}))
check("a 1970s no-reading-parses refusal before ENUM_FIX is due", False, gm.read_done({
    **bare, "refused": "no reading parses", "date": "1973-11-18", "wrapFix": gm.WRAP_FIX, "leftFix": gm.LEFT_FIX,
    "headRowFix": gm.HEAD_ROW_FIX, "listsFix": gm.LISTS_FIX, "headFix": gm.HEAD_FIX, "midFix": gm.MID_FIX,
    "solutionFix": gm.SOLUTION_FIX, "latticeFix": gm.LATTICE_FIX}))
check("the same refusal at ENUM_FIX stands", True, gm.read_done({
    **bare, "refused": "no reading parses", "date": "1973-11-18", "wrapFix": gm.WRAP_FIX, "leftFix": gm.LEFT_FIX,
    "headRowFix": gm.HEAD_ROW_FIX, "listsFix": gm.LISTS_FIX, "headFix": gm.HEAD_FIX, "midFix": gm.MID_FIX,
    "solutionFix": gm.SOLUTION_FIX, "latticeFix": gm.LATTICE_FIX, "enumFix": gm.ENUM_FIX, "downGap": gm.DOWN_GAP, "hangFix": gm.HANG_FIX}))
check("the same refusal at ENUM_FIX and DOWN_GAP but before HANG_FIX is due", False, gm.read_done({
    **bare, "refused": "no reading parses", "date": "1973-11-18", "wrapFix": gm.WRAP_FIX, "leftFix": gm.LEFT_FIX,
    "headRowFix": gm.HEAD_ROW_FIX, "listsFix": gm.LISTS_FIX, "headFix": gm.HEAD_FIX, "midFix": gm.MID_FIX,
    "solutionFix": gm.SOLUTION_FIX, "latticeFix": gm.LATTICE_FIX, "enumFix": gm.ENUM_FIX, "downGap": gm.DOWN_GAP}))
check("the same refusal at ENUM_FIX but before DOWN_GAP is due", False, gm.read_done({
    **bare, "refused": "no reading parses", "date": "1973-11-18", "wrapFix": gm.WRAP_FIX, "leftFix": gm.LEFT_FIX,
    "headRowFix": gm.HEAD_ROW_FIX, "listsFix": gm.LISTS_FIX, "headFix": gm.HEAD_FIX, "midFix": gm.MID_FIX,
    "solutionFix": gm.SOLUTION_FIX, "latticeFix": gm.LATTICE_FIX, "enumFix": gm.ENUM_FIX}))
# ENUM_FIX: the Down heading is placed above the first Down number after Across numbers when no enumeration marks the foot
_lh = 24
_across = [(1100, 1600 + 27 * i, 1130, 1623 + 27 * i, str(n)) for i, n in enumerate((28, 29, 30, 32, 33))]
_downs = [(1100, 1600 + 27 * 4 + 83 + 27 * i, 1130, 1623 + 27 * 4 + 83 + 27 * i, str(n)) for i, n in enumerate((1, 2, 3, 4, 5, 6))]
_bx = (200, 1600, 1000, 2500)
_nums = _across + _downs
check("a Down heading is set over the first Down number when no enumeration line is read", 1,
      len(gm.missing_down(_nums, _bx, _lh, 1900)))
# DOWN_GAP: a lone garbled word ("own") between the Across foot and the first Down clue is the heading; so is the empty
# line above a misread first Down number
_ax = [(1100, 1600 + 27 * i, 1130, 1623 + 27 * i, str(n)) for i, n in enumerate((28, 29, 30, 31))]
_ax += [(1135, 1600 + 27 * 4, 1400, 1623 + 27 * 4, "Across foot (5)"), (1167, 1600 + 27 * 5, 1221, 1617 + 27 * 5, "own")]
_dn = [(1100, 1600 + 27 * 6 + 27 * i, 1130, 1623 + 27 * 6 + 27 * i, str(n)) for i, n in enumerate((3, 4, 5, 6, 7))]
check("a lone garbled word between the lists is set as the Down heading", [(1100, 1735, 1196, 1752 + 7, "Down")],
      gm.missing_down(_ax + _dn, _bx, _lh, 1900))
_ax2 = [(1100, 1600 + 27 * i, 1130, 1623 + 27 * i, str(n)) for i, n in enumerate((28, 29, 31, 2))] + [
    (1135, 1600 + 27 * 4, 1400, 1623 + 27 * 4, "Across foot (5)"), (1135, 1600 + 27 * 5, 1400, 1623 + 27 * 5, "more words")]
_dn2 = [(1100, 1600 + 27 * 8 + 27 * i, 1130, 1623 + 27 * 8 + 27 * i, str(n)) for i, n in enumerate((1, 2, 3, 4, 5))]
check("the empty line above a Down number is set as the Down heading", 1, len(gm.missing_down(_ax2 + _dn2, _bx, _lh, 1900)))
check("no heading is set in a list of Across clues alone", [], gm.missing_down(_ax + _ax2, _bx, _lh, 1900))
check("a later no-clue-list refusal is not due", True, gm.read_done({**bare, "date": "1998-01-04"}))
# NO_LIST: a page refused no clue list by an older cut, whose present block holds headings, is read again once.
gm._NO_LIST_NAMES = frozenset({"nl.pdf"})
_nl = {**bare, "date": "1998-01-04", "file": "nl.pdf"}
check("a no-clue-list refusal in the NO_LIST list, before NO_LIST, is due", False, gm.read_done(_nl))
check("the same page at NO_LIST stands", True, gm.read_done({**_nl, "noList": gm.NO_LIST}))
check("a page the list does not name is not due for NO_LIST", True, gm.read_done({**_nl, "file": "y.pdf"}))
check("another refusal is not re-read", True, gm.read_done({**refused, "refused": "no Mephisto clue lists found on the page"}))
# the comb search finds a grid drawn with dotted thin rules and thick bars
dotted = np.zeros((1300, 1300), bool)
for i in range(13):
    dotted[100 + 80 * i - 1:100 + 80 * i + 2, 100:1060:3] = True
    dotted[100:1060:3, 100 + 80 * i - 1:100 + 80 * i + 2] = True
combed = gm.comb_lattices(dotted, keep=1)
check("the comb search finds a dotted lattice", True, bool(combed) and abs(combed[0][0][0] - 100) < 6 and abs(combed[0][1][12] - 1060) < 8)

# --- the Down list's head at the left column's foot (1 and 2 Down, under a "Down" heading)
import gale_listener as gl
W = [(100, 1500 + 40 * i, 140, 1530 + 40 * i, str(i)) for i in range(1, 3)]
right = [(600, 100 + 40 * i, 640, 130 + 40 * i, str(3 + i)) for i in range(6)]
check("the right column's left edge", 600, gm.right_edge(right, 1000, 100))
check("too few numbers: no edge", None, gm.right_edge(right[:3], 1000, 100))
foot = [(100, 3000, 180, 3030, "Down"), (600, 3000, 700, 3030, "solution"),
        (100, 3040, 140, 3070, "1"), (150, 3040, 400, 3070, "Marshal"),
        (100, 3080, 300, 3110, "stick"), (100, 3120, 140, 3150, "2"), (150, 3120, 400, 3150, "Could"),
        (100, 3160, 300, 3190, "arrangement"), (100, 3280, 400, 3310, "The editor's decision")]
got = gm.tail_strip(foot, ((90, 1400, 1040, 2950), []), 500, gl)
check("the strip runs from the Down heading to the gap", True, bool(got) and got[1] < 3000 and 3190 < got[3] < 3280)
check("it stops left of the right column", True, bool(got) and got[2] <= 590)
check("no Down heading at the foot: no strip", None, gm.tail_strip(foot[1:], ((90, 1400, 1040, 2950), []), 500, gl))

check("a count's own words are dropped", "bit (11)", gm.WORDS_COUNT.sub(r"(\1)", "bit (11, three words)"))
check("a plain count is left", "bit (5,4)", gm.WORDS_COUNT.sub(r"(\1)", "bit (5,4)"))

def numbered(x, n, y0=100):
    return [w for i in range(n) for w in ((x, y0 + 40 * i, x + 20, y0 + 40 * i + 25, str(i + 1)),
                                          (x + 30, y0 + 40 * i, x + 90, y0 + 40 * i + 25, "Word"))]
cols = numbered(20, 10) + numbered(620, 10) + numbered(140, 3, 900)
check("a short run of numbers inside a column is no column", [5, 605], gm.column_lefts(cols, 1200))
check("two real columns stay", [5, 605], gm.column_lefts(numbered(20, 10) + numbered(620, 8), 1200))

# DOWN_GAP: the entry rules' notice ("12 Coley Street") over the Across heading is not an Across number of 12
_nl = [(100, 1000, 300, 1030, "Solutions"), (100, 1040, 140, 1070, "12"), (150, 1040, 400, 1070, "Coley"),
       (100, 1100, 180, 1130, "Across")]
_nl += [(100, 1140 + 40 * i, 140, 1170 + 40 * i, str(n)) for i, n in enumerate((1, 9, 10, 11))]
_nl += [(100, 1300, 140, 1330, "30"), (100, 1340, 140, 1370, "1"), (100, 1380, 140, 1410, "2")]
_cut = ((90, 900, 1000, 1500), [])
_got = gm.headless_tail(_nl, _cut, 500, gl)
check("the notice's number is no Across number: the Down list opens at its first clue", 1340 - 6, _got and _got[1])
check("without the Across heading the notice's number still counts", 1140 - 6, gm.headless_tail(
    [w for w in _nl if w[4] != "Across"], _cut, 500, gl)[1])

# STRAY_FIX: a stray "2" between two Across clues (30, then 31) is no Down list; the real run 1, 2, 3 at the foot is
_sy = [(100, 1100, 180, 1130, "Across")] + [(100, 1140 + 40 * i, 140, 1170 + 40 * i, str(n)) for i, n in enumerate((1, 9, 10, 11, 29))]
_sy += [(100, 1340, 140, 1370, "2"), (100, 1380, 140, 1410, "31"), (100, 1420, 140, 1450, "32")]
check("a stray 2 inside the Across list opens no Down list", None, gm.headless_tail(_sy, ((90, 900, 1000, 1500), []), 500, gl))
check("1, 2, 3 under the Across list still open it", 1340 - 6, gm.headless_tail(
    [w for w in _sy if w[4] not in ("2", "31", "32")] + [(100, 1340 + 40 * i, 140, 1370 + 40 * i, str(i + 1)) for i in range(3)],
    ((90, 900, 1000, 1500), []), 500, gl)[1])

# BRACKET_FIX: the nearest filed anchors either side at ONE offset number the Sunday between them (the offset only falls).
_an = [("1982-10-03", -182), ("1982-11-07", -182), ("1982-11-14", -183), ("1983-01-30", -183)]
check("two anchors at one offset number the Sunday between", gm.week(D(1982, 10, 24)) - 182, gm.bracket_number(D(1982, 10, 24), _an))
check("two anchors at different offsets number nothing between", None, gm.bracket_number(D(1982, 11, 10), _an))
check("no anchor after it numbers nothing", None, gm.bracket_number(D(1983, 3, 6), _an))
check("a bracket at another offset than the run holding the day numbers nothing", None,
      gm.bracket_number(D(1980, 6, 1), [("1980-05-25", -181), ("1980-06-08", -181)]))
_anch = [tuple(a) for a in json.loads(gm.ANCHORS_FILE.read_text())]
check("anchors never rise", [], [(a, b) for a, b in zip(_anch, _anch[1:]) if b[1] > a[1]])
check("every bracket name is refused-unnumbered material the bracket numbers", True,
      all(gm.bracket_names()) and len(gm.bracket_names()) == len(json.loads(gm.BRACKET_FILE.read_text())))
check("a bracket page read before BRACKET_FIX is due", False,
      gm.read_done({"file": sorted(gm.bracket_names())[0], "refused": gm.UNNUMBERED, "version": gm.VERSION, "numberFix": gm.NUMBER_FIX}))
check("a bracket page read at BRACKET_FIX is not due again", True,
      gm.read_done({"file": sorted(gm.bracket_names())[0], "refused": gm.UNNUMBERED, "version": gm.VERSION, "numberFix": gm.NUMBER_FIX,
                    "bracketFix": gm.BRACKET_FIX, "date": "1976-02-22"}))

_fa = [(D(1977, 6, 19), -125), (D(1978, 1, 1), -127)]
_fl = frozenset(D(1977, 6, 19) + datetime.timedelta(weeks=k) for k in range(0, 28)) - {D(1977, 12, 18), D(1977, 12, 25)}
check("falls equal to the Sundays missing between two anchors number the weeks before the first missing one", gm.week(D(1977, 7, 3)) - 125,
      gm.fall_number(D(1977, 7, 3), _fa, _fl))
_fl3 = _fl - {D(1977, 8, 14)}
check("a gap with more Sundays missing than falls numbers nothing between its first and last missing Sunday", None,
      gm.fall_number(D(1977, 9, 4), _fa, _fl3))
check("a gap with more Sundays missing than falls numbers the weeks before its first missing Sunday at the first anchor's offset",
      gm.week(D(1977, 7, 3)) - 125, gm.fall_number(D(1977, 7, 3), _fa, _fl3))
_fa2 = [(D(1977, 6, 19), -125), (D(1978, 3, 5), -127)]
_fl2 = frozenset(D(1977, 6, 19) + datetime.timedelta(weeks=k) for k in range(0, 40)) - {D(1977, 8, 14), D(1977, 12, 18), D(1977, 12, 25)}
check("a gap with more Sundays missing than falls numbers the weeks after its last missing Sunday at the second anchor's offset",
      gm.week(D(1978, 1, 8)) - 127, gm.fall_number(D(1978, 1, 8), _fa2, _fl2))
check("a gap with fewer Sundays missing than falls numbers nothing", None,
      gm.fall_number(D(1978, 1, 8), [(D(1977, 6, 19), -126), (D(1978, 3, 5), -130)], _fl2))
check("a Sunday the list lacks is not numbered", None, gm.fall_number(D(1977, 12, 18), _fa, _fl))
check("anchors at one offset number the Sundays between whatever is missing", gm.week(D(1980, 1, 13)) - 180,
      gm.fall_number(D(1980, 1, 13), [(D(1979, 12, 16), -180), (D(1980, 3, 23), -180)], frozenset({D(1980, 1, 13)})))
check("every fall name is a page the falls number", True, all(gm.fall_names()) and len(gm.fall_names()) == len(json.loads(gm.FALL_FILE.read_text())))
check("a fall page read before FALL_FIX is due", False,
      gm.read_done({"file": sorted(gm.fall_names())[0], "refused": gm.UNNUMBERED, "version": gm.VERSION, "numberFix": gm.NUMBER_FIX}))

# A refused page the anchors and the list's missing Sundays now number is read again once (a computed list, FALL_FIX).
_fn_was = gm.fall_number
gm.fall_number = lambda day, anchors=None, listed=None: gm.week(day) - 180 if day == D(1980, 12, 21) else None
check("a refused page fall_number now numbers is due", False,
      gm.read_done({"file": "GALE_X.pdf", "refused": gm.UNNUMBERED, "date": "1980-12-21", "version": gm.VERSION, "numberFix": gm.NUMBER_FIX}))
check("a refused page fall_number numbers, read at FALL_FIX, is not due again", True,
      gm.read_done({"file": "GALE_X.pdf", "refused": gm.UNNUMBERED, "date": "1980-12-21", "version": gm.VERSION, "numberFix": gm.NUMBER_FIX,
                    "runFix": gm.RUN_FIX, "countFix": gm.COUNT_FIX, "bridgeFix": gm.BRIDGE_FIX, "anchorFix": gm.ANCHOR_FIX,
                    "fallFix": gm.FALL_FIX}))
check("a refused page fall_number leaves None stays done (1976: six Sundays missing, five falls)", True,
      gm.read_done({"file": "GALE_X.pdf", "refused": gm.UNNUMBERED, "date": "1976-03-14", "version": gm.VERSION, "numberFix": gm.NUMBER_FIX}))
gm.fall_number = lambda day, anchors=None, listed=None: gm.week(day) - 189 if day == D(1995, 1, 1) else None
check("a Sunday before the weekly count's first (1995-01-01) is numbered from the anchors and the missing Sundays",
      (gm.week(D(1995, 1, 1)) - 189, "missing Sundays"), gm.number_of((None, D(1995, 1, 1)), "nothing here"))
gm.fall_number = _fn_was

check("every misread name is a refused page the fix is for", True, all(gm.misread_names()) and len(gm.misread_names()) == len(json.loads(gm.MISREAD_FILE.read_text())))
check("an UNCONFIRMED page read before MISREAD_FIX is due", False,
      gm.read_done({"file": sorted(gm.misread_names())[0], "refused": gm.UNCONFIRMED, "seen": -141, "version": gm.VERSION, "numberFix": gm.NUMBER_FIX}))
check("an UNCONFIRMED page of another file stays done", True,
      gm.read_done({"file": "GALE_FP0.pdf", "refused": gm.UNCONFIRMED, "seen": -141, "version": gm.VERSION, "numberFix": gm.NUMBER_FIX}))
_fn = gm.fall_number
gm.fall_number = lambda day, anchors=None, listed=None: gm.week(day) - 111
_day = D(1966, 1, 16)
_page = lambda n: "MEPHISTO CROSSWORD No %d Across" % n
check("a lone printed number far off the anchored offset is a misread: the anchors number the page", gm.week(_day) - 111,
      gm.fall_checked(_day, _page(gm.week(_day) - 141)))
check("a lone printed number one or two off the offset above it still refuses", None, gm.fall_checked(_day, _page(gm.week(_day) - 109)))
check("two printed numbers that differ still refuse a far one", None,
      gm.fall_checked(_day, _page(gm.week(_day) - 141) + " Solution to Mephisto " + str(gm.week(_day) - 150)))
check("a printed number at the offset numbers the page", gm.week(_day) - 111, gm.fall_checked(_day, _page(gm.week(_day) - 111)))
gm.fall_number = _fn

_was = gm._page_read
_calls = []


def _fake(path, store=None, asker=None, _grid=None):
    _calls.append(set(gm._OFF))
    if "side_tail" in gm._OFF:
        return {"blank": ["1-across"] * 5}, None
    gm._USED.add("side_tail")
    return {"blank": ["1-across"] * 9}, None


gm._page_read = _fake
try:
    _got = gm.page_read(Path("GALE_X.pdf"))
    check("a page read worse with a cut feature applied is read again with it off and the fewer-blank read stands",
          (5, "side_tail off", [set(), {"side_tail"}]), (len(_got[0]["blank"]), _got[0].get("trial"), _calls))
finally:
    gm._page_read = _was
    gm._OFF.clear()
check("every read-trial name is a page the trial rereads", True, len(gm.read_trial_names()) == len(json.loads(gm.READ_TRIAL_FILE.read_text())))
check("a read-trial page read before READ_TRIAL is due", False,
      gm.read_done({"file": sorted(gm.read_trial_names())[0], "version": gm.VERSION, "blank": ["1-across"] * 5}))

# ALIGNED_EDGE: stray digits right of the column pull the median off it; the trial read takes the aligned left end
_col = [(509 + i % 3, 40 * i, 520, 40 * i + 14, str(i + 1)) for i in range(8)]
_stray = [(x, 20 * i, x + 8, 20 * i + 14, "5") for i, x in enumerate((590, 640, 700, 760, 820, 880, 930, 990, 640, 700, 760, 820))]
check("stray digits pull the plain edge off the column", True, gm.right_edge(_col + _stray, 1000, 20) > 600)
gm._ON.add("aligned_edge")
try:
    check("the trial read's edge is the column's", True, 505 < gm.right_edge(_col + _stray, 1000, 20) < 515)
finally:
    gm._ON.clear()
    gm._TRIED.clear()
check("no five numbers align: no aligned edge", None, gm.aligned_edge(_stray))
_was = gm._page_read


def _fake_on(path, store=None, asker=None, _grid=None):
    gm._TRIED.add("aligned_edge")
    return {"blank": ["1-across"] * (5 if "aligned_edge" in gm._ON else 9)}, None


gm._page_read = _fake_on
try:
    _got = gm.page_read(Path("GALE_X.pdf"))
    check("a page the aligned edge reads better stands on it", (5, "aligned_edge on"), (len(_got[0]["blank"]), _got[0].get("trial")))
finally:
    gm._page_read = _was
    gm._ON.clear()
    gm._TRIED.clear()
check("every aligned-edge name is a page the trial rereads", True, len(gm.aligned_edge_names()) == len(json.loads(gm.ALIGNED_EDGE_FILE.read_text())))

# NUMBERLESS: a clue with no number is laid on the light its numbered neighbours leave it, its count filling the light
import archive_org_listener as _al


def _clue(nums, text, enum):
    return {"tokens": [set(nums)], "text": text, "enums": {enum} if enum else set(), "see": None}


_lights = {"1-across": 5, "4-across": 7, "6-across": 4, "9-across": 6, "1-down": 3}
_parsed = {"across": [_clue([1], "First clue", "5"), _clue([], "Lost number clue", "7"), _clue([6], "Sixth clue", "4"),
                      _clue([], "Another lost one", "6")], "down": [_clue([1], "Down one", "3")]}
_got = gm.numberless_lay(_parsed, None, _al.lay, _lights)
check("a numberless clue takes the one light between its neighbours its count fills",
      ("Lost number clue", "7"), _got["4-across"][:2])
check("a numberless clue after the last numbered one takes the light after it", "Another lost one", _got["9-across"][0])
_parsed["across"][1] = _clue([], "Wrong count", "9")
check("a count no light fills lays nothing", False, "4-across" in gm.numberless_lay(_parsed, None, _al.lay, _lights))
check("every numberless name is a page the trial rereads", True, len(gm.numberless_names()) == len(json.loads(gm.NUMBERLESS_FILE.read_text())))

# RENUMBER: a clue laid under an id the grid has no light for takes the free light its neighbours bound, its count filling it
_parsed = {"across": [_clue([1], "First clue", "5"), _clue([3], "Misread number clue", "7"), _clue([6], "Sixth clue", "4")]}
_parsed = {**_parsed, "down": []}
_out = _al.lay(_parsed, None)
_got = gm.renumbered_lay(_parsed, _out, _lights)
check("a clue under an id no light has takes the free light between its neighbours", ("Misread number clue", "7"), _got["4-across"][:2])
check("the id no light has is dropped", False, "3-across" in _got)
_parsed["across"][1] = _clue([3], "Wrong count", "9")
check("a count no free light fills moves nothing", False, "4-across" in gm.renumbered_lay(_parsed, _al.lay(_parsed, None), _lights))
check("every renumber name is a page the trial rereads", True, len(gm.renumber_names()) == len(json.loads(gm.RENUMBER_FILE.read_text())))

# RENUMBER_GAP: a run of misnumbered clues and the free lights between its neighbours may differ in length
_parsed = {"across": [_clue([1], "First clue", "5"), _clue([3], "Misread number clue", "7"), _clue([6], "Sixth clue", "4")], "down": []}
_lights2 = {**_lights, "5-across": 6}
_got = gm.renumbered_lay(_parsed, _al.lay(_parsed, None), _lights2)
check("two free lights and one misnumbered clue: the count picks the light", ("Misread number clue", "7"), _got["4-across"][:2])
check("the other free light stays blank", False, "5-across" in _got)
_parsed = {"across": [_clue([1], "First clue", "5"), _clue([2], "Stray line", "3"), _clue([3], "Real clue", "7"), _clue([6], "Sixth clue", "4")], "down": []}
_got = gm.renumbered_lay(_parsed, _al.lay(_parsed, None), _lights)
check("two misnumbered clues and one free light: the light's length picks the clue", ("Real clue", "7"), _got["4-across"][:2])
check("one_fit: the one order-keeping choice", [0, 2], gm.one_fit([[True, False, False], [False, False, True]]))
check("one_fit: several choices give none", None, gm.one_fit([[True, True, True]]))
check("every renumber_gap name is a page the trial rereads", True, len(gm.renumber_gap_names()) == len(json.loads(gm.RENUMBER_GAP_FILE.read_text())))

# KEEP_BEST: a read leaving more lights blank than an earlier row of the same grid keeps the earlier row, new stamps on it
_kb = tempfile.mkdtemp()
_row = lambda n, blank, **kw: {"file": "GALE_X.pdf", "number": 5, "lights": 30, "blank": blank, **kw}
(Path(_kb) / gm.LEDGER).write_text(json.dumps(_row(0, ["1-across"])) + "\n" + json.dumps(_row(0, ["1-across", "2-down", "3-down"])) + "\n")
_got = gm.keep_best(_row(0, ["1-across", "2-down", "3-down", "4-down"]), {"keepBest": 1}, _kb)
check("a worse read keeps the best earlier row", 1, len(_got["blank"]))
check("the kept row takes the new stamps", 1, _got["keepBest"])
check("a read leaving fewer blank stands", 0, len(gm.keep_best(_row(0, []), {"keepBest": 1}, _kb)["blank"]))
check("another grid's row is not kept", 4, len(gm.keep_best({**_row(0, ["a", "b", "c", "d"]), "lights": 31}, {}, _kb)["blank"]))
check("every keep-best name is a page the stamp rereads", True, len(gm.keep_best_names()) == len(json.loads(gm.KEEP_BEST_FILE.read_text())))

# LOST_MANY: a page with its lists found and blank lights no reading laid is read again in their bands
import gale_jumbo_read as _gj
_lm = {"file": "GALE_L.pdf", "version": gm.VERSION, "lights": 32, "agreed": 24, "blank": ["1-down", "2-down", "5-down", "9-across"],
       "why": {k: _gj.UNLAID for k in ("1-down", "2-down", "5-down", "9-across")}, "whole": False}
check("lost-many is due on 4 blank lights of a found-lists page", True, _gj.lost_many_due(_lm))
check("not once stamped", False, _gj.lost_many_due({**_lm, "lostMany": _gj.LOST_MANY}))
check("not with the lists unfound", False, _gj.lost_many_due({**_lm, "agreed": 10}))
check("not when LOST_FIX already tried the 1-3 blank lights", False, _gj.lost_many_due({**_lm, "blank": ["1-down"], "lostFix": 1}))
check("cap is every light on a found page", 32, _gj.lost_most(24, 32))
check("cap is LOST_MOST on an unfound page", _gj.LOST_MOST, _gj.lost_most(10, 32))
check("every lost-many name is a page the stamp rereads", True, len(gm.lost_many_names()) == len(json.loads(gm.LOST_MANY_FILE.read_text())))
# GAP_CLUE: a number no line opens on is cropped between the column's two numbered lines that bound it
from PIL import Image as _Image
_ws = []
for _i, _n in enumerate((1, 2, 3, 5, 6)):
    _ws += [(20, 20 + 60 * _i, 36, 36 + 60 * _i, str(_n)), (44, 20 + 60 * _i, 120, 36 + 60 * _i, "Words here")]
_fake = type("G", (), {"figures": staticmethod(lambda w: w), "page_words": staticmethod(lambda im, k: _ws)})
_blk = (_Image.new("L", (300, 300), 255), "k")
_crops = gm.gap_crops(_blk, 4, _fake, _gj)
check("a lost number is cropped between the numbered lines that bound it", 1, len(_crops))
check("the strip runs from the line before to the line after", (200 - 2) - (140 - 6), _crops[0].height if _crops else 0)
check("a number a line opens on has no gap strip", [], gm.gap_crops(_blk, 3, _fake, _gj))
check("a number past the column's last has no GAP_CLUE strip", [], gm.gap_crops(_blk, 9, _fake, _gj, edges_too=False))
# GAP_EDGE: the strip below the column's last numbered line, and the one above its first
_edge = gm.gap_crops(_blk, 9, _fake, _gj)
check("a number past the column's last is cropped from the last line to the block's bottom", [300 - (260 - 6)], [c.height for c in _edge])
_ws_low = [w for _i, _n in enumerate((5, 6, 7)) for w in ((20, 120 + 60 * _i, 36, 136 + 60 * _i, str(_n)), (44, 120 + 60 * _i, 120, 136 + 60 * _i, "Words here"))]
_fake_low = type("G", (), {"figures": staticmethod(lambda w: w), "page_words": staticmethod(lambda im, k: _ws_low)})
_top = gm.gap_crops(_blk, 2, _fake_low, _gj)
check("a number below the column's first is cropped from the block's top to that line", [120 - 2], [c.height for c in _top])
check("a number below the first has no GAP_CLUE strip", [], gm.gap_crops(_blk, 2, _fake_low, _gj, edges_too=False))
_ws_near = [w for y, n in ((20, 1), (58, 4), (200, 9)) for w in ((20, y, 36, y + 16, str(n)), (44, y, 120, y + 16, "Words here"))]
_fake_near = type("G", (), {"figures": staticmethod(lambda w: w), "page_words": staticmethod(lambda im, k: _ws_near)})
check("two lines a hair under two lines apart bound a lost clue only with GAP_SLACK", [0, 1], [len(gm.gap_crops(_blk, 2, _fake_near, _gj, edges_too=False)), len(gm.gap_crops(_blk, 2, _fake_near, _gj))])
check("every gap-edge name is a page the stamp rereads", True, len(gm.gap_edge_names()) == len(json.loads(gm.GAP_EDGE_FILE.read_text())))
check("every gap-clue name is a page the stamp rereads", True, len(gm.gap_clue_names()) == len(json.loads(gm.GAP_CLUE_FILE.read_text())))

# PRINTED_FIX: a page the VLM was asked, whole but for a suspect word, read before the VLM's agreeing spelling was kept
_pf = {"file": "GALE_FP1.pdf", "version": gm.VERSION, "whole": False, "blank": [], "vlmColumns": 2, "unfit": ["8-down: suspect"]}
check("a suspect-only page read before PRINTED_FIX is due", True, gm.printed_due(_pf) and not gm.read_done(_pf))
check("a page stamped printedFix is done", False, gm.printed_due({**_pf, "printedFix": gm.PRINTED_FIX}))
check("a page the VLM was never asked is not due", False, gm.printed_due({**_pf, "vlmColumns": None}))
check("a page with a blank light is not due", False, gm.printed_due({**_pf, "blank": ["3-across"]}))
check("a page whose fault is a bracket alone is not due", False, gm.printed_due({**_pf, "unfit": [["8-down", "holds a bracket it never pairs: 'x)'"]]}))
check("a whole page is not due", False, gm.printed_due({**_pf, "whole": True}))

# WINDOW: a page whose lists parsed to under half its lights' clues is tried with the lists read over the page outside the grid
_wn = sorted(gm.window_names())
_wr = {"file": _wn[0] if _wn else "x", "version": gm.VERSION, "whole": False, "lights": 36, "listsRead": gm.LISTS_READ, "clues": 7, "blank": ["1-across"] * 4,
       "columnFix": gm.COLUMN_FIX, "vlmColumns": 2, "stripFix": gm.STRIP_FIX, "numberless": gm.NUMBERLESS, "keepBest": gm.KEEP_BEST,
       "renumber": gm.RENUMBER, "renumberGap": gm.RENUMBER_GAP, "gapEdge": gm.GAP_EDGE}
check("every window name is a page the stamp rereads", True, len(_wn) == len(json.loads(gm.WINDOW_FILE.read_text())) and bool(_wn))
check("a named page read before WINDOW is due", True, bool(_wn) and not gm.read_done(_wr))
check("a named page stamped windowFix is done", True, bool(_wn) and bool(gm.read_done({**_wr, "windowFix": gm.WINDOW})))
check("an unnamed page is no more due than a stamped one", bool(gm.read_done({**_wr, "windowFix": gm.WINDOW})), bool(gm.read_done({**_wr, "file": "GALE_FP0.pdf"})))
check("the window masks the grid and takes the whole page", ((0, 0, 300, 400), [(8, 18, 102, 122)]), gm.window_cut(_Image.new("L", (300, 400)), (10, 20, 100, 120)))

# a VLM outage is a deferral: read_unit re-raises it, writes no row, and a "crashed: Down" row is due and uncounted
import vlm_reader as _vr
_td = Path(tempfile.mkdtemp())
(_td / "saved").mkdir()
(_td / "saved" / "p.pdf").write_bytes(b"x")
_orig_rp = gm.read_page
def _down(*a, **k):
    raise _vr.Down("VLM is down (unreachable)")
gm.read_page = _down
_raised = False
try:
    gm.read_unit("p.pdf", _td / "saved", _td / "store")
except _vr.Down:
    _raised = True
finally:
    gm.read_page = _orig_rp
check("a VLM outage from read_page re-raises", True, _raised)
check("a VLM outage writes no ledger row", {}, gm.load_ledger(_td / "store"))
_dr = {"file": "p.pdf", "failed": "crashed: Down: x", "attempts": 3, "version": gm.VERSION}
check("a crashed Down row is due whatever its attempts", False, bool(gm.read_done(_dr)))
check("a crashed Down row plans as a stamp reread", gm.gale_read.STAMP_REREAD, gm.due_reason(_dr))
check("a crashed Down row adds no attempts", 0, _gj.gale_read.crash_attempts(_dr))

# BAR_PITCH: the named pages are due once, a stamped one is done, an unnamed one is no more due.
check("a named page read before BAR_PITCH is due", False, gm.read_done({"file": "GALE_FP1802187313.pdf", "number": 513, "version": gm.VERSION, "whole": True}))
check("a named page stamped barPitch is done", True, bool(gm.read_done({"file": "GALE_FP1802187313.pdf", "number": 513, "version": gm.VERSION, "whole": True, "barPitch": gm.BAR_PITCH})))

# SPLIT_FIX: a reader's "1 How to get ..." line under a DOWN heading right of ACROSS is cut into its number and words.
import gale_listener as _gl
_hd = [(20, 36, 194, 89, "Across"), (715, 36, 856, 92, "Down")]
_ln = [(718, 120, 1300, 160, "1 How to get a rug"), (20, 120, 690, 160, "1 Help getting trunk"), (720, 220, 1300, 260, "(11) not a number")]
_cut = gm.split_down_numbers(_hd + _ln, _gl)
check("a Down line opening on its number is cut in two", True, any(w[4] == "1" and w[0] == 718 for w in _cut) and any(w[4] == "How to get a rug" for w in _cut))
check("the Across column's line is left whole", True, any(w[4] == "1 Help getting trunk" for w in _cut))
_under = [(20, 36, 194, 89, "Across"), (20, 700, 156, 760, "Down"), (20, 800, 600, 840, "1 How to get")]
check("headings one under the other leave the words as they are", True, gm.split_down_numbers(_under, _gl) == _under)
gm._SPLIT_FIX_NAMES = frozenset({"x.pdf"})
_sp = {"file": "x.pdf", "number": 1, "version": gm.VERSION, "whole": True}
check("a named whole page read before SPLIT_FIX is due", False, gm.read_done(_sp))
check("the same page at SPLIT_FIX stands", True, bool(gm.read_done({**_sp, "splitFix": gm.SPLIT_FIX})))
check("an unnamed page is not due for SPLIT_FIX", True, bool(gm.read_done({**_sp, "file": "y.pdf"})))

# LISTS_READ: whole-line boxes with bare numbers get their stop; the strip right of the grid takes in a broken clue's end
_bl = [(10, 40 * k, 400, 40 * k + 26, f"{k} Doctor fluids and they") for k in range(1, 9)] + [(500, 40 * k, 900, 40 * k + 26, f"{k + 10} Soldiers covered in") for k in range(1, 9)]
check("a whole-line box's bare number is given its stop", True, any(w[4] == "3. Doctor fluids and they" for w in gm.bare_stops(_bl)))
_te = {k: [(500, y, 700, y + 26, t)] for k, (y, t) in enumerate([(40, "Another article's line"), (130, "of pearl (4)"), (160, "30 New Zealand attempt")])}
check("the end of a clue broken over the columns is found over the strip's first number", 130, gm.tail_end(_te, 160, 30))
check("a line with no count over it is none", None, gm.tail_end({0: _te[0], 1: [(500, 130, 700, 156, "of the article")], 2: _te[2]}, 160, 30))
_lr = {"file": "x.pdf", "version": gm.VERSION, "whole": False, "blank": ["3-down"], "lights": 36}
check("an incomplete page read before LISTS_READ is due", [True, False, False, False],
      [gm.lists_due(r) for r in (_lr, {**_lr, "listsRead": gm.LISTS_READ}, {**_lr, "whole": True}, {**_lr, "refused": "x"})])

print("FAILED" if fails else "all ok")
# column_stop_cut: the left column's lines level with and under last week's answers' heading in the right column stay in
# the cut (32-across under it), down to the Down heading; a left column with no clue there leaves the cut as it was
import gale_listener as _gl
_stop = (500, 1000, 600, 1020, "Solution")
_left = [(100, 996, 300, 1016, "kingdom (7)"), (100, 996, 130, 1016, "16"), (135, 996, 200, 1016, "across"), (100, 1028, 130, 1048, "32"), (140, 1028, 300, 1048, "In retrospect"),
         (100, 1060, 300, 1080, "cause suspension (7)"), (100, 1092, 180, 1112, "Down")]
check("the cut runs on down the left column to its Down heading", ((90, 100, 900, 1090), [(490, 990, 900, 1090)]),
      gm.column_stop_cut(_left + [_stop], _stop, (90, 100, 900, 1000), 20, _gl))
check("no clue under the heading: the cut as it was", ((90, 100, 900, 1010), []),
      gm.column_stop_cut([(100, 1004, 300, 1024, "Chess notes"), _stop], _stop, (90, 100, 900, 1000), 20, _gl))

# column_foot_due: a listed page left incomplete is due once; a whole or restamped one is not
_row = {"file": "GALE_FP1802762274.pdf", "version": gm.VERSION, "blank": ["27-across"]}
check("a listed page is due", True, gm.column_foot_due(_row))
check("stamped, whole and unlisted ones are not", [False] * 3,
      [gm.column_foot_due({**_row, **x}) for x in ({"columnFoot": 1}, {"whole": True}, {"file": "other.pdf"})])

# HEADING_FIX: the Across heading's own number beats the offset; a solution's "Across" and the ordinary crossword's do not count.
_hd = D(1978, 10, 15)
_hb = (-182, -125)
check("the Across heading's number is read", [1007], gm.heading_numbers(_hd, "ACROSS No. 1007 difficulty South", _hb))
check("the ordinary crossword's heading is no Mephisto's", [], gm.heading_numbers(_hd, "ACROSS No. 2794 4 Not on time", _hb))
check("a solution's Across after its number is not the heading", [], gm.heading_numbers(_hd, "Solution to Mephisto. No. 1006 Across: 1, PSYCHE", _hb))
check("the page's heading numbers it, not the offset", (1007, "page heading"), gm.number_of((None, _hd), "ACROSS No. 1007 Mephisto No. 1006 Across:"))
check("1978 runs are those the headings print", -129, gm.run_offset(_hd))

# mephisto-203: the counts fit 13, 18, 28 and 33 across one square along as well, so the thicker bars decide.
import ios_barred as ib

_printed = ["r...b.b..b.b","....brb..br.", "....b.b..b..", "...brrrb....", "r+bbrr.b.rr.", "...bb..b+...",
            "..r.b...bbb.", "rr..brr.brr.", "..b.r+rb....", "..b..b.b....", "+.b..+.b....", "..........r."]
_bars = ib.sides_of(_printed)
_sides = {side: 2.0 for side in _bars}
for _side, (_low, _high) in {(3, 0, "r"): (1.11, 1.51), (4, 2, "r"): (1.09, 1.94), (3, 4, "r"): (1.46, 2.37),
                             (4, 4, "r"): (1.498, 2.0)}.items():
    _sides[_side], _sides[ib.mirror_of(_side)] = _low, _high
_one_along = {(3, 4, "r"): (3, 0, "r"), (4, 4, "r"): (4, 2, "r")}
_one_along.update({ib.mirror_of(a): ib.mirror_of(b) for a, b in list(_one_along.items())})
check("a bar pair nearest the bar line gives way to a thicker one with the same lights", _printed,
      gm.thicker_bars({"rows": _printed, "sides": _sides, "thin": 1.0},
                      ib.rows_of({_one_along.get(side, side) for side in _bars})))

check("a page Gale dates a week out takes the date it prints", (None, D(1984, 5, 27)),
      gm.printed_cite("GALE_FP1802551130.pdf", (None, D(1984, 5, 20))))
check("another page keeps Gale's date", (None, D(1984, 5, 6)), gm.printed_cite("GALE_FP1802550224.pdf", (None, D(1984, 5, 6))))

sys.exit(1 if fails else 0)
