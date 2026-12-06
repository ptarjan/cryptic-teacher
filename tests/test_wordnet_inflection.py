#!/usr/bin/env python3
# trove_solution_ocr.wordnet() inflects a lemma by its part of speech: the noun bullbat takes a plural,
# not -er, so a recogniser's BULLBATER (misread PULLBAKER) is no word; a verb still takes -er, -ing.
#
#     python3 tests/test_wordnet_inflection.py
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import trove_solution_ocr as t

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


check("a noun takes a plural only", {"bullbats"}, t.inflected("bullbat", "n"))
check("a verb takes -s -ed -ing -er", {"strolls", "strolled", "strolling", "stroller"}, t.inflected("stroll", "v"))
check("an adjective in e takes -r -st", {"wiser", "wisest"}, {"wiser", "wisest"} & t.inflected("wise", "a"))
check("an adjective takes no plural", False, "adorneds" in t.inflected("adorned", "a"))
check("a verb in e drops it before -ing", True, "dancing" in t.inflected("dance", "v"))
check("a noun in y takes -ies", True, "bullies" in t.inflected("bully", "n"))
check("BULLBATER is no word", False, t.known("BULLBATER"))
check("BULLBATS is", True, t.known("BULLBATS"))
check("a verb + er is (STROLLER)", True, t.known("STROLLER"))
check("a noun in consonant + y takes -ies only", {"oligopolies"}, t.inflected("oligopoly", "n"))
check("a noun in vowel + y takes -s", {"toys"}, t.inflected("toy", "n"))
check("a verb in consonant + y: -ies -ied -ier -ing", {"carries", "carried", "carrier", "carrying"}, t.inflected("carry", "v"))
check("an adjective in consonant + y: -ier -iest", {"happier", "happiest"}, t.inflected("happy", "a"))
check("a verb in vowel + y: plain endings", {"plays", "played", "playing", "player"}, t.inflected("play", "v"))
check("OLIGOPOLYS is no word", False, t.known("OLIGOPOLYS"))
check("OLIGOPOLIES is", True, t.known("OLIGOPOLIES"))
check("LADYS (a possessive WordNet holds as a lemma) is no word", False, t.known("LADYS"))
check("LADIES is", True, t.known("LADIES"))
check("STUDYED is no word", False, t.known("STUDYED"))
check("a name's plural with no -ies stays (KENNEDYS)", True, t.known("KENNEDYS"))
check("STANDBYS stays", True, t.known("STANDBYS"))
check("TOYS stays", True, t.known("TOYS"))
sys.exit(1 if fails else 0)
