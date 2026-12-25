#!/usr/bin/env python3
# Does tools/find_preambles.py tell the setter's instructions a blog sets out from its writer's own account of
# them, and find a puzzle's post by its title?
#
#     python3 tests/test_find_preambles.py
import sys

import _path  # puts tools/ on sys.path
import find_preambles as f

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


check("quoted after its name (Toughie 1315)",
      [("quoted", "14 thematic answers are clued by wordplay only; of these, one contains all the others.")],
      f.candidates_in("We\u2019re told in the preamble: \u201c14 thematic answers are clued by wordplay only; of these, "
                      "one contains all the others.\u201d I\u2019ve identified them"))
check("quoted by a reader (FT 16765)", [("quoted", "The nine clues which lack definitions form three thematic trios")],
      f.candidates_in("Grant @8, rubric was, \u201cThe nine clues which lack definitions form three thematic trios\u201d."))
check("labelled (FT 17091)", [("labelled", "All the solutions are thematic and almost all lack their definition")],
      f.candidates_in("The instructions are : All the solutions are thematic and almost all lack their definition"))
check("labelled, on the next line (FT 17357)", [("labelled", "All the across solutions are linked by a theme.")],
      f.candidates_in("The special instructions published with the app read as follows:\nAll the across solutions are "
                      "linked by a theme.\nSlightly confusing"))
check("a paraphrase is none (Genius 90)", [],
      f.candidates_in("We were told that six pairs of clues represented 9dn and had no definition."))
check("a clue quoted from the preamble is none (Genius 112)", [],
      f.candidates_in("The preamble tells us that the answer to a \u2018megaclue\u2019 \u2013 \u201cGet a credible Marx line of "
                      "beauty, if girl a top model\u201d (16 words) \u2013 needs to be entered"))
TITLES = {"1": ["Financial Times 16,441 by GOLIATH", "u1", ""], "2": ["Independent 16441 / Phi", "u2", ""],
          "3": ["Financial Times 116,441", "u3", ""], "4": ["Guardian Quiptic 1,315/Pasquale", "u4", ""]}
check("a post by its series and number", {"1": "u1"}, f.post_links("ftcryptic-16441", TITLES))
check("a Quiptic's post is no Guardian cryptic's", {}, f.post_links("cryptic-1315", TITLES))
sys.exit(1 if fails else 0)
