#!/usr/bin/env python3
# Does the burn's gate hold a Times Jumbo whose lights carry the concise
# crossword's clues, and only that?
#
#     python3 tests/test_clue_cutoff_concise.py
#
# The page prints the concise beside the cryptic on the same grid, and the
# reader laid one column of it on the Jumbo's lights: 15 annotate runs were
# bought and withdrawn in one night. Near misses: timesjumbo-998 (its ten
# shortest clues in a row average 4.5 words) and timesjumbo-708 ("Union paper").
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import clue_cutoff

fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print(f"FAIL {name}: got {got!r}, wanted {want!r}")


def jumbo(*downs, pid="timesjumbo-1", channel="newspaper"):
    return {"id": pid, "source": {"retrievedFrom": channel},
            "entries": [{"number": n, "direction": "down", "clue": {"text": t}} for n, t in enumerate(downs, 1)]}


CONCISE = ["Domestic manager", "Wanderer", "Descent", "Knives, forks, spoons", "Interminable", "Put into effect",
           "Frightened", "Part of the Mass", "Russian tsar who died in", "Stuff found before in old tank"]
CRYPTIC = ["Shoulder bag left under a chest exploded", "Caught behind twice, so calling it a day?",
           "Excitement plus nervous energy", "New date, one around end of autumn, for social event"]
SHORT = ["They pay rent, a variable number in camp", "Saw male, fifty, in bunk", "Haggard, doctor with beard",
         "Put at risk-attend here for treatment", "Not the groom's wedding tackle!", "Rash haste in rain?",
         "Welcome hug", "Filling for chocolates, plainer variety", "Conscript dropping inflatable into river",
         "Standard Agatha Christie novel?"]

held = clue_cutoff.concise_lights(jumbo(*CRYPTIC, *CONCISE))
check("every light of the concise's column is named", set(f"{n}-down" for n in range(5, 15)) - set(held), set())
check("and a cryptic clue no run reaches is not", "1-down" in held, False)
check("the gate's suspects carry it", "14-down" in clue_cutoff.raw_suspects(jumbo(*CRYPTIC, *CONCISE)), True)
check("short cryptic clues in a row are the setter's (timesjumbo-998)", clue_cutoff.concise_lights(jumbo(*SHORT)), [])
check("scattered two-word clues are the setter's", clue_cutoff.concise_lights(jumbo(*(CRYPTIC + ["Union paper"]) * 4)), [])
check("pointers are no clue", clue_cutoff.concise_lights(jumbo(*CRYPTIC, *["See 4"] * 12)), [])
check("five concise clues are too few to tell (CONCISE_SHORT_CLUES is six)", clue_cutoff.concise_lights(jumbo(*CONCISE[:5])), [])
check("another series is not measured", clue_cutoff.concise_lights(jumbo(*CONCISE, pid="cyclops-1")), [])
check("a Jumbo from the publisher was not read off a page", clue_cutoff.concise_lights(jumbo(*CONCISE, channel="publisher")), [])

print("FAIL" if fails else "ok")
sys.exit(1 if fails else 0)
