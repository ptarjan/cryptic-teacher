#!/usr/bin/env python3
# A first or last pick's block note says how many letters it keeps, read off
# what it gives and the words it picks from: TH from "this" is the first 2
# letters, never "first letters" (which reads as one from each word).
#
#     python3 tests/test_select_note_count.py
import sys

import _path  # puts tools/ on sys.path
import annotation

fails = 0


def same(what, got, want):
    global fails
    print(f"  {'ok' if got == want else 'FAIL'}: {what}: {got!r}" + ("" if got == want else f", want {want!r}"))
    fails += got != want


N = annotation.select_note
same("one letter", N("first", None, "T", "this"), "first letter")
same("a stretch of one word", N("first", None, "TH", "this"), "first 2 letters")
same("a stretch of the last word", N("last", None, "OGS", "dogs"), "last 3 letters")
same("one from each word", N("first", None, "BC", "big cat"), "first letter of each word")
same("one from the end of each word", N("last", None, "GT", "big cat"), "last letter of each word")
same("a stretch over two words", N("first", None, "BIGC", "big cat"), "first 4 letters")
same("other picks keep their words", N("middle", None, "AB", "xaby"), "middle letters")

# Wired through the block a pick makes: the note is derived from the leaf's words.
node = {"op": "first", "parts": [{"words": "this"}]}
blocks = annotation._blocks(node, {id(node): "TH"})
same("the block of first(this) checked as TH", [(b.get("gives"), b.get("note")) for b in blocks], [("TH", "first 2 letters")])

print("all ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
