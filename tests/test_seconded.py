#!/usr/bin/env python3
# A clue voted off a scan is settled against the VLM's reading of its column (ocr_clues.seconded, gale_jumbo_read.vlm_seconded):
# the marks, words and counts the OCR readers share a slip on and another read has right. Cases from the 12-26 pages.
#
#     python3 tests/test_seconded.py
import _path  # puts tools/ on sys.path
import sys

import dashes
import gale_jumbo_read as gj
import ocr_clues
from _check import want_got_expected as check, fails

both = ocr_clues.seconded

check("a dash the vote lost", "Tree cut down — river reversed — criminal acts",
      both("Tree cut down river reversed — criminal acts", "Tree cut down - river reversed - criminal acts",
           ["Tree cut down river reversed — criminal acts"]))
check("a dash that lost one space", "One attendant — or thirty?",
      both("One attendant -or thirty?", "One attendant - or thirty?", ["One attendant -or thirty?"]))
check("a \"!\" read as nothing", "Door-keeper with a top-hat? That's right!",
      both("Door-keeper with a top-hat? That's right", "Door-keeper with a top-hat? That's right!",
           ["Door-keeper with a top-hat? Thatl's rightl"]))
check("a speck the second print and a reader lack", "But is one indecisive when maintaining boundaries?",
      both("But is one indecisive when . maintaining boundaries?", "But is one indecisive when maintaining boundaries?",
           ["But is one indecisive when maintaining boundaries?", "But is one indecisive when . maintaining boundaries?"]))
kept = "How this clue is framed, with plain, clear terms"
check("a comma the VLM alone drops stays", kept,
      both(kept, "How this clue is framed, with plain clear terms", [kept, kept]))
check("a word a reader and the VLM spell alike", "One cold man put in the river",
      both("One cold man nut in the river", "One cold man put in the river",
           ["One cold man nut in the river", "One cold man put in the river"]))
kept = "Embroidery specimen seamstresses originally found"
check("a word only the VLM spells so stays", kept,
      both(kept, "Embroidery specimen seamstress originally found", [kept]))
kept = "Projects for which I stamps are required"
check("a word is not taken away by fewer reads than keep it", kept,
      both(kept, "Projects for which stamps are required", ["Projects for which stamps are required", kept, kept]))
check("and is by as many", "A steep award — but only once",
      both("I A steep award -but only once", "A steep award – but only once", ["A steep award — but only once"]))
check("a line's broken word closed as the VLM reads it", "A top-hat for weight-watchers",
      both("A top-hat for weight- watchers", "A top-hat for weight-watchers", []))
for kept, second in (("Between pre- and post-war", "Between pre- and post-war"),
                     ("Deepest mines not-worked", "Deepest mines not worked")):
    check(f"a hyphen the readers print stays ({kept})", kept, both(kept, second, [kept]))
kept = "Mammals \"of the North\" here"
check("a change that leaves a quote open is not made", kept, both(kept, "Mammals \"of the North here", [kept]))
check("a count a reader parts as the VLM does", "11", ocr_clues.seconded_count("5,6", "11", ["11", None]))
check("the VLM's parting alone does not", "5,6", ocr_clues.seconded_count("5,6", "11", []))
check("another total is not a parting", "5", ocr_clues.seconded_count("5", "11", ["11"]))

# a count left in the text beside a misread laid one is the count: the vote does not take it out as words
_t = "Midnight under this? That's one for the British summer"
check("the text's count stands", {"54-across": (_t, "9,4,4", None)},
      gj.vlm_seconded([f"54 {_t} (9,4,4)"], {"54-across": (f"{_t} (9,4,4)", "9,44", None)}, {"54-across": 17},
                      [("page", {"54-across": (f"{_t} (9,4,4)", None, None)})]))

# a number misread as "9. 10." linked two clues: the VLM and a reader print each on its own count
_nine, _ten = "Term of life has to be reckoned", "Mangle, then untwist it and there'll be a mixture"
_laid = {"9-down": (_ten, "7", ["9-down", "10-down"])}
_lays = [("page", {"9-down": (_nine, "5", None), "10-down": (_ten, "7", None)})]
_parts = [f"9 {_nine} (5)\n10 {_ten} (7)"]
_got = gj.vlm_seconded(_parts, _laid, {"9-down": 5, "10-down": 7}, _lays)
check("each light takes its clue", {"9-down": (_nine, "5", None), "10-down": (_ten, "7", None)}, _got)
check("a link the VLM reads as one stays", _laid,
      gj.vlm_seconded([f"9, 10 {_ten} (5,7)"], _laid, {"9-down": 5, "10-down": 7}, _lays))

# a dash that lost its second space, where the text alone is certain
for was, now in (("Agree with artist -it's monstrous!", "Agree with artist \u2014 it's monstrous!"),
                 ("Big lorry -it overturned", "Big lorry \u2014 it overturned"),
                 ("Useful, no doubt, -for an umpire", "Useful, no doubt, \u2014 for an umpire")):
    check(f"a half-spaced dash ({was})", now, dashes.lost_space(was))
for kept in ("A lesson in self -discipline", "Gilbertian baby -farmer", "Pumps for weight- watchers", "Turns round, -ed evil",
             "Tweedle-dum and -dee?", "\"The -s are dumb\" (Milton)"):
    check(f"a hyphen the text cannot call a dash stays ({kept})", kept, dashes.lost_space(kept))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
