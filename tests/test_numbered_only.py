#!/usr/bin/env python3
"""A "? N" line, a clue the page heads with a number alone, is laid on N's one clueless light where every reader types it and
the count fits (typed_forms.numbered_only); else it stands and holds the page."""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import file_held_copies as held
import typed_forms
from _check import quiet_args, fails


def check(ok, said):
    quiet_args(said, ok)


LENGTHS = {"1-down": 7, "4-across": 8, "6-down": 8, "9-across": 5, "9-down": 5}
BOTH = "D 1 Latest showers (7)\n? 4 Notes hacking (8)\n? 6 A splendid play (8)\n"


def laid(first, second, lengths=LENGTHS):
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for name, text in (("a", first), ("b", second)):
            folders[name] = pathlib.Path(tmp) / name
            folders[name].mkdir()
            (folders[name] / "p.txt").write_text(text)
        out = typed_forms.numbered_only(folders, "p", pathlib.Path(tmp) / "into", lengths)
        return [(d / "p.txt").read_text() for d in out.values()], held.vanishing(out["a"] / "p.txt")


texts, lost = laid(BOTH, BOTH)
check(texts == [BOTH.replace("? 4", "A 4").replace("? 6", "D 6")] * 2 and lost is None, f"laid as {texts!r}, {lost}")
for said, first, second, lengths in (
        ("one reader's alone", BOTH, BOTH.replace("? 4", "A 4"), LENGTHS),
        ("counts that differ", BOTH, BOTH.replace("hacking (8)", "hacking (7)"), LENGTHS),
        ("a count the light has not", *[BOTH.replace("(8)", "(9)")] * 2, LENGTHS),
        ("two clueless lights at a number", *["? 9 Words (5)\n"] * 2, LENGTHS),
        ("no clueless light at a number", *["D 6 Other (8)\n? 6 Words (8)\n"] * 2, LENGTHS),
        ("no light at a number", *["? 5 Words (5)\n"] * 2, LENGTHS),
        ("no agreed grid", BOTH, BOTH, None)):
    texts, lost = laid(first, second, lengths)
    check(texts == [first, second], f"{said}: laid as {texts!r}")
    check("?" not in first or "lands on no light" in (lost or ""), f"{said}: not held, {lost}")

for said, plain, italics in (
        ("*See preamble* (4)", "See preamble (4)", 1),
        ("About 24 hours (8, *two words*)", "About 24 hours (8, two words)", 0),
        ("A starred clue* (5)", "A starred clue* (5)", 0),
        ("*Starred (5) and *other (3)", "*Starred (5) and *other (3)", 0)):
    got = typed_forms.notation(said, False)
    check(got[0] == plain and len(got[2]) == italics, f"{said!r} is read as {got!r}")
lines = typed_forms.read_clues("A 37 About 24 hours (8, *two words*)")[0]
check(lines == ["A 37 About 24 hours (8, two words)"], f"the count is filed as {lines!r}")

sys.exit(1 if fails else 0)
