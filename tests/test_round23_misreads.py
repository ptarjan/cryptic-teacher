#!/usr/bin/env python3
# Round 23: misreads of right hints that the owner asked the checker to stop refusing (favourite F and the
# rule-shape-misread kinds). Each case has the real hint it must accept and a faulty one it must still refuse.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import validate_annotations as v

fails = 0
def check(name, want, got):
    global fails
    ok = want == got
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")

# favourite = F (FAIR "Favourite tune, not bad"); damned D stays refused
check("favourite F is attested", 0, v.bare_initials({"op": "charade", "parts": [
    {"words": "Favourite", "gives": "F"}, {"words": "tune", "gives": "AIR"}]}))
check("damned D is still no attested abbreviation", 1, v.bare_initials({"op": "charade", "parts": [
    {"words": "Damned", "gives": "D"}, {"words": "villain", "gives": "ROGUE"}]}))

# a cut folded into a leaf: one run cut out of a word is a fault, a phrase meaning letters is not
check("'1:00 having colon removed' = C is no folded cut (CALL)", 0, v.folded_deletion_leaves(
    {"op": "charade", "parts": [{"words": "1:00 having colon removed", "gives": "C"}]}))
check("'Soldiers without officers' = OR is no folded cut (ORDERED)", 0, v.folded_deletion_leaves(
    {"op": "charade", "parts": [{"words": "Soldiers without officers", "gives": "OR"}]}))
check("'pupils? Half missing' = PUP is still a folded cut", 1, v.folded_deletion_leaves(
    {"op": "charade", "parts": [{"words": "pupils? Half missing", "gives": "PUP"}]}))
check("'man dropping article' = M is still a folded cut", 1, v.folded_deletion_leaves(
    {"op": "charade", "parts": [{"words": "man dropping article", "gives": "M"}]}))

# "far edges of" names its end; "extremely" over one word; a bare "edges of" still says both ends
last = lambda text, *words: {"op": "last", "indicators": [{"text": text}],
                             "parts": [{"words": w} for w in words]}
check("last<Far edges of> over two words is right (ENCHANT)", 0, v.extremes_as_one_end(last("Far edges of", "the", "tarpaulin")))
check("last<extremely> over one word is one end (ESTATE)", 0, v.extremes_as_one_end(last("extremely", "fine")))
check("last<edges of> still says both ends", 1, v.extremes_as_one_end(last("edges of", "the", "tarpaulin")))
check("last<extremities of> over one word still says both ends", 1, v.extremes_as_one_end(last("extremities of", "fine")))

# "cut ... short" is one phrase; two real cuts are still two indicators
dele = lambda inds, cut: {"op": "deletion", "indicators": [{"text": t, "at": a} for t, a in inds],
                          "parts": [{"words": "cry", "gives": "SQUAWK"}, cut]}
check("del<cut><short> over one cut letter is one phrase (SQUAW)", 0, v.double_indicators(
    dele([("cut", 5), ("short", 13)], {"gives": "K"})))
# both halves must be deletion words on their own ("without" is a container word as often as a deletion one)
check("del<losing><dropping> with no joined phrase is still two indicators", 1, v.double_indicators(
    dele([("losing", 5), ("dropping", 13)], {"gives": "K"})))
check("del<cut><short> taking two cuts is still two", 1, v.double_indicators(
    dele([("cut", 5), ("short", 13)], {"gives": "KW"})))

# one deletion for every word: without bottoms takes a letter from each piece
uncle = {"op": "deletion", "indicators": [{"text": "without bottoms"}], "parts": [
    {"op": "charade", "parts": [{"words": "relative", "gives": "UNCLE"}, {"words": "remaining", "gives": "OTHER"}]},
    {"gives": "E"}, {"gives": "R"}]}
check("del<without bottoms>(UNCLE+OTHER, E, R) is right (UNCLOTHE)", 0, v.deletion_inside_node(uncle, "Bare relative remaining without bottoms"))
one = {"op": "deletion", "indicators": [{"text": "without bottoms"}], "parts": [
    {"op": "charade", "parts": [{"words": "relative", "gives": "UNCLE"}, {"words": "remaining", "gives": "OTHER"}]},
    {"gives": "E"}]}
check("one letter over two pieces is still a deletion inside one", 1, v.deletion_inside_node(one, "Bare relative remaining without bottoms"))

two = lambda cut: {"op": "deletion", "indicators": [{"text": "without bottoms"}], "parts": [
    {"op": "charade", "parts": [{"words": "relative", "gives": "UNCLE"}, {"words": "remaining", "gives": "OTHER"}]}] + cut}
check("without bottoms taking each word's first letter is not its bottom", 1, v.deletion_inside_node(
    two([{"gives": "U"}, {"gives": "O"}]), "Bare relative remaining without bottoms"))
check("a 'top' in the indicator does not name the end of a last op", 1, v.extremes_as_one_end(last("extremities at the top", "fine")))

# beheadInLeaf: the phrase alone has no word to cut; a word with its head cut still does
check("[lacking finish]RAW is only the phrase (STRAW)", 0, v.behead_in_leaf(
    {"op": "charade", "parts": [{"words": "lacking finish", "gives": "RAW"}]}))
check("[Youngster losing head]ID is still a folded cut", 1, v.behead_in_leaf(
    {"op": "charade", "parts": [{"words": "Youngster losing head", "gives": "ID"}]}))

# upfront is U + front, a word that names its own pick; a plain word is still a bare initial
check("[upfront]U names its own pick (AUGUR)", 0, v.bare_initials({"op": "charade", "parts": [{"words": "upfront", "gives": "U"}]}))
# (words under BARE_INITIAL_MIN_LETTERS, 6, are never flagged, so the plain word must have 6+ letters)
check("[upended]U is still a bare initial", 1, v.bare_initials({"op": "charade", "parts": [{"words": "upended", "gives": "U"}]}))

print("FAILED" if fails else "all ok", fails)
sys.exit(1 if fails else 0)
