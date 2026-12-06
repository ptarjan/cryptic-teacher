#!/usr/bin/env python3
# A mark the OCR set between a clue's number and its words is not a word.
#
#     python3 tests/test_book_stray_marks.py
import _path  # puts tools/ on sys.path
import parse_penguin_book as ppb

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


for line, want in [("26 = Sailor boy in his hammock awaiting Santa? (4)", "26 Sailor boy in his hammock awaiting Santa? (4)"),
                   ("27 __Boisterous party in afternoon (4)", "27 Boisterous party in afternoon (4)"),
                   ("24 «Freely available, new books (2,3)", "24 Freely available, new books (2,3)"),
                   ("27 | use 19 across (7)", "27 I use 19 across (7)"),
                   ("20, 21 = Yield before attack (4,2,6)", "20, 21 Yield before attack (4,2,6)"),
                   ("25 “Missile man (3)", "25 “Missile man (3)"),
                   ("4 |(6)", "4 |(6)"),
                   ("5 Acid test (4)", "5 Acid test (4)")]:
    check(line, ppb.restore_edges(line), want)
check("quote opens a clue", bool(ppb.LEADING_NUMBER_RE.match("25 “Missile man (3)")), True)
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
