#!/usr/bin/env python3
# Does tools/build_authored_puzzle.py refuse a hidden answer that sits inside one
# word or starts or ends on a word boundary, forwards or reversed, and pass one
# that crosses a space and begins and ends inside words? And does
# tools/validate_annotations.py refuse an annotation whose answer runs across a
# word break in its wordplay, or sits inside one word anywhere but the front,
# back or middle a deletion or selection keeps, when the type has no
# hidden_word and no block or indicator note calls it a coincidence?
#
#     python3 tests/test_hidden_edges.py
#
# "Some Che apparel is shoddy" starts CHEAP on the whole word "Che"; published
# setters almost never do that (2 of 2,578 forward hidden words start on a
# boundary, 2 end on one), so our own clues may not. "Osprey swallows victim"
# hides PREY inside one word; 267 of those published clues do that, and we don't.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import sys
import wordplay
from build_authored_puzzle import hidden_edge_errors

def verdict(text, answer, types=("hidden_word",), tree=None):
    # A file stores the wordplay tree; the check reads its type from
    # annotation.view(). A pure hidden word is hid() over the clue, under rev()
    # when it reads backwards.
    if tree is None:
        tree = {"op": "hidden", "parts": [{"words": text}]}
        if "reversal" in types:
            tree = {"op": "reversal", "parts": [tree]}
    entry = {"number": 1, "direction": "across", "solution": answer,
             "clue": {"text": text}, "annotation": {"wordplay": tree}}
    try:
        return not hidden_edge_errors({"entries": [entry]})
    except wordplay.WordplayError:
        return False    # letters the clue does not hide: the tree itself refuses it

REV = ("hidden_word", "reversal")
cases = [
    ("Some Che apparel is shoddy", "CHEAP", (), False),      # starts on "Che"
    ("Osprey swallows victim", "PREY", (), False),           # ends where "Osprey" does
    ("an apple a day", "PLEA", (), False),                   # ends on "a"
    ("Wise man holds up fingers", "NAMES", REV, False),      # reversed, ends on "man"
    ("Milan side buried in print errors", "INTER", (), True),
    ("Some quiche appetisers look tacky", "CHEAP", (), True),
    ("Ospreys swallow victim", "PREY", (), False),           # inside one word
    ("Milan side is in splinters", "INTER", (), False),      # inside one word
    ("Wise manager holds up fingers", "NAMES", REV, True),
    ("People, as ever, hide the magic word", "PLEASE", (), True),
    ("rejigging ham-fistedly", "GINGHAM", (), True),          # a hyphen joins one word
    ("left-wing", "TWIN", (), False),                        # ... so this is inside one
    ("a friend's cottage", "SCOT", (), True),                # the S is inside "friend's"
    ("no such letters here", "CHEAP", (), False),            # not hidden at all
]
fails = []
for text, answer, types, want in cases:
    got = verdict(text, answer, types or ("hidden_word",))
    if got != want:
        fails.append(f"{answer} in {text!r}: {'passed' if got else 'refused'}, "
                     f"want {'pass' if want else 'refusal'}")
# A clue that is not a pure hidden word is not this check's business.
if not verdict("Son leaves room for walk", "PACE",
               tree=wordplay.parse("del([room]SPACE, [Son]S)", "Son leaves room for walk")):
    fails.append("a deletion was judged as a hidden word")

for f in fails:
    print("  FAIL:", f)
if fails:
    sys.exit(1)
print(f"  ok: {len(cases)} hidden words judged on their edges")

import validate_annotations as v

def unmarked(clue, answer, types, definition, notes=(), blocks=()):
    ann = {"answer": answer, "type": list(types),
           "definitions": [{"text": definition, "at": clue.index(definition)}],
           "blocks": [{"clueFragment": clue, "gives": answer, "note": n} for n in notes]
                     + [{"clueFragment": f, "gives": g} for f, g in blocks]}
    errors = []
    v.check_unmarked_hidden_word("1A", ann, clue, errors)
    return errors

EGRET = "One likely to wade in after getting pushed around"
checks = [
    ("reversed, typed as a cryptic definition", 1,
     unmarked(EGRET, "EGRET", ["cryptic_definition"], "One likely to wade in")),
    ("reversed and typed", 0,
     unmarked(EGRET, "EGRET", ["hidden_word", "reversal"], "One likely to wade in")),
    ("inside the definition only", 0,
     unmarked(EGRET, "EGRET", ["cryptic_definition"], EGRET)),
    ("forwards, typed as a container", 1,
     unmarked("Soldier out in Egypt bears standard", "ROUTINE", ["container"], "standard")),
    ("a coincidence the note owns", 0,
     unmarked("Party food is cold, in short supply", "DISCO", ["charade"], "Party",
              ["the pieces sit side by side, a coincidence the setter does not signal"])),
    ("whole words are not hidden", 0,
     unmarked("It’s a revolution in sparkling wine", "ASTI", ["reversal"], "sparkling wine")),
    # Across words, a deletion clueing each word as a piece is not hiding it.
    ("pieces trimmed by a deletion", 0,
     unmarked("Imitate a pet with no tail", "APE", ["charade", "deletion"], "Imitate",
              blocks=[("a", "A"), ("pet", "PE")])),
    ("pieces, but no deletion", 1,
     unmarked("Imitate some of a pet", "APE", ["charade"], "Imitate",
              blocks=[("a", "A"), ("pet", "PE")])),
    # Inside one word: a deletion or selection keeps a front, back or middle;
    # anywhere else the run is hidden.
    ("inside one word, typed as a selection", 1,
     unmarked("Some photoshopping rubbish", "TOSH", ["letter_selection"], "rubbish")),
    ("inside one word, reversed", 1,
     unmarked("Set down, coming back in sundials", "LAID", ["letter_selection"], "Set down")),
    ("inside one word, typed", 0,
     unmarked("Some photoshopping rubbish", "TOSH", ["hidden_word"], "rubbish")),
    ("the heart of one word", 0,
     unmarked("At heart, Photoshop's rubbish", "TOSH", ["letter_selection"], "rubbish")),
    ("one word stripped", 0,
     unmarked("Sexpot stripped for show", "EXPO", ["deletion"], "show")),
    ("the front of one word, curtailed", 0,
     unmarked("Signal disapproval when boozing loses its sparkle", "BOO", ["deletion"],
              "Signal disapproval")),
    ("the front of one word, but no deletion", 1,
     unmarked("Decrease: some pressure concerning steam ship?", "PRESS", ["charade"], "Decrease")),
    ("inside one word, a coincidence the note owns", 0,
     unmarked("Pitch from Hollywood A-lister starting late", "TAR", ["deletion"], "Pitch",
              ["the letters sitting inside starting are a coincidence"])),
    ("anagram of a whole word beside a link word", 0,
     unmarked("Fit tap that turns", "APT", ["anagram"], "Fit",
              blocks=[("tap", "APT")])),
    ("anagram of a whole word, the run reversed across the join", 0,
     unmarked("Swarming to put the fire out", "RIFE", ["anagram"], "Swarming",
              blocks=[("fire", "RIFE")])),
    ("deletion stripping a clued SHAM off Saw Fulham", 0,
     unmarked("Saw Fulham without pretence as frightfully impressive", "AWFUL",
              ["deletion"], "frightfully impressive",
              blocks=[("pretence", "SHAM"), ("Saw Fulham", "SAWFULHAM")])),
    ("deletion, but no block gives the stripped ends", 1,
     unmarked("Frightfully impressive seen in Saw Fulham without pretence", "AWFUL",
              ["deletion"], "Frightfully impressive",
              blocks=[("Saw Fulham", "SAWFULHAM")])),
    ("a possessive is a whole word", 0,
     unmarked("Kramer's taken aback, giving notice", "REMARK", ["reversal"], "notice")),
]
# The wordplay that is there makes the run: no hidden_word, and no note is needed. Each tree is the
# located tree annotation.view hands the check; a leaf sits under the op it is a part of.
def treed(clue, answer, types, definition, tree):
    def loc(n):
        n = dict(n)
        if "words" in n and "at" not in n:
            n["at"] = clue.index(n["words"])
        n["indicators"] = [{**i, "at": clue.index(i["text"])} for i in n.get("indicators") or []]
        if not n["indicators"]:
            del n["indicators"]
        if "parts" in n:
            n["parts"] = [loc(p) for p in n["parts"]]
        return n
    ann = {"answer": answer, "type": list(types), "wordplay": loc(tree),
           "definitions": [{"text": definition, "at": clue.index(definition)}], "blocks": []}
    errors = []
    v.check_unmarked_hidden_word("1A", ann, clue, errors)
    return errors

def leaf(words, gives=None):
    return {"words": words, **({"gives": gives} if gives else {})}

checks += [
    ("times-29715 ANODYNE: deletion leftover of a reversed leaf", 0,
     treed("Missing early Democrat and Liberal days, deny Donald returning is dull", "ANODYNE",
           ["deletion", "reversal", "charade"], "dull",
           {"op": "deletion", "indicators": [{"text": "Missing early"}], "parts": [
               {"op": "reversal", "indicators": [{"text": "returning"}], "parts": [leaf("deny Donald")]},
               {"op": "charade", "parts": [leaf("Democrat", "D"), leaf("Liberal", "L"), leaf("days", "D")]}]})),
    ("quiptic-1366 CHINA: a charade of CH + IN + A", 0,
     treed("Church in America or another country", "CHINA", ["charade"], "another country",
           {"op": "charade", "parts": [leaf("Church", "CH"), leaf("in"), leaf("America", "A")]})),
    ("times-29671 EMO: the run sits inside the reversal indicator", 0,
     treed("Music from Cockney's place of origin making a comeback", "EMO", ["reversal", "deletion"], "Music",
           {"op": "reversal", "indicators": [{"text": "making a comeback"}], "parts": [
               {"op": "deletion", "indicators": [{"text": "Cockney's"}],
                "parts": [leaf("place of origin", "HOME"), {"gives": "H"}]}]})),
    ("timesquick-3430 ETNA: the run sits inside the selection indicator", 0,
     treed("Smoker from the south wanted to get naked", "ETNA", ["reversal", "letter_selection"], "Smoker",
           {"op": "reversal", "indicators": [{"text": "from the south"}], "parts": [
               {"op": "middle", "indicators": [{"text": "to get naked"}], "parts": [leaf("wanted")]}]})),
    ("cryptic-29837 INCA: IN + CA", 0,
     treed("One-time Quechua speaker in California", "INCA", ["charade"], "One-time Quechua speaker",
           {"op": "charade", "parts": [leaf("in"), leaf("California", "CA")]})),
    ("timesquick-3025 OWN: inside an indicator word", 0,
     treed("Have now to get head down", "OWN", ["cycling"], "Have",
           {"op": "cycling", "indicators": [{"text": "to get head down"}], "parts": [leaf("now")]})),
    ("a charade whose pieces do not cover the run is still hidden", 1,
     treed("Standard found in soldier out in Egypt", "ROUTINE", ["charade"], "Standard",
           {"op": "charade", "parts": [leaf("soldier", "RO"), leaf("Egypt", "UTINE")]})),
    ("a tree with the run in one leaf and no op above it is still hidden", 1,
     treed("Standard found in soldier out in Egypt", "ROUTINE", ["container"], "Standard",
           {"words": "soldier out in Egypt", "gives": "ROUTINE"})),
    # The rule is one: a run is refused only when an unjobbed hiding indicator stands beside it.
    ("a coincidence with no hiding word beside it passes (HIT in 'with it')", 0,
     treed("Strike husband getting with it", "HIT", ["charade"], "Strike",
           {"op": "charade", "parts": [leaf("husband", "H"), leaf("it", "IT")]})),
    ("a whole charade under a reversal passes (CON, 'no Conservative' reversed)", 0,
     treed("Trickster backed no Conservative", "CON", ["reversal", "charade"], "Trickster",
           {"op": "reversal", "indicators": [{"text": "backed"}],
            "parts": [{"op": "charade", "parts": [leaf("no", "NO"), leaf("Conservative", "C")]}]})),
    ("the same run with an unjobbed 'some' beside it is refused", 1,
     treed("Some no Conservative, trickster", "CON", ["charade"], "trickster",
           {"op": "charade", "parts": [leaf("no", "NO"), leaf("Conservative", "C")]})),
    # A hiding word beside the run refuses it only when the hidden reading accounts for the whole clue:
    # a clue word the filed wordplay uses (a leaf, an indicator) outside the definition, run and signal
    # belongs to another device, so the run is a coincidence.
    ("cryptic-29430 BILL: 'Over' reverses and the pound figure is LLI", 0,
     treed("Over \u00a3501 billion in account?", "BILL", ["reversal", "charade"], "account",
           {"op": "reversal", "indicators": [{"text": "Over"}], "parts": [
               {"op": "charade", "parts": [leaf("\u00a3501", "LLI"), leaf("billion", "B")]}]})),
    ("independent-11801 WAY: W + AY", 0,
     treed("Wife always shows style", "WAY", ["charade"], "style",
           {"op": "charade", "parts": [leaf("Wife", "W"), leaf("always", "AY")]})),
    ("indysunday-1303 MERE: METRE less its T", 0,
     treed("Measure piece of tile removed from lake", "MERE", ["deletion"], "lake",
           {"op": "deletion", "indicators": [{"text": "piece of tile removed"}],
            "parts": [leaf("Measure", "METRE"), {"gives": "T"}]})),
    # "in" right after the run is a link ("Tree leaves in ..."), not a hiding signal; before the run, or any
    # other signal after it, still refuses.
    ("'in' after the run is a link, not a signal", 0,
     treed("Style always in motion", "WAY", ["charade"], "Style",
           {"op": "charade", "parts": [leaf("always", "WAY")]})),
    ("'in' before the run still signals hiding", 1,
     treed("Style in always motion", "WAY", ["charade"], "Style",
           {"op": "charade", "parts": [leaf("always", "WAY")]})),
    ("'some' after the run still signals hiding", 1,
     treed("Style always some motion", "WAY", ["charade"], "Style",
           {"op": "charade", "parts": [leaf("always", "WAY")]})),
]

bad = [f"{name}: {len(errs)} errors, want {want} {errs}" for name, want, errs in checks
       if len(errs) != want]
for f in bad:
    print("  FAIL:", f)
if bad:
    sys.exit(1)
print(f"  ok: {len(checks)} unmarked hidden words judged")
