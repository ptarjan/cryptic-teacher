"""GARBLED_VOUCH: fa.garbled_accept takes a reread whose flagged word an OCR reader spells just so (the reread and the reader are two
readers), cuts a reread to the clue's own lines, and still refuses every other flaw; the reason's due. Pure, on typed readings (plain
script, no pytest)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


THEIRS = "1 It requires a Murat tocausesuch a wound (6)."
OCR = ["1 It requires a Murat tocausesuch a wound (6)."]
reply = "1 It requires a Murat to cause such a wound (6)."

taken = []
same("a name an OCR reader prints too stands, kept as printed", ("It requires a Murat to cause such a wound", "6"),
     fa.garbled_accept(reply, "1-down", 6, [], THEIRS, OCR, taken))
same("the word taken is the clue's asPrinted", ["Murat"], taken)
same("no reader prints it: refused as before", None, fa.garbled_accept(reply, "1-down", 6, [], THEIRS, ["1 It requires a Mural tocausesuch a wound (6)."], []))
same("no readers given: refused as before", None, fa.garbled_accept(reply, "1-down", 6, [], THEIRS))

# a repeated word the setter prints stands only when the reader repeats it as often
rep = "29 Conducted back by a Greek letter to a Greek show place (6)"
same("repeated word both print twice", True, bool(fa.garbled_accept(rep, "29-across", 6, [], rep, [rep], [])))
same("repeated word the reader prints once: refused", None, fa.garbled_accept(rep, "29-across", 6, [], rep, ["29 Conducted back by a Greek letter (6)"], []))

# a stray mark or a lone letter is never vouched, though the reader prints it
same("a stray mark is not vouched", None, fa.garbled_accept("5 the*reet, and more words (4)", "5-down", 4, [], "5 the*reet, and more words (4)",
                                                             ["5 the*reet, and more words (4)"], []))
same("a lone letter is not vouched", None, fa.garbled_accept("5 A m p h i b i a n known in law (4)", "5-down", 4, [], "5 A m p h i b i a n known in law (4)",
                                                              ["5 A m p h i b i a n known in law (4)"], []))
same("a count that does not fill the light still refuses", None, fa.garbled_accept(reply, "1-down", 7, [], THEIRS, OCR, []))

# the reread cut to the clue's own lines
band = '(9)\n17 "John -- my jo, John, We\nclamb the hill thegither"\n(Robert Burns). (8)'
same("garbled_own: a neighbour's tail over the clue is cut", '17 "John -- my jo, John, We clamb the hill thegither" (Robert Burns). (8)', fa.garbled_own(band, "17-down", 8))
same("garbled_own: a reply on the number stays", reply, fa.garbled_own(reply, "1-down", 6))
same("garbled_own: no count fills the light, as it was", band, fa.garbled_own(band, "17-down", 5))
same("garbled_own: a next clue's number ends the search", "3 x\n4 y (6)", fa.garbled_own("3 x\n4 y (6)", "9-down", 6))

same("garbled_vouchable: not a word", True, fa.garbled_vouchable("'clamb.': not a word"))
same("garbled_vouchable: both read", True, fa.garbled_vouchable("both read 'Lebensraum', not a word"))
same("garbled_vouchable: a repeated word", True, fa.garbled_vouchable("'Greek': an earlier word repeated inside the clue"))
same("garbled_vouchable: not a stray letter", False, fa.garbled_vouchable("'p': a stray letter"))
same("garbled_vouchable: not a stray mark", False, fa.garbled_vouchable("'to.Henry': a stray mark inside a word"))

spec = importlib.util.spec_from_file_location("garbled_vouch", os.path.join(ROOT, "tools", "reasons", "20261231_2359_garbled_vouch.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def row(why, at="2026-12-01T00:00:00+00:00"):
    return {"edition": "GaleTimes1950UKEnglish/1950-02-04", "inputs": "x", "readAt": at,
            "verdicts": [{"number": 6205, "id": "times-6205", "blank": {"2-down": why}}]}


real_state, real_fix = fa.filed_state, fa.specific_fix_reason
fa.filed_state = lambda series, n: None
fa.specific_fix_reason = lambda r, own=False: None
try:
    same("due: a name flagged", True, bool(mod.due(row("'Murat': a word misread as a name"))))
    same("due: not a stray mark", False, bool(mod.due(row("'a.b': a stray mark inside a word"))))
    same("due: not a lost opening", False, bool(mod.due(row("starts mid-clue"))))
    same("due: read after the cutoff", False, bool(mod.due(row("'Murat': a word misread as a name", at="2999-01-01T00:00:00+00:00"))))
    fa.filed_state = lambda series, n: (False, True)
    same("due: not a filed puzzle", False, bool(mod.due(row("'Murat': a word misread as a name"))))
    fa.filed_state = lambda series, n: None
    fa.specific_fix_reason = lambda r, own=False: "older"
    same("due: defers to an older reason", False, bool(mod.due(row("'Murat': a word misread as a name"))))
finally:
    fa.filed_state, fa.specific_fix_reason = real_state, real_fix

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
