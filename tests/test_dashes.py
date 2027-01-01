#!/usr/bin/env python3
# A dash between words is stored " — " and an ellipsis "…" (tools/dashes.py),
# whatever the source spelt; hyphens, blanks and a continued clue's leader
# stay; every offset into the clue moves with the text; the write gate refuses
# any other spelling.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
import dashes
import puzzle_integrity
from _check import want_got_args as check, fails

CASES = [
    # A dash between words, in any spelling.
    ("spaced hyphen", "Beer - or punch", "Beer — or punch"),
    ("spaced en", "Classic film – when Jack is dropped", "Classic film — when Jack is dropped"),
    ("house em stays", "Comb for sale — two pounds off", "Comb for sale — two pounds off"),
    ("double hyphen", "Bowler seen at Dover -- and at Boulogne", "Bowler seen at Dover — and at Boulogne"),
    ("triple hyphen", "nude review --- it's not customary", "nude review — it's not customary"),
    ("closed-up em (a book's)", "Job settled—stamp not required", "Job settled — stamp not required"),
    ("em before a quote", "Out—'now'", "Out — 'now'"),
    ("em after a quote", "'Firm has sacked man' – journalist's", "'Firm has sacked man' — journalist's"),
    ("half-spaced em", "One man is on shiftwork— showed distress", "One man is on shiftwork — showed distress"),
    ("half-spaced double hyphen", "not short of part --of a bridle", "not short of part — of a bridle"),
    ("spaced minus", "One − volume", "One — volume"),
    ("horizontal bar", "snakes ― these better?", "snakes — these better?"),
    ("two in one clue", "Least fine - or finest - way inside", "Least fine — or finest — way inside"),
    # Left alone.
    ("hyphen in a word", "Press-cutting a 20-look", "Press-cutting a 20-look"),
    ("hyphen broken at a line end", "the swings and rounda- bouts", "the swings and rounda- bouts"),
    ("hyphen closed on its word", "a pot -boiler?", "a pot -boiler?"),
    ("closed-up en: a compound", "a so–and–so", "a so–and–so"),
    ("closed-up en: a range", "5–10 strings", "5–10 strings"),
    ("closed-up double hyphen", "however--then", "however--then"),
    ("blank before a citation", "pamper'd Jades of - (2 Hen. IV)", "pamper'd Jades of - (2 Hen. IV)"),
    ("blank before a mark", 'Cry "—! and let slip"', 'Cry "—! and let slip"'),
    ("blank, long rule", "Young Lochinvar came \"to —— at our 23\"", "Young Lochinvar came \"to —— at our 23\""),
    ("blank, mixed rule", "or pins, if ———-", "or pins, if ———-"),
    ("blank, run of hyphens", 'down to a ---- sea', 'down to a ---- sea'),
    ("blank closed on its closing quote", '"Pretty-dimpled boys, like smiling --" (A & C)',
     '"Pretty-dimpled boys, like smiling --" (A & C)'),
    ("blank closed on its opening quote", "'—rank and gross in nature'", "'—rank and gross in nature'"),
    ("blank after an opening quote", '"— \'e \'asn\'t adapted"', '"— \'e \'asn\'t adapted"'),
    ("bowdlerised word ending", "or cut back? —k off!", "or cut back? —k off!"),
    ("nbsp before a hyphen", "finishing early\xa0- order staff", "finishing early — order staff"),
    ("bowdlerised word", "Perhaps Athens regime'll b-- off!", "Perhaps Athens regime'll b-- off!"),
    ("bowdlerised word, em", "I am after b— spicy stuff", "I am after b— spicy stuff"),
    ("stammer", "I—I can't say", "I—I can't say"),
    ("blank printed as the house dash", "Thus — doth make", "Thus — doth make"),
    ("leader dash", "— and 5", "— and 5"),
    ("trailer dash", "See 7 —", "See 7 —"),
    ("leader hyphen", "- 7 Wrongly report", "- 7 Wrongly report"),
    # Ellipses.
    ("three stops", "Bar open to gin...", "Bar open to gin…"),
    ("leader stops", "... and came to a conclusion", "… and came to a conclusion"),
    ("spaced stops", "I . . . I . . . imbeciles", "I … I … imbeciles"),
    ("four stops", "In the temple....", "In the temple…"),
    ("the character stays", "Bringing up a child causes …", "Bringing up a child causes …"),
    ("two stops are a speck", "Pope goes quietly on row ..", "Pope goes quietly on row .."),
    ("blank before an ellipsis", "Soap and -- ... more", "Soap and -- … more"),
    ("empty", "", ""),
]
for name, given, want in CASES:
    check(name, want, dashes.normal(given))
    check(f"{name}: a fixed point", want, dashes.normal(want))

text = "Job settled—stamp not ... required"
new, at = dashes.mapped(text)
check("the offset map is one longer than the text", len(text) + 1, len(at))
check("an offset after the change moves by its growth", new.index("stamp"), at[text.index("stamp")])
check("an offset before it stays", 4, at[4])
check("the text's end maps to the new end", len(new), at[len(text)])

entry = {
    "number": 1, "direction": "across",
    "clue": {"text": "Job settled—stamp not ... required", "italics": [{"at": 12, "length": 5}],
             "asPrinted": ["settled—stamp"]},
    "annotation": {
        "definitions": [{"text": "stamp not", "at": 12}, {"text": "not ... required", "at": 18}],
        "wordplay": {"op": "charade", "indicators": [{"text": "settled—stamp"}],
                     "parts": [{"words": "... required"}]},
        "hiddenLetter": {"kind": "clue", "letter": "r", "at": 26},
    },
}
puzzle = {"id": "t-1", "entries": [entry]}
before = copy.deepcopy(puzzle)
out = dashes.normalise(puzzle)
check("normalise leaves the caller's puzzle as it was", before, puzzle)
e = out["entries"][0]
t = e["clue"]["text"]
check("the clue is normalised", "Job settled — stamp not … required", t)
it = e["clue"]["italics"][0]
check("italics move with the text", "stamp", t[it["at"]:it["at"] + it["length"]])
for d in e["annotation"]["definitions"]:
    check(f"definition {d['text']!r} is where its at says", d["text"], t[d["at"]:d["at"] + len(d["text"])])
check("a definition across the ellipsis is the new clue's words", "not … required",
      e["annotation"]["definitions"][1]["text"])
check("an indicator across the dash is the new clue's words", "settled — stamp",
      e["annotation"]["wordplay"]["indicators"][0]["text"])
check("a leaf's words follow the ellipsis", "… required", e["annotation"]["wordplay"]["parts"][0]["words"])
check("hiddenLetter still points at its letter", "r", t[e["annotation"]["hiddenLetter"]["at"]])
check("asPrinted keeps only tokens of the new text", ["settled", "stamp"], e["clue"]["asPrinted"])
flags = []
puzzle_integrity.check_annotation_quotes(out, flags)
check("every quoted phrase is still in the clue (no QUOTE)", [], flags)
check("a normal puzzle is returned as itself", True, dashes.normalise(out) is out)

flags = []
puzzle_integrity.check_dashes(puzzle, flags)
check("DASH flags a clue spelt another way", ["DASH"], [f[0] for f in flags])
flags = []
puzzle_integrity.check_dashes(out, flags)
check("mirror: the normalised clue passes", [], flags)
check("DASH is in the summary list", True, "DASH" in puzzle_integrity.FLAGS)

record = {"clues": {"across": [{"clue": {"text": "Beer - or punch..."}}], "down": []}}
check("clues-only records are normalised too", "Beer — or punch…",
      dashes.normalise_clues_only(record)["clues"]["across"][0]["clue"]["text"])

import enumeration

# A number puzzle's dash between two terms is a minus; between words it stays.
for text in ("C\u00b2 \u2014 D\u00b2", "E \u2014 \u221a(F + 1)", "(h\u00b2 \u2014 d\u00b2) + 1", "100 \u2014 23 (3)", "15A \u2014 40A",
             "(D+400)\u00b2\u2014U\u00b2=U\u00b2 \u2014 D\u00b2", "H\u00b2 \u2014 DE", "q\u00b3 \u2014 gi", "SS \u2014 GS", "PEP + CAB \u2014 COB + BEE"):
    want = text.replace(" \u2014 ", "\u2014").replace("\u2014", " \u2212 ")
    got = dashes.normalise({"id": "t-7", "numeric": True, "entries": [{"clue": {"text": text}}]})
    check(f"between terms, a minus: {text}", want, got["entries"][0]["clue"]["text"])
for text in ("2D \u2014 a square", "Square \u2014 a multiple of D", "Deadly sins \u2014 how many? Think;", "H \u2014 BOMB",
             "DEAD \u2014 LEVEL", "8ac \u2014 8dn", "Numbers (4) \u2014 5 of them", "Take these marbles \u2014 DN"):
    got = dashes.normalise({"id": "t-8", "numeric": True, "entries": [{"clue": {"text": text}}]})
    check(f"between words, a dash: {text}", text, got["entries"][0]["clue"]["text"])

# A number puzzle's minus, closed up or in a loose clue (Listener 1377); a loose clue's other dashes stay.
got = dashes.normalise({"id": "t-6", "numeric": True, "entries": [],
                        "offGrid": [{"clue": {"text": "H+D\u2014K"}}, {"clue": {"text": "From P/3 To A \u2014 b Fare - 2."}}]})
check("numeric offGrid: minus signs", ["H+D \u2212 K", "From P/3 To A \u2212 b Fare - 2."],
      [l["clue"]["text"] for l in got["offGrid"]])
flags = []
puzzle_integrity.check_dashes({"id": "t-6", "numeric": True, "offGrid": [{"clue": {"text": "D\u2014K"}}]}, flags)
check("DASH flags a loose clue's dash for a minus", ["DASH"], [f[0] for f in flags])

# A mark the print has as a word of its own stays in asPrinted through a rewrite (Listener 1555's braces).
e = {"clue": {"text": "f { a.g − 3 } + g  say", "asPrinted": ["{", "}", "−", "g"]}}
enumeration.collapse_entry_spaces(e)
check("asPrinted keeps the marks still in the clue", ["{", "}", "−", "g"], e["clue"]["asPrinted"])

# Annotation fields quote the clue, and spell its dashes and ellipses as it does.
import apply_annotations
import definitions

def fresh(text, ann):
    return {"id": "t-2", "entries": [{"number": 4, "direction": "down", "clue": {"text": text}, "annotation": ann}]}

# The spaced " - " is the dash, not the hyphen inside "Non-U".
old = fresh("Non-U eats, the first - they go", {
    "definitions": [{"text": "they go", "at": 24}],
    "wordplay": {"op": "deletion", "indicators": [{"text": "Non-U"}],
                 "parts": [{"words": "the first"}, {"words": "eats,"}]},
})
e = dashes.normalise(old)["entries"][0]
check("the spaced dash is the house dash", "Non-U eats, the first — they go", e["clue"]["text"])
check("the hyphenated indicator stays", "Non-U", e["annotation"]["wordplay"]["indicators"][0]["text"])
d = e["annotation"]["definitions"][0]
check("the definition still sits at its at", "they go", e["clue"]["text"][d["at"]:d["at"] + 7])
check("enumeration.find_words skips a hyphen inside a word", 15, enumeration.find_words("Non-U eats, ab - c", "-"))
check("find_words falls back to the first copy", 3, enumeration.find_words("Non-U", "-"))

# A clue already stored right with its annotation left behind is mended by a re-run.
ANN_CASES = [
    # (what, annotation with the stale quote, where to read it, clue, want)
    # The quotes are the definitions and the wordplay tree's indicators and
    # leaf words; link words, blocks and assembly are derived, not stored.
    ("definition across an ellipsis", {"definitions": [{"text": "not ... required"}]},
     lambda a: a["definitions"][0]["text"], "Job not … required", "not … required"),
    ("wordplay indicator across a dash",
     {"wordplay": {"op": "anagram", "indicators": [{"text": "settled - stamp"}], "parts": [{"words": "Job"}]}},
     lambda a: a["wordplay"]["indicators"][0]["text"], "Job settled — stamp not", "settled — stamp"),
    ("wordplay indicator across an en dash",
     {"wordplay": {"op": "anagram", "indicators": [{"text": "ox – it"}], "parts": [{"words": "devil"}]}},
     lambda a: a["wordplay"]["indicators"][0]["text"], "Large ox — it's a devil", "ox — it"),
    ("leaf words with stops", {"wordplay": {"op": "charade", "parts": [{"words": "gin..."}]}},
     lambda a: a["wordplay"]["parts"][0]["words"], "Bar open to gin…", "gin…"),
    ("leaf words across a dash", {"wordplay": {"op": "anagram", "parts": [{"words": "ox - it"}]}},
     lambda a: a["wordplay"]["parts"][0]["words"], "Large ox — it's a devil", "ox — it"),
    ("leaf words across a double hyphen", {"wordplay": {"op": "charade", "parts": [{"words": "all-round -- one"}]}},
     lambda a: a["wordplay"]["parts"][0]["words"], "Good artist all-round — one with drawing ability", "all-round — one"),
    ("misdirected word", {"features": {"misdirectedWord": "devil..."}}, lambda a: a["features"]["misdirectedWord"],
     "Large ox — it's a devil…", "devil…"),
]
for what, ann, get, text, want in ANN_CASES:
    pz = fresh(text, ann)
    flags = []
    puzzle_integrity.check_dashes(pz, flags)
    check(f"{what}: DASH flags the stale quote", ["DASH"], [f[0] for f in flags])
    out = dashes.normalise(pz)
    check(f"{what}: normalise mends it though the clue was right", want, get(out["entries"][0]["annotation"]))
    check(f"{what}: the clue is untouched", text, out["entries"][0]["clue"]["text"])
    flags = []
    puzzle_integrity.check_dashes(out, flags)
    check(f"{what}: mirror, the mended puzzle passes DASH", [], flags)
    check(f"{what}: a mended puzzle is returned as itself", True, dashes.normalise(out) is out)

# Left alone: quotes that are the clue's own words.
KEEP = [
    ("a hyphenated word", "all-round", "Good artist all-round — one"),
    ("the house dash", "—", "Good artist all-round — one"),
    ("a dash with its space", "— ", "me — or the king"),
    ("a word inside a word (hidden fodder)", "ndup", "round up"),
    ("two stops (a speck)", "..", "row .."),
    ("a blank run", "----", "down to a ---- sea"),
]
for what, phrase, text in KEEP:
    check(f"quote keeps {what}", phrase, dashes.quote(phrase, text))
pz = fresh("Pot - boiler", {"wordplay": {"op": "charade", "parts": [{"words": "Pot -"}]}})
check("a clue not yet normalised: a leaf's '-' follows it to the house dash", "Pot —",
      dashes.normalise(pz)["entries"][0]["annotation"]["wordplay"]["parts"][0]["words"])

# The annotate path (apply_annotations.normalize, used by annotate_check and
# apply_annotations) spells a new annotation's words the clue's way, so a
# '-' or '...' cannot be written again.
check("respell: '-' is the clue's dash", "—", definitions.respell("-", "Good artist all-round — one"))
check("respell: '...' is the clue's ellipsis", "…", definitions.respell("...", "Bar open to gin…"))
check("respell: a hyphenated word stays", "all-round",
      definitions.respell("all-round", "Good artist all-round — one"))
e = {"number": 1, "direction": "across", "clue": {"text": "Good artist all-round — one with gin…", "enumeration": "4"},
     "solution": "GINO"}
pz = {"id": "t-3", "entries": [e]}
got = apply_annotations.normalize({"def": "Good artist", "wp": "[gin...]GIN + [all-round]O"}, e, pz["entries"], puzzle=pz)
words = [p["words"] for p in got["wordplay"]["parts"]]
check("normalize: a leaf typed with stops is the clue's ellipsis", "gin…", words[0])
check("normalize: a hyphenated leaf stays", "all-round", words[1])

# A ligature is two or three letters, so straightening one is a clue rewrite
# like a dash's: every `at` and quoted phrase moves with it (8cb5a7e0b2 left
# azed-2778..2783's definition offsets one short). quotes.straighten goes
# through enumeration.rewrite_entry.
import quotes
lig = {"clue": {"text": "Ruﬃanly behaviour ‘with’ a girl, some of it",
                "italics": [{"at": 10, "length": 9}]},
       "annotation": {"definitions": [{"text": "Ruﬃanly behaviour", "at": 0},
                                      {"text": "some of it", "at": 34}],
                      "wordplay": {"op": "hidden", "indicators": [{"text": "some of"}],
                                   "parts": [{"words": "a girl, some of it"}]}}}
got = quotes.straighten({"entries": [lig]})["entries"][0]
text = got["clue"]["text"]
check("ligature: clue spelt out", "Ruffianly behaviour 'with' a girl, some of it", text)
check("ligature: definitions' at moved", [0, 35], [d["at"] for d in got["annotation"]["definitions"]])
check("ligature: definitions sit at their at", True,
      all(text[d["at"]:d["at"] + len(d["text"])] == d["text"] for d in got["annotation"]["definitions"]))
check("ligature: definition text spelt out", "Ruffianly behaviour", got["annotation"]["definitions"][0]["text"])
check("ligature: italics moved", [{"at": 12, "length": 9}], got["clue"]["italics"])
check("ligature: caller's puzzle untouched", 34, lig["annotation"]["definitions"][1]["at"])

# A scan's apostrophe read twice between two letters ("Guardian''s") is one at
# write time, offsets kept (wordplay.doubledApostrophe); a quote pair that is
# not between letters stays.
dbl = {"clue": {"text": "Guardian''s ‘‘big’’ bird, it''s found"},
       "annotation": {"definitions": [{"text": "bird, it''s found", "at": 20}],
                      "wordplay": {"op": "hidden", "indicators": [{"text": "it''s"}],
                                   "parts": [{"words": "Guardian''s"}]}}}
got = quotes.straighten({"entries": [dbl]})["entries"][0]
text = got["clue"]["text"]
check("doubled apostrophe: clue", "Guardian's ''big'' bird, it's found", text)
check("doubled apostrophe: definition moved", 19, got["annotation"]["definitions"][0]["at"])
check("doubled apostrophe: definition text", "bird, it's found", got["annotation"]["definitions"][0]["text"])
check("doubled apostrophe: definition sits at its at", "bird, it's found", text[19:])
check("doubled apostrophe: leaf and indicator", ["Guardian's", "it's"],
      [got["annotation"]["wordplay"]["parts"][0]["words"], got["annotation"]["wordplay"]["indicators"][0]["text"]])
clean = {"entries": [{"clue": {"text": "Guardian's big bird"}}]}
check("doubled apostrophe: clean puzzle returned as is", True, quotes.straighten(clean) is clean)

for text in ("= (r \u2212 3)\u2075 \u2212 (r \u2212 4)\u2075", "A \u2212 B", "9 \u2212 1", "\u03b2 \u2212 \u03b3 + \u03b1",
             "abcd = (d \u2212 c + b \u2212 a)\u00b3", "c \u2212 c reversed = 2628"):
    check(f"a minus in a sum: {text}", text if text != "A \u2212 B" else "A \u2014 B", dashes.mapped(text)[0])
check("a minus typed for a dash in words", "Took 9 \u2014 perhaps", dashes.mapped("Took 9 \u2212 perhaps")[0])
for text, want in (("Cube \u2014 D", "Cube \u2212 D"), ("Cube \u2013 D", "Cube \u2212 D"),
                   ("Square \u2014 a multiple of D", "Square \u2014 a multiple of D"),
                   ("Square \u2014 A multiple", "Square \u2014 A multiple"), ("B \u2014 a", "B \u2212 a"),
                   ("To A \u2014 b Fare", "To A \u2212 b Fare"), ("GI \u2014 R and U", "GI \u2212 R and U"),
                   ("Multiple of D \u2014 reversed", "Multiple of D \u2014 reversed")):
    numbers = {"numeric": True, "entries": [{"clue": {"text": text}}]}
    check(f"a number puzzle's dash: {text}", want, dashes.normalise(numbers)["entries"][0]["clue"]["text"])
    check(f"a number puzzle's dash, stored: {text}", [], dashes.unnormal(dashes.normalise(numbers)))
words = {"entries": [{"clue": {"text": "Cube \u2014 D"}}]}
check("a word puzzle keeps its dash before a letter", True, dashes.normalise(words) is words)

raise SystemExit(1 if fails else 0)
