#!/usr/bin/env python3
# Does tools/gale_tls_read.py keep a clue list's numbers in its column (joined_numbers)?
# 1993-11-12 (Gale EX1200472083): the finer gutter split the "7", "8", "14" numbers
# of the second down column from their clues, a sliver the crop then left out,
# so eight down clues lost their numbers and were never laid.
#
#     python3 tests/test_gale_tls_read.py
import _path  # puzzles tools/ on sys.path
import gale_tls_read as t

lh = 26
# a number sliver (631-666), its clues (679-1075)
assert t.joined_numbers([(631, 666), (679, 1075)], lh) == [(631, 1075)]
# two real columns stay two
assert t.joined_numbers([(98, 585), (666, 1075)], lh) == [(98, 585), (666, 1075)]
# a sliver last has nothing to join: kept as it was
assert t.joined_numbers([(98, 585), (700, 730)], lh) == [(98, 585), (700, 730)]
assert t.joined_numbers([], lh) == []
assert t.VERSION >= 11
# 1992-10-02: 7-down's "(9)" read "(5)", 3-down's "(8)": the light's own count where the figures are lookalikes
lengths = {f"{i}-down": 9 for i in range(1, 9)}
laid = {f"{i}-down": ("a clue", "9", None) for i in range(1, 7)} | {
    "7-down": ("a clue", "5", None), "8-down": ("a clue", "4", None)}
mended = t.mended_counts(laid, lengths)
assert mended["7-down"][1] == "9"  # 5 and 9 are lookalikes
assert mended["8-down"][1] == "4"  # 4 for 9 is not a misread figure
# a linked count mends one group: 1993-11-12's 11-down "(4,6)" for 12 is (4,8)
assert t.mended_counts({"1-down": ("c", "4,6", None)} | {f"{i}-down": ("c", "9", None) for i in range(2, 5)},
                       {"1-down": 12} | {f"{i}-down": 9 for i in range(2, 5)})["1-down"][1] == "4,8"
# a page whose lights mostly miss their counts has a grid no count is mended by
assert t.mended_counts({"1-down": ("c", "5", None), "2-down": ("c", "5", None)},
                       {"1-down": 9, "2-down": 9}) == {"1-down": ("c", "5", None), "2-down": ("c", "5", None)}
# 1992-04-17: a correction notice and a grid, no clue lists, is no puzzle
words = [(0, 0, 10, 10, w) for w in "We apologize for the errors in the numbering".split()]
assert t.no_lists_why(words).startswith("no puzzle on the page: a correction notice")
assert t.no_lists_why([(0, 0, 10, 10, "ACROSS")]) == "no TLS clue lists found on the page"
# 1992-06-05: a second list set beside the first with no gutter is cut where its numbers start
side = [(10, 100 + 30 * i, 200, 120 + 30 * i, "text") for i in range(14)] + [(300, 100 + 30 * i, 330, 120 + 30 * i, str(i + 6)) for i in range(14)] + [
    (340, 100 + 30 * i, 400, 120 + 30 * i, "clue") for i in range(14)]
assert t.side_by_side(side, 700, 20) == 290
assert t.side_by_side(side[:14], 700, 20) is None
# 1992-02-07: three stray "3"s in prose under the lists are no second list
stray = [(10, 100 + 30 * i, 200, 120 + 30 * i, "text") for i in range(14)] + [
    (300, 100 + 30 * i, 330, 120 + 30 * i, "3") for i in range(3)]
assert t.side_by_side(stray, 700, 20) is None
# 1993-02-26: the pitch drifts, the next column clips the last found one's edge: set from that edge instead
drift_words = [(10 + 30 * i, 10, 30 + 30 * i, 30, "w") for i in range(50)]
drift = t.pitch_columns(drift_words, (1000, 0, 1400, 400), [(0, 0, 464, 900), (69, 420, 531, 900)])
assert drift and drift[0][0] == 531
# 1993-01-22: a stray "5" in prose over clue 1 is trimmed; 1993-09-03's across 8-26 over down's 1 is not
assert t.prose_over([(100, 120, 5, 10), (400, 420, 1, 10), (440, 460, 2, 10)], 20) == 390
assert t.prose_over([(100 + 40 * i, 120 + 40 * i, 8 + i, 10) for i in range(5)] + [(400, 420, 1, 10)], 20) is None
# 1996-03-22: a RapidOCR reading drops the lone "4" before "Flowers for Jane's cousins": the page reading's is lent
import gale_listener as gl
page = [(65, 1277, 82, 1297, "4"), (97, 1276, 189, 1297, "Flowers"), (195, 1275, 233, 1297, "for"),
        (66, 1312, 81, 1332, "5"), (96, 1310, 204, 1333, "Gibbons'")]
rapid = [(92, 1273, 189, 1297, "Flowers"), (195, 1273, 233, 1297, "for"), (66, 1312, 81, 1332, "5"),
         (91, 1307, 204, 1333, "Gibbons'"), (66, 1350, 81, 1370, "6"), (96, 1350, 200, 1370, "Next"),
         (66, 1390, 81, 1410, "7"), (96, 1390, 200, 1410, "Then")]
lent = gl.lend_numbers({"page": page, "ch": rapid})
assert (65, 1277, 82, 1297, "4") in lent["ch"] and len(lent["ch"]) == 9 and sum(w[4] == "5" for w in lent["ch"]) == 1  # the "5" it read is not doubled
assert lent["page"] == page
assert t.VERSION >= 20
# the 60 modern back issues: tlsback:N units, never globbing a folder, led by the oldest number
import tempfile
assert len(t.BACK_DATES) == 60 and min(t.BACK_DATES) == 1337 and max(t.BACK_DATES) == 1612
assert all(__import__("datetime").date.fromisoformat(d).weekday() == 4 for d in t.BACK_DATES.values())
with tempfile.TemporaryDirectory() as store:
    due = t.plan_back(store)
    assert len(due) == 60 and due[0]["rel"] == "tlsback:1337" and not t.BACK_PREFIX.startswith(t.PREFIX)
    t.append_row({"file": "tlsback-1337", "version": t.BACK_VERSION}, store)
    assert len(t.plan_back(store)) == 59
# the footer's Friday and the byline of the-tls.com's own title line
foot = [(0, 3990, 100, 4000, "Friday,"), (110, 3990, 300, 4000, "September 4, 2020")]
words = [(0, 10, 300, 40, "TLS Crossword 1341 by Praxiteles")] + foot
day, setter = t.footer_and_setter(words, 4000)
assert str(day) == "2020-09-04" and setter == "Praxiteles", (day, setter)
# 1604: specks of the last solution grid under clue 14's count, and ahead of the column's lone "5"
col = [(12, 414, 30, 440, "14"), (42, 414, 150, 440, "Detective"), (186, 445, 240, 467, "clues (4, 5)"),
       (41, 486, 100, 510, "TTT"), (82, 494, 95, 512, "IL."), (12, 540, 30, 560, "15"),
       (42, 540, 150, 560, "Something")]
kept = [w[4] for w in t.strays_after_count(col)]
assert "TTT" not in kept and "IL." not in kept and "Detective" in kept and "15" in kept and "Something" in kept, kept
assert [w[4] for w in t.strays_after_count([(0, 0, 90, 30, "ACROSS"), (6, 40, 60, 60, "1"), (70, 40, 90, 60, "Go (4)"),
                                              (0, 80, 90, 110, "DOWN")])][-1] == "DOWN"
row = [(330, 835, 345, 860, "S"), (354, 835, 380, 860, "Il"), (393, 835, 410, 860, "O"), (456, 835, 470, 860, "O"),
       (492, 835, 514, 872, "5"), (537, 844, 588, 863, "Four"),
       (516, 784, 531, 802, "4"), (538, 783, 643, 808, "Language"), (517, 905, 531, 925, "6"),
       (537, 905, 590, 925, "Twist"), (516, 940, 531, 960, "7"), (537, 940, 590, 960, "Then")]
assert [w[4] for w in t.specks_before_number(row)] == ["5", "Four", "4", "Language", "6", "Twist", "7", "Then"]
assert [w[0] for w in t.aligned_numbers(t.specks_before_number(row)) if w[4] == "5"] == [516]
# LOST_FIX (r344): a page unfiled on one lost or suspect clue is read once more, then stands
import gale_jumbo_read as jr
row = {"file": "x.pdf", "version": t.VERSION, "blank": ["24-down"], "why": {"24-down": "no clue read for it"}, "whole": False,
       "vlmFix": t.VLM_FIX, "citeFix": t.CITE_FIX, "glueFix": t.GLUE_FIX, "namesFix": t.NAMES_FIX, "dashFix": t.DASH_FIX,
       "resumeFix": jr.RESUME_FIX, "unfit": {"blank": ["24-down"]}}
assert jr.lost_due(row) and not t.read_done(row)
assert not jr.lost_due({**row, "lostFix": jr.LOST_FIX}) and t.read_done({**row, "lostFix": jr.LOST_FIX})
assert not jr.lost_due({**row, "why": {"24-down": "both read 'GG', not a word"}})
assert not jr.lost_due({**row, "whole": True}) and not jr.lost_due({**row, "refused": "grid unread: x"})
sus = {**row, "blank": [], "why": {}, "unfit": {"suspect": {"5-down": "Like It)"}}}
assert jr.lost_due(sus) and not jr.lost_due({**sus, "unfit": {"suspect": {"a": "x", "b": "y", "c": "z", "d": "w"}}})
# a block with no lists settles nothing, and a page with no light to read again is returned as it was
assert jr.lost_filled([], {"1-down": ("a clue", "4", None)}, {}, {"1-down": 4}, None)[2] == set()
assert jr.lost_filled([], {}, {"1-down": "no clue read for it"}, {"1-down": 4}, None)[1] == {"1-down": "no clue read for it"}
# PRINTED_FIX: a page the VLM was asked, whole but for a suspect word, read before the VLM's agreeing spelling was kept
_pf = {"version": t.VERSION, "whole": False, "blank": [], "vlmColumns": 2, "unfit": {"suspect": {"5-down": "Like It)"}}}
assert t.printed_due(_pf) and not t.read_done(_pf)
assert not t.printed_due({**_pf, "printedFix": jr.PRINTED_FIX}) and not t.printed_due({**_pf, "vlmColumns": None})
assert not t.printed_due({**_pf, "blank": ["3-across"]}) and not t.printed_due({**_pf, "unfit": {"faults": {"a": "b"}}})
# a clue ends at its own count: the readers that drop every count lay a footer or boxed note onto the last clue
_L = {"22-down": 5, "25-down": 4, "9-down": 7}
_laid = {"22-down": ("Transatlantic greeting from J. G. Ballard () ssing: \u201cSo sweet love\u201d (Bridges)", "5", None),
         "25-down": ("Governess in grey, respectable attire the-tls co uk/crossword. Entries submitted", "4", None),
         "9-down": ("Mark causing indentation ()", "7", None)}
_BA = "Transatlantic greeting from J. G. Ballard"
_raw = _BA + " (5)\nssing: \u201cSo sweet love \u2014 that\u201d (Bridges) (6)."
_cuts = {}
_cut = t.tail_cut(_laid, [({"22-down": (_BA, "5", None)}, _raw)], _L, _cuts)
assert _cut["22-down"][0] == _BA
assert _cut["25-down"][0] == "Governess in grey, respectable attire"
assert _cut["9-down"][0] == "Mark causing indentation"
assert set(_cuts) == {"22-down", "25-down"} and _cuts["25-down"].startswith("the-tls")  # a "()" is no cut
# a count that does not fill the light leaves a clue as it was
assert t.tail_cut(_laid, [({"22-down": (_BA, "6", None)}, _raw)], {**_L, "22-down": 6})["22-down"] == _laid["22-down"]
# a reading that lost words before its count does not shorten a good clue: it prints nothing of them after the count
_good = {"1-down": ("a clue of many words here", "4", None)}
assert t.tail_cut(_good, [({"1-down": ("a clue of many", "4", None)}, "1 a clue of many (4)\n2 next clue (5)")],
                  {"1-down": 4}) == _good
# ... but the same reading that prints them after the count is a footer or note the clue does not own
assert t.tail_cut(_good, [({"1-down": ("a clue of many", "4", None)}, "1 a clue of many (4)\nwords here (5)")],
                  {"1-down": 4})["1-down"][0] == "a clue of many"
assert t.footer_cut("Clime where Dean Burgon found rose-red city The Crossword is now available on the Internet, at") \
    == "Clime where Dean Burgon found rose-red city"
assert t.footer_cut("www is the start") == "www is the start"
# a held clue with a glued tail or a "()" is set to the reread's clue; the glued one loses its annotation
def _pz(*clues):
    return {"entries": [{"number": i + 1, "direction": "down", "length": 5,
                         "clue": {"text": c, "enumeration": "5"}, "annotation": {"x": 1}} for i, c in enumerate(clues)]}


import gale_jumbo_read as jr
_held = _pz("Governess in grey and good attire The Crossword is now available", "Sound off the rail ()", "Plain old clue")
_new = _pz("Governess in grey and good attire", "Sound off the rail", "Plain old clue here")
_got = jr.held_mended(_held, _new, {"1-down": "The Crossword is now available on the Internet"})
assert set(_got) == {"1-down", "2-down"}
assert _held["entries"][0]["clue"]["text"] == "Governess in grey and good attire" and "annotation" not in _held["entries"][0]
assert _held["entries"][1]["clue"]["text"] == "Sound off the rail" and "annotation" in _held["entries"][1]
assert _held["entries"][2]["clue"]["text"] == "Plain old clue"  # a longer reread is no mend
# a reread that merely lost a clue's last words mends nothing: no cut of the light, or other words cut
_lost = _pz("Governess in grey and good attire here and there")
_short = _pz("Governess in grey and good attire")
assert jr.held_mended(_lost, _short) == {} and jr.held_mended(_lost, _short, {}) == {}
assert jr.held_mended(_lost, _short, {"1-down": "Entries submitted from the website"}) == {}
assert jr.held_mended(_lost, _short, {"1-down": "here and there"}) == {"1-down": "Governess in grey and good attire"}
_h2 = _pz("A clue with a tail here ()")
assert jr.held_mended(_h2, {"entries": [{**_pz("A clue")["entries"][0], "length": 6}]}) == {}
# a quotation's lone dash the vote dropped goes back where two readings set one between the same words, one marking it
_q = "\u201cI am always of the with the learned if they speak first\u201d (William Congreve)"
_ql = {"18-down": (_q, "7", None)}
_rd = [({"18-down": ("I am always of the \u2014 with the learned if they speak first\u201d", "7", None)}, ""),
       ({"18-down": ("I am always of the-with the learmed if they speak first\u201d", "7", None)}, ""),
       ({"18-down": (_q, None, None)}, "")]
assert t.dash_back(_ql, _rd)["18-down"][0].startswith("\u201cI am always of the \u2014 with the learned")
# a glued hyphen alone (a compound word) or one reading's dash is no evidence; no quotation is touched
assert t.dash_back(_ql, _rd[1:])["18-down"] == _ql["18-down"] and t.dash_back(_ql, _rd[:1])["18-down"] == _ql["18-down"]
_plain = {"1-down": ("I am always of the with", "7", None)}
assert t.dash_back(_plain, _rd[:2]) == _plain
_hd = _pz("\u201cI am always of the with the learned\u201d")
assert jr.held_mended(_hd, _pz("\u201cI am always of the \u2014 with the learned\u201d")) == {
    "1-down": "\u201cI am always of the \u2014 with the learned\u201d"} and "annotation" in _hd["entries"][0]
# TAIL_FIX: a page whose filed clues hold a glued tail or a "()" (tools/data/tls_tail_glue.json) is read once more
_page = sorted(t.tail_pages())[0]
_tr = {"file": _page, "version": t.VERSION, "whole": True, "blank": [], "clues": 28, "agreed": 28}
assert t.tail_due(_tr) and not t.read_done(_tr)
assert not t.tail_due({**_tr, "tailFix": t.TAIL_FIX})
assert not t.tail_due({**_tr, "file": "GALE_NOT_LISTED.pdf"}) and not t.tail_due({**_tr, "file": "tlsback-1337"})
# tls-525: the printed solution's own black squares cut lights (14-across VIV, 3 cells, printed as 4 in the clues' grid)
_g = [".....", ".#.#.", "....."]
_seen = {(r, c): ch == "#" for r, row in enumerate(_g) for c, ch in enumerate(row)}
assert t.printed_cut(_g, _seen) is None  # nothing blacker than the puzzle's own grid
assert t.printed_cut(_g, {**_seen, (2, 4): True}) == [".....", ".#.#.", "....#"]  # two lights end a cell short
assert t.printed_cut(_g, {**_seen, (0, 2): True}) is None  # a block mid-light splits it and numbers a new one
assert t.printed_cut(_g, {**_seen, (0, 0): True}) is None  # the light's number would move
_cut = t.printed_cut(_g, {**_seen, (2, 4): True})
def _ent(n, d, x, y, k, **c):
    return {"number": n, "direction": d, "position": {"x": x, "y": y}, "length": k,
            "clue": {"text": "c", "enumeration": str(k), **c}}
_held = {"entries": [_ent(1, "across", 0, 0, 5), _ent(1, "down", 0, 0, 3), _ent(2, "down", 2, 0, 3),
                     _ent(3, "down", 4, 0, 3, countFrom="grid"), _ent(4, "across", 0, 2, 5, countFrom="grid")]}
_new = t.reshaped(_held, _cut)
assert [(e["position"]["x"], e["length"], e["clue"]["enumeration"]) for e in _new["entries"][3:]] == [(4, 2, "2"), (0, 4, "4")]
assert _held["entries"][4]["length"] == 5 and t.reshaped(_held, None) is _held
# a cut light whose count was printed (no countFrom) is not cut: the print says what the grid says
assert t.reshaped({"entries": [dict(e, clue={**e["clue"], "countFrom": None}) for e in _held["entries"]]}, _cut)["entries"][4]["length"] == 5
# the citation cache keeps a page whose PDF is not on this machine, and takes no new row from an unreadable one
import json as _json, tempfile as _tf, pathlib as _pl
with _tf.TemporaryDirectory() as _d:
    _kept = [["GALE_EX1.pdf", "1983-05-13", 8]]
    (_pl.Path(_d) / t.CITES).write_text(_json.dumps(_kept))
    _was, t.page_files = t.page_files, lambda saved=None: [_pl.Path(_d) / "GALE_EX2.pdf"]
    try:
        _rows = t.cites(None, _d)
    finally:
        t.page_files = _was
    assert [(a, b.isoformat(), c) for a, b, c in _rows] == [tuple(r) for r in _kept]
    assert _json.loads((_pl.Path(_d) / t.CITES).read_text()) == _kept
print("ok")

# Puzzle 3's neighbours run below No 1: the key check asks for no puzzle numbered 0 or -2
with tempfile.TemporaryDirectory() as empty:
    t.key_verdict(3, {"entries": [_ent(1, "across", 0, 0, 3, solution="CAT")]}, {}, store=empty)

# Gale types the title, and mistypes it: the number is still the citation's (No 654)
import datetime as _dt
assert t.cite_of('"TLS Crosseord 654. " Times Literary Supplement, 23 June 2006, p. 35.') == (654, _dt.date(2006, 6, 23))
print("ok")

# a page whose gap holds other unnumbered pages is numbered by its own title, only between its neighbours' numbers
_rows = [("a.pdf", _dt.date(1995, 8, 18), 133), ("b.pdf", _dt.date(1995, 9, 15), None), ("c.pdf", _dt.date(1995, 9, 29), None),
         ("d.pdf", _dt.date(1995, 10, 20), 135)]
assert t.number_from_anchors("c.pdf", _rows)[0] is None
assert [t.number_from_title("c.pdf", _rows, n) for n in (134, 133, 135, 314, None)] == [134, None, None, None, None]
assert t.number_from_title("d.pdf", _rows, 134) is None
print("ok")
