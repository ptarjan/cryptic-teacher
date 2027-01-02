#!/usr/bin/env python3
# A refused write must name entries by the id the _ann file uses, with no traceback.
#
#     python3 tests/test_apply_refusal.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path
import _path  # puts tools/ on sys.path
import apply_annotations as A, fetch_puzzle, puzzle_integrity, groups
import puzzle_io
from _check import indented as check, fails

# A real annotated puzzle (a frozen copy in tools/fixtures) whose first
# annotated entry's definition loses its words.
path = Path("tools/fixtures/quiptic-619.json")
puzzle = puzzle_io.read_puzzle_file(path)
idx = next(i for i, e in enumerate(puzzle["entries"]) if (e.get("annotation") or {}).get("definitions"))
del puzzle["entries"][idx]["annotation"]["definitions"][0]["text"]
eid = groups.entry_id(puzzle["entries"][idx])
try:
    puzzle_integrity.refuse_bad_write(puzzle)
    check("write refused", False)
except puzzle_integrity.RefusedWrite as err:
    msg = A.refusal(path, puzzle, err)
    check("entry id named", f"{eid} definitions[0]: missing required key 'text'" in msg)
    check("no entries[N] path left", "entries[" not in msg)
    check("no Traceback", "Traceback" not in msg)
    print(msg)

# A cold solve's stated definition must sit at one end of its clue: the one
# that defined HALLWAY by the middle words "entrance area" is refused.
import apply_solution
hw = puzzle_io.read_puzzle_file(fetch_puzzle.resolve_puzzle("everyman-4168"))
hw = {**hw, "entries": [e for e in hw["entries"] if groups.entry_id(e) == "15-across"]}
got = apply_solution.check_definitions(hw, {"15-across": "entrance area"})
check("middle definition refused", len(got) == 1 and "sits in the middle" in got[0])
check("end definition passes", not apply_solution.check_definitions(hw, {"15-across": "At midpoint"}))
check("definition not in the clue refused",
      "not words of the clue" in "".join(apply_solution.check_definitions(hw, {"15-across": "corridor"})))
answers, defs = apply_solution.split_fill({"15-across": "HALLWAY"})
check("bare answer string needs a definition",
      apply_solution.check_definitions(hw, defs) == ["15-across: no definition given"])
# cryptic-21071 COLLYWOBBLES: only who says the spoonerism follows the definition.
sp = lambda text: {**hw, "entries": [{**hw["entries"][0], "clue": {"text": text}}]}
check("a definition before 'said Spooner' passes", not apply_solution.check_definitions(
    sp('"A fool mends boots for butterflies" said Spooner'), {"15-across": "butterflies"}))
check("Spooner's own wordplay is no definition", "sits in the middle" in "".join(apply_solution.check_definitions(
    sp("Butterflies for a fool who mends a boot, said Spooner"), {"15-across": "boot"})))
check("nor are words with more than Spooner after them", "sits in the middle" in "".join(apply_solution.check_definitions(
    sp("A fool for butterflies said Spooner mends boots"), {"15-across": "butterflies"})))
# listener-3402 MUU-MUU: the count "(6,hyphen)", kept in the clue's words, is no words after the definition.
for count in ("(6,hyphen)", "(6, hyphened)", "(6, hyphenated)", "(6, two words)"):
    check(f"a definition before the count {count} ends the clue", not apply_solution.check_definitions(
        sp(f"Upper-class in character, M first to undo dress. {count}"), {"15-across": "dress"}))
check("a hyphen in the clue's own words is no count", "sits in the middle" in "".join(apply_solution.check_definitions(
    sp("Upper-class in character, M first to undo dress with six hyphen marks"), {"15-across": "dress"})))
# listener-3402 OUTHERE, answered NOTHERE: its fellows are each a listed word and one letter more, and it is not.
plus_one = {f"{n}-down": w for n, w in enumerate(
    "GALHE RUGLE NOOSPE SADORE LIDR LKOURE LADYERS CAMELIS LAROMA PAUXA GQAIN".split(), 11)}
extra = lambda ans, fellows=plus_one, **kw: apply_solution.check_extra_letter(
    {}, {eid: "".join(sorted(w)) for eid, w in {**fellows, "10-down": ans}.items()}, {**fellows, "10-down": ans}, **kw)
said = extra("NOTHERE")
check("an answer that is no word and a letter, as its fellows are, is refused alone", len(said) == 1 and "10-down: NOTHERE" in said[0])
check("a word and a letter passes", not extra("OUTHERE"))
check("a listed word passes", not extra("DENTATE"))
check("a few fellows make no rule", not extra("NOTHERE", dict(list(plus_one.items())[:8])))
check("fellows that keep no such rule do not fire", not extra("NOTHERE", {**plus_one, "30-down": "QXZVK", "31-down": "ZZQXV"}))
check("notListed lets the answer stand", not extra("NOTHERE", rejects={"10-down": "NOTHERE"}))
check("an answer this run does not give is not asked", not extra("NOTHERE", skip={"10-down"}))
# listener-3507 STATITS and EISTRB6, which are STATIST and E1STRB6: the rows of jumbles read on as a text, which was not read.
rows = ["STATITSICSPL", "OVERSEASSEND", "ERSAVAILABLE"]
lights = {f"{n}-across": (x, y, rows[y][x:x + 4]) for n, (x, y) in enumerate(((x, y) for y in range(3) for x in (0, 4, 8)), 1)}
text_page = {"entries": [{"number": int(eid.split("-")[0]), "direction": "across", "length": 4, "position": {"x": x, "y": y}}
                         for eid, (x, y, _) in lights.items()]}
text_cells = {(x + i, y): {eid: ch} for eid, (x, y, held) in lights.items() for i, ch in enumerate(held)}
reads = lambda froms, **kw: apply_solution.check_rows_read(
    text_page, {eid: held for eid, (_, _, held) in lights.items()}, froms, text_cells, **kw)
turned = {eid: held[::-1] for eid, (_, _, held) in lights.items()}
said = reads(turned)
check("jumbles whose rows read on as a text are refused, the text printed",
      len(said) == 1 and "AVAILABLE, OVERSEAS, PLOVERS, SENDERS" in said[0] and "".join(rows) in said[0])
# listener-3507 CROWS, which is CAAWS, from AWACS: it held NRLAE and FARLO out of the order the text wants.
check("the refusal doubts the answer that crosses a letter out of order",
      "moves a letter another answer crosses" in said[0] and "it is the wrong word: reparse its clue" in said[0])
check("rowsRead lets the fill stand", not reads(turned, read=["1-across"]))
check("a page of few jumbles is not asked", not reads({"1-across": turned["1-across"]}))
# listener-664 ΚΡΗΜΝΑ, answered ΚΡΑΜΝΑ: its neighbour in the ladder holds the unchecked letter that no square does.
ladder = {"looseClues": True, "alphabet": "greek", "preamble": "As in Nos. 529 and 551, each rung has five of its letters in common with the next.",
          "offGrid": [{"clue": {"text": ""}}, {"clue": {"text": ""}}, {"clue": {"text": ""}}],
          "entries": [{"number": 17, "direction": "down", "length": 6, "clue": {"lines": [1]}},
                      {"number": 12, "direction": "across", "length": 6, "clue": {"lines": [2]}}]}
rungs = lambda word, page=ladder, **kw: apply_solution.check_ladder(
    page, {"17-down": word, "12-across": "ΚΡΗΝΑΙ", "3-offgrid": "ΚΡΗΝΑΣ"}, **kw)
said = rungs("ΚΡΑΜΝΑ")
check("a rung that shares too few letters with the next is refused",
      len(said) == 1 and "17-down ΚΡΑΜΝΑ and 12-across ΚΡΗΝΑΙ" in said[0] and "share 4 letters" in said[0])
check("rungs that keep the ladder's rule pass", not rungs("ΚΡΗΜΝΑ"))
check("a neighbour that is an anagram is refused", len(rungs("ΙΑΝΗΡΚ")) == 1)
check("rungs of two lengths are not compared", not rungs("ΚΡΑΜΝ"))
check("a page that states no such rule is not asked", not rungs("ΚΡΑΜΝΑ", {**ladder, "preamble": "A ladder."}))
check("notListed lets a rung stand", not rungs("ΚΡΑΜΝΑ", rejects={"17-down": "ΚΡΑΜΝΑ"}))
# book-30031 ALSO: the definition stands between the hidden letters and their indicator.
hid = sp("Cathedral songsters too taken in")
check("a mid-clue definition beside its hidden answer passes", not apply_solution.check_definitions(
    hid, {"15-across": "too"}, answers={"15-across": "ALSO"}))
check("an answer the clue does not hide is still refused", "sits in the middle" in "".join(
    apply_solution.check_definitions(hid, {"15-across": "too"}, answers={"15-across": "ALTO"})))
check("nor does one inside a single word count", "sits in the middle" in "".join(
    apply_solution.check_definitions(hid, {"15-across": "too"}, answers={"15-across": "SONG"})))
# book-8053 HUNT, answered SUIT: the clue hides a word that differs only in unchecked cells.
hunt = {**hw, "entries": [{**hw["entries"][0], "length": 4, "position": {"x": 0, "y": 0}, "direction": "across",
                           "clue": {"text": "Pursuit from which untold arguments spring"}}]}
hunt_cells = {(0, 0): {"a": 1}, (1, 0): {"a": 1, "b": 1}, (2, 0): {"a": 1}, (3, 0): {"a": 1, "b": 1}}
hides = lambda ans, **kw: apply_solution.check_hidden(
    hunt, {"15-across": ans}, {"15-across": "Pursuit"}, hunt_cells, **kw)
check("a rival hidden word fitting the crossings is refused, named", "hides HUNT" in "".join(hides("SUIT")))
check("the hidden word itself passes", not hides("HUNT"))
check("a rival the crossings rule out does not fire", not hides("RACE"))
check("notHidden lets the answer stand", not hides("SUIT", rejects={"15-across": "HUNT"}))
# ftcryptic-13143 SHMO, answered SIMP: an &lit hides its answer inside the definition, which is the whole clue.
shmo = {**hw, "entries": [{**hunt["entries"][0], "clue": {"text": "One responsible for some foolish moments?"}}]}
shmo_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 == 0 else {"a": 1} for i in range(4)}
lit = lambda ans, d: apply_solution.check_hidden(shmo, {"15-across": ans}, {"15-across": d}, shmo_cells)
check("a rival hidden in a whole-clue definition is refused",
      "hides SHMO" in "".join(lit("SIMP", "One responsible for some foolish moments")))
check("the &lit's own hidden answer passes", not lit("SHMO", "One responsible for some foolish moments"))
check("a rival inside a definition that is not the whole clue does not fire", not lit("SIMP", "foolish moments"))
# listener-1896 SOWSE, answered SOUSE: hidden from the start of one word into the next, and its W is a letter the page prints.
sow = {**hw, "preamble": "All are in Chambers's. Unchecked letters occur in WE, FIN! R = reversed; ignore punctuation.", "entries": [
    {**{k: v for k, v in hw["entries"][0].items() if k != "solution"}, "length": 5, "position": {"x": 0, "y": 0}, "direction": "across",
     "clue": {"text": "Not a purse from a sow's ear but pickled pork", "enumeration": "5"}}]}
sow_cells = {(i, 0): {"15-across": ch, **({"b": ch} if i in (1, 3, 4) else {})} for i, ch in enumerate("SOUSE")}
sow_hides = lambda ans: apply_solution.check_hidden(sow, {"15-across": ans}, {"15-across": "pickled pork"}, sow_cells)
check("a rival hidden from a word's start into another is refused", "hides SOWSE" in "".join(sow_hides("SOUSE")))
check("the word so hidden passes", not sow_hides("SOWSE"))
check("whole words are still not hidden", not apply_solution.check_hidden(
    {**sow, "entries": [{**sow["entries"][0], "clue": {"text": "Be low pickled pork", "enumeration": "5"}}]},
    {"15-across": "SOUSE"}, {"15-across": "pickled pork"}, {}))
check("the printed unchecked letters are read without the page's key",
      apply_solution.printed_unchecked(sow["preamble"]) == ["WEFIN"])
loose = lambda ans, phrase, skip=(), **kw: apply_solution.check_unchecked(
    {**sow, "preamble": f"Unchecked letters occur in {phrase}. R = reversed."}, {"15-across": ans},
    {(i, 0): {"15-across": ch} for i, ch in enumerate(ans)}, skip=skip, **kw)
said = "".join(loose("SOUSE", "WE'S SO"))
check("an unchecked letter the page does not print is refused, its light named",
      "U too many, W missing" in said and "15-across SOUSE (U)" in said)
check("the letters it prints pass, in any order", not loose("SOWSE", "WE'S SO"))
check("a phrase of another length is of some lights only, and not asked", not loose("SOUSE", "WE'S SOON"))
check("an answer the paper printed is not doubted", not loose("SOUSE", "WE'S SO", skip={"15-across"}))
check("notPhrase lets the fill stand", not loose("SOUSE", "WE'S SO", rejects={"15-across": "W"}))
check("a solve's checks ask it", "unchecked letters, and the fill's are not" in "".join(
    apply_solution.fill_problems({**sow, "preamble": "Unchecked letters occur in WE'S SO."}, {"15-across": "SOUSE"},
                                 {"15-across": "pickled pork"})[2]))
# cyclops-72 PRIVATES, answered PRIMATES: the word before the letter swap, differing in an unchecked cell.
priv = {**hw, "entries": [{**hw["entries"][0], "length": 8, "position": {"x": 0, "y": 0}, "direction": "across",
                           "clue": {"text": "Churchmen against replacing first of medieval organs"}}]}
priv_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 == 0 else {"a": 1} for i in range(8)}
swaps = lambda ans, d, cells=priv_cells, **kw: apply_solution.check_replaced(
    priv, {"15-across": ans}, {"15-across": d}, cells, **kw)
check("the word before a letter swap is refused, its rival named", "PRIVATES" in "".join(swaps("PRIMATES", "Churchmen")))
check("the word after the swap passes", not swaps("PRIVATES", "organs"))
check("a swap in a checked cell does not fire", not swaps(
    "PRIMATES", "Churchmen", {(i, 0): {"a": 1, "b": 1} for i in range(8)}))
check("notSwap lets the answer stand", not swaps(
    "PRIMATES", "Churchmen", rejects={"15-across": "PRIVATES"}))
# timesjumbo-926 CELEBRATED, answered CEREBRATED: changing one side turns an R into L in an unchecked cell.
side = {**hw, "entries": [{**hw["entries"][0], "length": 10, "position": {"x": 0, "y": 0}, "direction": "across",
                           "clue": {"text": "Thought changing one side would make one famous here"}}]}
side_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 else {"a": 1} for i in range(10)}
sided = lambda ans, d, cells=side_cells, puzzle=side, **kw: apply_solution.check_replaced(
    puzzle, {"15-across": ans}, {"15-across": d}, cells, **kw)
check("the word before a change of sides is refused, its rival named",
      "CELEBRATED" in "".join(sided("CEREBRATED", "Thought")))
check("a change of sides in a checked cell does not fire", not sided(
    "CEREBRATED", "Thought", {(i, 0): {"a": 1, "b": 1} for i in range(10)}))
check("notSwap lets the answer before a change of sides stand", not sided(
    "CEREBRATED", "Thought", rejects={"15-across": "CELEBRATED"}))
check("a clue that changes no side does not fire", not sided("CEREBRATED", "Thought", puzzle={
    **side, "entries": [{**side["entries"][0], "clue": {"text": "Thought to be famous on one side"}}]}))
# listener-2534 DELAWARE, answered DELAMARE: an M turned over is a W. Four lights share the clue line, so none carries its words.
line = "Faults in red items uncommonly required/Walter wanting fifth part upset, it's clear — I go into sea near Dover"
dela = {**priv, "looseClues": True, "offGrid": [{"clue": {"text": line, "enumeration": "8"}, "answers": 4}],
        "entries": [{**priv["entries"][0], "clue": {"lines": [1]}}]}
dela_cells = {(i, 0): {"a": 1} if i in (2, 4, 5) else {"a": 1, "b": 1} for i in range(8)}
turned = lambda ans, cells=dela_cells, puzzle=dela, **kw: apply_solution.check_replaced(
    puzzle, {"15-across": ans}, {"15-across": "I go into sea near Dover"}, cells, **kw)
check("the word before a letter is turned over is refused, its rival named", "DELAWARE" in "".join(turned("DELAMARE")))
check("so is it where the light has the clue to itself", "DELAWARE" in "".join(turned(
    "DELAMARE", puzzle={**dela, "entries": [{**dela["entries"][0], "clue": {"text": line}}]})))
check("a turn in a checked cell does not fire", not turned("DELAMARE", {(i, 0): {"a": 1, "b": 1} for i in range(8)}))
check("notSwap lets the answer before the turn stand", not turned("DELAMARE", rejects={"15-across": "DELAWARE"}))
check("a clue that turns nothing over does not fire", not turned("DELAMARE", puzzle={
    **dela, "offGrid": [{"clue": {"text": "Walter wanting fifth part, I go into sea near Dover"}}]}))
# timesjumbo-819 GET AWAY WITH MURDER, answered GOT: "managed to do" wants the base form, and the O is unchecked.
murder = {**hw, "entries": [{**{k: v for k, v in hw["entries"][0].items() if k != "solution"}, "length": 17,
                             "position": {"x": 0, "y": 0}, "direction": "across", "clue": {
                                 "text": "Jack the Ripper managed to do absolutely anything", "enumeration": "3,4,4,6"}}]}
murder_cells = {(i, 0): {"a": 1} if i % 2 else {"a": 1, "b": 1} for i in range(17)}
tensed = lambda ans, d="do absolutely anything", cells=murder_cells, **kw: apply_solution.check_tense(
    murder, {"15-across": ans}, {"15-across": d}, cells, **kw)
check("a past tense for a definition after 'to' is refused, the base form named",
      "GETAWAYWITHMURDER fits" in "".join(tensed("GOTAWAYWITHMURDER")))
check("so is it where the definition holds the 'to'", bool(tensed("GOTAWAYWITHMURDER", "managed to do absolutely anything")))
check("the base form passes", not tensed("GETAWAYWITHMURDER"))
check("a definition with no base form does not fire", not tensed("GOTAWAYWITHMURDER", "absolutely anything"))
check("a tense a crossing settles does not fire", not tensed(
    "GOTAWAYWITHMURDER", cells={(i, 0): {"a": 1, "b": 1} for i in range(17)}))
check("notSwap lets the past tense stand", not tensed("GOTAWAYWITHMURDER", rejects={"15-across": "GETAWAYWITHMURDER"}))
for kept, fires in ((None, True), ({"notSwap": {"15-across": "GETAWAYWITHMURDER"}}, False)):
    check(f"a solve's checks ask its tense, notSwap given: {not fires}", fires == ("is in the past tense" in "".join(
        apply_solution.fill_problems(murder, {"15-across": "GOTAWAYWITHMURDER"}, {"15-across": "do absolutely anything"},
                                     kept=kept)[2])))
# listener-313 BLUSH, answered PAUSE: the ending printed after the gap joins no word in E.
gap = {**hw, "entries": [{**{k: v for k, v in hw["entries"][0].items() if k != "solution"}, "length": 5, "position": {"x": 0, "y": 0},
                          "direction": "across", "clue": {"text": "'And at every close she ——'d to hear the one lov'd name'."}}]}
joins = lambda ans, text=None, **kw: apply_solution.check_gap_ending(
    {**gap, "entries": [{**gap["entries"][0], "clue": {"text": text}}]} if text else gap, {"15-across": ans}, **kw)
check("a word in E before a printed 'd is refused", "PAUSE'D is no spelling" in "".join(joins("PAUSE")))
check("a word that joins the ending passes", not joins("BLUSH"))
check("so is one before a printed ed", bool(joins("RAISE", "Than a ——ed ox and hatred therewith")))
check("an ending apart from the gap does not fire", not joins("RAISE", "To —— Ed is hard"))
check("nor does a plural's s", not joins("RAISE", "The breed of the ——s is as old as creation"))
check("notJoined lets the answer stand", not joins("PAUSE", rejects={"15-across": "'d"}))
for kept, fires in ((None, True), ({"notJoined": {"15-across": "'d"}}, False)):
    check(f"a solve's checks ask it, notJoined given: {not fires}", fires == ("straight after its gap" in "".join(
        apply_solution.fill_problems(gap, {"15-across": "PAUSE"}, {"15-across": "close"}, kept=kept)[2])))
# listener-1190 BLUED, answered BLOND: a guess, BLOOD, had BLOND's own light, and only unclued lights cross where the two differ.
jig = puzzle_io.read_puzzle_file(fetch_puzzle.resolve_puzzle("listener-1190"))
jig_key = {groups.entry_id(e): e["solution"] for e in jig["entries"]}
jig_ours = {**jig_key, "27-down": "DON", "32-across": "HOI", "32-down": "HOO", "36-across": "BLOND", "40-across": "BLOOD"}
trades = lambda fill, puzzle=jig, **kw: apply_solution.check_traded(puzzle, fill, **kw)
check("two loose answers that only unclued lights keep apart are refused, each light's sure letters named",
      len(got := trades(jig_ours)) == 1 and "36-across is BL??D, 40-across is ?LO?D" in got[0])
check("the published answers do not fire", not trades(jig_key))
check("notTraded lets the pair stand", not trades(jig_ours, rejects={"36-across": "40-across"}))
check("nor does a page whose clues are tied to their lights", not trades(jig_ours, {**jig, "looseClues": False}))
# timesjumbo-1228 SNIPEFISH, answered SPINEFISH: an unlisted compound whose anagram makes another in the unchecked cells.
snipe = {**hw, "entries": [{**hw["entries"][0], "length": 9, "position": {"x": 0, "y": 0}, "direction": "across",
                            "clue": {"text": "Swimmer, first in pool, finishes exercises", "enumeration": "9"}}]}
snipe_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 == 0 else {"a": 1} for i in range(9)}
orders = lambda ans, cells=snipe_cells, **kw: apply_solution.check_anagram(
    snipe, {"15-across": ans}, {"15-across": "Swimmer"}, cells, **kw)
check("an unlisted compound with a rival order is refused, the rival named", "SNIPEFISH" in "".join(orders("SPINEFISH")))
check("a rival the crossings rule out does not fire", not orders(
    "SPINEFISH", {(i, 0): {"a": 1, "b": 1} for i in range(9)}))
check("notCompound lets the answer stand", not orders("SPINEFISH", rejects={"15-across": "SNIPEFISH"}))
# timesjumbo-1019 TONING UP, answered TUNING UP: the clue's words spell the rival, one unchecked letter away.
tone = {**hw, "entries": [{**hw["entries"][0], "length": 8, "position": {"x": 0, "y": 0}, "direction": "across",
                           "clue": {"text": "Popular boxer knocked over by heavyweight, training", "enumeration": "6,2"}}]}
tone_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 == 0 else {"a": 1} for i in range(8)}
spells = lambda ans, cells=tone_cells, **kw: apply_solution.check_charade(
    tone, {"15-across": ans}, {"15-across": "training"}, cells, **kw)
check("a rival the clue's words spell is refused, named", "spell TONINGUP" in "".join(spells("TUNING UP")))
check("the answer they spell passes", not spells("TONING UP"))
check("a rival differing in a checked cell does not fire", not spells(
    "TUNING UP", {(i, 0): {"a": 1, "b": 1} for i in range(8)}))
check("notCharade lets the answer stand", not spells("TUNING UP", rejects={"15-across": "TONING UP"}))
# cryptic-20530 AUGURS, answered AUGERS: the word heard, one unchecked letter from the word defined.
# No published solution: fill_problems asks the clue only where the paper printed no answer.
bore = {**hw, "entries": [{**{k: v for k, v in hw["entries"][0].items() if k != "solution"},
                           "length": 6, "position": {"x": 0, "y": 0}, "direction": "across",
                           "clue": {"text": "Soothsayer's tools it is said", "enumeration": "6"}}]}
bore_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 == 0 else {"a": 1} for i in range(6)}
heard = lambda ans, d="Soothsayer's", cells=bore_cells, puzzle=bore, **kw: apply_solution.check_sound(
    puzzle, {"15-across": ans}, {"15-across": d}, cells, **kw)
check("the word a homophone is heard from is refused, its rival named", "AUGURS" in "".join(heard("AUGERS")))
check("so it is when the definition given takes in the indicator", "AUGURS" in "".join(heard("AUGERS", "tools it is said")))
check("a rival spelling the crossings rule out does not fire", not heard(
    "AUGERS", cells={(i, 0): {"a": 1, "b": 1} for i in range(6)}))
check("a clue with no homophone indicator does not fire", not heard("AUGERS", "tools", puzzle={
    **bore, "entries": [{**bore["entries"][0], "clue": {"text": "Soothsayer's boring tools"}}]}))
check("notSound lets the answer stand", not heard("AUGURS", rejects={"15-across": "AUGERS"}))
for kept, fires in ((None, True), ({"notSound": {"15-across": "AUGURS"}}, False)):
    check(f"a solve's checks ask it, notSound given: {not fires}", fires == ("sounds like" in "".join(
        apply_solution.fill_problems(bore, {"15-across": "AUGERS"}, {"15-across": "Soothsayer's"}, kept=kept)[2])))
# listener-1038 PERK, answered PERY: no word at all, one unchecked letter from listed ones.
perk = {**bore, "entries": [{**bore["entries"][0], "length": 4,
                             "clue": {"text": "Peer within sounds like Beveridge", "enumeration": "4"}}]}
perk_cells = {(i, 0): {"a": 1, "b": 1} if i < 3 else {"a": 1} for i in range(4)}
listed = lambda ans, cells=perk_cells, **kw: apply_solution.check_listed(perk, {"15-across": ans}, cells, **kw)
check("an answer that is no word is refused, the listed ones named", "PERK" in "".join(listed("PERY")))
check("a listed answer passes", not listed("PERK"))
check("a name the other data holds passes", not listed("OHIO"))
check("a listed word the crossings rule out does not fire", not listed(
    "PERY", {(i, 0): {"a": 1, "b": 1} for i in range(4)}))
rivals = listed("PERY")[0].split('"notListed": "')[1].split('"')[0]
check("notListed as the refusal gives it lets the answer stand", not listed("PERY", rejects={"15-across": rivals}))
# listener-2364 KNAR, answered SNAR: its S is crossed only by TSKRAI, an unclued light, which is TKARAI.
snar = {**bore, "entries": [{**bore["entries"][0], "length": 4, "clue": {"text": "Growl and row back", "enumeration": "4"}},
                            {"number": 37, "direction": "down", "position": {"x": 0, "y": 0}, "length": 6, "clue": {"missing": True}}]}
snar_cells = {(i, 0): {"15-across": 1, ("37-down" if i == 0 else "b"): 1} for i in range(4)}
held_up = lambda ans, defs, sure=(), **kw: apply_solution.check_listed(
    snar, {"15-across": ans}, snar_cells, loose=apply_solution.undefined_cells(snar, defs, snar_cells, sure), **kw)
growl = {"15-across": "Growl"}
said = "".join(held_up("SNAR", growl))
check("an unlisted answer held up by a light with no definition is refused, both named", "KNAR" in said and "but 37-down" in said)
check("the listed word there passes", not held_up("KNAR", growl))
check("a crossing light with a definition checks the letter", not held_up("SNAR", {**growl, "37-down": "snake"}))
check("so does one whose answer is known", not held_up("SNAR", growl, sure={"37-down"}))
check("notListed as that refusal gives it lets the answer stand", not held_up(
    "SNAR", growl, rejects={"15-across": said.split('"notListed": "')[1].split('"')[0]}))
check("a solve's checks ask it", "but 37-down" in "".join(apply_solution.fill_problems(
    snar, {"15-across": "SNAR", "37-down": "SKRAIT"}, growl, froms={"37-down": "KRAITS"})[2]))
# listener-57 ROUE, answered ROAE: its A was crossed by CADET, wrong too, and a clue of one word is all definition.
waster = lambda **kw: {**bore, "entries": [{**bore["entries"][0], "length": 4, "clue": {"text": "Spendthrift."}, **kw}]}
one_word = lambda ans, puzzle=waster(), **kw: apply_solution.check_one_word(puzzle, {"15-across": ans}, **kw)
said = "".join(one_word("ROAE"))
check("an answer to a one-word clue that is no word is refused, crossed letters doubted", "ROUE" in said and "reparse that clue" in said)
check("the listed word there passes", not one_word("ROUE"))
check("a clue of more words is not asked", not one_word("ROAE", waster(clue={"text": "Old spendthrift."})))
check("nor is one that only points at another", not one_word("ROAE", waster(clue={"text": "See 12."})))
check("nor is a light its label alters", not one_word("ROAE", waster(label="36 rev.")))
check("nor is one in a puzzle whose preamble may alter it", not one_word("ROAE", {**waster(), "preamble": "One letter is changed."}))
check("notListed as that refusal gives it lets the answer stand", not one_word(
    "ROAE", rejects={"15-across": said.split('"notListed": "')[1].split('"')[0]}))
check("a solve's checks ask it", "all definition" in "".join(
    apply_solution.fill_problems(waster(), {"15-across": "ROAE"}, {"15-across": "Spendthrift"})[2]))
# listener-477 MIU + RUS (MIURUS), answered MID and ODO: the clue lists the two lights, which the file does not link.
mouse = {**bore, "entries": [
    {"number": 35, "direction": "down", "position": {"x": 1, "y": 0}, "length": 3,
     "clue": {"text": "(35, 40A) Verse with short measure from a noted animal."}},
    {"number": 40, "direction": "across", "position": {"x": 0, "y": 2}, "length": 3, "clue": {"text": "See 35D."}}]}
joined = lambda a, b, puzzle=mouse, **kw: apply_solution.check_joined(
    puzzle, {"35-down": a, "40-across": b}, {(1, 0): {"35-down": "M", "x": "M"}, (1, 1): {"35-down": "I", "x": "I"},
                                            (1, 2): {"35-down": a[2], "40-across": b[1]}}, **kw)
worded = lambda text: {**mouse, "entries": [{**mouse["entries"][0], "clue": {"text": text}}, mouse["entries"][1]]}
said = "".join(joined("MID", "ODO"))
check("two lights of one answer that make no word are refused, a word that fits named", "MIDODO" in said and "MIURUS" in said)
check("the answer they make passes", not joined("MIU", "RUS"))
check("a clue that only names another light is not asked", not joined("MID", "ODO", worded("Verse, unlike 40A, from a noted animal.")))
check("nor is a list that says more of a light", not joined("MID", "ODO", worded("(35, 40 rev.) Verse from a noted animal.")))
check("nor is a light whose own clue is no pointer back", not joined("MID", "ODO", {**mouse, "entries": [
    mouse["entries"][0], {**mouse["entries"][1], "clue": {"text": "Force."}}]}))
check("lights the file links are asked too", joined("MID", "ODO", {**mouse, "entries": [
    {**mouse["entries"][0], "group": ["35-down", "40-across"], "clue": {"text": "Verse"}}, mouse["entries"][1]]}))
check("notListed as that refusal gives it lets the answer stand", not joined(
    "MID", "ODO", rejects={"35-down": said.split('"notListed": "')[1].split('"')[0]}))
check("a solve's checks ask it", "makes MIDODO" in "".join(apply_solution.fill_problems(
    mouse, {"35-down": "MID", "40-across": "ODO"}, {"35-down": "Verse with short measure"})[2]))
# A solve of this light alone has no crossing, so its refusal names more words than the grid above allows.
solved = lambda kept=None: [p for p in apply_solution.fill_problems(
    perk, {"15-across": "PERY"}, {"15-across": "Peer"}, kept=kept)[2] if "no word list here has PERY" in p]
check("a solve's checks ask it", len(solved()) == 1)
# listener-1809 ASUM, entered SUMA, answered ASUA: a rare river the wordplay does not spell, on a page that moves first letters.
river = {**bore, "preamble": "The first letter of every light is out of place.", "entries": [
    {**bore["entries"][0], "length": 4, "clue": {"text": "A tot found in Sudanese river", "enumeration": "4"}}]}
river_cells = {(i, 0): {"a": 1, "b": 1} if i != 2 else {"a": 1} for i in range(4)}
spelt = lambda ans, whole, cells=river_cells, puzzle=river, **kw: apply_solution.check_spelt(
    puzzle, {"15-across": ans}, {"15-across": "Sudanese river"}, {"15-across": whole} if whole else {}, cells, **kw)
check("an unlisted altered answer is refused where the clue spells another, named", "ASUM (entered SUMA)" in "".join(spelt("SUAA", "ASUA")))
check("so is an unaltered one", "spell ASUM," in "".join(spelt("ASUA", None, {(i, 0): {"a": 1} for i in range(4)})))
check("the answer the clue spells passes", not spelt("SUMA", "ASUM"))
check("a rival the crossings rule out does not fire", not spelt("SUAA", "ASUA", {(i, 0): {"a": 1, "b": 1} for i in range(4)}))
check("nor does one that leaves a word of the clue over", not spelt("SUAA", "ASUA", puzzle={
    **river, "entries": [{**river["entries"][0], "clue": {"text": "A tot drowned in Sudanese river", "enumeration": "4"}}]}))
check("notListed lets the answer stand", not spelt("SUAA", "ASUA", rejects={"15-across": "ASUM"}))
check("a solve's checks ask it of an altered light", "the clue's words spell ASUM" in "".join(apply_solution.fill_problems(
    river, {"15-across": "SUAA"}, {"15-across": "Sudanese river"}, froms={"15-across": "ASUA"})[2]))
# listener-3265 FOSSA, entered OSSA, answered RASSE, entered ASSE: another civet, which the clue's words do not spell.
civet = {**bore, "preamble": "Answers lose or gain a letter at either end.", "entries": [
    {**bore["entries"][0], "length": 4, "clue": {"text": "An animal of backward appearance is a civet."}}]}
back = lambda ans, whole, puzzle=civet, d="a civet", **kw: apply_solution.check_turned(
    puzzle, {"15-across": ans}, {"15-across": d}, {"15-across": whole} if whole else {}, **kw)
check("an altered answer is refused where the clue spells another word backwards, named", "FOSSA" in "".join(back("ASSE", "RASSE")))
check("the word the clue spells backwards passes", not back("OSSA", "FOSSA"))
check("an answer given no from is not asked", not back("ASSE", None))
check("nor does a clue with no reversal indicator fire", not back("ASSE", "RASSE", {
    **civet, "entries": [{**civet["entries"][0], "clue": {"text": "An animal of curious appearance is a civet."}}]}))
check("nor one that leaves words over", not back("ASSE", "RASSE", {
    **civet, "entries": [{**civet["entries"][0], "clue": {"text": "An animal of backward appearance drinking water is a civet."}}]}))
check("notListed lets the answer stand", not back("ASSE", "RASSE", rejects={"15-across": "FOSSA"}))
check("a solve's checks ask it", "read backwards, spell FOSSA" in "".join(apply_solution.fill_problems(
    civet, {"15-across": "ASSE"}, {"15-across": "a civet"}, froms={"15-across": "RASSE"})[2]))
# listener-3367 DECANI (South), entered DNCANI, given up as WATUSI, a dance: the definition is the first half of a name.
south = {**hw, "preamble": "", "entries": [{**hw["entries"][0], "length": 6, "position": {"x": 0, "y": 0}, "direction": "across",
                                            "clue": {"text": "South Island follows crazy dance", "enumeration": "6"},
                                            "solution": ""}]}      # the paper's own answer there would settle the light
misprints = {**south, "preamble": "Answers appear in the diagram with a misprint of exactly one letter."}
crossed = lambda letters: {(i, 0): {"b": c} for i, c in enumerate(letters) if c != "."}
mixed = lambda ans, letters, puzzle=south, **kw: apply_solution.check_mixed(
    puzzle, {"15-across": ans} if ans else {}, kw.pop("froms", {}), crossed(letters), **kw)
check("an anagram that uses every word of the clue is named against another answer", "DECANI" in "".join(mixed("WATUSI", ".....I")))
check("the anagram itself passes", not mixed("DECANI", "D.C.NI"))
check("a rival the crossings rule out does not fire", not mixed("WATUSI", "W....I"))
check("a light given up is asked, its misprint and one wrong crossing allowed",
      "'south' as the definition" in "".join(mixed(None, "DNTA.I", misprints, unsolved={"15-across"})))
check("so is a guess", mixed("WATUSI", "DNTA.I", misprints, guesses={"15-across": True}))
check("any other misprinted answer is allowed the misprint only", not mixed("WATUSI", "DNTA.I", misprints)
      and mixed("WATUSI", "DNCA.I", misprints))
check("a right answer entered misprinted passes", not mixed("DNCANI", "DNCA.I", misprints, froms={"15-across": "DECANI"}))
check("a word of the clue left over does not fire", not mixed("WATUSI", ".....I", {
    **south, "entries": [{**south["entries"][0], "clue": {"text": "South Island follows crazy old dance", "enumeration": "6"}}]}))
check("notListed lets the answer stand", not mixed("WATUSI", ".....I", rejects={"15-across": "DECANI"}))
check("a solve's checks ask it of a guess and of a light given up", all("DECANI" in "".join(apply_solution.fill_problems(
    misprints, fill, {"15-across": "dance"}, **kw)[2]) for fill, kw in (
        ({"15-across": "WATUSI"}, {"kept": {"guess": {"15-across": True}}}), ({}, {"unsolved": {"15-across": "why"}}))))
# listener-1109 EISSEN, right but given without its "from": the whole clue defines NESSIE, and nothing in it says reversed.
ness = lambda ans, text="Topical pet-name for northern lacustrine monster", **kw: apply_solution.check_backwards(
    {**hw, "entries": [{**hw["entries"][0], "length": 6, "clue": {"text": text, "enumeration": "6"}}]},
    {"15-across": ans}, {"15-across": text}, {}, **kw)
check("a word entered backwards with no from is refused, naming it", '"from": "NESSIE"' in "".join(ness("EISSEN")))
check("a row of squares of an openGrid is no answer to turn", not apply_solution.check_backwards(
    {**hw, "openGrid": {"way": "courses"}, "entries": [{**hw["entries"][0], "length": 6, "clue": {"lines": []}}]}, {"15-across": "EISSEN"}, {}, {}))
check("one the clue says is turned passes", not ness("EISSEN", "Lacustrine monster going backwards"))
check("one the clue's own letters spell passes", not ness("EISSEN", "Some of the leis, senna"))
check("the word forwards passes", not ness("NESSIE"))
check("one given with its from is not asked", not ness("EISSEN", skip={"15-across"}))
check("notListed lets a word that is really that stand", not ness("EISSEN", rejects={"15-across": "NESSIE"}))
# listener-1159 ESOR, answered ESOP: the preamble defines it, the quotation's "up" is no indicator, and the P is unchecked.
rose_cells = {(i, 0): {"a": 1, "b": 1} if i < 3 else {"a": 1} for i in range(4)}
rose = lambda ans, cells=rose_cells, d=None, **kw: apply_solution.check_backwards(
    {**perk, "entries": [{**perk["entries"][0], "clue": {"text": "' And burn thee up, as well as I ' (Herrick)", "enumeration": "4"}}]},
    {"15-across": ans}, {"15-across": d}, cells, **kw)
check("an undefined answer that is no word but a word backwards is refused, its near ones named", "ROSE" in "".join(rose("ESOP")))
check("a near one the crossings rule out is not named", "ROSE" not in "".join(rose("ESOP", {(i, 0): {"a": 1, "b": 1} for i in range(4)})))
check("an undefined word passes", not rose("ROSE"))
check("an undefined name the other data holds passes", not rose("EDAM"))
check("an answer part of its clue defines is not asked", not rose("ESOP", d="And burn"))
check("the right one given with its from is not asked", not rose("ESOR", skip={"15-across"}))
turned = rose("ESOP")[0].split('"notListed": "')[1].split('"')[0]
check("notListed as that refusal gives it lets the answer stand", not rose("ESOP", rejects={"15-across": turned}))
# listener-1159 BRETON and ESEEL, answered BINYON and NSEEN: neither is a word, and each held the other's N in place.
verse = {**perk, "entries": [
    {"number": 5, "direction": "across", "position": {"x": 0, "y": 0}, "length": 6,
     "clue": {"text": "' Or when my sorrow end '", "enumeration": "6"}},
    {"number": 6, "direction": "down", "position": {"x": 2, "y": 0}, "length": 5,
     "clue": {"text": "' Do all their dainty colours, And not a leaf is seen ' (Breton)", "enumeration": "5"}}]}
verse_cells = {**{(i, 0): {"5-across": 1, "x": 1} if i in (0, 2, 4, 5) else {"5-across": 1} for i in range(6)},
               **{(2, i): {"6-down": 1, "x": 1} for i in range(1, 5)}}
propped = lambda a, b, defs=None, **kw: apply_solution.check_propped(
    verse, {"5-across": a, "6-down": b}, defs or {}, verse_cells, **kw)
check("two crossing undefined answers that are no words are refused, a rival named", "BRETON" in "".join(propped("BINYON", "NSEEN")))
check("one beside a listed word passes", not propped("BRETON", "ESEEL"))
check("a pair with a definition given is not asked", not propped("BINYON", "NSEEN", {"6-down": "leaf"}))
check("one entered altered is not asked", not propped("BINYON", "NSEEN", skip={"6-down"}))
propped_by = propped("BINYON", "NSEEN")[0].split('"notListed": "')[1].split('"')[0]
check("notListed as that refusal gives it lets the pair stand", not propped("BINYON", "NSEEN", rejects={"5-across": propped_by}))
check("a solve's checks ask it of the pair", "each may be all that holds" in "".join(apply_solution.fill_problems(
    verse, {"5-across": "BINYON", "6-down": "NSEEN"}, {})[2]))
rivals = solved()[0].split('"notListed": "')[1].split('"')[0]
check("and take notListed as they gave it", not solved({"notListed": {"15-across": rivals}}))
check("but not one that leaves a word out", solved({"notListed": {"15-across": rivals.split(",", 1)[1]}}))
# genius-163 GREY, answered GRAY: GREASY less a chemical symbol. E and S stand apart in it; As does not.
cut_cells = {(i, 0): {"a": 1, "b": 1} if i % 2 else {"a": 1} for i in range(4)}
cut = lambda ans, whole="GREASY", cells=cut_cells, **kw: apply_solution.check_cut(
    hunt, {"15-across": ans}, {"15-across": whole}, cells, **kw)
check("letters taken from two places are refused where one cut fits, named", "GREY" in "".join(cut("GRAY")))
check("the answer one cut leaves passes", not cut("GREY"))
check("a rival cut the crossings rule out does not fire", not cut(
    "GRAY", cells={(i, 0): {"a": 1, "b": 1} for i in range(4)}))
check("an alteration that is no deletion does not fire", not cut("GRAY", "STREETS"))
check("notCut lets the answer stand", not cut("GRAY", rejects={"15-across": "GREY"}))
check("a solve's checks ask it", "do not stand together" in "".join(apply_solution.fill_problems(
    hunt, {"15-across": "GRAY"}, {"15-across": "Pursuit"}, froms={"15-across": "GREASY"})[2]))
# listener-3402 PEIFOGGERY (PETTIFOGGERY), answered PETFOGGERY: every fellow loses a doubled letter, and the third is unchecked.
pairs = dict(enumerate((w.split("-") for w in (
    "PETTIFOGGERY-PETFOGGERY CHOPPER-CHOER POWWOW-POOW DEKKO-DEO EXXON-EON FORESTALL-FORESTA GRUBBLE-GRULE RELENTLESS-RELENTLE "
    "HAJJI-HAI SAVVY-SAY RADII-RAD").split()), 1))
pair_lights = [{"number": n, "direction": "across", "length": len(a), "position": {"x": 0, "y": n}, "clue": {"text": "Some clue"}}
               for n, (_, a) in pairs.items()]
pair_cells = {(i, 1): {"1-across": 1} if i == 2 else {"1-across": 1, "b": 1} for i in range(10)}
doubled = lambda ans="PETFOGGERY", few=99, cells=pair_cells, **kw: apply_solution.check_doubled(
    {"entries": pair_lights[:few]}, {**{f"{n}-across": a for n, (_, a) in pairs.items()}, "1-across": ans},
    {f"{n}-across": w for n, (w, _) in pairs.items()}, cells, **kw)
said = doubled()
check("the one answer that loses no doubled letter is refused, the entry that does named", len(said) == 1
      and "1-across: PETFOGGERY" in said[0] and "PEIFOGGERY does, and fits" in said[0] and "PETTIFOERY" not in said[0])
check("the entry that loses the double passes", not doubled("PEIFOGGERY"))
check("one whose doubles the crossings rule out is told to reparse", "reparse the clue" in "".join(doubled(
    cells={(i, 1): {"1-across": 1, "b": 1} for i in range(10)})))
# listener-3402 HUSUSH (HUSHHUSH), answered HUSHSH to fit a wrong 10D: the word was right, and the light crossing it was not.
pairs[1], pair_lights[0] = ["HUSHHUSH", "HUSUSH"], {**pair_lights[0], "length": 6}
said = doubled("HUSHSH", cells={(i, 1): {"1-across": 1, f"{i}-down": 1} for i in range(6)})
check("a right word whose double one crossing bars is told to reparse that crossing",
      len(said) == 1 and "HUSUSH does, but 3-down will not cross it" in said[0] and "reparse 3-down" in said[0])
pairs[1], pair_lights[0] = ["PETTIFOGGERY", "PETFOGGERY"], {**pair_lights[0], "length": 10}
# listener-3402 EITDY, answered EDTIY: its jumble only followed NOD (NODDY), which is HAI; the wrong acrosses hid each other.
right = pairs[7], pairs[9]
pairs[7], pairs[9] = ["RAGGEDY", "RAGEY"], ["NODDY", "NOD"]
said = doubled(cells={(i, 9): {"9-across": 1, f"{i}-down": 1} for i in range(3)})
check("three wrong answers of eleven do not hide the rule, and the light crossing one is named",
      len(said) == 3 and any("9-across: NOD does not" in s and "reparse 2-down" in s for s in said))
# listener-3402 NTDEATE (DENTATE jumbled), answered NDEEATT to fit RAGEY: the word was right, so only its order is to be redone.
ragged = lambda source: "".join(apply_solution.check_doubled(
    {"entries": pair_lights}, {**{f"{n}-across": a for n, (_, a) in pairs.items()}, "3-down": "NDEEATT"},
    {**{f"{n}-across": w for n, (w, _) in pairs.items()}, "3-down": source},
    {(i, 7): {"7-across": 1, f"{i}-down": 1} for i in range(5)}, rejects={"1-across": "PETFOGGERY", "9-across": "NOD"}))
said = ragged("DENTATE")
check("a crossing light that is a jumble is told to jumble again, one that is not to reparse",
      "jumble DENTATE another way at 3-down, with D where they cross" in said and "reparse 2-down for another answer" in said)
check("a crossing light given as clued is told to reparse", "reparse 3-down for another answer" in ragged("NDEEATT"))
pairs[7], pairs[9] = right
check("a few fellows make no rule of doubles", not doubled(few=6))
check("notCut lets the answer stand against its fellows", not doubled(rejects={"1-across": "PETFOGGERY"}))
check("an answer this run does not give is not asked for its double", not doubled(skip={"1-across"}))
# listener-3333 STNS, answered TTNS as a guess from TITANS: the page takes one letter out wherever it occurs, and that loses two.
latent_words = dict(enumerate((w.split("-") for w in (
    "TITANS-TTNS THECLA-THELA CAMBRIAN-CMBRIN MANIS-ANIS PILAU-ILAU SCIENTISM-SCENTSM MOROCCO-MRCC SCORED-SCRED KICKED-ICED "
    "GIGGLINGS-ILINS RASHED-RTED").split()), 1))
latent_page = {"preamble": "From the answer to each such clue one letter is to be removed, every time it occurs, before entry.", "entries": [
    {"number": n, "direction": "across", "length": len(a), "position": {"x": 0, "y": n}, "clue": {"text": "Some clue"}}
    for n, (_, a) in latent_words.items()]}
latent = lambda first=("TITANS", "TTNS"), said=latent_page["preamble"], few=99, **kw: apply_solution.check_latent(
    {"preamble": said, "entries": latent_page["entries"][:few]},
    {**{f"{n}-across": a for n, (_, a) in latent_words.items()}, "1-across": first[1]},
    {**{f"{n}-across": w for n, (w, _) in latent_words.items()}, "1-across": first[0]}, **kw)
said = latent()
check("the one answer that loses two letters where the page takes out one is refused, both named",
      len(said) == 1 and "1-across" in said[0] and "TITANS entered as TTNS loses A and I." in said[0] and "9 of the 10" in said[0])
check("one that loses a letter throughout passes", not latent(("TITANIST", "TTANST")))
check("one that keeps an occurrence of it is refused", "and not every one" in "".join(latent(("TITANIST", "TTANIST"))))
check("a page that does not say so is not asked", not latent(said="Two letters are to be removed before entry."))
check("a few fellows make no rule of one letter", not latent(few=6))
check("notCut lets the exception stand", not latent(rejects={"1-across": "TTNS"}))
check("an answer this run does not give is not asked what it loses", not latent(skip={"1-across"}))
check("a solve's checks ask it", "loses A and I" in "".join(apply_solution.fill_problems(
    {**hw, **latent_page}, {f"{n}-across": a for n, (_, a) in latent_words.items()}, {},
    froms={f"{n}-across": w for n, (w, _) in latent_words.items()})[2]))
# listener-3402 DROZ (RZOD: ROD and an extra Z), answered DRZO: the page says the extra letter is never unchecked, and the third is.
rod = {"preamble": "The subsidiary indications lead to the word defined plus an extra letter, never unchecked and always different.",
       "entries": [{**hunt["entries"][0], "length": 4, "clue": {"text": "Shoot right cow dead."}}]}
rod_cells = {(i, 0): {"a": 1} if i == 2 else {"a": 1, "b": 1} for i in range(4)}
lone = lambda ans, whole="RZOD", puzzle=rod, **kw: apply_solution.check_letter_checked(
    puzzle, {"15-across": ans}, {"15-across": whole}, rod_cells, **kw)
said = "".join(lone("DRZO"))
check("an extra letter in an unchecked square is refused, the letter named", "it is Z" in said and "from RZOD" in said)
check("one in a checked square passes", not lone("DROZ"))
check("a jumble of a listed word, which has no extra letter, is not asked", not lone("DRAO", "ROAD"))
misprint = {**rod, "preamble": "Each light is entered with a misprint of a single letter (never unchecked): see below."}
check("a misprint in an unchecked square is refused, one in a checked square passes",
      lone("RODE", "ROSE", misprint) and not lone("RISE", "ROSE", misprint))
check("a page that does not say so is not asked", not lone("DRZO", puzzle={**rod, "preamble": "There is an extra letter."}))
check("notListed lets the answer stand where its extra letter is", not lone("DRZO", rejects={"15-across": "DRZO"}))
check("an answer this run does not give is not asked", not lone("DRZO", skip={"15-across"}))
check("a solve's checks ask it", "never unchecked, but in DRZO" in "".join(apply_solution.fill_problems(
    {**hunt, **rod}, {"15-across": "DRZO"}, {"15-across": "Shoot"}, froms={"15-across": "RZOD"})[2]))
# listener-114 LAIRS (LIARS jumbled), answered LAERS (EARLS jumbled): the label mixes the letters, and the third is unchecked.
lair = {**hw, "entries": [{**hunt["entries"][0], "length": 5, "label": "30 (anag.)",
                           "clue": {"text": "These never without listeners are."}}]}
lair_cells = {(i, 0): {"a": 1} if i == 2 else {"a": 1, "b": 1} for i in range(5)}
jumbled = lambda ans, whole, puzzle=lair, cells=lair_cells, **kw: apply_solution.check_jumbled(
    puzzle, {"15-across": ans}, {"15-across": whole}, cells, **kw)
said = "".join(jumbled("LAERS", "EARLS"))
check("a jumble that is no word is refused where another letter makes one, its source named", "LAIRS" in said and "LIARS" in said)
check("a jumble that is a word passes", not jumbled("LAIRS", "LIARS"))
check("a rival jumble the crossings rule out does not fire", not jumbled(
    "LAERS", "EARLS", cells={(i, 0): {"a": 1, "b": 1} for i in range(5)}))
check("a light with no such label is not asked", not jumbled(
    "LAERS", "EARLS", {**lair, "entries": [{**lair["entries"][0], "label": "30"}]}))
check("notListed as that refusal gives it lets the jumble stand", not jumbled(
    "LAERS", "EARLS", rejects={"15-across": said.split('"notListed": "')[1].split('"')[0]}))
check("a solve's checks ask it", "the jumble LAERS" in "".join(apply_solution.fill_problems(
    lair, {"15-across": "LAERS"}, {"15-across": "These never without listeners are"}, froms={"15-across": "EARLS"})[2]))
# listener-2864 EPOPT (COPT), answered ADOPT: 1D ANTILES, filed with no "from" on a page that alters every answer, held up its A.
hydra = {"preamble": "Answers must be treated in one of two ways.", "entries": [
    {"number": n, "direction": "down", "clue": {"text": "Some clue"}} for n in range(1, 11)]}
heads = {f"{n}-down": "ADOPT" for n in range(1, 11)}
unaltered = lambda bare, puzzle=hydra, **kw: apply_solution.check_unaltered(
    puzzle, heads, {eid: "COPT" for eid in heads if eid not in bare}, **kw)
said = "".join(unaltered({"1-down"}))
check("the one answer with no from among altered ones is refused, and only it", "1-down ADOPT: no" in said and "2-down" not in said)
check("a page with every from given passes", not unaltered(set()))
check("a page that leaves a fifth as clued passes", not unaltered({"1-down", "2-down"}))
check("a light the preamble names is not asked", not unaltered({"1-down"}, {**hydra, "preamble": "All are altered except 1."}))
check("notAltered lets the answer stand", not unaltered({"1-down"}, stand={"1-down"}))
check("a light left blank is not asked", not unaltered({"1-down"}, skip={"1-down"}))
# listener-962 AMGGO (MAGOG), answered AGGGO with no "from" where letters go in alphabetically: five words already in order hid it.
abecedary = {"preamble": "The letters of each answer are to be inserted in alphabetical order.", "entries": [
    {"number": n, "direction": "down", "clue": {"text": "Some clue"}} for n in range(1, 49)]}
in_order = dict(zip((f"{n}-down" for n in range(1, 7)), ("BELL", "BEL", "BENN", "AL", "AIL", "AGGGO")))
ordered = lambda last="AGGGO", **kw: apply_solution.check_unaltered(
    abecedary, {**{f"{n}-down": "AEHL" for n in range(7, 49)}, **in_order, "6-down": last}, {f"{n}-down": "HALE" for n in range(7, 49)}, **kw)
said = "".join(ordered())
check("past the few with no from, the one that is no word is refused, and only it",
      "6-down AGGGO: no" in said and "42 of the 48" in said and "BELL" not in said)
check("as many that are all words pass", not ordered("BEN"))
check("notAltered lets the one that is no word stand", not ordered(stand={"6-down"}))
# Given its "from", AGGGO is still no jumble of MAGOG, though the applier can read it as a substitution.
lettered = lambda entered, whole="MAGOG", others=("HALE", "AEHL"), **kw: apply_solution.check_same_letters(
    abecedary, {**{f"{n}-down": others[1] for n in range(7, 20)}, "6-down": entered},
    {**{f"{n}-down": others[0] for n in range(7, 20)}, "6-down": whole}, **kw)
said = "".join(lettered("AGGGO"))
check("an answer that swaps a letter on a page of jumbles is refused, and only it",
      "6-down: AGGGO is no rearrangement of MAGOG, which lacks its G" in said and "7-down" not in said)
check("its own letters pass in any order", not lettered("AMGGO"))
check("one a letter shorter is not asked", not lettered("AGGO"))
check("a page that swaps letters in all its answers passes", not lettered("AGGGO", others=("HALE", "HARE")))
check("notAltered lets the swapped letter stand", not lettered("AGGGO", stand={"6-down"}))
# listener-3265 SOLER (SOLERA), answered SOLES with no "from" under a heading that alters its answers, on a page where another does not.
medley = {**hydra, "entries": hydra["entries"] + [{**e, "direction": "across"} for e in hydra["entries"]], "clueGroups": [
    {"heading": "NORMAL CLUES", "lights": [f"{n}-across" for n in range(1, 11)]}, {"heading": "TOPPED AND TAILED", "lights": list(heads)}]}
topped = lambda bare, puzzle=medley, **kw: apply_solution.check_unaltered(
    puzzle, {**heads, **{f"{n}-across": "SORI" for n in range(1, 11)}}, {eid: "COPT" for eid in heads if eid not in bare}, **kw)
said = "".join(topped({"1-down"}))
check("the one answer with no from under a heading that alters the others is refused, and only it",
      "1-down ADOPT: no" in said and "under 'TOPPED AND TAILED'" in said and "across" not in said)
check("a heading that alters none passes", not topped(set()))
check("without the headings the page passes", not topped({"1-down"}, {**medley, "clueGroups": []}))
check("notAltered lets it stand under a heading", not topped({"1-down"}, stand={"1-down"}))
# listener-342 ROTCHE (TROCHE), answered ROTULE with no "from" on a page that asks for an anagram.
promised = lambda said, froms=(), **kw: apply_solution.check_promised({"preamble": said, "entries": []}, froms, **kw)
one_space = "NOTE.—In one space an anagram is required."
check("a promised anagram that no answer is entered as is refused", "no answer gives a \"from\"" in "".join(promised(one_space)))
check("so is a count of answers to be jumbled", promised("Ten answers must be jumbled before entry."))
check("so is a count of the lights just named (Listener 3689)", promised("Six-letter radials read inwards, but eight of these must be stirred before entry."))
check("an answer with its from passes", not promised(one_space, {"27-across": "TROCHE"}))
check("notAltered lets a fill with none stand", not promised(one_space, stand={"27-across"}))
# listener-49 ONSELEIN (SELENION), answered ONSILEIU, a jumble of no word, across the equally wrong ABICICRA.
mixed_clue = lambda text, answer="ONSILEIU", froms=(), **kw: apply_solution.check_said_mixed(
    {"entries": [{"number": 46, "direction": "across", "length": len(answer), "clue": {"text": text}}]}, {"46-across": answer}, froms, **kw)
peony = "A peony (letters mixed)."
check("a jumble the clue states is refused with no from", "gives no \"from\"" in "".join(mixed_clue(peony)))
check("so is one whose clue opens with the word", mixed_clue("(mixed) Patagonian deity (Shaks.).", "SEBESOT"))
check("the jumble with its from passes", not mixed_clue(peony, "ONSELEIN", {"46-across": "SELENION"}))
check("one holding a letter its from lacks is refused, the letters named",
      "no jumble of SELENION, which lacks its I/U" in "".join(mixed_clue(peony, froms={"46-across": "SELENION"})))
check("one the clue says is short of letters passes", not mixed_clue(
    "contendunt ludo et fulva — harena (letters mixed and 3 missing).", "LACTTN", {"46-across": "LUCTANTUR"}))
check("one the clue says has a letter added passes", not mixed_clue("A peony (letters mixed and one added).", "ONSELEINS", {"46-across": "SELENION"}))
check("notAltered lets the jumble stand", not mixed_clue(peony, stand={"46-across"}))
check("a light left blank is not asked about its jumble", not mixed_clue(peony, skip={"46-across"}))
check("a mixture of other lights is not one of this", not mixed_clue("(11 with mixed 40) Aries usually figures in them.", "ZODIACX"))
check("nor is a bare indicator after the words", not mixed_clue("Here doctor's order short is met (mixed).", "UUM"))
check("a clue that holds a jumble promises no altered answer", not promised(
    "Each clue contains a definition of the answer and a consecutive jumble of its letters."))
check("a page with no preamble passes", not promised(""))
# listener-3265 TRIO (TRIOR), answered TRIE (TRIER): only 49-across, refused for its definition and left blank, held its E.
juror = {"preamble": "The lights derive from the answers by either adding or deducting a top or tail.", "entries": [
    {"number": 37, "direction": "down", "position": {"x": 2, "y": 0}, "length": 4,
     "clue": {"text": "Juror and what he does, we hear, with state participation."}},
    {"number": 49, "direction": "across", "position": {"x": 0, "y": 3}, "length": 4, "clue": {"text": "Cross of an ox"}}]}
juror_cells = {**{(2, i): {"37-down": ch, "x": ch} for i, ch in enumerate("TRI")}, (2, 3): {"37-down": "E", "49-across": "E"}}
blanked = lambda ans="TRIE", whole="TRIER", cells=juror_cells, mid=("49-across",): apply_solution.unproved_crossings(
    juror, {"37-down": ans, "49-across": "ANEA"}, {"37-down": whole} if whole else {}, cells, mid)
check("an answer held up by a light left blank is named, with the other word it may be",
      "37-down TRIE from TRIER (or TRIO from TRIOR)" in blanked())
check("so is one entered as clued", "37-down TRIE (or " in blanked(whole=None) and "TRIO" in blanked(whole=None))
check("one that crosses no light left blank is not", not blanked(mid=("50-across",)))
check("nor one whose square another light checks too", not blanked(
    cells={**juror_cells, (2, 3): {"37-down": "E", "49-across": "E", "x": "E"}}))
check("nor one no other listed word fits", not blanked("TRIS", "TRIST", {**juror_cells, (2, 3): {"37-down": "S", "49-across": "S"}}))
# book-30071 EFFLORESCENT, book-30088 FANCIFUL: it stands between the anagram's letters and their indicator.
for text, d, ans in (("Effect loners achieve to make blossoming possible", "blossoming", "EFFLORESCENT"),
                     ("Una and Cliff in imaginative dance", "imaginative", "FANCIFUL")):
    check(f"a mid-clue definition beside its anagram passes: {ans}", not apply_solution.check_definitions(
        sp(text), {"15-across": d}, answers={"15-across": ans}))
    check(f"a word that is no anagram is still refused: {ans}", "sits in the middle" in "".join(
        apply_solution.check_definitions(sp(text), {"15-across": d}, answers={"15-across": ans[:-1] + "Z"})))
# listener-4253 EQUIDAE: a composite anagram, where the answer and other words of the clue are mixed into the rest.
horsey = "With fantastic string, this snobby horsey family dig equestrian racing results"
for what, text, ans, passes in (
        ("proves it", horsey, "EQUIDAE", True),
        ("the other way about", "Dig equestrian racing for this horsey family and string", "EQUIDAE", True),
        ("another answer", horsey, "EQUINAE", False),
        ("no \"this\"", horsey.replace("this ", "the "), "EQUIDAE", False),
        ("no indicator", "With string, this snobby horsey family dig equestrian results", "EQUIDAE", False),
        ("a word short", horsey.replace("dig ", ""), "EQUIDAE", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": "horsey family"}, answers={"15-across": ans}))
    check(f"a mid-clue definition in a composite anagram: {what}", ("sits in the middle" in said) != passes)
# listener-1159 INTERNAL: "nail" bent, before the definition, goes round the gull after it.
bent = "There's a bent nail, but this kind of evidence is provided by a gull"
for what, text, ans, passes in (
        ("proves it", bent, "INTERNAL", True),
        ("another answer", bent, "INTERVAL", False),
        ("no indicator", bent.replace("bent", "zinc"), "INTERNAL", False),
        ("other letters", bent.replace("nail", "nails"), "INTERNAL", False),
        ("another word named", bent.replace("gull", "zebra"), "INTERNAL", False),
        ("words left over", bent + " flying home", "INTERNAL", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": "this kind of evidence"}, answers={"15-across": ans}))
    check(f"a mid-clue definition between an anagram and the word it goes round: {what}", ("sits in the middle" in said) != passes)
# listener-2807 MALLEABLE, entered MALLABLE: BELLA mixed before the definition, inside the MALE named after it.
bella = "Poor Bella's liable to be beaten when he's around"
for what, text, d, ans, passes in (
        ("proves it", bella, "liable to be beaten", "MALLEABLE", True),
        ("another answer", bella, "liable to be beaten", "BREAKABLE", False),
        ("a definition cut short", bella, "to be beaten", "MALLEABLE", False),
        ("no anagram indicator", bella.replace("Poor", "Zinc"), "liable to be beaten", "MALLEABLE", False),
        ("nothing said to go round", bella.replace("around", "asleep"), "liable to be beaten", "MALLEABLE", False),
        ("other letters", bella.replace("Bella", "Betty"), "liable to be beaten", "MALLEABLE", False),
        ("no word left outside", bella, "liable to be beaten", "MXLLEABLE", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": d}, answers={"15-across": ans}))
    check(f"a mid-clue definition between an anagram and the word round it: {what}", ("sits in the middle" in said) != passes)
# listener-1839 YELD, entered HELD: YIELD becomes the definition without I, so the definition stands between the two.
barren = "Produce becomes unproductive without one"
for what, text, ans, passes in (
        ("proves it", barren, "YELD", True),
        ("the loss named the other way about", "Produce becomes unproductive when one leaves", "YELD", True),
        ("an answer that is no word with the letters back", barren, "ARID", False),
        ("nothing said to become it", barren.replace("becomes", "and"), "YELD", False),
        ("no loss", barren.replace("without", "beside"), "YELD", False),
        ("words left over", barren + " in the garden", "YELD", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": "unproductive"}, answers={"15-across": ans}))
    check(f"a mid-clue definition of what a word becomes by losing letters: {what}", ("sits in the middle" in said) != passes)
# listener-2864 GREAVE, entered BEREAVE: less its E it is GRAVE, and the definition may be given with the clue's "this" or without.
defence = "To deprive this old defence of energy would make things serious"
for what, text, d, ans, passes in (
        ("without \"this\"", defence, "old defence", "GREAVE", True),
        ("with \"this\"", defence, "this old defence", "GREAVE", True),
        ("another answer", defence, "this old defence", "GLEAVE", False),
        ("other letters lost", defence.replace("energy", "gold"), "this old defence", "GREAVE", False),
        ("no \"this\"", defence.replace("this", "an"), "an old defence", "GREAVE", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": d}, answers={"15-across": ans}))
    check(f"a mid-clue definition of an answer deprived of letters: {what}", ("sits in the middle" in said) != passes)
# listener-3526 PLACENTA + POLLOCK, entered PLACENTHCK: two clues run together, whose definitions meet mid-clue.
bridge = "Can't leap off Baby's Bridge to smother fish \u2014 cut back and use a grapple"
for what, text, d, frm, passes in (
        ("proves it", bridge, "Baby's Bridge to smother", "PLACENTAPOLLOCK", True),
        ("the anagram in the second clue", "Use a grapple, cut back fish Baby's Bridge can't leap off", "Baby's Bridge", "POLLOCKPLACENTA", True),
        ("the definition that no anagram is beside", bridge, "fish", "PLACENTAPOLLOCK", False),
        ("a definition cut short", bridge, "Bridge to smother", "PLACENTAPOLLOCK", False),
        ("no indicator", bridge.replace("off", "zinc"), "Baby's Bridge to smother", "PLACENTAPOLLOCK", False),
        ("other letters", bridge.replace("leap", "jump"), "Baby's Bridge to smother", "PLACENTAPOLLOCK", False),
        ("the rest no word", bridge, "Baby's Bridge to smother", "PLACENTAPOLLOXK", False),
        ("an unaltered light", bridge, "Baby's Bridge to smother", None, False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": d}, answers={"15-across": frm or "PLACENTAPOLLOCK"},
                                                    froms={"15-across": frm} if frm else ()))
    check(f"a mid-clue definition where two clues are run together: {what}", ("sits in the middle" in said) != passes)
    check(f"... and the refusal of an altered light says which to state: {what}",
          ("two clues run together" in said) == bool(frm and not passes))
# listener-965 NODULE, entered LONUDE, left blank: the clue says the answer cut in two is NO DULE, so its definition stands mid-clue.
lump = "There'll be nae grief in Auld Reekie if ye cut a wee lump in twa"
for what, text, d, ans, frm, passes in (
        ("an altered light's", lump, "a wee lump", "LONUDE", "NODULE", True),
        ("without its article", lump, "wee lump", "NODULE", None, True),
        ("words before \"if cut in two\"", "Ruminant makes attack if cut in two", "attack", "GOAT", None, False),
        ("an answer that is not two words", lump, "a wee lump", "PIMPLE", None, False),
        ("other middle words", lump, "grief", "NODULE", None, False),
        ("no condition", "Carriage cutting horse in two that looks ghastly", "horse", "NODULE", None, False),
        ("not cut in two", lump.replace("in twa", "in Fife"), "a wee lump", "NODULE", None, False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": d}, answers={"15-across": ans},
                                                    froms={"15-across": frm} if frm else ()))
    check(f"a mid-clue definition of an answer the clue cuts in two: {what}", ("sits in the middle" in said) != passes)
# tls-117 RHONE: five letters pass only as one whole word's anagram with an indicator on the other side.
import lesson_checks
real_indicators = lesson_checks._anagram_indicators
lesson_checks._anagram_indicators = lambda: frozenset({"ANAGRAMMATICALLY"})  # the live list grows daily ("ELSE" joined it)
rhone = "Horne-initially a French runner, and anagrammatically too"
for what, text, ans, passes in (
        ("one word's anagram and its indicator", rhone, "RHONE", True),
        ("the word itself is no anagram of itself", rhone, "HORNE", False),
        ("another word that fits the light", rhone, "RHINE", False),
        ("no indicator", "Horne-initially a French runner, and what else", "RHONE", False),
        ("letters from two words", "Her on a French runner, and anagrammatically too", "RHONE", False),
        ("letters inside a longer word", "Hornets see a French runner, and anagrammatically too", "RHONE", False),
        ("four letters", "Mail for a French runner, and anagrammatically too", "LIMA", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": "French runner"}, answers={"15-across": ans}))
    check(f"a five-letter anagram beside a mid-clue definition: {what}", ("sits in the middle" in said) != passes)
# listener-601 OTNI: four letters, or five in two words, pass only where they and the indicator are all the clue has beside the definition.
lesson_checks._anagram_indicators = lambda: frozenset({"DISGUISE"})
for what, text, ans, passes in (
        ("its letters and their indicator", "No, it's not retreating in disguise", "OTNI", True),
        ("the indicator first", "Disguise not retreating: no, it", "OTNI", True),
        ("five letters in two words", "Her on not retreating in disguise", "RHONE", True),
        ("a word over beside the letters", "No, it's hardly not retreating in disguise", "OTNI", False),
        ("a word over beside the indicator", "No, it's not retreating in heavy disguise", "OTNI", False),
        ("no indicator", "No, it's not retreating in Norfolk", "OTNI", False),
        ("other letters", "No, it's not retreating in disguise", "OTNE", False)):
    said = "".join(apply_solution.check_definitions(sp(text), {"15-across": "not retreating"}, answers={"15-across": ans}))
    check(f"a short anagram round a mid-clue definition: {what}", ("sits in the middle" not in said) == passes)
lesson_checks._anagram_indicators = real_indicators
see ={**hw, "entries": [{**hw["entries"][0], "clue": {"text": "See 5"}}]}
# An alphabetical jigsaw's clue opens with its answer's first letter for a number (book-9021): a label, only where every one does.
abc = {"cluesUnplaced": True, "entries": [
    {"number": n, "direction": "across", "length": len(a), "clue": {"text": t}, "position": {"x": 0, "y": n}}
    for n, (a, t) in enumerate((("DUMP", "D, depository of the French politician"), ("JINK", "J, dodge, possibly high")), 1)]}
abc_defs, abc_words = {"1-across": "depository", "2-across": "dodge"}, {"1-across": "DUMP", "2-across": "JINK"}
check("a definition after an alphabetical jigsaw's label passes",
      not apply_solution.check_definitions(abc, abc_defs, answers=abc_words))
very = {"number": 3, "direction": "across", "length": 4, "clue": {"text": "V is extremely light, and true of old"}, "position": {"x": 0, "y": 3}}
check("nor does a letter that is the clue's own first word end them (book-9104)", not apply_solution.check_definitions(
    {**abc, "entries": [*abc["entries"], very]}, {**abc_defs, "3-across": "extremely"}, answers={**abc_words, "3-across": "VERY"}))
check("the letters are no labels when one is not its answer's own", "sits in the middle" in "".join(
    apply_solution.check_definitions(abc, abc_defs, answers={**abc_words, "2-across": "DUCK"})))
check("nor in a numbered puzzle", "sits in the middle" in "".join(
    apply_solution.check_definitions({**abc, "cluesUnplaced": False}, abc_defs, answers=abc_words)))
check("a See clue needs none", not apply_solution.check_definitions(see, {}))

# azed-1940's preamble misplaces each clue (a one-word definition of its own entry stands
# anywhere in a clue that belongs to another entry): "flag", mid-clue in 16-across's
# "As of old, uniform hoisting of flag, extended in part", defines IRIS there.
import definitions
az = puzzle_io.read_puzzle_file(fetch_puzzle.resolve_puzzle("azed-1940"))
az16 = {**az, "entries": [e for e in az["entries"] if groups.entry_id(e) == "16-across"]}
check("the misplaced-definition preamble is recognised", definitions.misplaced_definitions(az))
check("the other misplaced-definition Azeds are recognised",
      all(definitions.misplaced_definitions(puzzle_io.read_puzzle_file(fetch_puzzle.resolve_puzzle(n)))
          for n in ("azed-2382", "azed-2053", "azed-2603", "azed-2189", "azed-2305")))
check("an ordinary preamble is not", not definitions.misplaced_definitions(
    {"preamble": "Each clue contains an extra letter in the wordplay."}))
check("a mid-clue one-word definition passes under that preamble",
      not apply_solution.check_definitions(az16, {"16-across": "flag"}))
check("the same definition is refused without the preamble",
      "sits in the middle" in "".join(apply_solution.check_definitions({**az16, "preamble": ""}, {"16-across": "flag"})))
check("a definition of two words is refused under it",
      "ONE-word" in "".join(apply_solution.check_definitions(az16, {"16-across": "uniform hoisting"})))
# The Listener's wordings: 1385 (a phrase may define) and 2062 (the answer goes elsewhere, reversed).
l1385 = ("Each of the clues marked* contains a word or phrase which defines the light required at the number where it "
         "stands, but the clue belongs as a whole to a light of the same length elsewhere. The other clues are normal.")
l2062 = ("Each clue contains a one-word definition of the light required at the number where it stands. The letters of "
         "the solution to each clue are to be reversed to form a new word, which is to be filled in the diagram elsewhere.")
check("the Listener's misplaced-definition preambles are recognised",
      all(definitions.misplaced_definitions({"preamble": p}) for p in (l1385, l2062)))
check("a definition of the light required where it stands alone is not",
      not definitions.misplaced_definitions({"preamble": l2062.split(". ")[0] + ". Down clues are normal."}))
check("a phrase passes where the preamble says a phrase may define",
      not apply_solution.check_definitions({**az16, "preamble": l1385}, {"16-across": "uniform hoisting"}))
check("and is refused where it says one word",
      "ONE-word" in "".join(apply_solution.check_definitions({**az16, "preamble": l2062}, {"16-across": "uniform hoisting"})))
l3602 = ("One of the entries is a word formed by removing two letters from a longer word. The clues to these entries contain a one-word "
         "definition of the entry to be made at that number (to which the figure in brackets refers), but belong as a whole to the longer "
         "word used to form a thematic word elsewhere. The remaining clues and entries are normal.")
counted = {**az16, "preamble": l3602, "preambleGrants": [{"grants": ["definitionAnywhere"], "count": 1, "words": "one-word definition"}]}
check("one that says it of the entry to be made at that number is recognised", definitions.misplaced_definitions(counted))
check("... and leaves the clues past its count normal, and none where it has no count",
      definitions.misplaced_beside({**counted, "entries": az["entries"]}) == len(az["entries"]) - 1 and definitions.misplaced_beside({**counted, "preambleGrants": []}) == 0)
two = {**counted, "entries": [*az16["entries"], {**az16["entries"][0], "number": 99}]}
said = {what: "ONE-word" in "".join(apply_solution.check_definitions(page, {"16-across": words})) for what, page, words in (
    ("end", two, "As of old"), ("middle", two, "uniform hoisting"), ("all counted", counted, "As of old"))}
check("so a definition of several words may stand at an end of its clue, and not where the count takes in every clue",
      said == {"end": False, "middle": True, "all counted": True})
check("a definition not in the clue is still refused under it",
      "not words of the clue" in "".join(apply_solution.check_definitions(az16, {"16-across": "rainbow"})))

# Listener 3293 says it of the across clues alone, and one of its one-word definitions has a hyphen. 2998 says "clue".
l3293 = ("The 26 across lights are words formed by removing the first and last letters from a longer word. Across clues contain "
         "a one-word definition of the light to be entered at that number, but belong as a whole to the longer word (to which "
         "the figure in brackets refers) used to form an across light elsewhere. Down clues are normal.")
l2998 = ("The across clues contain a one-word clue to the light to be entered at that number, but belong as a whole to the "
         "augmented version (to which the figures in brackets refer) of another across light. Down clues are normal.")
check("a preamble that misplaces the across clues' definitions says nothing of the down clues",
      [definitions.misplaced_definitions({"preamble": p}, i) for p in (l3293, l2998, az["preamble"])
       for i in ("1-across", "1-down")] == [True, False, True, False, True, True])
innards = {"preamble": l3293, "entries": [
    {"number": 22, "direction": "across", "clue": {"text": "A hundred original curtain-rods are not delivered to the judge"}},
    {"number": 1, "direction": "down", "clue": {"text": "Cobras not swimming horizontally"}}]}


# 2729: "a clue, of one or more words"; a puzzle hinted by the other reading of those words (2386) keeps it.
l2729 = ("The across clues contain a clue, of one or more words, to the light to be entered at that number, but belong as a whole "
         "to the augmented version (to which the figures in brackets refer) of another across light. Down clues are normal.")
check("a clue of one or more words to the light is its definition, and may be a phrase",
      definitions.misplaced_definitions({"preamble": l2729}, "1-across") and not definitions.misplaced_definitions(
          {"preamble": l2729}, "1-down") and definitions.misplaced_phrases({"preamble": l2729}))
check("unless the hints take each clue whole from another number", not definitions.misplaced_definitions(
    {"preamble": l2729, "entries": [{"wordplaySource": "7-across", "definitionSource": "7-across"}]}))
import solve_packet
for wants, text in (("the one word in this light's own printed clue that defines the light; the longer word is defined by "
                     "another across clue", l2998), ("the word or words in this light's own printed clue", l2729)):
    of = {"preamble": text, "entries": innards["entries"]}
    check(f"the packet and the refusal say which definition is wanted: {wants[:17]}",
          wants in "\n".join(solve_packet.preamble_lines(of)) and "(across clues)" in "\n".join(solve_packet.preamble_lines(of))
          and wants in "".join(apply_solution.check_definitions(of, {"22-across": "went off", "1-down": "Cobras"})))
check("an ordinary puzzle's packet says nothing of it", "belongs as a whole" not in "\n".join(
    solve_packet.preamble_lines({"preamble": "Down clues are normal.", "entries": innards["entries"]})))


def innards_says(across, down):
    return "".join(apply_solution.check_definitions(innards, {"22-across": across, "1-down": down}))


check("so a normal clue's definition may be a phrase, and a hyphened word is one word",
      not innards_says("curtain-rods", "swimming horizontally"))
check("two words are still refused in the clues it covers", "ONE-word" in innards_says("original curtain-rods", "swimming horizontally"))
check("and the middle of the clue in those it does not", "sits in the middle" in innards_says("curtain-rods", "not swimming"))

# Listener 1935 tells its normal clues apart by their place in the list, which the file does not keep: the reader's ids are
# a guess (12-down for 5-down), so they count the clues whose definition may stand mid-clue and do not say which.
import preamble_grants
l1935 = {"preamble": "The eight clues listed first are normal. In each of the remainder the clue consists of one word, or of several consecutive words",
         "entries": [{"number": n, "direction": "down", "clue": {"text": t}} for n, t in (
             (5, "First working in the southern food-fish trade,"), (12, "Quite seriously you'll have to settle in soon"))]}
guess = [{"grants": ["definitionAnywhere"], "clues": ["12-down"], "words": "the clue consists of one word, or of several consecutive words"}]


def placed(page, twelve="Quite seriously"):
    page = {**page, "preambleGrants": preamble_grants.with_squares_read(page, guess)}
    return "".join(apply_solution.check_definitions(page, {"5-down": "food-fish", "12-down": twelve}))


check("a mid-clue definition passes in a clue the reader guessed out of the list", not placed(l1935))
check("but in no more clues than the reader counted", "1 more than it allows" in placed(l1935, "settle"))
check("and ids stand where the preamble does not go by place", "sits in the middle" in placed({**l1935, "preamble": "Eight clues are normal."}))

# listener-495 UNTENDER: the clues are themselves anagrams, so where a definition stands among their words says nothing.
l495 = {"preamble": "The original clues have, with the exception of a few words been turned into anagrams ; one word of the original "
                    "has not infrequently become two words, but the reverse process has not been employed.",
        "entries": [{"number": 12, "direction": "across", "length": 8,
                     "clue": {"text": "Shout by an imp. Coil it in any stone. Inn serves."}}]}
jumbled = lambda said, **page: "".join(apply_solution.check_definitions({**l495, **page}, {"12-across": said}))
check("a mid-clue definition passes where the clues are anagrams", not jumbled("Coil it in any stone"))
check("words the clue does not print are still refused there", "not words of the clue" in jumbled("South by implication"))
for other in ("", "In six clues one word has been turned into an anagram.", "The clues are anagrams of their answers.",
              "Some clues have been made into anagrams of the answers."):
    check(f"but not under {other!r}", "sits in the middle" in jumbled("Coil it in any stone", preamble=other))

# A scan that kept some of its answers is filled around them, never over them;
# a previous model fill is not the paper's and may be replaced.
part = {**hw, "solutions": {"origin": "published"},
        "entries": [{**hw["entries"][0], "solution": "HALLWAY"}]}
check("a fill agreeing with the printed answer passes",
      not apply_solution.check_printed(part, {"15-across": "HALL-WAY"}))
check("a fill disagreeing with it is refused",
      "the paper printed HALLWAY" in "".join(apply_solution.check_printed(part, {"15-across": "GALLWAY"})))
check("a missing answer to a printed entry is refused",
      len(apply_solution.check_printed(part, {})) == 1)
model = {**part, "solutions": {"origin": "model", "model": "opus", "date": "2026-10-01", "check": "x"}}
check("a model fill may be replaced", not apply_solution.check_printed(model, {"15-across": "GALLWAY"}))
# A blog write-up is the answer key: a light its parser left blank is never
# solved over, or the model's fill badges every blog answer "unverified".
blog = {**hw, "solutions": {"origin": "writeup", "blog": "timesforthetimes", "url": "u",
                            "date": "2023-08-29", "check": "x"},
        "entries": [{**hw["entries"][0], "solution": ""}]}
check("a blog write-up's blank is refused, named",
      "15-across" in "".join(apply_solution.check_writeup(blog)))
check("a model fill may still be solved over", not apply_solution.check_writeup(model))
# A clue printed with no words (genius-190's unclued 12-across) takes null:
# it is not owed an annotation, and an explanation for it is refused.
g190 = fetch_puzzle.resolve_puzzle("genius-190")
def refused(anns):
    try:
        A.apply(Path(g190), anns)
    except SystemExit as err:
        return str(err)
    return ""
check("a wordless clue is not owed an annotation", "12-across" not in refused({}))
check("an annotation on a wordless clue is refused",
      "we hold no clue words for 12-across" in refused({"12-across": {"def": "spirit", "wp": "GIN"}}))
# A redo that kept every old hint names the clue the checker refused and the rule (indysunday-1478 4-across:
# 207 parked puzzles said only "the checker refused each new parse or the hint came out unchanged").
import json, tempfile
with tempfile.TemporaryDirectory() as tmp:
    A.REFUSAL_LOG = Path(tmp)
    shape = ("is on the shape re-annotation list (bareInitial: a leaf gives the first letter) and this tree is "
             "still flagged: span_overlap: 1 pair(s) share words; selectIndEndsLeaf: a leaf ends with the "
             "indicator. Write the wordplay tree again so no step has those faults, or give null")
    rows = [{"time": "2026-12-04T22:00:00Z", "clue": "9-down", "wp": "x", "why": "old run"},
            {"time": "2026-12-04T23:00:00Z", "clue": "4-across", "wp": "x", "why": shape},
            {"time": "2026-12-04T23:01:00Z", "clue": "6-down", "wp": "x",
             "why": "this redo gives up what the annotation on file had: downgraded: the old. Or give null to keep"}]
    (Path(tmp) / "p-1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    said = A.refusal_summary("p-1", "2026-12-04T22:30:00Z")
    check("names the clue and the shape rule with its findings",
          "4-across: shape_queue.py re-annotation list (bareInitial), the tree is still flagged: "
          "span_overlap; selectIndEndsLeaf" in said)
    check("names a regression refusal", "6-down: shape_queue.py regressions: downgraded: the old" in said)
    check("leaves out a refusal from before the run", "9-down" not in said)
    check("a puzzle with no log says nothing", A.refusal_summary("p-2", "") == "")
# --try runs apply's own redo gate (redo_refusal), so a session sees the refusal before it files.
import clue_peek
fx = puzzle_io.read_puzzle_file(Path("tools/fixtures/quiptic-619.json"))
ent = next(e for e in fx["entries"] if ((e.get("annotation") or {}).get("wordplay") or {}).get("op") not in (None, "cryptic")
           and (e.get("annotation") or {}).get("definitions"))
fid = groups.entry_id(ent)
bare = "cd([" + ent["clue"]["text"].split(" (")[0] + "])"
tried = clue_peek.try_wp(fx, fid, bare)
check("--try says apply would refuse a downgrade to a bare cryptic op",
      "BUT apply would refuse this tree" in tried and "downgraded" in tried)
with tempfile.TemporaryDirectory() as tmp:
    A.REFUSAL_LOG = Path(tmp)
    clue_peek.try_wp(fx, fid, bare)
    check("a tree refused at --try is in the refusal log", f"{fid}: shape_queue.py regressions: downgraded"
          in A.refusal_summary(fx["id"], ""))
check("apply's gate says the same of it", "downgraded" in (A.redo_refusal(
    ent, {**ent["annotation"], "wordplay": {"op": "cryptic", "parts": [{"words": "x", "at": 0}]}}, {}, fx.get("id")) or ""))
check("the clue's own annotation passes the gate", A.redo_refusal(ent, ent["annotation"], {}, fx.get("id")) is None)
# A clue that is not on the list is held to the validator's shape rules too: a redo may keep a fault it had but
# adds none (cyclops-175 1a: a single leaf passed --try and the gate, and the validator refused it).
import copy
one_leaf = copy.deepcopy(ent["annotation"])
one_leaf["wordplay"] = {"words": ent["clue"]["text"].split(" (")[0], "gives": ent["solution"], "at": 0}
said = A.redo_refusal(ent, one_leaf, {}, fx.get("id")) or ""
check("a redo of an unlisted clue that adds a single-leaf wordplay is refused",
      "adds what the validator refuses" in said and "singleLeaf" in said)
had_leaf = {**ent, "annotation": one_leaf}
check("a redo that keeps the fault the clue already had is not refused for it",
      "adds what the validator refuses" not in (A.redo_refusal(had_leaf, copy.deepcopy(one_leaf), {}, fx.get("id")) or ""))
print("apply_refusal: all checks passed" if not fails else "apply_refusal: FAILED")
raise SystemExit(1 if fails else 0)
