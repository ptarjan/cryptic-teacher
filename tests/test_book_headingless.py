#!/usr/bin/env python3
# A clue page with no ACROSS or DOWN heading is a puzzle of its own when its numbers
# open at 1, rise and fall back to a Down opening; one that carries on a Down list is not.
#
#     python3 tests/test_book_headingless.py
import _path  # puts tools/ on sys.path
import parse_penguin_book as ppb

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


across = [f"{n} Clue words number {n} (5)" for n in (1, 5, 9, 10, 11, 12, 14, 16, 19, 21, 24, 25, 27)]
down = [f"{n} Down clue words {n} (6)" for n in (2, 3, 4, 6, 7, 8, 13, 15, 17, 18, 20, 22)]
whole = "\n".join(["40", ""] + across + [""] + down)
check("restart", ppb.numbering_restarts(whole.split("\n")), 2)
check("new puzzle", ppb.is_continuation_leaf(whole), False)
rest = "\n".join(["41", ""] + [f"{n} Down clue words {n} (6)" for n in (12, 13, 15, 17, 18, 20, 22, 23, 24)])
check("continuation", ppb.is_continuation_leaf(rest), True)
check("no restart", ppb.numbering_restarts(rest.split("\n")), None)
lines = ppb.tidy_leaf(whole).split("\n")
start, mode = ppb.find_content_start(lines)
check("mode", mode, "headingless")
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
