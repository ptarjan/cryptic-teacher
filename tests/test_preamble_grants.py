#!/usr/bin/env python3
# preambleGrants: what a preamble lets its clues leave out, to which clues, in whose words
# (tools/preamble_grants.py), who may write it, and how a new one is read (tools/read_preamble.py).
import _path  # puts tools/ on sys.path
import contextlib
import copy
import io
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import apply_annotations
import apply_solution
import claude_call
import puzzle_write
import preamble_grants as G
import puzzle_integrity
import puzzle_schema
import read_preamble
import validate_committed as VC
from _check import got_want_below_repr as same, fails

SAYS = "Two across clues are undefined. Wordplay in each down clue omits a letter."
TWO = {"grants": ["noDefinition"], "clues": ["across"], "count": 2, "words": "Two across clues are undefined"}
DOWN = {"grants": ["letterStep"], "clues": ["down"], "words": "Wordplay in each down clue omits a letter"}


def puzzle(*undefined, grants=(TWO, DOWN), preamble=SAYS):
    ids = ("1-across", "4-across", "5-across", "2-down")
    return {"id": "t-1", "preamble": preamble, "preambleGrants": list(grants), "entries": [
        {"number": int(i.split("-")[0]), "direction": i.split("-")[1], "clue": {"text": "Some words here", "enumeration": "4"},
         **({"annotation": {"definedByPreamble": True}} if i in undefined else {})} for i in ids]}


p = puzzle()
same("a grant reaches the direction it names", [G.allows(p, "noDefinition", i) for i in ("1-across", "2-down")], [True, False])
same("a grant reaches the entry it names", [G.allows(puzzle(grants=[{**TWO, "clues": ["4-across"]}]), "noDefinition", i)
                                            for i in ("4-across", "1-across")], [True, False])
same("another kind is not granted by it", G.allows(p, "letterStep", "1-across"), False)
same("no reading grants nothing", G.allows({"preamble": SAYS}, "noDefinition", "1-across"), False)
same("a preamble with no reading is unread; [] is read", (G.unread({"preamble": SAYS}), G.unread(puzzle(grants=()))), (True, False))

same("as many clues as the preamble counts pass", G.over_count(puzzle("1-across", "4-across")), [])
same("one more is refused", len(G.over_count(puzzle("1-across", "4-across", "5-across"))), 1)
both = [{**TWO, "count": 1, "clues": ["1-across", "4-across"]}, {**TWO, "count": 1, "clues": ["1-across"]}]
same("two grants share their clues out", G.over_count(puzzle("1-across", "4-across", grants=both)), [])

same("a true reading has no problem", G.problems(p), [])
FILLED = {"grants": ["fullSquares"], "count": 2, "words": "TWO SQUARES ARE FILLED"}
said = {"messages": [{"text": "TWO SQUARES ARE FILLED", "kind": "extra", "order": "clues"}]}
same("filled squares may be in the message the clues spell", G.problems({**puzzle(grants=[FILLED]), **said}), [])
same("but not where no message says so", len(G.problems(puzzle(grants=[FILLED]))), 1)
same("and no other grant may be", len(G.problems({**puzzle(grants=[{**FILLED, "grants": ["noDefinition"]}]), **said})), 1)
same("words the preamble does not print are refused", len(G.problems(puzzle(grants=[{**TWO, "words": "All clues are undefined"}]))), 1)
same("a clue the puzzle lacks is refused", len(G.problems(puzzle(grants=[{**TWO, "clues": ["9-down"]}]))), 1)
same("grants with no preamble are refused", len(G.problems(puzzle(preamble=""))), 1)
flags = []
puzzle_integrity.check_preamble(puzzle(grants=[{**TWO, "words": "All clues are undefined"}]), flags)
same("the corpus check reads every quote", len(flags), 1)
same("the schema takes a reading", [m for m in puzzle_schema.validate(p) if "preambleGrants" in m], [])
same("the schema refuses an unknown grant",
     bool([m for m in puzzle_schema.validate(puzzle(grants=[{**TWO, "grants": ["anything"]}])) if "preambleGrants" in m]), True)

# The run that writes the hints may not write the reading.
real = VC.committed_top
try:
    VC.committed_top = lambda path: {"preambleGrants": [TWO]}
    for what, now, want in (("kept", [TWO], 0), ("widened", [{**TWO, "count": 9}], 1), ("dropped", None, 1)):
        errs = []
        VC.check_hand_filed_unchanged({} if now is None else {"preambleGrants": now}, Path("x"), errs)
        same(f"a run's file with the reading {what}", len(errs), want)
finally:
    VC.committed_top = real
try:
    read = apply_annotations.read_puzzle_file
    apply_annotations.read_puzzle_file = lambda path: puzzle()
    apply_annotations.apply(Path("t-1.json"), {"preambleGrants": []})
    same("apply refuses the key", "accepted", "refused")
except SystemExit as e:
    same("apply refuses the key", "preambleGrants" in str(e), True)
finally:
    apply_annotations.read_puzzle_file = read

# A cold solve may leave out the definition the preamble supplies (nation-3331's colours), and no other.
told = {"5-across": "Some", "2-down": "Some"}
same("a fill leaves the granted definitions out", apply_solution.check_definitions(puzzle(), told), [])
same("but not more than the preamble counts", len(apply_solution.check_definitions(puzzle(), {"2-down": "Some"})), 1)
same("nor one it does not cover", apply_solution.check_definitions(puzzle(), {"5-across": "Some"}), ["2-down: no definition given"])

# A clues-only puzzle's first fill (`deferred` given) may leave a definition blank while its preamble is unread: no one can read
# it before the grid gives clue numbers. No other fill may, and a read preamble is held to what it grants.
told = {"1-across": "Some", "4-across": "Some", "5-across": "Some"}
refusal = ["2-down: no definition given"]
unread = {k: v for k, v in puzzle().items() if k != "preambleGrants"}
deferred = []
same("unread, held clues-only: the blank is not refused", apply_solution.check_definitions(unread, told, None, deferred), [])
same("and is named for the reading", deferred, ["2-down"])
deferred = []
same("unread but not held clues-only: refused", apply_solution.check_definitions(unread, told), refusal)
same("no preamble: refused though held clues-only",
     apply_solution.check_definitions({k: v for k, v in unread.items() if k != "preamble"}, told, None, deferred), refusal)
same("read, granting nothing: refused though held clues-only",
     apply_solution.check_definitions(puzzle(grants=[]), told, None, deferred), refusal)
same("read, the grants not covering it: refused though held clues-only",
     apply_solution.check_definitions(puzzle(), told, None, deferred), refusal)
same("none of those was set aside", deferred, [])

# A rewrite keeps the reading of the same preamble and drops a changed one's.
held, new = {"preamble": "a", "preambleGrants": [TWO]}, {"preamble": "a"}
puzzle_write.keep_reading(held, new)
same("a re-fetch keeps the reading", new.get("preambleGrants"), [TWO])
new = {"preamble": "b", "preambleGrants": [TWO]}
puzzle_write.keep_reading(held, new)
same("a changed preamble is read again", "preambleGrants" in new, False)
same("a write keeps a reading that grants nothing", puzzle_schema.prune({"preambleGrants": [], "notes": []}), {"preambleGrants": []})

# The reader: a quote that is not in the preamble goes back once, and is never filed.
raw = {k: v for k, v in copy.deepcopy(p).items() if k != "preambleGrants"}
replies = [{"grants": [{**TWO, "words": "invented words"}]}, {"grants": [TWO]}]
asked = []
same("a refused reading is asked for again",
     read_preamble.ask(raw, lambda prompt: (asked.append(prompt), replies.pop(0))[1])["preambleGrants"], [TWO])
same("with what was wrong", "invented words" in asked[1], True)
try:
    read_preamble.ask(raw, lambda prompt: {"grants": [{**TWO, "words": "invented words"}]})
    same("a second bad quote is no reading", "filed", "refused")
except ValueError:
    same("a second bad quote is no reading", "refused", "refused")

# Squares left blank because answers clash there (Listener 3569) take two letters: read by code, though the reader grants nothing.
CLASHES = "Unclued entries are linked; 20 squares where crossing words clash (never involving an unclued answer) should be left blank in the final grid."
BLANKS = {"grants": ["fullSquares"], "count": 20, "words": "20 squares where crossing words clash (never involving an unclued answer) should be left blank"}
clashing = {k: v for k, v in puzzle(preamble=CLASHES).items() if k != "preambleGrants"}
for what, said in (("a reader that grants nothing", []), ("one that forgets the count", [{k: v for k, v in BLANKS.items() if k != "count"}])):
    same(f"clashes left blank are granted with their count, by {what}",
         read_preamble.ask(clashing, lambda prompt, said=said: {"grants": said})["preambleGrants"], [BLANKS])
for what, says, count in (("a count in words", "Twenty-two cells in which answers clash must be left empty.", 22),
                          ("two words of it", "In all, twenty two cells where answers clash remain blank.", 22),
                          ("cells blank only at first (Listener 4199)", "Across and down entries clash in seven cells, which must be left blank initially.", None),
                          ("the same in this order", "Seven cells where entries clash must be left blank initially.", None),
                          ("clashes that are resolved", "Ten cells where answers clash must be resolved. Two others are left blank.", None),
                          ("no count", "Those squares where answers clash should be left blank.", None),
                          ("squares that give no answer a letter (Listener 3129)",
                           "Fourteen of the squares do not contribute letters to any of the answers.", 14),
                          ("squares that give some answers none", "Four of the squares do not contribute letters to the down answers.", None),
                          ("blanks with no clash", "Six squares where no word runs should be left blank.", None)):
    same(f"clashes left blank: {what}", (G.blank_clashes({"preamble": says}) or {}).get("count"), count)

# Printer's Devilry: a fresh reading that leaves out `deletion` goes back; a committed one is not judged.
PD = "Each clue, except 2 Down, is a passage from which the printer has removed a hidden answer, closing the gap."
ONLY = {"grants": ["noDefinition"], "clues": ["across"], "words": "the printer has removed a hidden answer"}
BOTH = {**ONLY, "grants": ["noDefinition", "deletion"]}
devil = {k: v for k, v in puzzle(preamble=PD).items() if k != "preambleGrants"}
replies, asked = [{"grants": [ONLY]}, {"grants": [BOTH]}], []
same("a Devilry reading without deletion is asked for again",
     read_preamble.ask(devil, lambda prompt: (asked.append(prompt), replies.pop(0))[1])["preambleGrants"], [BOTH])
same("and names the clues lacking it", "for 1-across, 4-across, 5-across" in asked[1], True)
same("deletion in a grant of its own will do",
     G.devilry_problems(puzzle(preamble=PD, grants=[ONLY, {**ONLY, "grants": ["deletion"]}])), [])
same("a committed reading without it still validates", G.problems(puzzle(preamble=PD, grants=[ONLY])), [])
same("another sentence's undefined clue needs no deletion",
     G.devilry_problems(puzzle(preamble=PD + " " + SAYS, grants=[BOTH, {**TWO, "clues": ["2-down"]}])), [])
named = "This is a Printer’s Devilry puzzle, in which the letters of each light are left out."
quote = {"grants": ["noDefinition"], "words": "the letters of each light are left out"}
same("the form's name marks its sentence", len(G.devilry_problems(puzzle(preamble=named, grants=[quote]))), 1)

# A clue that also indicates the word removed from its answer (Listener 3207): no clue word says to take it out, so a fresh
# reading that grants `buildsEntry` alone goes back, and the hint builds both and deletes one.
TREES = ("DOWN lights are formed by the removal of one word from another longer one. Down clues consist of a definition of the "
         "longer word, and subsidiary indications to the word removed and to the residue to be entered in the diagram, these "
         "three components appearing in any order. Across clues are normal.")
BUILT = {"grants": ["buildsEntry"], "clues": ["down"],
         "words": "subsidiary indications to the word removed and to the residue to be entered in the diagram"}
SIGNED = {**BUILT, "grants": ["buildsEntry", "deletion"]}
got = G.removed_clued_problems(puzzle(preamble=TREES, grants=[BUILT]))
same("a reading that leaves the removed word's deletion out goes back", [len(got), "for 2-down" in got[0]], [1, True])
same("... and is refused as any fresh reading is", got[0] in read_preamble.refused(puzzle(preamble=TREES, grants=[BUILT])), True)
same("... with it, not", G.removed_clued_problems(puzzle(preamble=TREES, grants=[SIGNED])), [])
latent = "Subsidiary indications refer to the mutilated forms. The letters removed spell a message."
same("a clue to the entry alone needs none", G.removed_clued_problems(
    puzzle(preamble=latent, grants=[{**BUILT, "words": "Subsidiary indications refer to the mutilated forms"}])), [])
same("the run is told how to write it, for the clues it covers",
     G.removed_clued(puzzle(preamble=TREES, grants=[SIGNED]), ["1-across", "2-down"]), ["2-down"])
OWN = {"grants": ["deletion"], "clues": ["down"], "words": "removal of one word from another longer one"}
same("... with the deletion in an item of its own too", G.removed_clued(puzzle(preamble=TREES, grants=[BUILT, OWN]), ["1-across", "2-down"]),
     ["2-down"])
same("... and not where the preamble signs no deletion", G.removed_clued(puzzle(preamble=TREES, grants=[BUILT]), ["2-down"]), [])

import annotation
import validate_annotations
from validate_shape_ops import stamp_device_ops
SEEMS = "Seems well up in standard English"


def taken_out(grant, wp="del(rev<up>([well]SPA) + ins<in>([English]E, [standard]PAR), PEAR)"):
    """The findings on 2-down's wordplay (APPEARS less PEAR) that say an op or a word of it has no place."""
    e = {"number": 2, "direction": "down", "length": 3, "clue": {"text": SEEMS, "enumeration": "7"}, "solution": "APS",
         "alteration": {"from": "APPEARS", "steps": [{"op": "deletion"}], "builds": "entered"}}
    p = {"id": "t-1", "preamble": TREES, "preambleGrants": [grant], "entries": [e]}
    ann = stamp_device_ops(annotation.from_model({"def": "Seems", "wp": wp}, e, p), p["preambleGrants"])
    return [m for m in validate_annotations.shape_warnings("2D", ann, SEEMS, "APS") if "no indicator" in m or "no link" in m]


same("with the grant the removed word is built and taken out", taken_out(SIGNED), [])
same("without it that deletion has no indicator", bool(taken_out(BUILT)), True)
same("the removed word's clue words may not be left out", ["standard" in m for m in taken_out(SIGNED, "rev<up>([well]SPA)")], [True])

# Answers of the theme the preamble says it does not label (Listener 3785): those clues have no definition, and a clue it
# does not name still owes one.
PATCH = "Although I forgot to label any of the vegetables in my vegetable patch, eight of the rows have come up perfectly."
PLOT = {"grants": ["noDefinition"], "clues": ["1-across", "4-across"], "words": "I forgot to label any of the vegetables"}
patch = puzzle(preamble=PATCH, grants=[PLOT])
same("an unlabelled answer's blank definition stands", apply_solution.check_definitions(patch, {"5-across": "Some", "2-down": "Some"}), [])
same("... another clue's does not", apply_solution.check_definitions(patch, {"2-down": "Some"}), ["5-across: no definition given"])
same("... and the quote is the preamble's", G.problems(patch), [])

# A clue that holds a definition of its own light but belongs as a whole to another is not at the wrong number (Listener 3293).
INNARDS = ("Across clues contain a one-word definition of the light to be entered at that number, but belong as a whole to the "
           "longer word used to form an across light elsewhere. Down clues are normal.")
WHOLE = {"grants": ["clueElsewhere"], "clues": ["across"], "words": "belong as a whole to the longer word"}
said = G.misplaced_problems(puzzle(preamble=INNARDS, grants=[WHOLE]))
same("a fresh reading may not call it wrongly numbered", [len(said), "1-across" in said[0], "wordplaySource" in said[0]], [1, True, True])
same("... of the clues it speaks of", G.misplaced_problems(puzzle(preamble=INNARDS, grants=[{**WHOLE, "clues": ["down"]}])), [])
same("... and one that says clues are wrongly numbered may", G.misplaced_problems(puzzle(
    preamble="All across clues are wrongly numbered.", grants=[{**WHOLE, "words": "All across clues are wrongly numbered"}])), [])

# That one grant goes from a fresh reading and the rest of it stands, with no second ask (Listener 2998, 3122).
GROWN = "The across lights are formed by removing the second letter from a longer word. "
CUT = {"grants": ["deletion"], "clues": ["across"], "words": "formed by removing the second letter from a longer word"}
bare = {k: v for k, v in puzzle(preamble=GROWN + INNARDS).items() if k != "preambleGrants"}


def read_once(*grants, of=bare):
    asks = []
    with contextlib.redirect_stderr(io.StringIO()) as log, mock.patch.object(puzzle_schema, "validate", return_value=[]):
        try:
            got = read_preamble.ask(of, lambda prompt: asks.append(prompt) or {"grants": [dict(g) for g in grants]})["preambleGrants"]
        except ValueError as e:
            got = str(e)
    return got, len(asks), log.getvalue()


got, asks, log = read_once(WHOLE, CUT)
same("the good grant is filed without the bad one", (got, asks), ([CUT], 1))
same("... and the log says so", "dropped the clueElsewhere grant" in log, True)
same("a grant of two kinds keeps the other", read_once({**WHOLE, "grants": ["clueElsewhere", "definitionAnywhere"]})[0],
     [{**WHOLE, "grants": ["definitionAnywhere"]}])
got, asks, log = read_once({k: v for k, v in WHOLE.items() if k != "clues"}, CUT)
same("one that reaches normal clues too is still refused", ("wordplaySource" in got, asks, log), (True, 2, ""))
same("a wrong quote is still refused, whatever stands beside it", "is not words of the preamble" in read_once(
    WHOLE, {**CUT, "words": "words nobody printed here"})[0], True)
wrongly = {**bare, "preamble": "All across clues are wrongly numbered."}
NUMBERED = {**WHOLE, "words": "All across clues are wrongly numbered"}
same("clues that are wrongly numbered keep the grant", read_once(NUMBERED, of=wrongly)[:2], ([NUMBERED], 1))

# partnerClue: a run-together clue's partner words are no link words; an ordinary clue's stray words still are.
import validate_shape_warn as VW
RT = "Clues to the pairs of across answers have been run together."
RTG = {"grants": ["partnerClue"], "clues": ["12-across"], "words": "Clues to the pairs of across answers have been run together"}
RTCLUE = "10 returns in time to depress viewer, including fine drama series in cut"
rt = {"id": "t-2", "preamble": RT, "preambleGrants": [RTG], "entries": [
    {"number": 12, "direction": "across", "clue": {"text": RTCLUE, "enumeration": "6"}},
    {"number": 13, "direction": "across", "clue": {"text": "See 12", "enumeration": "8"}, "wordplaySource": "12-across",
     "annotation": {"definitions": [{"text": "See", "at": 0}], "wordplay": {"op": "container", "indicators": [
         {"text": "including", "at": RTCLUE.index("including")}], "parts": [
         {"words": "cut", "at": RTCLUE.index("cut"), "gives": "LOIN"},
         {"words": "fine", "at": RTCLUE.index("fine"), "gives": "OK"}]}}}]}
spans = G.partner_spans(rt, "12-across")
same("the partner's filed words are found in the clue", sorted(t for _, t in spans), ["cut", "fine", "including"])
same("a clue the grant does not name has none", G.partner_spans(rt, "13-across"), [])
rt_no = copy.deepcopy(rt)
rt_no["preambleGrants"] = []
same("no grant, no partner words", G.partner_spans(rt_no, "12-across"), [])
rt_bad = copy.deepcopy(rt)
rt_bad["entries"][1]["annotation"]["wordplay"]["parts"][0]["at"] = 3     # a span that is not these letters in this clue
same("a span whose letters the clue does not print there is dropped", [t for _, t in G.partner_spans(rt_bad, "12-across")].count("cut"), 0)
own = {"definitions": [{"text": "depress", "at": RTCLUE.index("depress")}],
       "wordplay": {"op": "container", "indicators": [{"text": "in", "at": 11}], "parts": [
           {"words": "time", "at": 14, "gives": "HR"}, {"words": "10", "at": 0, "gives": "EMMA"}]}}
stray = VW.stored_link_words(own["wordplay"], own, RTCLUE)
same("without the grant the partner's words are link words", any("viewer" in w for w in stray), True)
held = VW.stored_link_words(own["wordplay"], {**own, "_partnerSpans": spans}, RTCLUE)
same("with it the partner's stretch is no link word, and the words outside it still are", held, ["returns", "to"])
# near miss: an ordinary clue whose stray word is not the partner's keeps it, whatever the grant says
plain = "10 returns in time to depress viewer, but lately"
held = VW.stored_link_words(own["wordplay"], {**own, "_partnerSpans": []}, plain)
same("an ordinary clue's stray words are still refused", any("viewer" in w for w in held), True)
early = VW.stored_link_words(own["wordplay"], {**own, "_partnerSpans": [(0, "10")]}, plain)
same("a partner span at the clue's start excuses nothing after it", any("viewer" in w for w in early), True)

# Listener 4081: every clue is two side by side, and no entry files the one that is not for the grid.
TWO = "Each clue is actually two clues side by side, to words of equal length."
TWOCLUE = "Hello Sailor! Captain RN in variety entertainment"
two = {"id": "t-3", "preamble": TWO, "preambleGrants": [{"grants": ["partnerClue"], "words": TWO[:-1]}], "entries": [
    {"number": 10, "direction": "across", "clue": {"text": TWOCLUE, "enumeration": "4"}}]}
marks = G.partner_marks(two, "10-across")
same("a partner no entry files is known by the preamble", marks, {"_partnerUnfiled": True})
same("run together, but not said to be two clues side by side", G.partner_marks({**two, "preamble": RT}, "10-across"), {})
same("no grant, no unfiled partner", G.partner_marks({**two, "preambleGrants": []}, "10-across"), {})
same("a filed partner is its words", G.partner_marks(rt, "12-across"), {"_partnerSpans": spans})
own = {"definitions": [{"text": "Captain", "at": 14}], "wordplay": {"op": "charade", "parts": [
    {"words": "Hello", "at": 0, "gives": "AH"}, {"words": "Sailor", "at": 6, "gives": "AB"}]}}
same("the clue's other half is no link word", VW.stored_link_words(own["wordplay"], {**own, **marks}, TWOCLUE), [])
same("without the mark it is", bool(VW.stored_link_words(own["wordplay"], own, TWOCLUE)), True)
gap = "Hello lately Sailor! Captain RN in variety entertainment"
own = {"definitions": [{"text": "Captain", "at": 21}], "wordplay": {"op": "charade", "parts": [
    {"words": "Hello", "at": 0, "gives": "AH"}, {"words": "Sailor", "at": 13, "gives": "AB"}]}}
same("a stray word inside the used half still is one", VW.stored_link_words(own["wordplay"], {**own, **marks}, gap), ["lately"])
lead = "Perhaps hello Sailor! Captain RN in variety entertainment"
own = {"definitions": [{"text": "Captain", "at": 22}], "wordplay": {"op": "charade", "parts": [
    {"words": "hello", "at": 8, "gives": "AH"}, {"words": "Sailor", "at": 14, "gives": "AB"}]}}
same("only one side is the partner's", VW.stored_link_words(own["wordplay"], {**own, **marks}, lead), ["Perhaps"])

# Listener 1430: each clue's second line is the next answer's, filed or not; the first line's own stray words stay links.
NEXT = "There are clues, the first line of which refers to the light to be inserted, the second line containing a clue to the next light."
NEXTCLUE = "Hawker found north of the border. A trail for the unwary in disorder."
lined = {"id": "t-5", "preamble": NEXT, "preambleGrants": [{"grants": ["partnerClue"], "words": NEXT[10:-1]}], "entries": [
    {"number": 2, "direction": "across", "clue": {"text": NEXTCLUE}}]}
marks = G.partner_marks(lined, "2-across")
same("the preamble gives each clue's second line to the next answer", marks, {"_partnerLine": True})
same("no grant, no second line", G.partner_marks({**lined, "preambleGrants": []}, "2-across"), {})
same("a preamble that only runs clues together says nothing of lines", G.partner_marks({**lined, "preamble": RT}, "2-across"), {})
leaf = {"words": "Hawker", "at": 0, "gives": "YAGGER"}
own = {"definitions": [{"text": "Hawker", "at": 0}], "wordplay": leaf}
held = " ".join(VW.stored_link_words(leaf, {**own, **marks}, NEXTCLUE))
same("the second line is no link word", "unwary" in held or "trail" in held, False)
same("the rest of the first line still is", "border" in held, True)
held = " ".join(VW.stored_link_words(leaf, {**own, **marks}, NEXTCLUE.replace(". A trail", " a trail")))
same("with no line break to be seen nothing is excused", "unwary" in held, True)

# Listener 1430: the clues take no light (offGrid), and each line's second sentence is the clue to the next one.
import annotation
import groups
CHAINED = "Port, and the next, A literal omission."
chain = {"id": "t-4", "preamble": RT, "preambleGrants": [{"grants": ["partnerClue"], "words": RTG["words"]}], "entries": [], "offGrid": [
    {"label": "1", "clue": {"text": CHAINED}, "solution": "BRISTOL"},
    {"label": "2", "clue": {"text": "Poee poee."}, "solution": "LIPOGRAM", "wordplaySource": "1-offgrid",
     "annotation": {"definitions": [{"text": "Poee", "at": 0}],
                    "wordplay": {"words": "A literal omission", "at": CHAINED.index("A literal"), "gives": "LIPOGRAM"}}}]}
filed = [(CHAINED.index("A literal"), "A literal omission")]
same("a clue line's partner words are the ones the next line quotes", G.partner_spans(chain, "1-offgrid"), filed)
view = groups.alone(chain, "1-offgrid")
same("the same on the line's own light", G.partner_spans(view, "1-across"), filed)
same("and the next line finds its source there", annotation.wordplay_clue(groups.alone(chain, "2-offgrid")["entries"][0],
                                                                       groups.alone(chain, "2-offgrid"))[0], CHAINED)

# Listener 1486: a clue line leads to two answers, one for each solution, each from its own half (`alsoAnswers`).
TWINS = "Some wine on a boat and hearing the value of speech"
twin = {"id": "t-5", "preamble": RT, "preambleGrants": [{"grants": ["partnerClue"], "words": RTG["words"]}], "entries": [], "offGrid": [
    {"label": "a", "answers": 2, "clue": {"text": TWINS}, "solution": "PORTTALK",
     "annotation": {"definitions": [], "wordplay": {"words": "Some wine", "at": 0, "gives": "PORT"}},
     "alsoAnswers": [{"annotation": {"definitions": [], "wordplay": {"words": "the value", "at": TWINS.index("the value"), "gives": "TALK"}}}]}]}
halves = [(0, "Some wine"), (TWINS.index("the value"), "the value")]
same("each answer of a clue line is the other's partner",
     [G.partner_spans(groups.alone(twin, cid), "1-across") for cid in ("1-offgrid", "1-offgrid/2")], [halves[1:], halves[:1]])
twin_ann = groups.alone(twin, "1-offgrid")["entries"][0]["annotation"]
same("its words are no link words of this one, and any past them still are",
     VW.stored_link_words(twin_ann["wordplay"], {**twin_ann, "_partnerSpans": halves[1:]}, TWINS), ["of speech"])
ungranted = {**twin, "preambleGrants": []}
same("no grant, no twin's words", G.partner_spans(groups.alone(ungranted, "1-offgrid"), "1-across"), [])
# Listener 1530: off the light too, the second answer is named whole, or it is given its own words for the partner's.
same("the second answer of a line is the first's partner on the whole puzzle",
     [G.partner_marks(twin, groups.answer_id(groups.line_entry(twin, cid))) for cid in ("1-offgrid", "1-offgrid/2")],
     [{"_partnerSpans": halves[1:]}, {"_partnerSpans": halves[:1]}])

# definitionAnywhere (Listener 1246): a flagged entry's definition may sit in the middle of its clue, no other's.
ANY = ("Every numbered clue contains a clue to the light itself and clues to each of two different anagrams or "
       "pseudo-anagrams of the light, though not necessarily in this order.")
RIVET = "Contrive without study to fasten a French window-pane"


def rivet(**kw):
    return {"id": "x-9", "preamble": ANY, "entries": [{"number": 27, "direction": "across", "length": 5,
            "clue": {"text": RIVET, "enumeration": "5"}}], **kw}


flag = {"grants": ["definitionAnywhere"], "words": "though not necessarily in this order"}
mid = {"27-across": "to fasten"}
same("a flagged puzzle's mid-clue definition is accepted",
     apply_solution.check_definitions(rivet(preambleGrants=[flag]), mid), [])
for what, kw in (("no reading", {}), ("an empty reading", {"preambleGrants": []}),
                 ("a grant of other entries", {"preambleGrants": [{**flag, "clues": ["down"]}]})):
    got = apply_solution.check_definitions(rivet(**kw), mid)
    same(f"the same preamble with {what} is refused", ["sits in the middle" in p for p in got], [True])
got = apply_solution.check_definitions(rivet(preambleGrants=[flag]), {"27-across": "to secure"})
same("flagged or not, the definition is words of the clue", ["is not words of the clue" in p for p in got], [True])
same("the grant is words of the preamble", G.problems(rivet(preambleGrants=[flag])), [])

# A run withdrawn for a grant the reading missed (annotate_check.py --withdraw --grant): the preamble is read
# once more, and only what that reading grants of the named kind is filed.
import tempfile
import failed_inputs

SOUND = "In every clue the two parts of the answer are clued, split by sound."
HOMOPHONE = {"grants": ["homophone"], "words": "split by sound"}
missed = puzzle(grants=[], preamble=SOUND)
asked_for = {"grants": ["homophone"], "clues": []}
with tempfile.TemporaryDirectory() as tmp:
    mark, prompts = Path(tmp) / "t-1.reread", []

    def reader(*grants):
        return lambda prompt: (prompts.append(prompt), {"grants": list(grants)})[1]
    got = read_preamble.reread(missed, asked_for, "41 clues are homophones", reader(HOMOPHONE), mark)
    same("a signed grant is filed", got["preambleGrants"], [HOMOPHONE])
    same("the reader is told what the run said, as a claim",
         ["41 clues are homophones" in prompts[0], "It is a claim" in prompts[0]], [True, True])
    hashes = [failed_inputs.input_hash("t-1", ("puzzle", x)) for x in (missed, got)]
    same("and the puzzle's inputs change, so its record is due", hashes[0] != hashes[1], True)
    same("a second withdrawal does not read the same preamble again",
         [read_preamble.reread(missed, asked_for, "again", reader(HOMOPHONE), mark), len(prompts)], [None, 1])
    changed = {**missed, "preamble": SOUND + " Numbers give lengths."}
    same("a changed preamble is read again",
         read_preamble.reread(changed, asked_for, "x", reader(HOMOPHONE), mark) is not None, True)
    mark.unlink()
    same("a reading that grants nothing files nothing, whatever the run claims",
         read_preamble.reread(missed, asked_for, "they are homophones", reader(), mark), None)
    mark.unlink()
    try:
        read_preamble.reread(missed, asked_for, "x", reader({**HOMOPHONE, "words": "all clues are puns"}), mark)
        same("a grant in words the preamble does not print is refused", "filed", "refused")
    except ValueError:
        same("a grant in words the preamble does not print is refused", mark.exists(), False)
    both = {**HOMOPHONE, "grants": ["noDefinition", "homophone"]}
    same("only the named kind is taken",
         read_preamble.reread(missed, asked_for, "x", reader(both), mark)["preambleGrants"], [HOMOPHONE])
    mark.unlink()
    held_already = puzzle(grants=[HOMOPHONE], preamble=SOUND)
    same("a grant already held is nothing new",
         read_preamble.reread(held_already, asked_for, "x", reader(HOMOPHONE), mark), None)


# A model call out of time is one line and exit 75 (no verdict), not a traceback. The wait for a slot is not
# part of the model's time: the launcher is handed the limit and the caller's own deadline allows for a queue.
limits, parked = [], []


def out_of_time(cmd, **kwargs):
    limits.append((kwargs["env"][claude_call.LIMIT_VAR], kwargs["timeout"]))
    return subprocess.CompletedProcess(cmd, claude_call.LIMIT_EXIT, "", "")


def grants_nothing(cmd, **kwargs):
    return subprocess.CompletedProcess(cmd, 0, '{"grants": []}', "")


def run_reader(puzzle_now, argv, tmp, run=out_of_time):
    said = io.StringIO()
    with mock.patch.object(subprocess, "run", run), \
            mock.patch.object(claude_call, "env", lambda: {}), \
            mock.patch.object(read_preamble.puzzle_paths, "find", lambda pid: Path(f"{pid}.json")), \
            mock.patch.object(read_preamble, "read_puzzle_file", lambda path: puzzle_now), \
            mock.patch.object(read_preamble, "park", lambda pid, why: parked.append((pid, why))), \
            mock.patch.object(read_preamble.gitio, "live_checkout", lambda root=None: Path(tmp)), \
            contextlib.redirect_stderr(said):
        return read_preamble.main(argv), said.getvalue()


unread = {k: v for k, v in puzzle().items() if k != "preambleGrants"}
with tempfile.TemporaryDirectory() as tmp:
    same("a timed-out reading is deferred, in one line", list(run_reader(unread, ["ct-1", "--model", "opus"], tmp)),
         [read_preamble.DEFERRED, "read_preamble: ct-1: model call timed out: claude (opus) gave no reply in 600s\n"])
    same("the model is given 600 s, the queue more", limits, [("600", 600 + claude_call.QUEUE_S)])

    lacked = Path(tmp) / "lacked.grant"
    lacked.write_text('{"grants": ["homophone"], "clues": []}')
    held = puzzle(grants=[], preamble=SOUND)
    ask_file = Path(tmp) / ".failed_fills" / "ct-1.ask"
    code, _ = run_reader(held, ["ct-1", "--missing", str(lacked), "--why", "they sound"], tmp)
    same("a second reading whose call failed keeps the ask", [code, ask_file.exists(), parked],
         [read_preamble.DEFERRED, True, []])
    with mock.patch.object(read_preamble.gitio, "live_checkout", lambda root=None: Path(tmp)):
        same("so a puzzle already read is due one before its next run", read_preamble.due("ct-1", held), True)
    code, _ = run_reader(held, ["ct-1"], tmp, grants_nothing)
    same("made before that run and adding nothing, it parks the puzzle and launches nothing",
         [code, ask_file.exists(), parked], [1, False, [("ct-1", "they sound")]])

    ask_file.write_text('{"grants": ["homophone"], "clues": [], "why": "they sound"}')
    parked.clear()
    code, _ = run_reader(puzzle(grants=[HOMOPHONE], preamble=SOUND), ["ct-1"], tmp, out_of_time)
    same("an ask another reading already met is dropped, with no call and no park",
         [code, ask_file.exists(), parked], [0, False, []])

# A reading that was paid for is never paid for twice: when the file cannot be written, the reply and the ask stay,
# and the next run files it with no call. (A reload under a running reading once failed the write's own imports.)
with tempfile.TemporaryDirectory() as tmp:
    calls, filed = [], []

    def grants_homophone(cmd, **kwargs):
        calls.append(kwargs["input"])
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"grants": [HOMOPHONE]}), "")

    def cannot_write(path, puzzle):
        raise ImportError("cannot import name 'new' from 'old'")
    fills = Path(tmp) / ".failed_fills"
    left = lambda: sorted(p.name for p in fills.iterdir())
    lacked = Path(tmp) / "lacked.grant"
    lacked.write_text('{"grants": ["homophone"], "clues": []}')
    with mock.patch.object(read_preamble, "write_puzzle_file", cannot_write):
        code, _ = run_reader(held, ["ct-1", "--missing", str(lacked), "--why", "they sound"], tmp, grants_homophone)
    same("a reading that cannot be filed is kept with its ask", [code, len(calls), left()],
         [read_preamble.DEFERRED, 1, ["ct-1.ask", "ct-1.reading", "ct-1.reread"]])
    with mock.patch.object(read_preamble, "write_puzzle_file", lambda path, p: filed.append(p["preambleGrants"])):
        code, _ = run_reader(held, ["ct-1"], tmp, grants_homophone)
    same("and the next run files it, with no second call", [code, len(calls), filed, left()],
         [0, 1, [[HOMOPHONE]], ["ct-1.reread"]])

# Every module a write needs is in memory before a model call, so one first imported after it cannot fail.
written = """
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, "tools")
import claude_call, puzzle_write
claude_call.run(["true"], "", env={}, cwd=".", timeout=5)
ours = lambda: {n for n, m in list(sys.modules.items()) if "/tools/" in (getattr(m, "__file__", None) or "")}
before = ours()
puzzle = json.loads(sys.stdin.read())
with tempfile.TemporaryDirectory() as tmp:
    puzzle_write.write_puzzle_file(Path(tmp) / f"{puzzle['id']}.json", puzzle)
print(sorted(ours() - before))
"""
fixture = Path(puzzle_write.ROOT, "tests/fixtures/live-times-18184.json").read_text()
r = subprocess.run([sys.executable, "-c", written], input=fixture, capture_output=True, text=True,
                   cwd=puzzle_write.ROOT, check=False)
same("a write after a model call imports nothing new", [r.returncode, r.stdout.strip(), r.stderr[-500:]], [0, "[]", ""])

# Letters moved to share a cell once the grid is complete are entered a letter a square: no fullSquares (Listener 4272).
MOVED = ("In the completed grid, every instance of certain letters must be moved thematically from three thematic names, "
         "to share a cell with another letter, leaving its original cell blank.")
ENTERED = "Every instance of certain letters must be moved to share a cell with another letter before entry."
SHARE = {"grants": ["fullSquares"], "words": "to share a cell with another letter"}
for said, want in ((MOVED, []), (ENTERED, [SHARE])):
    same(f"the grant on {said!r}", G.with_squares_read({"preamble": said, "entries": []}, [SHARE]), want)

# Two solutions of one design, each clue line printing a clue of both: a partner's words are no link words (Listener 1571).
TWO = "There are two solutions; the design is the same for each solution."
pair = {"preamble": TWO, "entries": [], "offGrid": [{"label": "a", "answers": 2, "clue": {"text": "x"}},
                                                    {"label": "b", "clue": {"text": "y"}}]}
same("partnerClue for the lines of two answers", G.with_squares_read(pair, []),
     [{"grants": ["partnerClue"], "clues": ["1-offgrid"], "words": "There are two solutions"}])
same("no line of two answers, no grant", G.with_squares_read({**pair, "offGrid": pair["offGrid"][1:]}, []), [])
same("the preamble says nothing of two, no grant", G.with_squares_read({**pair, "preamble": "Punctuation is to be ignored."}, []), [])

HEARD = ("The words to be inserted in the diagram sound the same as the answers to the clues, but are spelt differently "
         "(and, of course, have different meanings). Thus the clue ' vision ' would be answered by ' site '.")
same("every word entered by sound, of another meaning, leaves each clue without its definition",
     G.with_squares_read({"preamble": HEARD}, []), [{"grants": ["noDefinition"], "words": HEARD.split(". Thus")[0]}])
for said in ("Some answers are homophones and are to be entered as heard.",
             "The words to be inserted in the diagram sound the same as the answers to the clues.",
             "Twelve of the words to be inserted in the diagram sound the same as the answers to the clues, but have different meanings."):
    same(f"an ordinary homophone preamble does not earn it: {said}", G.with_squares_read({"preamble": said}, []), [])

sys.exit(1 if fails else 0)
