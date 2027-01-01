#!/usr/bin/env python3
"""A page whose labels are co-ordinates written by its own answers (`openGrid` way `coordinates`), on Listener 2086: its solved grid
is proved, and one change to an answer, to the preamble's groups, to an edge or to a word it names breaks the proof."""
import copy
import json
import sys
from math import isclose, log2

import _path  # puts tools/ on sys.path
import apply_solution
import file_typed_pages
import label_squares
import open_grid
import puzzle_paths
import puzzle_schema
import puzzle_tags
import solve_packet
from _check import fails
from _check import want_got_args as check

ROWS = ("WALRUSBOOJUM", "AFRITCAREERY", "STANCHNFILER", "TAMKDODOVLEI", "ERPROTEGEYVA", "LOMENTRANCID",
        "JUPATISQUINT", "USLDISNESTCH", "BEUSSCAWBEER", "JONAHHTIERCE", "UPARSECGENOA", "BERTHSHONEST")
#: The edges, and the other lines in the order of the list.
ANSWERS = ("SCHOTTISCHES", "BANDERSNATCH", "LOMENT", "RANCID", "JUPATI", "SQUINT",
           "BEEN", "MYRIAD", "URE", "AFRIT", "EVINCE", "VLEI", "JONAH", "FOG", "TERN", "DISNEST", "HONEST", "BERTHS", "AFT", "LUNAR",
           "TIERCE", "THREAT", "PROTEGE")
WORDS = {"1": "THIMBLES", "2": "CARE", "3": "FORKS", "4": "HOPE", "5": "RAILWAYSHARE", "6": "SMILES", "7": "SOAP",
         "8": "HUNTING", "9": "SNARKS", "SL": "WALRUS", "BR": "BOOJUM", "ON": "DODO", "IJ": "JUBJUB"}


def unsolved():
    """The page as it is printed, whether or not its solution has been filed since."""
    puzzle = json.loads(puzzle_paths.find("listener-2086").read_text(encoding="utf-8"))
    for part in (*puzzle["entries"], *puzzle["offGrid"]):
        part.pop("solution", None)
    puzzle["openGrid"] = {"way": "coordinates"}
    return puzzle


PAGE = unsolved()


def solved(rows=ROWS, answers=ANSWERS, words=WORDS, **change):
    puzzle = {**copy.deepcopy(PAGE), **change}
    for e in puzzle["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        e["solution"] = rows[y][x:x + e["length"]]
    for item, answer in zip(puzzle["offGrid"], answers):
        item["solution"] = answer
    puzzle["openGrid"] = {"way": "coordinates", **({"words": dict(words)} if words is not None else {})}
    return puzzle


def put(at, word, way="across", rows=ROWS):
    """`rows` with `word` written from the square `at` (column, row)."""
    grid = [list(row) for row in rows]
    for k, ch in enumerate(word):
        grid[at[1] + k * (way == "down")][at[0] + k * (way == "across")] = ch
    return tuple(map("".join, grid))


def swap(answers, old, new):
    return tuple(new if answer == old else answer for answer in answers)


def refused(what, puzzle, want=""):
    got = open_grid.faults(puzzle)
    check(what, True, any(want in line for line in got))


check("the page as printed has no fault", [], open_grid.faults(PAGE))
check("the right grid is proved", [], open_grid.faults(solved()))
check("the schema takes the way, with its words", [], [m for m in puzzle_schema.validate(solved()) if "openGrid" in m])

# one answer moved a square, the grid with it
refused("JONAH a square to the right", solved(put((0, 9), "AJONAH")))
refused("URE a square down", solved(put((10, 0), "OURE", "down")))
refused("LUNAR a square up, where no label names its start", solved(put((2, 6), "LUNARA", "down")))
refused("AFT a square to the right", solved(put((2, 0), "AFT", "down")))
# the answer stays and the grid loses it
refused("a letter of the grid is not its answer's", solved(put((2, 8), "O")))
refused("an answer is not the grid's", solved(answers=swap(ANSWERS, "LUNAR", "LONAR")))

# a letter of a group
for old, new in (("(OL. NT.", "(OL. NS."), ("TO. EP.", "TO. EQ."), ("(NU. CN.", "(NU. CT."), ("(HT. EJ.", "(HN. EJ.")):
    assert PAGE["preamble"].count(old) == 1, old
    refused(f"the preamble's {old} read as {new}", solved(preamble=PAGE["preamble"].replace(old, new)))
refused("a group with a square too few", solved(preamble=PAGE["preamble"].replace("(NU. CN. CL. EU)", "(NU. CN. CL)")))
refused("the word of a group changed", solved(words={**WORDS, "2": "CORE"}), "not, in that order, the words of one text")
refused("two groups' words changed about", solved(words={**WORDS, "1": WORDS["2"], "2": WORDS["1"]}))
refused("a name of the cast changed", solved(words={**WORDS, "ON": "DIDO"}), "not, in that order, the words of one text")
refused("another name of the cast", solved(words={**WORDS, "ON": "LILY"}))
refused("CARE made CORE, its square and the answer through it too", solved(put((11, 4), "O"), swap(ANSWERS, "MYRIAD", "MYRIOD"), {**WORDS, "2": "CORE"}),
        "not, in that order, the words of one text")
refused("no words are recorded", solved(words=None), "1-word")
refused("a word is missing", solved(words={k: v for k, v in WORDS.items() if k != "9"}), "9-word")
refused("a word of no group", solved(words={**WORDS, "10": "CARE"}))

# an edge's word, in its clue alone and in the grid too
refused("an edge's answer changed", solved(answers=swap(ANSWERS, "LOMENT", "MOMENT")))
refused("an edge's answer changed, the grid with it", solved(put((0, 5), "MOMENT"), swap(ANSWERS, "LOMENT", "MOMENT")))
refused("a down edge changed, the grid with it", solved(put((6, 0), "BANDERSNITCH", "down"), swap(ANSWERS, "BANDERSNATCH", "BANDERSNITCH")))

# what the page has to say
refused("the preamble says nothing of positions", {**PAGE, "preamble": PAGE["preamble"].replace("Letter positions can be ascertained", "Words can be found")},
        "letter positions")
refused("the preamble names no cast", {**PAGE, "preamble": PAGE["preamble"].replace("four words starting", "five words starting")})
refused("a label of one letter", {**PAGE, "offGrid": [*PAGE["offGrid"][:-1], {**PAGE["offGrid"][-1], "label": "T"}]}, "two letters")
refused("another key of the way", {**PAGE, "openGrid": {"way": "coordinates", "elided": "CATO"}})
refused("another way's page takes no words", {**PAGE, "openGrid": {"way": "either", "words": {"1": "CARE"}}}, "`words` are of")

# the price of a line is what its label leaves open, and never less
faults, (names, laid, own), (_, _, (bits,)) = label_squares.laid_lines(
    solved(), lambda at, n: open_grid.runs("heading", at, n, (12, 12), True, None, PAGE["bars"]))
cost = dict(zip((name.split()[1] for name in names), own))
check("no fault in laying them", [], faults)
for word, ways in (("JONAH", 1), ("HONEST", 1), ("BERTHS", 2), ("LUNAR", 3), ("FOG", 5), ("TIERCE", 6)):
    check(f"{word} is laid in {ways} ways by its label", True, isclose(cost[word], log2(ways)))
check("a named word costs its choice out of the cast too", True, all(cost[word] > 6 for word in ("WALRUS", "BOOJUM", "DODO", "JUBJUB")))
check("the groups cost their text, their words in it and the squares they might name", True, bits > 40)

# what reads the form
check("a row of the eye file says it", {"way": "coordinates"}, open_grid.typed_way("coordinates"))
told = file_typed_pages.seen_open()["listener-2086"]
numbers = {(y, x): int(name) for y, row in enumerate(PAGE["squareLabels"]) for x, name in enumerate(row) if name}
rows = PAGE["bars"]
loose = [{key: item[key] for key in ("heading", "label", "clue") if key in item} for item in PAGE["offGrid"]]
body, why = file_typed_pages.open_puzzle(rows, numbers, {}, PAGE["preamble"], told, [loose, loose])
check("its two typed readings file it so", (None, {"way": "coordinates"}, PAGE["squareLabels"]),
      (why, *((body or {}).get(key) for key in ("openGrid", "squareLabels"))))
unnamed = [item for item in loose if item["label"] != "4"]
check("a printed number with no clue is held", True, "printed number" in (file_typed_pages.open_puzzle(
    rows, numbers, {}, PAGE["preamble"], told, [unnamed, unnamed])[1] or ""))
check("the page's row has the way", "coordinates", told[1])
check("its answers run no winding path", False, "winding" in puzzle_tags.tags(PAGE))
packet = solve_packet.open_way(PAGE)
check("the packet names the keys of the words", True, all(key in packet for key in ('"1-word"', '"2-word"', '"IJ-word"')))
fill = {**{f"{e['number']}-across": {"answer": e["solution"]} for e in solved()["entries"]},
        **{f"{k}-offgrid": {"answer": answer} for k, answer in enumerate(ANSWERS, 1)}, **{f"{name}-word": word for name, word in WORDS.items()}}
filed, wrong = apply_solution.loose_fill(copy.deepcopy(PAGE), dict(fill))[:2]
check("a fill's words are filed", ([], WORDS), (wrong, (filed if isinstance(filed, dict) else {}).get("openGrid", {}).get("words")))

sys.exit(1 if fails else 0)
