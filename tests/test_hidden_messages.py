#!/usr/bin/env python3
# Hidden-letter devices: each hiddenLetter agrees with its clue's blocks or
# text, a message is spelt by its clues' letters in order, a preamble naming
# a device without `messages` is counted by the ratchet, and the converter reads
# letters off existing blocks.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
import annotation
import hidden_messages as hm
import preamble_grants
import puzzle_schema
import validate_annotations as v
from _check import want_any_got as check, fails

PREAMBLE = ("Wordplay in each across clue omits a letter from the entry. In order, "
            "the omissions form a hint, which must be written below the grid.")


def entry(n, direction, clue, answer, tree, hidden=None):
    """A clue as a file stores it: its wordplay tree, the device's letter a leaf
    with no clue words (supplied) or one a deletion takes out (extra)."""
    ann = {"definitions": [{"text": clue.split()[-1], "at": clue.rindex(" ") + 1}],
           "wordplay": tree, "explanation": {"walkthrough": "w"}}
    if hidden:
        ann["hiddenLetter"] = hidden
    return {"number": n, "direction": direction, "position": {"x": 0, "y": n},
            "length": len(answer), "clue": {"text": clue, "enumeration": str(len(answer))},
            "solution": answer, "annotation": ann}


def puzzle(entries, messages=None, preamble=PREAMBLE):
    p = {"id": "genius-1", "number": 1, "date": "2026-01-01",
         "preamble": preamble, "dimensions": {"cols": 9, "rows": 9},
         "source": {"publisher": "Guardian", "url": "https://x.example/1", "retrievedFrom": "publisher",
                    "acquiredBy": "tools/genius_puzzles.py", "acquiredOn": "2026-01-01", "gridOrigin": "published"},
         "solutions": {"origin": "published"}, "entries": entries}
    if messages:
        p["messages"] = messages
    return p


# HI: 1-across and 3-across each omit a letter (a leaf with no clue words
# supplies it); 2-down's wordplay gives an extra X, which a deletion takes out.
def entries(hidden=True):
    return [
        entry(1, "across", "Bat ox", "HOT",
              {"op": "charade", "parts": [{"gives": "H", "note": "the omitted letter"},
                                          {"words": "Bat", "gives": "O"}, {"words": "ox", "gives": "T"}]},
              {"kind": "omitted", "letter": "H"} if hidden else None),
        entry(3, "across", "Sat on", "SIT",
              {"op": "container", "parts": [{"words": "Sat", "gives": "ST"},
                                            {"gives": "I", "note": "the omitted letter"}]},
              {"kind": "omitted", "letter": "I"} if hidden else None),
        entry(2, "down", "Tome hat", "TOME",
              {"op": "deletion", "parts": [{"words": "Tome", "gives": "TOMEX"}, {"gives": "X"}]},
              {"kind": "extra", "letter": "X"} if hidden else None),
    ]


def seen(e):
    """The annotation as hidden_messages reads it: annotation.view()'s blocks."""
    return annotation.view(e["annotation"], e)


MSG = [{"text": "HI", "kind": "omitted", "direction": "across", "order": "clues", "placement": "belowGrid"}]


def problems(p):
    p = puzzle_schema.order(p)
    view = annotation.view_puzzle(p)
    return (puzzle_schema.validate(p) + hm.message_problems(view)
            + [x for e in view["entries"] for x in hm.letter_problems(e["annotation"], e)])


check("letters spell the message", False, problems(puzzle(entries(), MSG)))
bad = copy.deepcopy(MSG); bad[0]["text"] = "IH"
check("letters out of order", True, problems(puzzle(entries(), bad)))
un = copy.deepcopy(bad); un[0]["order"] = "unordered"
check("unordered reads them in any order", False, problems(puzzle(entries(), un)))
later = copy.deepcopy(bad); later[0]["from"] = "3-across"
check("`from` reads round from a later clue", False, problems(puzzle(entries(), later)))
later[0]["from"] = "9-across"
check("`from` names a clue of the puzzle", True, problems(puzzle(entries(), later)))
later[0].update({"from": "3-across", "order": "unordered"})
check("`from` needs clue order", True, problems(puzzle(entries(), later)))
wrong = entries(); wrong[1]["annotation"]["hiddenLetter"]["letter"] = "A"
check("omitted letter the blocks do not lack", True, problems(puzzle(wrong, MSG)))
wrong = entries(); wrong[2]["annotation"]["hiddenLetter"]["letter"] = "T"
check("extra letter the blocks do not add", True, problems(puzzle(wrong, MSG)))
mis = entries(); mis[0]["annotation"]["hiddenLetter"] = {"kind": "misprint", "letter": "C", "printed": "B", "at": 0}
check("misprint at its printed letter", False, hm.letter_problems(seen(mis[0]), mis[0]))
mis[0]["annotation"]["hiddenLetter"]["at"] = 1
check("misprint at the wrong offset", True, hm.letter_problems(seen(mis[0]), mis[0]))
mis[0]["annotation"]["hiddenLetter"] = {"kind": "extra", "letter": "X", "at": 1}
check("extra takes no offset", True, hm.letter_problems(seen(mis[0]), mis[0]))
# A whole-name surplus (genius-211: ETA, a Greek letter): the extra element is
# several letters, read as one unit by a message.
whole = entry(2, "down", "Tome hat", "TOME",
              {"op": "deletion", "parts": [{"words": "Tome", "gives": "TOMEETA"}, {"gives": "ETA"}]},
              {"kind": "extra", "letter": "ETA"})
check("whole-name extra element", False, hm.letter_problems(seen(whole), whole))
off = copy.deepcopy(whole); off["annotation"]["hiddenLetter"]["letter"] = "PI"
check("whole-name extra the blocks do not add", True, hm.letter_problems(seen(off), off))
om = copy.deepcopy(whole); om["annotation"]["hiddenLetter"]["kind"] = "omitted"
check("only an extra element may be several letters", True, hm.letter_problems(seen(om), om))
check("whole-name element read by a message", False, problems(puzzle(
    [whole], [{"text": "ETA", "kind": "extra", "order": "clues"}], preamble="Each clue has a surplus element. In order, these spell a word.")))
# genius-211 17d PUNCTURE: the surplus NU is in the clue word (moNUment), the blocks give JUNCTURE (the
# word before its J becomes P), so the surplus is read against that word, not the answer.
punct = entry(8, "down", "Flat monument gets a new character on top", "PUNCTURE",
              {"op": "substitution", "parts": [
                  {"op": "deletion", "parts": [{"words": "monument", "gives": "JUNCTURENU"}, {"gives": "NU"}]},
                  {"gives": "J"}, {"gives": "P"}]},
              {"kind": "extra", "letter": "NU"})
check("surplus element beside a one-letter swap", False, hm.letter_problems(seen(punct), punct))
wrong_el = copy.deepcopy(punct); wrong_el["annotation"]["hiddenLetter"]["letter"] = "XI"
check("a surplus the blocks do not hold stays refused", True, hm.letter_problems(seen(wrong_el), wrong_el))
no_swap = copy.deepcopy(punct)
del no_swap["annotation"]["wordplay"]["parts"][1:]
no_swap["annotation"]["wordplay"]["op"] = "deletion"
no_swap["annotation"]["wordplay"]["parts"] = punct["annotation"]["wordplay"]["parts"][0]["parts"]
check("with no swap the same blocks are not the answer's letters plus NU", True,
      hm.letter_problems({**seen(punct), "wordplay": no_swap["annotation"]["wordplay"]}, punct))
# Letters Latent (genius-263): a letter dropped wherever it occurs is supplied
# once per occurrence, each in its own leaf with no clue words.
latent = entry(5, "across", "Gamma ian scholar", "GRAMMARIAN",
               {"op": "charade", "parts": [
                   {"op": "container", "parts": [{"words": "Gamma", "gives": "GAMMA"},
                                                 {"gives": "R", "note": "supplied"}]},
                   {"gives": "R", "note": "supplied"}, {"words": "ian", "gives": "IAN"}]},
               {"kind": "omitted", "letter": "R"})
check("latent letter supplied at each occurrence", False, hm.letter_problems(seen(latent), latent))
check("latent letter reads as omitted", True, hm.entry_letter(seen(latent), latent) == ("omitted", "R") or [])
mixed = seen(latent); mixed["blocks"][1]["gives"] = "S"
check("two different supplied letters are no one omission", True, hm.entry_letter(mixed, latent) != ("omitted", "R") or [])
# genius-187 TRESTLE: T swapped for W in WRESTLED, then the extra D dropped; the
# swapped-out W is a block of its own, so counting block letters finds two.
trestle = entry(6, "down", "Struggled time for women's support", "TRESTLE",
                {"op": "deletion", "parts": [
                    {"op": "substitution", "parts": [{"words": "Struggled", "gives": "WRESTLED"},
                                                     {"words": "women's", "gives": "W"},
                                                     {"words": "time", "gives": "T"}]},
                    {"gives": "D", "note": "the extra letter"}]},
                {"kind": "extra", "letter": "D"})
check("substitution then extra letter dropped", False, hm.letter_problems(seen(trestle), trestle))
check("trestle reads as extra D", True, hm.entry_letter(seen(trestle), trestle) == ("extra", "D") or [])
# listener-3999 26d PAOLO: the extra I comes off the letters an anagram scrambles, a deletion under it
# beside the clue's own N cut; the anagram does not hide it, and the two cuts stay two ops.
paolo_tree = {"op": "anagram", "indicators": [{"text": "Arrangement"}], "parts": [
    {"op": "deletion", "parts": [
        {"op": "deletion", "indicators": [{"text": "after striking"}],
         "parts": [{"words": "Polonia", "gives": "POLONIA"}, {"words": "new", "gives": "N"}]},
        {"gives": "I"}]}]}
paolo = entry(7, "down", "Arrangement for Polonia after striking new coin", "PAOLO", paolo_tree,
              {"kind": "extra", "letter": "I"})
check("an extra letter cut under an anagram reads as extra I", True,
      hm.tree_extra(paolo["annotation"], paolo) == ("extra", "I") or [])
check("the preamble's cut is no second half of the N cut", True,
      (v.nested_same_op(paolo_tree), v.nested_same_op(paolo_tree, paolo["annotation"])) == (1, 0) or [])
check("nor an op with no indicator", False, v.unindicated_ops(paolo_tree, paolo["annotation"]))
unscrambled = copy.deepcopy(paolo)
unscrambled["annotation"]["wordplay"] = paolo_tree["parts"][0]["parts"][0]
check("a deletion that leaves no anagram of the answer gives no extra letter", False,
      hm.tree_extra(unscrambled["annotation"], unscrambled))
check("schema refuses an unknown kind", True,
      puzzle_schema.validate(puzzle_schema.order(puzzle(entries(), [{**MSG[0], "kind": "swapped"}]))))

# The ratchet: a preamble naming a device with no messages warns once, as
# `puzzle:`, so count_backlog counts it under "messages".
p = puzzle(entries(hidden=False))
warns = hm.check_preamble(p)
check("device without messages is counted", True, warns)
check("ratchet counts it once", True, v.count_backlog(warns)["messages"] == 1 or [])
check("with messages nothing is counted", False, hm.check_preamble(puzzle(entries(), MSG)))
# genius-211: "each of these six letters" refers back to the letters, no message is read off them, and the
# preamble's reading grants a letter step: nothing is owed. A preamble that says the letters spell still is.
BACKREF = ("In six clues their wordplay element contains surplus letters, to be ignored. In a further six "
           "clues more recent versions of each of these six letters are lacking from their wordplay.")
GRANT = [{"grants": ["letterStep"], "count": 6, "letters": "any", "words": "surplus letters, to be ignored"}]
back = puzzle(entries(hidden=False), preamble=BACKREF)
check("back-reference without a grant is still counted", True, hm.check_preamble(back))
back["preambleGrants"] = GRANT
check("back-reference with a letter-step grant owes no messages", False, hm.check_preamble(back))
spelled = puzzle(entries(hidden=False), preamble=BACKREF + " These letters spell a word.")
spelled["preambleGrants"] = GRANT
check("a preamble that says the letters spell is still owed messages", True, hm.check_preamble(spelled))
# listener-2920, 3900: the device gives a clue several letters, which `hiddenLetter` (one a clue) cannot hold.
for owed, text in [(False, "Each clue contains 2 unwanted consecutive letters, to be removed. These letters are in no order."),
                   (False, "In each clue one or more letters are omitted. These letters must be restored."),
                   (False, "Omit one or two consecutive letters from each of these sixteen answers. Arrange the "
                           "discarded letters in the form of a word square."),
                   (True, "Each clue contains one extra letter, to be removed. These letters are in no order."),
                   (True, "Each clue contains two extra letters. In clue order these letters spell a phrase.")]:
    check(f"messages owed is {owed}: {text!r}", not owed, hm.names_no_message(puzzle(entries(hidden=False), preamble=text)) or [])
for text in ["Seven solutions, not defined, are linked.",
             # listener-2528: "in order from their numbers" says which way answers are entered
             "Italicised answers are to be Playfair-coded and then entered in order from their numbers towards the centre.",
             "Answers lose a letter before entry.",
             # listener-3340: the words are read as words
             "Each down clue contains one redundant word. The redundant words, in clue order, form ten definitions "
             "(one of three words, the rest of two).",
             # listener-4048: extra words that define things are read as words
             "Clues to the former class each contain an extra word; these define in order five elements of a smaller structure.",
             "Erratum: 12 across should read (5).",
             "The first letters of the unclued answers are irrelevant.",
             # cryptic-26974: groups of letters left out of wordplay, read nowhere
             "In one case, these letters involve the beginning and end of the alphabet. These groups of "
             "three or four letters are to be included in the solution, but are omitted from the wordplay.",
             # cyclops-743: a minor omission from a quoted extract, not a clue letter
             "Running round the shaded squares is an extract (with a minor omission). The 55 letters "
             "of this entry not crossing with normal solutions are: A B C",
             # near-misses of the two widenings: no clue, no reading together
             "A letter must be removed from each answer before entry.",
             "A letter must be removed from each clue before solving. Take care.",
             # listener-2467: "in order to" says why, not how the letters are read
             "Ten answers are given definitions in which one letter only has been misprinted. In order to prevent "
             "solvers completing the puzzle without understanding the title, 22 down is unclued."]:
    check(f"not a device: {text!r}", False, hm.device_kinds(text))
for text in ["Each clue contains a misprint; the correct letters spell a quotation.",
             "One letter too many is generated by the wordplay in each clue; these extra letters spell an instruction.",
             "Each clue has a misprint; the correct letters, taken in order to form a phrase, name the theme.",
             # near miss of listener-4048's: the extra words' letters are what is read
             "Each clue contains an extra word; the first letters of these words, in order, define the missing element.",
             PREAMBLE,
             # genius-250: removed letter per clue, read as "the superfluous material"
             "A letter must be removed from each clue before solving. Careful consideration of the "
             "superfluous material will lead to one conclusion.",
             # genius-194: a number word between "these" and "omissions"
             "In the remaining sixteen clues, the wordplay omits one letter from the solution. When "
             "these sixteen omissions are added, the logic will become apparent."]:
    check(f"a device:{text[:40]!r}", True, hm.device_kinds(text))

# azed-2064, listener-2701: "the letters" of an answer's mixture and the "first letters" of a Playfair row are
# no letters the misprints spell; a sentence that says what such letters give still owes the message.
SQUARE = ("Half the clues contain a misprint of one letter only in each. Each clue holds a mixture of the letters "
          "of the solution. For the last letters in a row or column the first letters in the same row or column "
          "become the encoded forms.")
check("a Playfair square and a letter mixture owe no messages", False, hm.check_preamble(puzzle(entries(hidden=False), preamble=SQUARE)))
check("... and the preamble still names the misprint", True, hm.device_kinds(SQUARE) == ["misprint"])
for told in [" The first letters of these clues give two coded messages.",
             " The letters forming the interruptions can be arranged to identify their nature."]:
    check(f"messages are owed where the letters tell:{told!r}", True,
          hm.check_preamble(puzzle(entries(hidden=False), preamble=SQUARE + told)))

# listener-2701, whose misprints are only located: the letters beside a pair in its square are none of theirs.
check("the letters beside a Playfair pair owe no messages", False, hm.check_preamble(puzzle(entries(hidden=False), preamble=(
    "Each answer must be entered with one letter misprinted. Where a pair of letters appears in the same row or column, the coded form is "
    "produced from the letters immediately to the right of or below each respectively."))))
# listener-4253: the letters of a coin, mixed up in each clue's extra word, are the coin's. What the extra words, or those letters, tell is owed.
COINS = "Each clue includes an extra word containing a consecutive mixture of the letters of the note or coin to be inserted"
for owed, text in [(False, COINS + ", whose length is given."),
                   (False, "Each down clue has the superfluous addition of a consecutive jumble of the letters of one of the across answers."),
                   (True, COINS + ", and the letters give a name."),
                   (True, COINS + ". In clue order the initials of the extra words spell a name."),
                   (True, "Each clue includes an extra word. The letters of the extra words must be found.")]:
    check(f"messages owed is {owed}: {text[-50:]!r}", owed, hm.check_preamble(puzzle(entries(hidden=False), preamble=text)))

# listener-3820: letters put into the answers and only highlighted there. They are owed as a message once anything says
# that letters spell, give or tell something, or that clues hold letters of their own.
INTO = "Fifteen answers have extra letters interpolated (not necessarily consecutively) before entry. "
MARKED = "The interpolated letters must be highlighted, to accord with the continuation of the quotation."
for owed, text in [
        (False, INTO + MARKED),
        (False, "Six entries have additional letters inserted before being entered. " + MARKED),
        (True, INTO + "The interpolated letters spell a name."),
        (True, INTO + "In clue order the interpolated letters are a name."),
        (True, INTO + "The interpolated letters give a further line."),
        (True, INTO.replace(" before entry.", " before entry, which spell a name.")),
        (True, INTO + "Each clue has an extra letter. The extra letters must be highlighted."),
        (True, "Fifteen clues have extra letters interpolated before entry. " + MARKED),
        (True, "Fifteen answers have clues with extra letters added before entry. " + MARKED),
        (True, "Fifteen answers have extra letters. " + MARKED)]:
    check(f"messages owed is {owed}: {text[-70:]!r}", owed,
          hm.check_preamble(puzzle(entries(hidden=False), preamble=text)))

# The converter reads the letters off the blocks and writes them back. A run
# of fewer than four letters is too short to tell from chance, so spell OPEN.
four = [entry(n, "across", f"Clue {n} word", ans,
              {"op": op, "parts": sorted([{"gives": miss, "note": "the omitted letter"},
                                          {"words": "Clue", "gives": ans.replace(miss, "", 1)}],
                                         key=lambda x: op == "container" and "words" not in x)})
        for n, ans, miss, op in [(1, "OAK", "O", "charade"), (3, "SPA", "P", "container"),
                                 (5, "EAR", "E", "charade"), (7, "NIL", "N", "charade")]]
status, text, new = hm.convert(puzzle(four))
check("converter reads the across omissions", True, status == "converted" and text == "OPEN" or [])
if new:
    check("converted puzzle is clean", False, problems(new))
# Letters moved by alterations (genius-221): an across drops one, a down gains
# one; no clue carries a hiddenLetter, and a message of kind `alteration` reads them.
def altered(n, direction, sol, frm):
    e = entry(n, direction, "Clue word", sol, {"op": "charade", "parts": [{"words": "Clue", "gives": frm}]})
    del e["annotation"]
    e["alteration"] = {"from": frm, "steps": [{"op": "deletion" if direction == "across" else "insertion"}]}
    return e

moved = [altered(1, "across", "HOT", "HOST"), altered(3, "across", "SIT", "SITE"),
         altered(2, "down", "TOMES", "TOME")]
amsg = [{"text": "SEE", "kind": "alteration", "order": "unordered"}]
check("alteration letter dropped or gained", True, [hm.alteration_letter(e) for e in moved] == ["S", "E", "S"])
# One letter dropped wherever it occurs (listener-3268), the same each time and none of it left.
through = [altered(n, "across", got, frm) for n, (frm, got) in enumerate(
    [("BEEEATERS", "BATRS"), ("DOPPELGANGER", "DOPPLGANGR"), ("HOST", "HOT")], 1)]
check("a letter dropped wherever it occurs is one letter", True, [hm.alteration_letter(e) for e in through] == ["E", "E", "S"])
check("... and spells the message in clue order", False,
      hm.message_problems(puzzle(through, [{**amsg[0], "text": "EES", "order": "clues"}])))
for frm, got, why in [("BEEEATERS", "BEATRS", "one left behind"), ("BEEEATERS", "BATR", "another letter gone too"),
                      ("BEEEATERS", "BARTS", "the rest out of order"), ("BATRS", "BEEEATERS", "gained, not dropped")]:
    check(f"... not with {why}", True, hm.alteration_letter(altered(1, "across", got, frm)) is None or [])
check("alteration message spelt by moved letters", False,
      hm.message_problems(puzzle(moved, [{**amsg[0], "text": "SES"}])))
check("alteration message with the wrong letters", True,
      hm.message_problems(puzzle(moved, [{**amsg[0], "text": "SEA"}])))
check("alteration message may read in clue order", False,
      hm.message_problems(puzzle(moved, [{**amsg[0], "text": "SES", "order": "clues"}])))
check("alteration message in clue order must match in order", True,
      hm.message_problems(puzzle(moved, [{**amsg[0], "text": "SSE", "order": "clues"}])))
check("alteration message needs an order of clues or unordered", True,
      hm.message_problems(puzzle(moved, [{**amsg[0], "text": "SES", "order": "alphabetical"}])))
# On an `openGrid` page the clues are lines, and the message is read off those altered (listener-4068).
def lines_page(text, **more):
    lines = [{"clue": {"text": "x"}, "solution": e["solution"], "alteration": e["alteration"]} for e in moved]
    lines[0]["heading"], lines[2]["heading"] = "Across", "Down"
    return {**puzzle([], [{**amsg[0], "text": text, **more}]), "openGrid": {"way": "plain"}, "offGrid": lines}

check("alteration message read off an open grid's lines", False, hm.message_problems(lines_page("SES", order="clues")))
check("... and refused where they spell another", True, hm.message_problems(lines_page("SEA")))
check("... of one list alone", False, hm.message_problems(lines_page("SE", direction="across")))
check("... and not of the other", True, hm.message_problems(lines_page("SE", direction="down")))
# Answers entered with a misprint whose correct letters spell the phrase (listener-2794).
slips = [{"number": n, "direction": "across", "solution": got, "clue": {"text": "x"},
          "alteration": {"from": frm, "steps": [{"op": "substitution"}]}}
         for n, (frm, got) in enumerate([("CAT", "COT"), ("DIN", "DUN"), ("DOG", "DOT")], 1)]
slip = {"text": "AIG", "kind": "alteration", "order": "clues"}
check("a misprinted entry's correct letters spell the message", False,
      hm.message_problems({"entries": slips, "messages": [{**slip, "correct": True}]}))
check("without `correct` the entered letters are read", True,
      hm.message_problems({"entries": slips, "messages": [slip]}))
check("the entered letters are not the correct ones", True,
      hm.message_problems({"entries": slips, "messages": [{**slip, "text": "OUT", "correct": True}]}))
check("`correct` reads alterations only", True,
      hm.message_problems({"entries": slips, "messages": [{**slip, "kind": "extra", "correct": True}]}))
# Both letters of each misprint are read, either first, where the preamble says so (listener-3681, listener-4180's words).
PAIRS = "The pairs of letters (either way around) involved in each misprint, in the order clued, spell out a name."
twain = {"text": "AO UI TG", "kind": "alteration", "order": "clues", "both": True}


def both(said=PAIRS, es=slips, **top):
    return hm.message_problems({"preamble": said, "entries": es, "messages": [{**twain, **top}]})


for text in ["AO UI TG", "OA IU GT"]:
    check(f"each misprint gives its two letters, either way round: {text}", False, both(text=text))
for text in ["AO UI T", "AU OI TG", "AIG", "UI AO TG"]:
    check(f"... and nothing else: {text}", True, both(text=text))
check("an answer that gains a letter has no pair", True, both(es=[*slips[:2], {**slips[2], "alteration": {
    "from": "DO", "steps": [{"op": "insertion"}]}}]))
for said, ok in [("Each answer has a misprint. The correct letters spell a name.", False),
                 ("To encode a word, split it into pairs of letters. Each answer has a misprint.", False),
                 ("A name is given by both of the letters involved in substitutions.", True)]:
    check(f"both letters are read {'' if ok else 'not '}where the preamble says: {said[:40]}", not ok, both(said))
check("`both` reads alterations only", True, both(kind="misprint"))
check("... and not with `correct`", True, both(correct=True))
# An altered square two lights share is one letter (listener-2548): COT across and OAT down share their O.
crossed = [{"number": 1, "direction": d, "position": {"x": x, "y": y}, "length": 3, "solution": got,
            "clue": {"text": "x"}, "alteration": {"from": frm, "steps": [{"op": "substitution"}]}}
           for d, x, y, frm, got in [("across", 0, 0, "CAT", "COT"), ("down", 1, 0, "AAT", "OAT")]]
check("a shared altered square is one letter", False,
      hm.message_letters({"entries": crossed}, {"kind": "alteration"}) != (["O"], True))
# ... but one of each answer where only that gives the message its letters (listener-3816, 29 misprints for 29 letters)
for text, want in (("O", ["O"]), ("OO", ["O", "O"]), ("OOO", ["O"])):
    check(f"a square misprinted in both its answers, for {text}", False,
          hm.message_letters({"entries": crossed}, {"kind": "alteration", "order": "clues", "text": text})[0] != want)
for text in ("OX", "XO", "OO"):
    check(f"... which then has to be spelt so: {text}", text != "OO",
          hm.message_problems({"entries": crossed, "messages": [{"kind": "alteration", "order": "clues", "text": text}]}))
listed = {"clueGroups": [{"lights": [f"{e['number']}-{e['direction']}" for e in crossed[::-1]]}], "entries": crossed}
check("clues are read in the order of the page's own list", False, hm.clue_order(listed) != crossed[::-1])
check("alteration kind passes the schema", False,
      [m for m in puzzle_schema.validate(puzzle_schema.order(puzzle(moved, [{**amsg[0], "text": "SES"}]))) if "messages" in str(m)])

# azed-2397: the wordplay builds the entered form (CHCHLIC), so the blocks give the entered letters and the
# letter the preamble drops (every O of CHOCOHOLIC) is read off the alteration, not the blocks.
def entered(answer, frm, hidden, direction="across", builds="entered"):
    e = entry(1, direction, "Aaa bbb", answer, {"words": "Aaa", "gives": answer}, hidden)
    e["alteration"] = {"from": frm, "steps": [{"op": "deletion" if direction == "across" else "insertion"}]}
    if builds:
        e["alteration"]["builds"] = builds
    return e

ent = entered("CHCHLIC", "CHOCOHOLIC", {"kind": "omitted", "letter": "O"})
check("an entered form's omitted letter is the alteration's", False, hm.letter_problems(seen(ent), ent))
check("it reads as omitted O", True, hm.entry_letter(seen(ent), ent) == ("omitted", "O") or [])
check("the blocks are held to the entered form, not the full answer", False,
      [1 for a in [seen(ent)] if a["blocks"] and
       hm.block_letters(a, "CHCHLIC", ent) != "CHCHLIC"])
wrong = entered("CHCHLIC", "CHOCOHOLIC", {"kind": "omitted", "letter": "H"})
check("a wrong omitted letter on an entered form is refused", True, hm.letter_problems(seen(wrong), wrong))
partial = entered("CHCHOLIC", "CHOCOHOLIC", {"kind": "omitted", "letter": "O"})
check("an entered form that dropped only some Os is no omission", True, hm.entered_letter(partial) is None or [])
unbuilt = entered("CHCHLIC", "CHOCOHOLIC", {"kind": "omitted", "letter": "O"}, builds=None)
check("without builds: entered the old blocks rule still holds", True, hm.entered_letter(unbuilt) is None or [])
ext = entered("HALEXIA", "ALEXIA", {"kind": "extra", "letter": "H"}, "down")
check("an entered form's extra letter is the alteration's", False, hm.letter_problems(seen(ext), ext))
badext = entered("HALEXIA", "ALEXIA", {"kind": "extra", "letter": "A"}, "down")
check("a wrong extra letter on an entered form is refused", True, hm.letter_problems(seen(badext), badext))

# genius-211 23-across CUBE: a homophone (QUEUE heard as CUE) and a supplied B.
# The soundsLike block must not hide the supplied letter.
cube = entry(23, "across", "Power line for telephone", "CUBE",
             {"op": "container", "parts": [
                 {"op": "homophone", "spelt": "CUE",
                  "indicators": [{"text": "for telephone", "at": 11}],
                  "parts": [{"words": "line", "at": 6, "gives": "QUEUE"}]},
                 {"gives": "B", "note": "supplied"}]},
             {"kind": "omitted", "letter": "B"})
check("homophone plus a supplied letter is an omission", False, hm.letter_problems(seen(cube), cube))
cube_x = copy.deepcopy(cube); cube_x["annotation"]["hiddenLetter"]["letter"] = "E"
check("a wrong letter beside a homophone is still refused", True, hm.letter_problems(seen(cube_x), cube_x))
cube_n = entry(23, "across", "Power line for telephone", "CUE",
               copy.deepcopy(cube["annotation"]["wordplay"]["parts"][0]), {"kind": "omitted", "letter": "B"})
check("a homophone alone gives no letter", True, hm.entry_letter(seen(cube_n), cube_n) is None or [])

# listener-3218: each clue prints a pair of redundant letters, struck out before it is read. "I ride and run" is "I de
# and run", so the anagram is of I DE RUN; the hint quotes the clue as printed.
PAIRS = "Clues each contain a pair of redundant letters. Taken in clue order, the redundant letters form words."
RIDE = "I ride and run furiously after friend provides drug"
spared = entry(1, "across", RIDE, "PALUDRINE", {"op": "charade", "parts": [
    {"words": "friend", "at": 31, "gives": "PAL"},
    {"op": "anagram", "indicators": [{"text": "furiously", "at": 15}],
     "parts": [{"words": "I ride", "at": 0, "gives": "IDE"}, {"words": "run", "at": 11}]}]},
    {"kind": "spare", "letter": "RI", "at": 2})
other = entry(3, "across", "Tidy mad ox", "TY", {"words": "Tidy", "at": 0, "gives": "TY"}, {"kind": "spare", "letter": "ID", "at": 1})
later = {k: v for k, v in entry(5, "across", "Bat ox", "HOT", None).items() if k != "annotation"}
RIID = [{"text": "RIID", "kind": "spare", "order": "clues"}]


def pairs(*es, messages=RIID, preamble=PAIRS):
    return puzzle(copy.deepcopy(list(es)), messages, preamble)


def spare_said(p):
    return [what for _, what in hm.spare_problems(p)]


check("a struck pair is a hidden letter the schema and checks take", False, problems(pairs(spared, other)) + spare_said(pairs(spared, other)))
HINTED = "Surprises are in store, revealing a problem."
check("a preamble that only hints at them signs no struck letters", True, spare_said(pairs(spared, other, preamble=HINTED)))
granted = {**pairs(spared, other, preamble=HINTED), "preambleGrants": [{"grants": ["spareLetters"], "count": 2, "words": "Surprises are in store"}]}
check("unless a person files the grant", False, spare_said(granted))
for n, over in ((2, False), (1, True)):
    check(f"which covers at most the {n} it counts", over,
          preamble_grants.over_count({**granted, "preambleGrants": [{**granted["preambleGrants"][0], "count": n}]}))
read = hm.leftover(spared)
check("the checks read the clue without it", True, read["clue"]["text"] == "I de and run furiously after friend provides drug")
check("... every quoted phrase and offset with it", True, [
    read["clue"]["text"][n["at"]:][:len(n["words"])] == n["words"] for n in
    (read["annotation"]["wordplay"]["parts"][0], *read["annotation"]["wordplay"]["parts"][1]["parts"])] == [True] * 3)
check("... once only, and the entry as filed is left", True, hm.leftover(read) is read and spared["clue"]["text"] == RIDE)
check("... so the fodder is the clue's own letters", 0, v.anagram_synonyms(read["annotation"]["wordplay"], read["annotation"], read["clue"]["text"]))
said = [x for x in v.validate_puzzle(pairs(spared, other))[1] if x.startswith("1A: ") and ("hiddenLetter" in x or "wordplay" in x)]
check("the validator takes the clue", False, said)


def spoilt(change, **top):
    e = copy.deepcopy(spared)
    change(e["annotation"])
    return spare_said(pairs(e, other, **top))


keep = lambda ann: None
fodder = lambda ann: ann["wordplay"]["parts"][1]["parts"][0]
for name, got, says in [
        ("at the wrong place", spoilt(lambda a: a["hiddenLetter"].update(at=3)), "does not print those letters"),
        ("that the wordplay still uses", spoilt(lambda a: fodder(a).update(gives="IRIDE")), "is read without them"),
        ("left in a leaf that gives its own words", spoilt(lambda a: fodder(a).pop("gives")), "is read without them"),
        ("quoted alone", spoilt(lambda a: fodder(a).update(words="ri", at=2)), "quotes the struck letters alone"),
        ("with a second wordplay", spoilt(lambda a: a.update(alsoWordplay=[a["wordplay"]])), "no second wordplay"),
        ("no message reads", spoilt(keep, messages=None), "no message of kind"),
        ("the preamble does not describe", spoilt(keep, preamble="Each clue is normal, in clue order."), "does not say")]:
    check(f"letters struck out {name} are refused", True, any(says in w for w in got) or [])
check("the clues hinted so far must fit the message in order", False, spare_said(pairs(spared, later, other)))
check("... and are refused when they do not", True, spare_said(pairs(spared, later, other, messages=[{**RIID[0], "text": "IDLE RIOT"}])))
INITIAL = {"text": "RI", "kind": "spare", "order": "clues", "initial": True}
FIRSTS = "Each clue contains either a single letter or a group of consecutive letters that must be removed before solving, assistance being given by reading the first letter removed from each clue."
for what, wrong, message, words in (("a preamble that has only the first letter of each run read takes the message of those", False, INITIAL, FIRSTS),
                                    ("... which must be what they spell", True, {**INITIAL, "text": "RO"}, FIRSTS),
                                    ("... and is not the whole runs", True, RIID[0], FIRSTS),
                                    ("a preamble that has the whole runs read takes no first letters alone", True, INITIAL, None)):
    firsts = pairs(spared, other, messages=[message], **({"preamble": words} if words else {}))
    if words:
        firsts["preambleGrants"] = [{"grants": ["spareLetters"], "count": 2, "words": "a group of consecutive letters that must be removed before solving"}]
    check(what, wrong, spare_said(firsts) + hm.message_problems(firsts))
check("a whole puzzle's letters must spell it", True, hm.message_problems(pairs(spared, other, messages=[{**RIID[0], "text": "RIIDS"}])))
check("struck letters excuse no bare letters in the wordplay", 1, v.bare_in_charade(
    {"op": "charade", "parts": [{"gives": "X"}, {"words": "ox", "gives": "OX"}]}, spared["annotation"]))

# listener-3301: each down clue's surplus word gives two letters, dropped by a step no clue word signals. The other blocks
# may hold what an indicated cut takes away.
cut = entry(9, "down", "Pass emptied bottle a litre short", "BOTTE", {"op": "charade", "parts": [
    {"op": "deletion", "indicators": [{"text": "short", "at": 28}],
     "parts": [{"words": "bottle", "at": 13, "gives": "BOTTLE"}, {"words": "litre", "at": 22, "gives": "L"}]},
    {"op": "deletion", "parts": [{"words": "emptied", "at": 5, "gives": "ED"}, {"gives": "ED"}]}]},
    {"kind": "extra", "letter": "ED"})
check("letters a preamble's own step drops are extra ones", False, hm.letter_problems(seen(cut), cut))
for name, change in [("other letters than it drops", lambda t, h: h.update(letter="BO")),
                     ("a step a clue word signals", lambda t, h: t["parts"][1].update(indicators=[{"text": "a", "at": 20}])),
                     ("a dropped piece of the clue's words", lambda t, h: t["parts"][1]["parts"][1].update(words="a", at=20))]:
    off = copy.deepcopy(cut)
    change(off["annotation"]["wordplay"], off["annotation"]["hiddenLetter"])
    check(f"... never {name}", True, hm.letter_problems(seen(off), off))

# "correctly spelt" (listener-2051) and "the alphabet in order" (listener-2749) promise no message.
check("answers entered correctly spelt promise no message", True, not hm.device_kinds(
    "Eighteen clues contain a misprint of one letter only in each, occurring always in the definition part of "
    "the clue; their answers are to appear in the diagram correctly spelt."))
check("a cipher's alphabet in order promises no message", True, not hm.device_kinds(
    "A CODEWORD in which no letter recurs is followed by the rest of the alphabet in order. All clues contain "
    "one misprint in the definition part of the clue."))
check("misprints that spell a phrase still do", True, hm.device_kinds(
    "Each clue contains a misprint; the correct letters, in clue order, spell a phrase.") == ["misprint"])

# "the 26 letters of the alphabet" explains a pangram (listener-4082).
check("the 26 letters of the alphabet promise no message", True, not hm.device_kinds(
    "The grid contains all 26 letters of the alphabet."))
check("26 letters that spell something still do", True, bool(hm.device_kinds(
    "The 26 letters omitted from the answers, in clue order, spell a phrase.")))

# listener-4291: letters taken out of all but one of the clues; never letters taken out of answers.
for text, kinds in [
        ("A single letter must be removed from all but one of the clues before solving. In clue order the removed "
         "letters spell out the accomplishment so far.", ["extra"]),
        ("One letter has to be deleted from most of the across clues. These letters spell a name.", ["extra"]),
        ("A letter must be removed from each answer to the clues before entry. These letters spell a name.", []),
        # listener-3020: the missing letters are empty squares of the unclued words
        ("In the unclued words, the missing letters, when entered to comply with the titular theme, spell, left to "
         "right, top to bottom, a word.", []),
        ("The missing letters of the unclued lights spell a name.", []),
        ("The wordplay of each clue leads to the answer with missing letters. These letters spell a name.", ["omitted"]),
        ("Each clue to an unclued word's neighbour has a missing letter. These letters spell a name.", ["omitted"]),
        # listener-4081
        ("Each clue is two clues, with a rogue letter either inserted or removed somewhere along its length, the rogue "
         "letters spelling out a message.", ["extra", "added"]),
        ("Each clue holds a rogue letter. In clue order the rogue letters give a message.", ["extra"]),
        ("One rogue letter is removed from each answer before entry.", [])]:
    check(f"{text[:60]!r} names {kinds}", True, hm.device_kinds(text) == kinds or [])

# listener-4180: one phrase read from letters added, struck out, and both letters of a misprint, either first.
MIXED = ("Each clue contains a misprint, of one of three types: addition of a single letter, omission of a letter or "
         "substitution of one letter for another. A quotation is provided by, in clue order, the letters added or "
         "omitted and both of the letters involved in substitutions.")
swap = entry(4, "across", "Bat ox", "HOT", {"words": "Bat", "at": 0, "gives": "HOT"},
             {"kind": "misprint", "letter": "C", "printed": "B", "at": 0})
gain = entry(6, "across", "Cot ox", "HAT", {"words": "Cot", "at": 0, "gives": "HAT"}, {"kind": "added", "letter": "A"})


def mixed(text, *es, kind=("added", "spare", "misprint")):
    return pairs(*(es or (spared, swap, gain)), messages=[{"text": text, "kind": list(kind), "order": "clues"}],
                 preamble=MIXED)


for text in ["RIB CA", "RIC BA"]:
    check(f"a phrase of several kinds takes a misprint's letters either way: {text}", False,
          problems(mixed(text)) + spare_said(mixed(text)))
for text in ["RIBA", "RICA", "RIB CO", "BC RIA"]:
    check(f"... and nothing else: {text}", True, hm.message_problems(mixed(text)))
check("a kind the phrase does not list is not read", True, hm.message_problems(mixed("RIB CA", kind=("added", "spare"))))
check("part hinted, the letters so far must fit", False, spare_said(mixed("RIC BA", spared, later, gain)))
check("... and are refused when they do not", True, spare_said(mixed("CAB RI", spared, later, gain)))

EXTRANEOUS = "Half of the clues each contain an extraneous letter. The transferred letters spell out a quotation."
check("an extraneous letter is a surplus one", True, "extra" in hm.device_kinds(EXTRANEOUS))
check("... extraneous matter is no letter device", False, hm.device_kinds(EXTRANEOUS.replace("letter.", "remark.").replace("letters", "remarks")))

if fails:
    raise SystemExit(1 if fails else 0)
print("all hidden-message checks passed")
