#!/usr/bin/env python3
# A bare container whose leaf means being in something ("shipped" = in an SS) needs its note to say
# "in SS". repairs.mend_wp adds that where the note already says it in other words, and nowhere else;
# the noIndicator warning names the leaf and what to write.
#
#     python3 tests/test_in_phrase_note_mend.py
import _path  # puts tools/ on sys.path
import repairs as R
import validate_shape_ops as S
import validate_shape_warn as VW
import wordplay

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def tree(a, clue):
    t = wordplay.parse(a["wp"], clue)
    for node in S._walk(t):
        if node.get("words") in a.get("notes", {}):
            node["note"] = a["notes"][node["words"]]
    return t


def mended(wp, words, note, clue, answer):
    a = {"wp": wp, "notes": {words: note}}
    changed = R.mend_wp(a, clue, answer, only=[R.IN_NOTE]) == [R.IN_NOTE]
    return a, changed


for label, wp, words, note, clue, answer in (
        ("put in a ship, an SS", "ins([shipped]SS, [a hill]TOR + [that is]IE)", "shipped",
         "shipped means put in a ship, an SS, so the rest goes in between those letters",
         "Tales of a hill that is shipped", "STORIES"),
        ("in spectacles, which look like OO", "ins([Bespectacled]OO, [bachelor]B)", "Bespectacled",
         "bespectacled means in spectacles, and a pair of round lenses looks like OO", "Bespectacled bachelor", "OBO")):
    check(f"{label}: unindicated to begin with", S.unindicated_ops(tree({"wp": wp, "notes": {words: note}}, clue)) == 1)
    a, changed = mended(wp, words, note, clue, answer)
    check(f"{label}: the note is mended", changed)
    check(f"{label}: no noIndicator finding is left", S.unindicated_ops(tree(a, clue)) == 0)
    check(f"{label}: the wp is as filed", a["wp"] == wp)
    check(f"{label}: a second mend changes nothing", not R.mend_wp(a, clue, answer, only=[R.IN_NOTE]))

# a container that truly has no indicator stays refused
for label, wp, words, note, clue, answer in (
        ("empty is not in", "ins([cups], [empty]O)", "empty", "empty means with nothing in, and nothing is O",
         "These empty cups", "COUPS"),
        ("the eater holds it", "ins([sow]SOW, [omnivorous]ALL)", "sow", "the female pig is written as it stands",
         "Like an omnivorous sow", "SALLOW"),
        ("the letters never named", "ins([buried]SOD, [United Nations]UN)", "buried",
         "buried means in the earth, so 'in', then a word for turf", "The noise that buried United Nations", "SOUND"),
        ("means put in, not in anything", "ins([caught]SS, [it]I)", "caught",
         "caught means put in, so SS goes round", "caught it", "SIS")):
    a, changed = mended(wp, words, note, clue, answer)
    check(f"{label}: left alone", not changed and a["notes"][words] == note)
    check(f"{label}: still refused", S.unindicated_ops(tree(a, clue)) == 1)

said = VW._route_warnings("1A", {"wordplay": tree({"wp": "ins([buried]SOD, [United Nations]UN)", "notes": {}},
                                                  "buried United Nations")})
said = next(w for w in said if S.NO_INDICATOR in w)
check("the container warning names the leaf and the note to write", '{"buried": "buried means in SOD"}' in said)
check("and the indicator form", "ins<that word>" in said)
rev = S.unindicated_hint(tree({"wp": "rev([collapse]KEEL)", "notes": {}}, "collapse"))
check("the reversal warning names the leaf and the note to write", '{"collapse": "collapse means KEEL back"}' in rev)
check("the note the reversal warning asks for passes",
      S.unindicated_ops(tree({"wp": "rev([collapse]KEEL)", "notes": {"collapse": "collapse means KEEL back"}},
                             "collapse")) == 0)

check("'no word to signal' declares an unsignalled anagram",
      bool(S._NO_SIGNAL.search("the same letters, again with no word to signal the shuffle")))

# an anagram the notes declare unsignalled keeps its fodder whole: cutting the N out would undeclare it
a = {"wp": "ana([amused] + [N])", "notes": {"N": S.NO_SIGNAL_NOTE}}
check("a declared unsignalled anagram is not cut by the model mends",
      not R.mend_wp(a, "Such a stony look amused N.", "MEDUSAN") and a["wp"] == "ana([amused] + [N])")

raise SystemExit(1 if fails else 0)
