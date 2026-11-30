#!/usr/bin/env python3
# A first or last pick's block note says how many letters it keeps, read off
# what it gives and what it picks from: TH from "this" is the first half,
# never "first letters" (which reads as one from each word), and BES from
# "nearby" (giving BESIDE) is the first half of BESIDE, never "first 3 letters"
# of the clue words it is not a stretch of.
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
# Half the letters is said as half, by count alone (len // 2 or rounded up), not off a "half" in the clue.
same("half of one word", N("first", None, "TH", "this"), "first half")
same("an odd length halves rounding down", N("first", None, "TR", "Truro"), "first half")
same("three of four is no half", N("last", None, "OGS", "dogs"), "last 3 letters")
same("rounding up", N("last", None, "URO", "Truro"), "last half")
same("a stretch short of half", N("first", None, "TEA", "teachers"), "first 3 letters")
same("accents fold, as the checker reads them", N("last", None, "TE", "pâté"), "last half")
same("a possessive is read without its 's", N("first", None, "DO", "Doha's"), "first half")
# A synonym leaf is picked from as the letters it gives, not as its clue words.
same("half a synonym", N("first", None, "BES", "nearby", "BESIDE"), "first half")
same("the back half of a synonym", N("last", None, "BET", "water ice", "SORBET"), "last half")
# Letters that are no opening stretch of what they come from get no count: a false one misleads.
same("letters not from the start", N("first", None, "BES", "nearby"), "some letters")
same("the whole word is no pick of it", N("first", None, "THIS", "this"), "some letters")
same("one from each word", N("first", None, "BC", "big cat"), "first letter of each word")
same("one from the end of each word", N("last", None, "GT", "big cat"), "last letter of each word")
same("one from each of some words, in order", N("first", None, "CT", "coins and tenners"), "first letters")
same("the end of each of some words", N("last", None, "EE", "rope and twine"), "last letters")
same("a stretch over two words", N("first", None, "BIGC", "big cat"), "first 4 letters")
same("other picks keep their words", N("middle", None, "AB", "xaby"), "middle letters")

# Wired through the block a pick makes: the note is derived from the leaf's words.
node = {"op": "first", "parts": [{"words": "this"}]}
blocks = annotation._blocks(node, {id(node): "TH"})
same("the block of first(this) checked as TH", [(b.get("gives"), b.get("note")) for b in blocks], [("TH", "first half")])
node = {"op": "first", "parts": [{"words": "nearby", "gives": "BESIDE"}]}
blocks = annotation._blocks(node, {id(node): "BES"})
same("a synonym leaf's block counts from what it gives", [(b.get("gives"), b.get("note")) for b in blocks],
     [("BES", "first half")])
node = {"op": "last", "parts": [{"words": "ends of", "select": "last", "gives": "SF"}]}
same("a leaf naming its own pick picks from its words", annotation.pick_source(node["parts"][0]), None)

# A pick from a step records the step's reading it is taken from, so what the
# pick is said to come from starts (ends) with it: AN is half of ANAN (the
# middle of BANANA), never of NA, its one-pair default.
import wordplay  # noqa: E402

tree = wordplay.parse("first<half of>(middle<peeled>([banana]))")
got = wordplay.evaluate(tree, "AN")
same("a pick from a step reads the step as it is picked from", got.get(id(tree["parts"][0])), "ANAN")
tree = wordplay.parse("last<tail of>(alt<odd bits of>([water]))")
got = wordplay.evaluate(tree, "R")
same("a one-letter pick too", got.get(id(tree["parts"][0])), "WTR")

print("all ok" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
