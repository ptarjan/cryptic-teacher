#!/usr/bin/env python3
# Do the Times Jumbo solution pages (TimesJumbo/Solutions, fetched by tools/gale_fetch.py)
# reach the puzzles tools/gale_jumbo_read.py filed: is a page linked to its puzzle by the
# number in its title or, untitled, by its date; is each filed puzzle with a page on disk
# planned once (fa.JUMBO_SOLUTION, in the queue's lists) and again only for a new page;
# does a read take only answers that fit the grid and leave a blog's or hand's answers be;
# and does a page whose read crashed come back as due instead of "read"?
#
#     python3 tests/test_gale_jumbo_read.py
#
# A fake HOME and temp folders: no OCR, no ~/.cache, no tools/data, nothing waited on.
import _path  # puzzles tools/ on sys.path
import atexit
import os
import shutil
import sys
import tempfile
tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
os.environ["HOME"] = tmp
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
import datetime
import json
from pathlib import Path
import file_archive_org_puzzles as fa
import gale_jumbo_read as gj
import puzzle_paths
from _check import want_got_expected as check, fails
puzzle_paths.puzzle_files = lambda *series: []  # a plan lists the filed puzzles (gale_read.filed_whole); none are here

D = datetime.date
root = Path(tmp)
sols, saved, store = root / "Solutions", root / "Fetched", root / "store"
sols.mkdir()
saved.mkdir()

# --- titles and citations
check("a title's number", 477, gj.title_number("Solution to Jumbo 477"))
check("a holiday title's number", 168, gj.title_number("Solution to Bank Holiday Jumbo 168"))
check("an OCR-typo title's number", 169, gj.title_number("Jumbo Corssword 169"))
check("an Answers page has no number", None, gj.title_number("Answers."))
check("a number out of range is none", None, gj.title_number("Solution to Jumbo 12"))
check("the citation's title and date", ("Answers.", D(2014, 11, 15)),
      gj.citation('"Answers." Times, 15 Nov. 2014, p. 152. The Times Digital Archive'))

# --- the folder, listed from docs.json
docs = root / "docs.json"
docs.write_text(json.dumps({
    "TTDA/jumbo-solution/2014-11-15": {"doc": "GALE|AITKPZ288054937", "title": "Answers.", "kind": "jumbo-solution"},
    "TTDA/jumbo-solution/1998-03-21": {"why": "no such page"},
}))
# the file is a log: a lookup since its last fold is a line after the object
gj.gi.gale_docs.keep("TTDA/jumbo-solution/1998-03-14", {
    "doc": "BMYQQQ097178141", "title": "Solution to Jumbo 477", "kind": "jumbo-solution"}, docs)
for name in ("GALE_AITKPZ288054937.pdf", "GALE_BMYQQQ097178141.pdf", "GALE_ZZGPAS115349261.pdf", ".hidden.pdf"):
    (sols / name).write_bytes(b"not a pdf")
files = gj.solution_files(sols, docs)
check("pages dated from docs.json, an unreadable untitled one left out",
      [("GALE_BMYQQQ097178141.pdf", D(1998, 3, 14), "Solution to Jumbo 477"),
       ("GALE_AITKPZ288054937.pdf", D(2014, 11, 15), "Answers.")], files)
check("the folder is listed once", True, gj._LISTED[str(sols)] is gj._LISTED[str(sols)] and len(gj._LISTED) == 1)

# a citation read off a PDF is kept for the next process; a PDF that has grown since is read again
kept, pdf_text, opened = root / "titles", gj.gi.pdf_text, []
gj.gi.pdf_text = lambda data, pages=None: opened.append(len(data)) or '"Solution to Jumbo 500." Times, 13 Jan. 2001, p. 9.'
late = ("GALE_ZZGPAS115349261.pdf", D(2001, 1, 13), "Solution to Jumbo 500.")
for what, reads in (("read off the PDF", 1), ("kept", 1), ("read again once it has grown", 2)):
    if reads == 2:
        (sols / late[0]).write_bytes(b"not a pdf, and longer")
    gj._LISTED.clear()  # a new process
    check(f"an untitled page's citation, {what}", (True, reads), (late in gj.solution_files(sols, docs, kept), len(opened)))
gj.gi.pdf_text = pdf_text
gj._LISTED.clear()

# --- linking
dated = {477: D(1998, 3, 7), 569: D(2014, 11, 1), 500: D(2001, 1, 6)}
check("a numbered page links to its number, an Answers page to the puzzles just before it",
      {"GALE_BMYQQQ097178141.pdf": [477], "GALE_AITKPZ288054937.pdf": [569]}, gj.links(files, dated))
check("a numbered page does not link by date", [], gj.links([files[0]], {478: D(1998, 3, 7)})[files[0][0]])
check("candidates by number", ["GALE_BMYQQQ097178141.pdf"], gj.candidates({"number": 477, "date": "1998-03-07"}, files))
check("candidates by date", ["GALE_AITKPZ288054937.pdf"], gj.candidates({"number": 569, "date": "2014-11-01"}, files))
check("no page before its puzzle", [], gj.candidates({"number": 570, "date": "2014-11-22"}, files))

# --- the page plan: a crashed read stays due
for n in ("A.pdf", "B.pdf", "C.pdf", "D.pdf"):
    (saved / n).write_bytes(b"x")
for row in ({"file": "A.pdf", "version": gj.VERSION, "refused": "no grid on the page"},
            {"file": "B.pdf", "failed": "crashed: NameError: x", "attempts": 1, "version": None},
            {"file": "C.pdf", "failed": "crashed: NameError: x", "attempts": gj.gale_read.CRASH_LIMIT, "version": gj.VERSION,
             "crashFix": gj.gale_read.CRASH_FIX}):
    gj.append_row(row, store)
check("a verdict and a page crashed too often are read; a crash and a page with no row are due",
      ["jumbo:B.pdf", "jumbo:D.pdf"], sorted(u["rel"] for u in gj.plan_pages(saved, store)))
check("the pages' reason is a never-read one", {"never read (Gale fetch)"}, {u["reason"] for u in gj.plan_pages(saved, store)})
# a page crashed out before CRASH_FIX (tesseract_safe) is due again, under the stamp reason, with fresh attempts
(saved / "E.pdf").write_bytes(b"x")
old = {"file": "E.pdf", "failed": "crashed: RuntimeError: tesseract failed (-8)", "attempts": gj.gale_read.CRASH_LIMIT, "version": gj.VERSION}
check("a crash row of an older CRASH_FIX is due", False, gj.read_done(old))
check("its reason is the stamp re-read", gj.gale_read.STAMP_REREAD, gj.due_reason(old))
check("a crash row of this CRASH_FIX at the limit is done", True,
      gj.read_done({**old, "crashFix": gj.gale_read.CRASH_FIX}))
check("older crashes count for no attempts", 0, gj.gale_read.crash_attempts(old))
(saved / "E.pdf").unlink()

# --- the number off the page's text
check("the number after the entry address, a line apart", 139,
      gj.number_in_text("Entries should be sent to: Jumbo coming the 3\nCrossword 139, The Times, 1 Pennington Street"))
check("the banner's number", 168, gj.number_in_text("40 SPORT / JUMBO CROSSWORD 1.68\nBedtime bugle"))
check("a typo'd Jumbo word", 145, gj.number_in_text("Entries sent to: Junbo Jim's first\nCrossword 145, The Times 1 Pennington"))
check("the book advert is no number", None, gj.number_in_text("The Times Jumbo Crosswords Book 3 is available"))
check("a prize-text number", 1033, gj.number_in_text("sent to: Jumbo 1,033"))
# the cached page words of GALE_XNLPAH305771470 (Jumbo 1031, filed as 1029 off the solutions heading)
page_1031 = ('marked "Cryptic" or "times2" and sent to: Jumbo\n'
             'a may use Postcode 1,031, The Times, 3 Thomas More Square, London,\n'
             'solutions will be published on April 27.\n'
             'Bank Holiday Jumbo Crossword 1,029 solutions\n'
             'Solution to Cryptic Jumbo ,029 Solution to T2 Jumbo 1,029 1 Bread fragment (5)')
check("a solutions heading's number is not the puzzle's", 1031, gj.number_in_text(page_1031))
check("nor when it is the only number", None, gj.number_in_text("Bank Holiday Jumbo Crossword 1,029 solutions"))
check("nor after 'Solution to'", None, gj.number_in_text("Solution to Bank Holiday Jumbo Crossword 168"))
check("an address asking for the solution", 339,
      gj.number_in_text("Send your solution to Jumbo 339, The Times, 1 Pennington Street"))
check("a typo'd citation word", 140, gj.cite_of('"Jumbo Crosswrd 140." Times, 13 Dec. 1997, p. 92.')[0])

# --- the grid: Jumbo-sized lattices only, boxes widened when cut short
calls = []


def fake(box, pad):
    calls.append((box[0], pad))
    if box[0] == 0:
        return ["x" * 15] * 15, None
    return (["x" * 27] * 27, None) if pad > 6 else (None, "a 27x27 lattice at 70px a cell is larger than the frame")


check("the Jumbo-sized box after a bigger 15x15", ((100, 0, 1100, 1000), 27),
      (lambda r: (r[0], len(r[1])))(gj.pick_grid([(0, 0, 1000, 1000), (100, 0, 1100, 1000)], fake)))
check("the narrow pad tried, then the wide", [(0, 6), (100, 6), (100, 80)], calls)
check("only a 15x15 is no Jumbo", (None, None, "the grid on the page is 15x15, not a Jumbo's"),
      gj.pick_grid([(0, 0, 1000, 1000)], fake))
check("a refusal is the first why", "x", gj.pick_grid([(100, 0, 1100, 1000)], lambda b, p: (None, "x"))[2])
check("the title fallback follows the real titles", [(1, 2, 3, 4), (0, 0, 500, 0)],
      gj.with_fallback_title(lambda w: [(1, 2, 3, 4)], 500)([]))
check("VERSION bumped", True, gj.VERSION >= 3)


# --- the clue cut: the widest box over every title, the module's titles put back
class FakeListener:
    times_titles = staticmethod(lambda words: [(5, 5, 9, 9), (0, 0, 500, 0)])


def fake_cuts(words):
    t = FakeListener.times_titles(words)[0]
    return [((0, 0, 10, 10), [])] if t[0] == 5 else [((0, 0, 100, 200), [])]


original = FakeListener.times_titles
check("the title-less cut's wider box wins", [((0, 0, 100, 200), [])], gj.widest_cuts(fake_cuts, FakeListener)([]))
check("the titles are put back", original, FakeListener.times_titles)
check("no cut under any title is none", [], gj.widest_cuts(lambda w: [], FakeListener)([]))
check("a box's area", 200, gj.area((0, 0, 10, 20)))
check("an inverted box has no area", 0, gj.area((5, 5, 1, 1)))

# --- the queue's lists hold the new reason
import edition_queue as eq
check("ranked", True, fa.JUMBO_SOLUTION in fa.RANKS)
check("in UNFILED_FIRST", True, fa.JUMBO_SOLUTION in eq.UNFILED_FIRST)
check("answers-only (CPU_ONLY)", True, fa.JUMBO_SOLUTION in eq.CPU_ONLY)
check("evidence", True, eq.evidence_reason(fa.JUMBO_SOLUTION))

# --- the solution plan
check("nothing filed: no solution unit", [], gj.plan_solutions(store, sols, docs))
gj.append_row({"file": "E.pdf", "number": 477, "date": "1998-03-07", "whole": True, "wrote": True, "version": gj.VERSION}, store)
gj.append_row({"file": "F.pdf", "number": 478, "date": "1998-03-14", "whole": False, "version": gj.VERSION}, store)
units = gj.plan_solutions(store, sols, docs)
check("a filed puzzle with its page on disk is a unit, an unfiled one is not", ["jumbo:solution:477"], [u["rel"] for u in units])
check("the unit's reason", fa.JUMBO_SOLUTION, units[0]["reason"])
check("plan() joins the pages' and the solutions'", {"jumbo:B.pdf", "jumbo:D.pdf", "jumbo:solution:477"},
      {u["rel"] for u in gj.plan(saved, store, sols, docs)})
gj.append_solved({"number": 477, "version": gj.SOLVED_VERSION, "tried": ["GALE_BMYQQQ097178141.pdf"]}, store)
check("tried: not planned again", [], gj.plan_solutions(store, sols, docs))
(sols / "GALE_NEW000000001.pdf").write_bytes(b"x")
docs.write_text(json.dumps({
    "TTDA/jumbo-solution/1998-03-21": {"doc": "NEW000000001", "title": "Solution to Jumbo 477"},
    "TTDA/jumbo-solution/1998-03-14": {"doc": "BMYQQQ097178141", "title": "Solution to Jumbo 477"}}))
check("a new page for it makes it due again", ["jumbo:solution:477"], [u["rel"] for u in gj.plan_solutions(store, sols, docs)])

# --- a puzzle filed by hand (wrote None, whole) counts once its file exists
import fetch_puzzle
gj.append_row({"file": "H.pdf", "number": 479, "date": "1998-03-14", "whole": True, "wrote": None, "version": gj.VERSION}, store)
_pp = fetch_puzzle.puzzle_path
fetch_puzzle.puzzle_path = lambda series, n: Path(store) / f"nofile-{n}.json"
check("by hand, no puzzle file: not filed", [477], sorted(r["number"] for r in gj.filed_rows(store)))
(Path(store) / "nofile-479.json").write_text("{}")
check("by hand, file exists: filed", [477, 479], sorted(r["number"] for r in gj.filed_rows(store)))
fetch_puzzle.puzzle_path = _pp

# --- reading a solution into a puzzle
def puzzle(**over):
    e = lambda d, sol=None: {"number": 1, "direction": d, "length": 3, "position": {"x": 0, "y": 0},
                             "clue": {"text": "c"}, "solution": sol}
    p = {"id": "timesjumbo-477", "dimensions": {"cols": 3, "rows": 3}, "entries": [e("across"), e("down")],
         "source": {"acquiredBy": gj.TOOL}, "solutions": {}}
    p.update(over)
    return p


def reader(answers):
    return lambda path, index, box, crop, grid: dict(answers)


found = lambda fit: (lambda path, grid, store: (fit, 0, (0, 0, 9, 9)))
v, new = gj.solve_puzzle(puzzle(), ["a.pdf"], sols, store, found(0.99), reader({"1-across": "CAT", "1-down": "COT"}))
check("fitting answers fill the blank lights", {"1-across": "CAT", "1-down": "COT"}, v.get("filled") and
      {fa.entry_id(e): e["solution"] for e in new["entries"]})
v, new = gj.solve_puzzle(puzzle(), ["a.pdf"], sols, store, found(0.99), reader({"1-across": "CAT", "1-down": "DOG"}))
check("answers crossing on another letter are refused", (None, True), (new, "fit" in v["refused"]))
v, new = gj.solve_puzzle(puzzle(), ["a.pdf"], sols, store, found(0.99), reader({"1-across": "CATS"}))
check("an answer of the wrong length is refused", None, new)
v, new = gj.solve_puzzle(puzzle(), ["a.pdf"], sols, store, found(0.80), reader({"1-across": "CAT"}))
check("a page whose blocks are not the puzzle's is refused", (None, True), (new, "blocks" in v["refused"]))
v, new = gj.solve_puzzle(puzzle(), ["a.pdf"], sols, store, lambda *a: None, reader({"1-across": "CAT"}))
check("no grid on any page is refused", None, new)
check("the solved version moved for the square-patch grid search", True, gj.SOLVED_VERSION >= 3)
no_blocks = {"version": gj.SOLVED_VERSION, "refused": gj.NO_BLOCKS + " (best 0.91)"}
check("a no-blocks refusal judged before FIT_FIX is judged again", True, gj.stale_reading(no_blocks))
check("a no-blocks refusal at this FIT_FIX stands at this version", False, gj.stale_reading(dict(no_blocks, fitFix=gj.FIT_FIX)))
check("any other refusal at this version stands", False, gj.stale_reading({"version": gj.SOLVED_VERSION, "refused": "no answer read"}))
check("a row of an older version is stale", True, gj.stale_reading({"version": gj.SOLVED_VERSION - 1, "refused": "no answer read"}))
check("a Times2 heading read with a ? for the 2 is a Times2's", (True, False),
      (bool(gj.CONCISE_HEAD.search("Solution to Times? Jumbo 951")), bool(gj.CONCISE_HEAD.search("Solution to Cryptic Jumbo 951"))))
# A Times page's grid is ~38% of its width: page_grids may offer only a photo or text block (both
# "lattices"); the square patches of ink are offered too, and the block fit judges them.
_pg, _gs = gj.gi.page_grids, gj.fa.grids_on
gj.gi.page_grids = lambda img: [[10, 10, 1210, 1210]]
gj.fa.grids_on = lambda img, shaped=None: [(12, 12, 1208, 1208), (2000, 3000, 3800, 4800), (0, 0, 100, 100)]
check("square patches join page_grids' boxes, near duplicates and tiny ones dropped",
      [[10, 10, 1210, 1210], [2000, 3000, 3800, 4800]], gj.grid_candidates(type('Leaf', (), {'width': 4775})()))
gj.gi.page_grids, gj.fa.grids_on = _pg, _gs
held = puzzle()
held["entries"][0]["solution"] = "COT"
v, new = gj.solve_puzzle(held, ["a.pdf"], sols, store, found(0.99), reader({"1-across": "CAT", "1-down": "TOT"}))
check("a held answer is not overwritten", "COT", (new or held)["entries"][0]["solution"])
blog = puzzle(solutions={"blog": {"url": "x"}})
blog["entries"][0]["solution"] = "COT"
before = copy.deepcopy(blog)
v, new = gj.solve_puzzle(blog, ["a.pdf"], sols, store, found(0.99), reader({"1-across": "CAT", "1-down": "COT"}))
check("a blog's answers stand: nothing but a blank light is taken", ("COT", "COT"),
      tuple((new or blog)["entries"][i]["solution"] for i in (0, 1)))
check("the held puzzle itself is untouched", before, blog)
other = puzzle(source={"acquiredBy": "tools/archive_org_jumbo.py"})
v, new = gj.solve_puzzle(other, ["a.pdf"], sols, store, found(0.99), reader({"1-across": "CAT", "1-down": "COT"}))
check("another tool's file is never filled", None, new)

# --- a crashed page read comes back as due, and writes nothing
def boom(path, store):
    raise RuntimeError("injected crash")


gj.read_page, real = boom, gj.read_page
import contextlib, io as _io
_quiet = contextlib.redirect_stderr(_io.StringIO())  # the injected crash is reported on stderr by design
_quiet.__enter__()
check("a crash is a failed unit", "failed", gj.read_unit("jumbo:D.pdf", saved, store))
check("the page is still due", True, "jumbo:D.pdf" in [u["rel"] for u in gj.plan_pages(saved, store)])
check("no puzzle file written", [], sorted(p.name for p in (root / "puzzles").rglob("*.json")) if (root / "puzzles").exists() else [])
gj.read_unit("jumbo:D.pdf", saved, store)
gj.read_unit("jumbo:D.pdf", saved, store)
check("settled as refused after CRASH_LIMIT crashes", False, "jumbo:D.pdf" in [u["rel"] for u in gj.plan_pages(saved, store)])
_quiet.__exit__(None, None, None)
gj.read_page = real

# --- PRINTED_FIX: a rare word the page and the VLM spell alike is the print's
pl = {"48-across": 10, "48-down": 3}
lid_text = "What uprose with Lias rocks, perhaps?"
got = gj.vlm_printed({"vlm": "48 What uprose with Lias rocks, perhaps? (10)"},
                     {"48-across": (lid_text + " (10)", "10", None)}, pl)
check("a word both readings spell is kept as printed", {"48-across": ["Lias"]}, got)
got = gj.vlm_printed({"vlm": "48 What uprose with Lies rocks, perhaps? (10)"},
                     {"48-across": (lid_text + " (10)", "10", None)}, pl)
check("a word the VLM spells otherwise is not", {}, got)
old = {"file": "x.pdf", "version": gj.VERSION, "vlmColumns": 2, "whole": False}
check("a not-whole row the VLM was asked is due once", False, gj.read_done(old))
check("stamped, it is done", True, gj.read_done({**old, "printedFix": gj.PRINTED_FIX}))
check("a row the VLM never saw is done", True, gj.read_done({**old, "vlmColumns": None}))

# --- OPENS_FIX: a page left blank is read again with the column finder widened to the Jumbo's bare numbers
import gale_listener as _gl
check("the Listener's finder wants a stop after the number", None, _gl.OPENS.match("12 River runs into shelter (5)"))
check("the first widening takes a number then a word", True, bool(gj.OPENS_FORMS[0].match("12 River runs into shelter (5)")))
check("it leaves a number alone in its box", None, gj.OPENS_FORMS[0].match("12"))
check("the second takes it", True, bool(gj.OPENS_FORMS[1].match("12")))
check("neither takes a count's figures", None, gj.OPENS_FORMS[1].match("(12) Tender"))


class _FakeGL:
    OPENS = _gl.OPENS

    def times_read(self, blocks, lengths):
        # reads better only while the finder is the second widening
        return ({"agreed": 9 if self.OPENS is gj.OPENS_FORMS[1] else 2}, {"1-across": ("x", "3", None)})


def _score(read, laid):
    return (10 - read["agreed"], -read["agreed"])


fake = _FakeGL()
was_opens = fake.OPENS
got = gj.opens_retry(fake, {}, [], {"agreed": 2}, {"1-across": ("x", "3", None)}, _score)
check("the better widening is kept", (9, 1), (got[0]["agreed"], got[2]))
check("the finder is put back", True, fake.OPENS is was_opens)
got = gj.opens_retry(fake, {}, [], {"agreed": 10}, {"1-across": ("x", "3", None)}, _score)
check("a page with no blank light is not read again", (10, None), (got[0]["agreed"], got[2]))
# a page no block was cut on is refused, never a crash, and the retries leave it so (Jumbo 981: "list index out of range")
none = ({"refused": gj.NO_LIST_REFUSAL}, None)
check("no block reads as no clue list", none, _gl.times_read([], {}))
check("the widened finder on no block", (*none, None), gj.opens_retry(_gl, {}, [], *none, _score))
check("the resumed lists on no block", (*none, False), gj.resume_retry(_gl, {}, [], *none, _score))
gj._OPENS_FIX_NAMES = frozenset({"x.pdf"})
row = {"file": "x.pdf", "version": gj.VERSION, "whole": False}
check("a listed not-whole row is due once", False, gj.read_done(row))
check("stamped, it is done", True, gj.read_done({**row, "opensFix": gj.OPENS_FIX}))
check("an unlisted row is done", True, gj.read_done({**row, "file": "y.pdf"}))
gj._OPENS_FIX_NAMES = None
# the committed list covers the pages read before OPENS_FIX that were left with 4+ blank lights (r337 census, 36 pages)
check("the committed opens list holds the pre-fix blank pages", True,
      {"GALE_IF0501489171.pdf", "GALE_IF0502271379.pdf", "GALE_IF0501034960.pdf"} <= gj.opens_fix_names())
check("an old row of a listed page is due", False,
      gj.read_done({"file": "GALE_IF0502271379.pdf", "version": gj.VERSION, "whole": False}))

# --- VLM_ALL_FIX: a page whose lists were found has its blank columns asked whatever the count of blank lights
check("lists found: the cap is the lights", 76, gj.vlm_cap(40, 76))
check("lists found at the half: the cap is the lights", 76, gj.vlm_cap(38, 76))
check("lists lost: the cap stays", gj.VLM_BLANKS, gj.vlm_cap(37, 76))
check("no lights: the cap stays", gj.VLM_BLANKS, gj.vlm_cap(0, 0))
gj._VLM_ALL_NAMES = frozenset({"x.pdf"})
row = {"file": "x.pdf", "version": gj.VERSION, "whole": False, "opensFix": gj.OPENS_FIX}
check("a listed not-whole row is due once for the VLM", False, gj.read_done(row))
check("stamped, it is done", True, gj.read_done({**row, "vlmAllFix": gj.VLM_ALL_FIX}))
check("an unlisted row is done", True, gj.read_done({**row, "file": "y.pdf"}))
check("a stamp re-due is planned under the fix reread reason", gj.gale_read.STAMP_REREAD, gj.due_reason(row))
check("a page never read keeps its reason", "never read (Gale fetch)", gj.due_reason(None))
check("the fix reread reason is ranked", True, gj.gale_read.STAMP_REREAD in gj.fa.RANKS)
gj._VLM_ALL_NAMES = None

# --- RESUME_FIX: a page read with fewer clues than lights (clues lost, not misread) is read again once
row = {"file": "x.pdf", "version": gj.VERSION, "blank": ["5-down"], "clues": 70, "lights": 76}
check("blank, clues short of lights: due", False, gj.read_done(row))
check("stamped, it is done", True, gj.read_done({**row, "resumeFix": gj.RESUME_FIX}))
check("clues as many as lights: done", True, gj.read_done({**row, "clues": 76}))
check("a whole page is done", True, gj.read_done({**row, "whole": True}))
check("a refused page is not this stamp's", True, gj.read_done({**row, "refused": "no grid on the page"}))

# --- WINDOW_READ: a page refused "no reading parses" is read again once with the whole-page window
row = {"file": "x.pdf", "version": gj.VERSION, "refused": "no reading parses"}
check("refused no parse: due", False, gj.read_done(row))
check("stamped, it is done", True, gj.read_done({**row, "windowRead": gj.WINDOW_READ}))
check("another refusal is not this stamp's", True, gj.read_done({**row, "refused": "no grid on the page"}))
# r351: the refusal "no clue list on the page" (with or without a "see page" tail) takes the same window
nolist = {"file": "x.pdf", "version": gj.VERSION, "refused": "no clue list on the page"}
check("refused no clue list: due", False, gj.read_done(nolist))
check("refused no clue list, see page tail: due", False, gj.read_done({**nolist, "refused": "no clue list on the page (see page 4)"}))
check("no clue list stamped, it is done", True, gj.read_done({**nolist, "windowRead": gj.WINDOW_READ}))
check("a laid reading is left as it stands", ({"clues": 3}, {"1-across": 1}, None),
      gj.window_retry(None, None, None, (0, 0, 1, 1), {}, {"clues": 3}, {"1-across": 1}))
check("whole-page cut masks the grid", ((0, 0, 100, 200), [(8, 18, 32, 42)]),
      gj.whole_page_cut(type("I", (), {"width": 100, "height": 200})(), (10, 20, 30, 40)))
import gale_listener as _gl
_rows = [(0, 20, 0, 90, "1 Opens the list (5)"), (30, 50, 0, 90, "2 Next clue (4)"),
         (400, 420, 0, 90, "Prize of five pounds"), (440, 460, 0, 90, "9 After the box (6)"),
         (470, 490, 0, 90, "10 And on (3)"), (500, 520, 0, 90, "11 And more (7)")]
check("the numbers climbing under the text resume the column", 3, _gl.resumed(_rows, 2, _rows[:2]))
check("a heading before them ends it", 0, _gl.resumed(_rows[:2] + [(400, 420, 0, 90, "DOWN")] + _rows[3:], 2, _rows[:2]))
check("fewer than three numbers under it end it", 0, _gl.resumed(_rows[:5], 2, _rows[:2]))
check("resuming is off by default", False, _gl.RESUME_LISTS)
check("the retry keeps a reading with fewer blank lights", True,
      gj.resume_retry(_gl, {}, [], {}, {"a": 1}, lambda r, lid: (1,) if lid == {"a": 1} else (0,),
                      lambda b, ln: ({}, {"b": 2}))[2])
check("the retry is off again after", False, _gl.RESUME_LISTS)

# ANSWER_FIX: a blog list lacking lights of the grid still lays clues by the lights it has; another puzzle's list never does
_ls = {"1-across": 3, "1-down": 4, "2-down": 5}
gj._BLOG_ANSWERS["all"] = {"timesjumbo-7": {(1, "across"): "cat", (1, "down"): "toes"},
                           "timesjumbo-8": {(1, "across"): "cat", (1, "down"): "toes", (2, "down"): "abc"},
                           "timesjumbo-9": {(1, "across"): "cat", (7, "down"): "toes"},
                           "timesjumbo-10": {(1, "across"): "cat", (1, "down"): "toes", (2, "down"): "tulip"}}
check("a list lacking a light gives the lights it has", {"1-across": "CAT", "1-down": "TOES"}, gj.known_answers(7, _ls))
check("a wrong length on a listed light is another puzzle's", {}, gj.known_answers(8, _ls))
check("a listed light the grid lacks is another puzzle's", {}, gj.known_answers(9, _ls))
check("a whole list is used", 3, len(gj.known_answers(10, _ls)))
check("an unlisted number gives none", {}, gj.known_answers(11, _ls))
_row = {"number": 7, "version": 1, "lights": 3, "whole": False}
check("a row with a list lacking a light is due", True, gj.answer_due(_row))
check("a row with fewer lights than the list is not", False, gj.answer_due({**_row, "lights": 1}))
check("a stamped row is not due", False, gj.answer_due({**_row, "answerFix": gj.ANSWER_FIX}))
_laid, _blank, _got = gj.answer_laid({}, [{"laid": {"1-down": ("Warm feet cover (4)", None, None), "2-down": ("Fruit (5)", None, None)}}],
                                     {}, {"1-down": "x", "2-down": "x"}, _ls, {"1-down": "TOES"})
check("only a light with an answer is laid by it", {"1-down"}, _got)
check("the light with no answer stays blank", ["2-down"], sorted(_blank))
gj._BLOG_ANSWERS.pop("all")

# TITLE_FIX: a title the OCR garbled ("oryptio clues", "times clues") is told by its size and its spelling's nearest name
def _w(x, y, text, h=40):
    return (x, y, x + 20 * len(text), y + h, text)


_body = [_w(100, 2000 + 60 * i, "clue", 40) for i in range(12)]
_page = _body + [_w(100, 1000, "oryptio", 70), _w(360, 1000, "clues", 70), _w(100, 4000, "times", 70), _w(330, 4000, "clues", 70)]
check("a garbled cryptic title is found by its size and spelling", [(100, 1000, 460, 1070)], gj.cryptic_titles(_page))
check("a garbled concise title is found too", [(100, 4000, 430, 4070)], gj.concise_titles(_page))
_prose = _body + [_w(100, 1000, "four", 40), _w(200, 1000, "clues", 40), _w(100, 4000, "times", 40), _w(300, 4000, "clues", 40)]
check("clues in prose set at the lines' size is no title", [], gj.cryptic_titles(_prose) + gj.concise_titles(_prose))
check("the exact title still reads", 1, len(gj.cryptic_titles(_body + [_w(100, 1000, "Cryptic", 70), _w(330, 1000, "clues", 70)])))
check("a digit word is the Concise's", True, gj.concise_alike("12"))
check("a word near cryptic is not the Concise's", False, gj.concise_alike("oryptio"))
check("Jumbo is no cryptic title", False, gj.cryptic_alike("Jumbo"))
_t = {"file": "x", "version": gj.VERSION, "refused": gj.CONCISE_REFUSAL}
check("concise-refused, unstamped: due", False, gj.read_done(_t))
check("concise-refused, stamped: done", True, gj.read_done({**_t, "titleFix": gj.TITLE_FIX, "columnFix": gj.COLUMN_FIX}))
check("no-lists refusal, unstamped: due", False, gj.read_done({**_t, "refused": gj.NO_LISTS}))
check("another refusal is no title row", False, gj.title_due({**_t, "refused": gj.NO_NUMBER}))

# DISPUTE_FIX: a disputed word's blank light, or a lists-found page with no blank light, is read again once
_d = {"file": "x", "version": 1, "agreed": 29, "lights": 30, "whole": False, "blank": ["5-down"],
      "why": {"5-down": "both read 'bk', not a word"}}
check("disputed word due", True, gj.dispute_due(_d))
check("stamped page not due", False, gj.dispute_due({**_d, "disputeFix": gj.DISPUTE_FIX}))
check("whole page not due", False, gj.dispute_due({**_d, "whole": True}))
check("count-short light is no dispute", False, gj.dispute_due({**_d, "why": {"5-down": "no count read"}}))
check("lists-found page with no blank light due", True, gj.dispute_due({**_d, "blank": [], "why": {}}))
check("lists-not-found page with no blank light not due", False, gj.dispute_due({**_d, "blank": [], "why": {}, "agreed": 3}))


# --- CRYPTIC_HEADS_FIX: a page refused as the Concise's is read again once, if its file is on the committed list
gj._CRYPTIC_HEADS_NAMES = frozenset({"x.pdf"})
row = {"file": "x.pdf", "version": gj.VERSION, "refused": gj.CONCISE_REFUSAL, "titleFix": gj.TITLE_FIX,
       "columnFix": gj.COLUMN_FIX}
check("concise-refused, listed, unstamped: due", False, gj.read_done(row))
check("stamped, it is done", True, gj.read_done({**row, "headsFix": gj.CRYPTIC_HEADS_FIX}))
check("unlisted, it is done", True, gj.read_done({**row, "file": "y.pdf"}))
gj._CRYPTIC_HEADS_NAMES = None
check("committed list holds the 2004 pages", True, "GALE_IF0502876881.pdf" in gj.cryptic_heads_names())


# LOST_SHORT: a line opening on a count's tail continues the clue above; a count-short light is read again from its band.
_cols = {"times": [[(0, 20, 10, 400, "ACROSS"), (30, 50, 10, 400, "12 Slow to start the crossword (5,"),
                    (55, 75, 10, 400, "8)"), (80, 100, 10, 400, "13 Another clue (4)")]]}
check("band takes the count's wrapped tail", (30, 75, 10, 400), gj.short_band(_cols, "12-across", {"12-across": 13}))
check("a clue with no wrapped tail has no band", None, gj.short_band(_cols, "13-across", {"13-across": 4}))
check("short-count reason", True, bool(gj.SHORT_RE.match("its count (5) is short of the light's 13")))
check("lost reason is no short count", False, bool(gj.SHORT_RE.match("no clue read for it")))
check("unlisted page not due", False, gj.lost_short_due({"file": "x", "lostShort": 0}))
_f = next(iter(gj.lost_short_names()))
check("listed page due", True, gj.lost_short_due({"file": _f, "lostShort": 0}))
check("stamped page not due", False, gj.lost_short_due({"file": _f, "lostShort": gj.LOST_SHORT}))
_short = {"file": "x", "version": 1, "blank": ["5-down"], "why": {"5-down": "its count (4) is short of the light's 10"}, "agreed": 30, "lights": 30}
check("measured count-short blank due", True, gj.lost_short_due(dict(_short)))
check("measured count-short stamped not due", False, gj.lost_short_due({**_short, "lostShort": gj.LOST_SHORT}))
check("measured count-short whole not due", False, gj.lost_short_due({**_short, "whole": True}))
check("other blank not count-short", False, gj.lost_short_due({**_short, "why": {"5-down": "no clue read for it"}}))

# RUNS_CUT: a clue run on into another light's (number and count lost) is cut where the write gate refuses it (timesjumbo-321)
_runs = {"34-across": ("Lunar being is absurd phenomenon to interest astronomers, Not following the pop charts?", "9", None),
         "37-across": ("Not following the pop charts?", "7", None),
         "1-across": ("St. George's Day, 1564.", "4", None), "5-down": ("St. George's Day, 1918.", "4", None)}
_cut = gj.runs_cut(_runs)
check("the run-on clue ends before the next one", "Lunar being is absurd phenomenon to interest astronomers", _cut["34-across"][0])
check("the clues the gate passes are left", True, all(_cut[k] == _runs[k] for k in ("37-across", "1-across", "5-down")))
_figs = {"59-across": ("Woman, deceptively fleeced 67, 2, Note central to Purcell", "7", None), "60-across": ("Note central to Purcell", "1", None)}
check("a cut ending on figures (a garbled count) is not made", _figs, gj.runs_cut(_figs))
check("a listed page read before PROVED_FIX is due", True, gj.proved_due({"file": "GALE_EX1200441208.pdf", "whole": True, "refusedWrite": "x"}))
check("a stamped page is not", False, gj.proved_due({"file": "GALE_EX1200441208.pdf", "provedFix": gj.PROVED_FIX}))
check("an unlisted page is not", False, gj.proved_due({"file": "x"}))

# a number neither the citation nor the OCR gives is its row's (timesjumbo-617)
check("a number the OCR misses", (617, "looked"), gj.number_of(None, None, None, [], name="GALE_IF0502957369.pdf"))

# a puzzle filed off a newspaper edition's page (file_typed_pages) has no saved page to ask to be read again
gj.append_row({"file": "NewsUK1998UKEnglish/1998-12-28_66395", "number": 9202, "date": "1998-12-28", "whole": True,
               "wrote": True, "version": gj.VERSION}, store)
check("no read asked of an edition's page", None, gj.request_page(9202, ["blog"], store))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
