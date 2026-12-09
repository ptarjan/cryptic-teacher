"""TRIMMED_HELD / SUB_POOLED (times-940, 1933-02-10): a held clue the reread has only a neighbour's words out of is the held clue less
those words, the words no other clue has staying (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def puzzle(**clues):
    return {"id": "times-0", "entries": [{"number": int(k.split("_")[0]), "direction": k.split("_")[1],
                                          "clue": {"text": t}} for k, t in clues.items()]}


held = puzzle(**{"5_down": "China town, to find bred in the.", "17_down": "Not what one likes to find bred in the bone.",
                 "8_down": "City famed for its dogs are in the war-good temper, ren already hidden",
                 "2_down": "Come along, the dogs are in the warren already hidden",
                 "9_down": "Tidy up the garden and mend fence, to find bred in the."})
reread = puzzle(**{"5_down": "China town.", "17_down": "Not what one likes to find bred in the bone.",
                   "8_down": "City famed good temper.", "2_down": "Come along, the dogs are in the warren already hidden",
                   "9_down": "Tidy up the garden."})
got = fa.trimmed_lights(held, reread)
check("the neighbour's run goes", "China town.", got.get("5-down"))
check("a clue the reread leaves is not trimmed", None, got.get("17-down"))
check("words no other clue has stay, the neighbour's go", "City famed for its good temper.", got.get("8-down"))
check("the reread's lost words stay", "Tidy up the garden and mend fence.", got.get("9-down"))

# FULLER_READING (tls-414, 2001): the reread keeps the held words in order and adds words no other clue has.
others = {"21-across": "Poets' island concealed in Carlyle's bosom"}
check("a cut word's stub and the words after it", True, fa.fuller_reading(
    "Hotelier, per", "Hotelier, perhaps, who offered Shangri-la?", others))
check("a word cut at a line's end and its neighbour", True, fa.fuller_reading(
    "Successor to Shaw who appears inner", "Successor to Shaw who appears in Poets' Corner", others))
check("a name and a cross-reference gained", True, fa.fuller_reading(
    "Reach aim somehow with fabulous", "Reach aim somehow with fabulous sort of 26", {}))
check("a held word the reread lacks", False, fa.fuller_reading("Sent free, nation.", "Sent free.", {}))
check("a word broken in two is no stub", False, fa.fuller_reading("Out of place in fashionable English port", "Out of place in fashion- able English port", {}))
check("two held words read as one", False, fa.fuller_reading("Before the circle is complete a wait finishes the song.", "Before the circle is complete await finishes the song.", {}))
check("a neighbour's line laid in", False, fa.fuller_reading(
    "China town.", "China town, to find bred in the.", {"17-down": "Not what one likes to find bred in the bone."}))
check("a capitalised neighbour word laid in mid-clue", False, fa.fuller_reading(
    "In this way rob another kind of rubber", "In this way rob another kind Peel of rubber", {}))
check("a stray token put before a capitalised first word", False, fa.fuller_reading(
    "What organised labour did to bring English and Scots together", "Is What organised labour did to bring English and Scots together", {}))
check("a stray token before a capitalised first word, upper case", False, fa.fuller_reading(
    "Scheme having no chance, getting whistled around morning", "IS Scheme having no chance, getting whistled around morning", {}))
check("two stray words put before a capitalised first word", False, fa.fuller_reading(
    "Girl with a Christmas song in the East", "A year Girl with a Christmas song in the East", {}))
check("a real word put before a capitalised first word", True, fa.fuller_reading(
    "Victor loses his head", "Close to The Bull, Victor loses his head", {}))
check("a word lengthened by the last letter of the word before it", False, fa.fuller_reading(
    "Fancies one would have English capital since", "Fancies sone would have English capital since", {}))
check("a word lengthened by a doubled letter, in the middle of a clue", False, fa.fuller_reading(
    "French dogs in prickly shrub extremely dangerous", "French dogs sin prickly shrub extremely dangerous", {}))
check("a word lengthened by a letter other than the one before", True, fa.fuller_reading(
    "Prisoner ravelled when taken round", "Prisoner travelled when taken round", {}))
check("a line-end half laid in beside its whole word", False, fa.fuller_reading(
    "Stray cat I recollect wandering", "Stray cat I recollect wan wandering", {}))
check("a hyphened line-end half laid in beside its whole word", False, fa.fuller_reading(
    "Round sum a prophet returns", "Round sum a pro- prophet returns", {}))
check("words after a clue already ended by an anagram note", False, fa.fuller_reading(
    "Send spies (anag.).", "Send spies (anag.). appearance.", {}))
check("a held end mark the reread moves to a longer clue's end", True, fa.fuller_reading(
    "Involved in dancing? Not!", "Involved in dancing? Not I!", {}))
check("an answer line in capitals laid after a clue", False, fa.corrects("Screw up many a loveless lawyer", "Screw up many a loveless lawyer JOTTER PAD"))
check("empty brackets laid in", True, fa.furniture_gained("Denied profits relief", "Denied profits relief () a 52"))
check("a stray star and a trailing backslash", [True, True], [fa.furniture_gained("Roused prison radical", "Roused prison radical * ride"),
                                                              fa.furniture_gained("Point to Dave's odd misses", "Point to Dave's odd misses feathers\\")])
check("a capital word the held clue has too is no furniture", False, fa.furniture_gained("Boy on the BBC", "Boy on the BBC, say"))
check("a word laid in beside the same word", False, fa.fuller_reading(
    "No doubt the look-out of this cat", "No doubt the the look-out of this cat", {}))
check("a word laid in beside the word it begins", False, fa.fuller_reading(
    "Concert on island without a musical instrument", "Concert on island without a aa musical instrument", {}))
check("a stray figure", False, fa.fuller_reading("Take shelter here.", "Take shelter here. 2", {}))
check("a notice row is the notice alone, for columns() to drop", [fa.NOTICE], [l[4] for l in fa.merge_rows(
    [(10, 30, 0, 100, "The nine hundred and tenth"), (12, 32, 120, 300, fa.NOTICE)])])

def seven(clues, answer="REDWINE"):
    return {"source": {"acquiredBy": fa.TOOL}, "dimensions": {"cols": len(answer), "rows": len(clues)},
            "entries": [{"number": i + 1, "direction": "across", "position": {"x": 0, "y": i}, "length": len(answer),
                         "clue": c, "solution": answer} for i, c in enumerate(clues)]}


# BLANK_FOREIGN_COUNT (ftcryptic-5525): a blank clue is not filled with a line whose printed count is another light's.
blank = seven([{"text": "", "enumeration": "7"}, {"text": "Wine colour", "enumeration": "7"}])
fill = seven([{"text": "Draws dissected Eastern insect (5)", "enumeration": "7"}, {"text": "Wine colour", "enumeration": "7"}])
check("a blank clue stays blank under a line whose count is another light's",
      [["1-across"], ["", "Wine colour"]],
      [fa.keep_held_clues(fill, blank), [e["clue"]["text"] for e in fill["entries"]]])
fits = seven([{"text": "Draws dissected Eastern insect (7)", "enumeration": "7"}, {"text": "Wine colour", "enumeration": "7"}])
check("a blank clue is filled with a line whose count fits", [[], "Draws dissected Eastern insect (7)"],
      [fa.keep_held_clues(fits, blank), fits["entries"][0]["clue"]["text"]])

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
