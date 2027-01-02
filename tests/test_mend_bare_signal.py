#!/usr/bin/env python3
# A link word filed as the anagram indicator (RUMBA, "A dance from Burma") is freed and the anagram noted as
# unsignalled, where the clue reads one way; a clue with a possible signal elsewhere, a synonym as fodder or a
# walkthrough that explains the freed word is left to the model.
#
#     python3 tests/test_mend_bare_signal.py
import copy

import _path  # puts tools/ on sys.path
import mend_bare_signal as M
import validate_shape_ops as S
from _check import indented as check, fails


def stored(clue, definition, ind, fodder, walk=None, gives=None, misdirected=None):
    leaf = {"words": fodder, "at": clue.index(fodder), **({"gives": gives} if gives else {})}
    ann = {"definitions": [{"text": definition, "at": clue.index(definition)}],
           "wordplay": {"op": "anagram", "indicators": [{"text": ind, "at": clue.index(ind), "note": "shuffled"}],
                        "parts": [leaf]},
           "explanation": {"surface": "Somewhere far off.", **({"walkthrough": walk} if walk else {})},
           "features": {"aptDefinition": False, **({"misdirectedWord": misdirected} if misdirected else {})}}
    return ann


RUMBA = stored("A dance from Burma", "dance", "from", "Burma", misdirected="from")
got = M.mend(RUMBA, "A dance from Burma", "RUMBA")
check("a link word as indicator is freed", got and "indicators" not in got["wordplay"])
check("the fodder carries the standard note", got and got["wordplay"]["parts"][0]["note"] == S.NO_SIGNAL_NOTE)
check("the mended tree is an unsignalled anagram", got and S.unsignalled_anagrams(got["wordplay"]))
check("a misdirectedWord naming the freed word goes", got and "misdirectedWord" not in got["features"])
check("the annotation given is not changed", "indicators" in RUMBA["wordplay"])


def left(name, clue, definition, ind, fodder, answer, **kw):
    check(name, M.mend(stored(clue, definition, ind, fodder, **kw), clue, answer) is None)


check("fodder before the link is mended too",
      M.mend(stored("Burma for a dance", "dance", "for a", "Burma"), "Burma for a dance", "RUMBA"))


def walked(walk):
    got = M.mend(stored("A dance from Burma", "dance", "from", "Burma", walk=walk), "A dance from Burma", "RUMBA")
    return got and got["explanation"]["walkthrough"]


check("a sentence naming the freed word as the signal is replaced",
      walked("Cuba gave the ballroom this one. 'From' is the only anagram signal.")
      == f"Cuba gave the ballroom this one. {M.STANDARD_SENTENCE}")
check("... and dropped where the text already says the letters move",
      walked("BURMA is rearranged; 'from' is the only signal.") == "BURMA is rearranged.")
left("a signal sentence carrying another fact", "A dance from Burma", "dance", "from", "Burma", "RUMBA",
     walk="'From' is the only anagram signal, and Burma lies east of India.")
left("another word offered as the hint", "A dance from Burma", "dance", "from", "Burma", "RUMBA",
     walk="'From' is the only signal. 'Dance' may also hint at arranging.")
check("a walkthrough about something else stays", M.mend(
    stored("A dance from Burma", "dance", "from", "Burma", walk="Cuba gave the ballroom this one."),
    "A dance from Burma", "RUMBA"))
left("a freed word that is no plain link", "What, no cream? It's a fiddle!", "It's a fiddle", "What", "no cream",
     "CREMONA")
left("a signal inside the definition", "What the cook might make with mice", "What the cook might make", "with",
     "mice", "CIME")
left("another word uncovered", "Please to pass the time", "pass", "to", "Please", "ELAPSE")
left("a synonym as fodder", "Control from Ireland", "Control", "from", "Ireland", "REIN", gives="ERIN")
left("fodder that does not give the answer", "A dance from Burma", "dance", "from", "Burma", "SAMBA")


PUZZLE = {"id": "sundaytimes-1", "date": "1954-11-07"}
ENTRY = {"number": 1, "direction": "across", "length": 5, "solution": "RUMBA",
         "clue": {"text": "A dance from Burma", "enumeration": "5"}}
MODEL = {"def": "dance", "wp": "ana<from>([Burma])", "notes": {"from": "made out of"}, "surface": "Somewhere far off.",
         "misdirectedWord": "from", "aptDefinition": False}
a = copy.deepcopy(MODEL)
check("a fresh annotation is mended in the model's shape", M.mend_model(a, ENTRY, [ENTRY], PUZZLE))
check("... its wp the bare anagram, the note on its fodder, no misdirectedWord",
      a["wp"] == "ana([Burma])" and a["notes"] == {"Burma": S.NO_SIGNAL_NOTE} and a["misdirectedWord"] == "none")
a = {**MODEL, "walkthrough": "'From' is the only anagram signal."}
check("... a fresh walkthrough is reworded the same way",
      M.mend_model(a, ENTRY, [ENTRY], PUZZLE) and a["walkthrough"] == M.STANDARD_SENTENCE)
a = copy.deepcopy(MODEL)
check("not where the profile wants a signal",
      not M.mend_model(a, ENTRY, [ENTRY], {**PUZZLE, "date": "1985-01-01"}) and a == MODEL)

SUNDAY = {"id": "canberra-880417", "series": "canberra", "date": "1988-04-17"}


def fresh(clue, definition, ind, solution, puzzle=SUNDAY, **more):
    fodder = clue.split()[-1]
    model = {"def": definition, "wp": f"ana<{ind}>([{fodder}])", "notes": {ind: "shuffled"},
             "surface": "Somewhere far off.", "aptDefinition": False, **more}
    entry = {**ENTRY, "solution": solution, "clue": {"text": clue, "enumeration": str(len(solution))}}
    return model if M.mend_model(model, entry, [entry], puzzle) else None


check("a banded Sunday frees any word that cannot signal", fresh("How a Cuban number for Burma", "Cuban number", "How", "RUMBA"))
check("... not on a weekday", not fresh("How a Cuban number for Burma", "Cuban number", "How", "RUMBA",
                                       puzzle={**SUNDAY, "date": "1988-04-18"}))
check("... not where the definition may hold the signal", not fresh("How a number might be Burma", "number might be",
                                                                  "How", "RUMBA"))
got = fresh("A dance from Burma", "dance", "from", "RUMBA", walkthrough="'From' is the signal, and Burma lies east.")
check("... a walkthrough that cannot be reworded is replaced",
      got and got["walkthrough"] == M.plain_walkthrough([{"words": "Burma"}]))

raise SystemExit(1 if fails else 0)
