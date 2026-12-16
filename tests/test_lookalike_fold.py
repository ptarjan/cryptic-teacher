"""LOOKALIKE_FOLD: a close-up reply equals an OCR reader that differs only in the multiplication sign/x, 1/I/l, 0/O (words_alike, reader_equals,
context_alike); a reply's own 1 or 0 in a token with letters stays exact; a reader's line-break hyphen is tried joined (garbled_ends_alike).
Pure, on typed readings (plain script)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
here = os.path.dirname(os.path.abspath(__file__))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


same("x and the multiplication sign", True, fa.reader_equals("Wordsworth made it 3ft × 2ft this way", ["Wordsworth made it 3ft x 2ft this way"]))
same("a reader's lookalike letter", True, fa.reader_equals("Lay down the law in an edict", ["Iay down the law in an edict"]))
same("a reader's l for a figure", True, fa.reader_equals("Mag replaces Eth in 21 across", ["Mag replaces Eth in 2l across"]))
same("a reader's 0 for a letter", True, fa.reader_equals("Old coins like o and o", ["0ld coins like o and o"]))
same("a digit that truly differs", False, fa.reader_equals("Mag replaces Eth in 21 across", ["Mag replaces Eth in 22 across"]))
same("a reply's digit in a word with letters is not a reader's letter", False, fa.reader_equals("Sustained by love in E11", ["Sustained by love in Ell"]))
same("an exact word still equal", True, fa.reader_equals("Under 1S team", ["Under 1S team"]))
same("another word is no lookalike", False, fa.reader_equals("Lay down the law", ["Say down the law"]))
same("the folded form is not the text kept", "Lay down the law in an edict",
     fa.garbled_accept("4 Lay down the law in an edict (4,3)", "4-down", 7, [], "4 Iay down the law in an edict (4,3)", ["4 Iay down the law in an edict (4,3)"], [], True)[0])
same("context: the sign against x between the same words", True, fa.context_alike(["it", "3ft×2ft", "way"], "3ft×2ft", ["it", "3ftx2ft", "way"]))
same("context: a digit word with letters stays exact", False, fa.context_alike(["in", "e11"], "e11", ["in", "ell"]))
# a reader's line-break hyphen joined, two readers lacking the count
rd = ["6 As a goal it gives the Con- fucianist moderate satisfaction"] * 2
same("ends alike: a word broken at a line's end", True, fa.garbled_ends_alike("As a goal it gives the Confucianist moderate satisfaction", rd, 8))
same("ends alike: another ending refused", False, fa.garbled_ends_alike("As a goal it gives the Confucianist moderate pleasure", rd, 8))

spec = importlib.util.spec_from_file_location("lookalike_fold", os.path.join(here, "..", "tools", "reasons", "20261231_2359_lookalike_fold.py"))
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)
same("reason: no row, not due", False, reason.due({}))
print("ok" if not fails else f"{fails} failed")
assert not fails
