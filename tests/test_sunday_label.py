"""SUNDAY_LABEL_NEXT and SOLUTION_NOTE as pure functions of cached words and clue texts: no reader, no filer."""
import sys

import _path  # puts tools/ on sys.path

import fa_titles
import scan_queue
from _check import plain as check, fails


def line(y, *words, x=3000):
    """One printed line as a reader caches it: (x0, y0, x1, y1, text) words side by side."""
    out = []
    for text in words:
        out.append((x, y, x + 20 * len(text), y + 30, text))
        x += 20 * len(text) + 15
    return out


def reads(ch, en5):
    return {"ch": line(4000, *ch), "en5": line(4000, *en5)}


def got(r, title, run=None):
    found = fa_titles.sunday_label_next(r, title, run)
    return found and found[0]


both = reads(("ACROSS", "No.2757"), ("ACROSS", "No.", "2757"))
check("1978-01-15: titled 2756 over ACROSS No. 2757 takes 2757", got(both, 2756) == 2757)
check("the box is the label's", fa_titles.sunday_label_next(both, 2756, None)[1][:2] == (3000, 4000))
glued = reads(("ACROSS", "No.27569", "Houses"), ("ACROSS", "No.", "2756", "9"))
check("1978-01-08: the first clue's number run on after the label", got(glued, 2755) == 2756)
check("1978-11-19: a comma after No", got(reads(("ACROSS", "No.27992"), ("ACROSS", "No,", "2799")), 2798) == 2799)
check("a label that agrees with the title changes nothing", got(both, 2757) is None)
both_columns = {name: line(4000, "ACROSS", "No.2799", x=3000) + line(4000, "ACROSS", "No.1012", x=300) for name in ("ch", "en5")}
check("1978-11-19: the Mephisto's own label beside it is another crossword's", got(both_columns, 2798) == 2799)
check("a second crossword's label is not taken (1984-04-22: 1237 beside 3024)",
      got(reads(("ACROSS", "No.1237"), ("ACROSS", "No.1237")), 3024) is None)
check("1984-05-20: not against the run that proves the title",
      got(reads(("ACROSS", "No.3029"), ("ACROSS", "No.3029")), 3028, run=3028) is None)
check("not where the title is filed for the page's day", fa_titles.sunday_label_next(both, 2756, None, filed=True) is None)
check("a run that proves the label takes it", got(both, 2756, run=2757) == 2757)
check("one reader alone is not enough", got({"ch": line(4000, "ACROSS", "No.2757"), "ch.gf": line(4000, "ACROSS", "No.2757")}, 2756) is None)
check("two numbers read is none", got(reads(("ACROSS", "No.2753"), ("ACROSS", "No.2755")), 2752) is None)
check("a number on another line is not the label's",
      got({"ch": line(4000, "ACROSS") + line(4200, "No.2757"), "en5": line(4000, "ACROSS") + line(4200, "No.2757")}, 2756) is None)


def puzzle(*texts):
    return {"entries": [{"clue": {"text": t}} for t in texts]}


copy_0813 = puzzle("SE-A-A-P-E;", "two men:", "E- AVES-DROP-PER & Lit;", "A-MEN-T-I-A:", "TELL-EP. rev.: 5: anag:", "A-P-GO rev.-EAN:",
                   "DIET-T:", "IT in anag.")
copy_1119 = puzzle("", "BAS-O-CH:", "A-RUM:", "C-A-VIL", "Collectorate, source of uproar in discussion", "anag:", "", "F-ED-OR-A:")
check("the 08-13 side copy's solution notes are caught", scan_queue.solution_notes(copy_0813))
check("the 11-19 side copy's too", scan_queue.solution_notes(copy_1119))
check("clues are not", not scan_queue.solution_notes(puzzle(
    "Tune worth endless trouble for inexperienced teacher.", "Rev. of 33", "Rev. of 28", "Rev. of 32", "Rev. of 5",
    "A T-shirt for the X-ray department.", "Agreed with a point conveyed to the editor.")))
check("a clue's own leading or pointed \"rev.\" is no note", not scan_queue.solution_notes(puzzle(
    "See 19 rev.", "*** rev. Spotted.", "rev. Characteristic of an emperor's ablutions.", "rev. A charade.",
    "* rev. ‘Where breathes the wind’.", "See 9 down rev.")))
check("a column's \"rev.\" after its letters, or before them, still is", scan_queue.solution_notes(puzzle(
    "TELL-EP. rev.: 5:", "A-P-GO rev.-EAN:", "rev. EAN:", "SEA rev.", "rev. of TAR in", "DIET-T:")))
verdict = {}
import local_mirror
local_mirror.check = lambda: None
scan_queue.vlm_guard = lambda unit: None


def written(*args):
    raise AssertionError("written")


check("file_puzzle refuses such a copy before any write", not scan_queue.file_puzzle(
    written, "test", None, {"id": "sundaytimes-2784", **copy_0813}, verdict) and "solution column" in verdict.get("refusedWrite", ""))

HEADINGS = {"ch": [(2142, 5308, 2427, 5362, "CROSSWORD No.2755"), (2459, 5311, 2825, 5365, "Crossword No. 2754:A.E."),
                   (2842, 5320, 3012, 5362, "DOWN"),
                   (2114, 5359, 2224, 5398, "Across:")]}
got = fa_titles.sunday_heading_box(HEADINGS, 2755, (2142, 5308, 3012, 5365))
check(f"a heading box run on into the next column is cut to its own words: {got}", got == (2142, 5308, 2427, 5362))
got = fa_titles.sunday_heading_box(HEADINGS, 2755, (2142, 5308, 2427, 5362))
check(f"a tight heading box stands: {got}", got == (2142, 5308, 2427, 5362))
got = fa_titles.sunday_heading_box(HEADINGS, 2790, (2142, 5308, 3012, 5365))
check(f"a box whose number no read holds stands: {got}", got == (2142, 5308, 3012, 5365))
got = fa_titles.sunday_heading_box(HEADINGS, 2755, (2142, 5200, 3012, 5365))
check(f"a title of two lines stands: {got}", got == (2142, 5200, 3012, 5365))

if fails:
    print("test_sunday_label: failed")
    sys.exit(1)
print("test_sunday_label: all passed")
