#!/usr/bin/env python3
# A definition's `at` is computed from its text by the rules in
# tools/definitions.py, refused where they leave it ambiguous, and checked by
# validate_annotations against the clue; a definitionFit that reads the
# definition back is refused.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import definitions as D
import puzzle_schema
import validate_annotations as v

fails = 0
def check(name, want, got):
    global fails
    ok = want == got
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")

def at(clue, *texts):
    return [d["at"] for d in D.place([{"text": t} for t in texts], clue)]

check("once", [4], at("Big cat", "cat"))
check("whole words: not inside Part", [23], at("Part of medicine man’s art", "art"))
check("the enumeration is not in the text", [0], at("4, whichever way you look at it!", "4"))
check("at an end: last of two", [41], at("Speak about Irish city, but not northern city", "city"))
check("at an end: first of two", [0], at("Down, as in Watership Down?", "Down, as"))
check("no overlap with the other definition, in clue order", [0, 6],
      at("Down, as in Watership Down?", "Down", "as in Watership Down?"))
check("a given `at` that points at its text is kept", [22],
      [d["at"] for d in D.place([{"text": "Down", "at": 22}], "Down, as in Watership Down?")])
check("a wrong `at` is recomputed", [4],
      [d["at"] for d in D.place([{"text": "cat", "at": 1}], "Big cat")])
check("straight quotes typed for curly ones take the clue's spelling", ["Don\u2019t panic"],
      [d["text"] for d in D.place([{"text": "Don't panic"}], "Don\u2019t panic \u2014 and don\u2019t shave!")])
check("note is kept", "why", D.place([{"text": "cat", "note": "why"}], "Big cat")[0]["note"])

def refused(clue, *texts):
    try:
        D.place([{"text": t} for t in texts], clue)
    except ValueError as err:
        return str(err)
    return None
check("both ends is ambiguous", True, "occurs 3 times" in (refused("up and up and up", "up") or ""))
check("not in the clue", True, "not in the clue" in (refused("Big cat", "dog") or ""))
check("a copied enumeration is dropped from the definition", [0],
      at("In which (hint) you will find a clue", "In which (hint) you will find a clue (5,8)"))
check("a copied hyphenated enumeration is dropped", [4], at("Big cat", "cat (2-3, 4)"))
check("an enumeration-only difference does not hide a missing word", True,
      "not in the clue" in (refused("Big cat", "dog (3)") or ""))
# A blank clue (an OCR read left it empty) carrying an annotation's definition is left alone, not a crash.
blank = {"id": "times-1", "entries": [{"number": 22, "direction": "down", "clue": {"text": "", "enumeration": "4"},
                                       "annotation": {"definitions": [{"text": "x"}]}}]}
check("place_puzzle: a blank clue's definitions are left as they are", [{"text": "x"}],
      D.place_puzzle(blank)["entries"][0]["annotation"]["definitions"])

# set_clue_text: the one way a stored clue's text changes; offsets follow it.
def held(text, *defs, italics=None):
    clue = {"text": text, "enumeration": "4"}
    if italics:
        clue["italics"] = italics
    return {"clue": clue, "annotation": {"definitions": [dict(d) for d in defs]}}

h = held("Beforedance, cat", {"text": "cat", "at": 13}, {"text": "dance", "at": 6}, italics=[{"at": 13, "length": 3}])
check("set_clue_text: reports a change", True, D.set_clue_text(h, "Before dance, cat", "t-1 1-across"))
check("set_clue_text: the text is set", "Before dance, cat", h["clue"]["text"])
check("set_clue_text: every `at` is placed again, in clue order", [7, 14], [d["at"] for d in h["annotation"]["definitions"]])
check("set_clue_text: italics follow their words", [{"at": 14, "length": 3}], h["clue"]["italics"])
check("set_clue_text: the same text changes nothing", False, D.set_clue_text(h, "Before dance, cat"))
dashed = {"clue": {"text": "one will succeed"}}
D.set_clue_text(dashed, "Man joining tax collectors - one will succeed")
check("set_clue_text: a spaced hyphen is stored as the house dash", "Man joining tax collectors \u2014 one will succeed", dashed["clue"]["text"])
h = held("Big cat", {"text": "cat", "at": 4})
try:
    D.set_clue_text(h, "Big dog", "t-1 2-down")
    err = ""
except ValueError as e:
    err = str(e)
check("set_clue_text: a lost definition is refused, naming the clue", True, err.startswith("t-1 2-down:") and "not in the clue" in err)
check("set_clue_text: nothing changed after a refusal", ("Big cat", 4), (h["clue"]["text"], h["annotation"]["definitions"][0]["at"]))

# A moved `at` is written where the schema has it (text, at, meaning), not after the other keys
# (independent-551, 1128, 1644, 2922: puzzle_schema.order() refused them after a mend).
h = held("Big cat", {"text": "cat", "at": 4, "meaning": "a feline"})
D.set_clue_text(h, "Big black cat", "t-1 3-down")
check("set_clue_text: a re-placed definition keeps the schema's key order",
      ["text", "at", "meaning"], list(h["annotation"]["definitions"][0]))
check("place: the keys come back in the schema's order, `at` filled where it was missing",
      ["text", "at", "meaning"], list(D.place([{"text": "cat", "meaning": "a feline"}], "Big cat")[0]))
check("place: a note is ordered the same way", ["text", "at", "note"],
      list(D.place([{"text": "cat", "note": "n", "at": 4}], "Big cat")[0]))

# features.misdirectedWord quotes the clue: a mend that no longer holds the word drops it
# (independent-1644 3-down: "handers" run into "backhanders").
def featured(text, word):
    h = held(text, {"text": "Such as clean", "at": 0})
    h["annotation"]["features"] = {"aptDefinition": False, "joke": "pun", "misdirectedWord": word}
    return h

h = featured("Such as clean handers", "handers")
D.set_clue_text(h, "Such as clean dishes for backhanders", "t-1 3-down")
check("set_clue_text: a misdirectedWord the new text lacks is dropped",
      {"aptDefinition": False, "joke": "pun"}, h["annotation"]["features"])
h = featured("Such as clean handers", "clean")
D.set_clue_text(h, "Such as clean dishes for backhanders", "t-1 3-down")
check("set_clue_text: a misdirectedWord the new text holds is kept", "clean", h["annotation"]["features"]["misdirectedWord"])
check("drop_unheld_misdirected_word: an annotation with no features is left", False,
      D.drop_unheld_misdirected_word({"definitions": []}, "Big cat"))

# Wordplay spans follow the text too (timesjumbo-1062 27-down: a reread added " — ").
def anagram_held(text, ind_at, route2=False):
    ann = {"definitions": [{"text": "it'll lead to disaster", "at": max(0, text.find("it'll"))}],
           "wordplay": {"op": "anagram", "indicators": [{"text": "possibly", "at": ind_at}],
                        "parts": [{"words": "Circus lion loose", "at": 0}]}}
    if route2:
        ann["alsoWordplay"] = [{"op": "anagram", "indicators": [{"text": "loose", "at": 12}],
                                "parts": [{"words": "Circus lion", "at": 0}]}]
    return {"clue": {"text": text, "enumeration": "9,6"}, "annotation": ann}

h = anagram_held("Circus lion loose possibly, it'll lead to disaster", 18, route2=True)
D.set_clue_text(h, "Circus lion loose — possibly, it'll lead to disaster", "t-1 27-down")
w = h["annotation"]["wordplay"]
check("set_clue_text: a wordplay indicator's `at` follows its words", 20, w["indicators"][0]["at"])
check("set_clue_text: a part's `at` stays on its words", 0, w["parts"][0]["at"])
check("set_clue_text: an alsoWordplay indicator follows too", 12, h["annotation"]["alsoWordplay"][0]["indicators"][0]["at"])
h = anagram_held("loose cat, loose dog possibly", 0)
h["annotation"]["wordplay"]["indicators"][0] = {"text": "loose", "at": 11}
h["annotation"]["definitions"] = []
D.set_clue_text(h, "loose cat, a loose dog possibly", "t-1")
check("set_clue_text: a repeated word keeps the copy it was on", 13, h["annotation"]["wordplay"]["indicators"][0]["at"])
h = anagram_held("Circus lion loose possibly, it'll lead to disaster", 18)
before = (h["clue"]["text"], h["annotation"]["wordplay"]["indicators"][0]["at"])
try:
    D.set_clue_text(h, "Circus lion loose maybe, it'll lead to disaster", "t-1 27-down")
    err = ""
except ValueError as e:
    err = str(e)
check("set_clue_text: a lost indicator is refused, naming the clue", True, err.startswith("t-1 27-down:") and "'possibly'" in err)
check("set_clue_text: nothing changed after that refusal", before, (h["clue"]["text"], h["annotation"]["wordplay"]["indicators"][0]["at"]))
old = {"entries": [{"number": 27, "direction": "down", **anagram_held("Circus lion loose possibly, it'll lead to disaster", 18)}]}
new = {"entries": [{"number": 27, "direction": "down", **anagram_held("Circus lion loose — possibly, it'll lead to disaster", 18)}]}
new["entries"][0]["annotation"]["definitions"] = old["entries"][0]["annotation"]["definitions"]
check("carry_changed_texts: a kept annotation follows a reread's new text", 20,
      D.carry_changed_texts(old, new)["entries"][0]["annotation"]["wordplay"]["indicators"][0]["at"])

def errors(defs, pid="t-1"):
    puzzle = {"id": pid, "entries": [{"number": 1, "direction": "across",
              "clue": {"text": "Changes colour", "enumeration": "9"}, "solution": "TURNSTONE",
              "annotation": {"type": ["charade"], "answer": "TURNSTONE", "explanation": {"walkthrough": "w"},
                             "definitions": defs, "assembly": {"pieces": ["TURNS", "TONE"]},
                             "blocks": [{"clueFragment": "Changes", "gives": "TURNS"},
                                        {"clueFragment": "colour", "gives": "TONE"}]}}]}
    return [e for e in v.validate_puzzle(puzzle_schema.order(puzzle))[1] if "definition" in e]
check("validator: `at` on its text", [], errors([{"text": "Changes", "at": 0}]))
check("validator: `at` off its text", True,
      any("is not at 3" in e for e in errors([{"text": "Changes", "at": 3}])))

def asterisk_refused(text, pid):
    return any("only an asterisk" in e for e in errors([{"text": text}, {"text": "Changes", "at": 0}], pid))
check("validator: an Azed competition light's asterisk is no definition", True, asterisk_refused("*", "azed-2157"))
check("validator: a themed puzzle's asterisk may be one", False, asterisk_refused("*", "cryptic-24641"))
check("validator: a word is", False, asterisk_refused("colour", "azed-2157"))

def thin_errors(answer, definition, fit):
    errs = []
    v.check_definition_fit("1A", {"answer": answer, "definitions": [{"text": definition}],
                                  "explanation": {"definitionFit": fit}}, errs, [])
    return [e for e in errs if "too thin" in e]
check("definitionFit: a short example sentence is not thin", [],
      thin_errors("DORA", "Girl", "Dora is a girl's name."))
check("definitionFit: a short synonym with a new word is not thin", [],
      thin_errors("IRE", "Anger", "Ire is anger or fury."))
check("definitionFit: a fragment is still thin", 1, len(thin_errors("DORA", "Girl", "A name.")))

def fit_errors(answer, definition, fit):
    errs = []
    v.check_definition_fit("1A", {"answer": answer, "definitions": [{"text": definition}],
                                  "explanation": {"definitionFit": fit}}, errs, [])
    return [e for e in errs if "restates" in e]
check("definitionFit: one word beyond definition and answer is an explanation", [],
      fit_errors("CARDIFF", "City", "Cardiff is the capital city of Wales."))
check("definitionFit: a plain synonym with a gloss passes", [],
      fit_errors("SIP", "take a drink", "To sip is to drink in small mouthfuls."))
check("definitionFit: the definition read back is refused", 1,
      len(fit_errors("LION CUB", "young animal", "A lion cub is the young of a lion, so it is a young animal.")))
check("definitionFit: the army ant is refused", 1,
      len(fit_errors("CRAWLER", "army ant", "An army ant is a crawler, as it is.")))

# respell: the clue's own characters for the same run of clue words, from the
# failing first checks of headless annotate runs.
check("respell: a typed apostrophe", "we’re", D.respell("we're", "about certain we’re not"))
check("respell: case", "type of shirt", D.respell("Type of shirt", "Hung out type of shirt with"))
check("respell: a doubled space", "Spanish  port", D.respell("Spanish port", "Spanish  port-sour blend"))
check("respell: a comma the clue lacks", "that Parisian",
      D.respell("that, Parisian", "Fashionably petite and fit one, that Parisian"))
check("respell: a hyphen for a space", "brick-carrier", D.respell("brick carrier", "Strange brick-carrier"))
check("respell: case and quotes together", "One’s handle in one’s hand?",
      D.respell("ONE'S HANDLE in one’s hand?", "One’s handle in one’s hand?"))
check("respell: closing marks the clue prints are kept", "Make.it eight thousand,",
      D.respell("Make it eight thousand,", "Make.it eight thousand, say"))
check("respell: verbatim stays", "a cat", D.respell("a cat", "a cat sat"))
check("respell: other words stay", "a step", D.respell("a step", "Take a revolutionary step"))
check("respell: inside a word is no match", "Ate", D.respell("Ate", "Caterpillar"))
check("respell: two different spellings stay", "THE", D.respell("THE", "The cat and the dog"))

# verbatim_hint says what to write for each way a fragment misses its clue.
check("hint: the clue's spelling", True,
      "spells it 'Mammal’s'" in v.verbatim_hint("Mammal's", "Mammal’s covering"))
check("hint: the words skipped", True,
      "prints 'revolutionary' between them" in v.verbatim_hint("a step", "Take a revolutionary step in"))
check("hint: an ellipsis is a skip", True,
      "'out of the wood'" in v.verbatim_hint("Not ... say", "Not out of the wood say"))
check("hint: a misread word names printedClue", True,
      "'iumbled' where this has 'jumbled'" in v.verbatim_hint("jumbled crowd", "Very hot iumbled crowd")
      and "printedClue" in v.verbatim_hint("jumbled crowd", "Very hot iumbled crowd"))
check("hint: unrelated words get the plain rule", True,
      "character for character" in v.verbatim_hint("horserace", "Spectators see chap"))
def _refusal(text, clue):
    try:
        D.place([{"text": text}], clue)
    except ValueError as err:
        return str(err)
    return ""


_msg = _refusal("a comic strip hero", "a comic I strip hero")
check("refusal names the nearest clue span and asks for printedClue", True,
      "nearest words in the clue are 'a comic I strip hero'" in _msg and "printedClue" in _msg)
check("refusal with no near span stays plain", True, "nearest words" not in _refusal("zebra crossing", "a comic I strip hero"))
check("nearest_span: a word the scan inserted is spanned", "killed while I hunting",
      D.nearest_span("killed while hunting", "Sold killed while I hunting"))
if fails:
    raise SystemExit(fails)
print("all definition placement checks passed")
