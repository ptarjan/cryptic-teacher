#!/usr/bin/env python3
# The doesNotGive mend recasts a hidden word written wrong: hid() over a looked-up word takes part of it, a
# mistyped hidden anagram fodder is the printed run, an indicator that is really fodder joins it.
#
#     python3 tests/test_recast_mend.py
import _path  # puts tools/ on sys.path
import wordplay

fails = 0


def check(name, wp, clue, answer, want):
    global fails
    try:
        got = wordplay.render(wordplay.translate({"wp": wp, "notes": {}}, clue, answer))
    except wordplay.WordplayError:
        got = None
    ok = got == want
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" -> {got}"))
    fails += not ok


check("the start of a looked-up word", "hid<in>([the highest mountain]EVEREST)",
      "It is always in the highest mountain", "EVER", "first<in>([the highest mountain]EVEREST)")
check("its end", "hid<in>([an Aldershot display]TATTOO)", "Overmuch in an Aldershot display", "TOO",
      "last<in>([an Aldershot display]TATTOO)")
check("inside a charade", "[Before]PRE +<starting> hid<the ending>([dodge]ELUDE)",
      "Before starting the introduction, dodge the ending", "PRELUDE",
      "[Before]PRE +<starting> last<the ending>([dodge]ELUDE)")
check("a run inside it", "hid<taken to heart by>([the victors]WINNERS)",
      "Not out and so taken to heart by the victors", "INNER",
      "del<taken to heart by>([the victors]WINNERS, W, S)")
check("a run it holds twice stays refused", "hid<in>([the fruit]ABANANAS)", "Name in the fruit", "ANA", None)
check("a mistyped hidden anagram fodder", "ana(hid([garlic salt or onions]CSALTORONI))",
      "Medicine, garlic salt or onions?", "CASTOROIL", "ana(hid([garlic salt or onions]ICSALTORO))")
check("an indicator that is really fodder", "hid<In><held>([Elgar is])", "In Elgar is held to be showy",
      "GARISH", "hid<In>([Elgar is held])")

raise SystemExit(1 if fails else 0)
