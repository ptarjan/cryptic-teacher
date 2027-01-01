#!/usr/bin/env python3
# Does a puzzle held as its clues alone become a grid puzzle once answered,
# and can nothing in between be written?
#
#     python3 tests/test_clues_only.py
#
# A solved book puzzle from the corpus (book-8001) is stripped to its clues in
# printed order (no numbers, no positions, no answers) and written to a scratch
# clues_only/. tools/apply_solution.py is then given its answers in clue order:
# the grid it derives must be the published one, numbered the same, filed in
# the scratch puzzles/, and the clues-only copy gone. The refusals: a light
# carrying a number, position or answer; an unknown filer; a grid kind with no
# builder (a Listener book's barred grid), which no solve queue takes either;
# an id already held with its grid; a fill that no grid holds.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution
import clues_only
import puzzle_io
import puzzle_integrity
import puzzle_paths
import puzzle_write
import renamed_ids
from groups import entry_id
from reconstruct_grid import grid_of
import reconstruct_grid
import _solved
# The searches are the same every push: their answers are kept (tests/_solved.py says by what).
reconstruct_grid.reconstruct = _solved.keeping(reconstruct_grid, "reconstruct")

fails = []
source = puzzle_io.read_puzzle_view(puzzle_paths.find("book-8001"))


def stripped(puzzle):
    lights = {}
    for d in clues_only.DIRECTIONS:
        es = sorted((e for e in puzzle["entries"] if e["direction"] == d),
                    key=lambda e: e["number"])
        lights[d] = [{"clue": e["clue"], "length": e["length"]} for e in es]
    return {"id": puzzle["id"], "number": puzzle["number"], "series": puzzle["series"],
            "name": puzzle["name"], "year": puzzle["year"],
            "dimensions": puzzle["dimensions"],
            "source": {"url": puzzle["source"]["url"],
                       "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-06"},
            "clues": lights}


def answers(puzzle):
    """The published answers as a solver's fill: in clue order, each with a
    definition (the annotation's, else the clue's first word)."""
    def one(e):
        defs = (e.get("annotation") or {}).get("definitions") or []
        word = defs[0]["text"] if defs else e["clue"]["text"].split()[0].strip(",.;:!?")
        return {"answer": e["solution"], "definition": word}
    return {d: [one(e) for e in sorted(
        (e for e in puzzle["entries"] if e["direction"] == d), key=lambda e: e["number"])]
        for d in clues_only.DIRECTIONS}


def refused(record, why):
    try:
        clues_only.write(record)
    except puzzle_integrity.RefusedWrite:
        return
    fails.append(f"a clues-only record with {why} was written")


def apply(pid, fill, scratch, check_only=False, flags=("--no-reindex",)):
    path = Path(scratch) / "fill.json"
    path.write_text(json.dumps(fill))
    sys.argv = ["apply_solution.py", pid, "--fill", str(path), "--model", "test",
                *flags] + (["--check-only"] if check_only else [])
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            apply_solution.main()
    except SystemExit as err:
        return err.code or 0, out.getvalue()
    return 0, out.getvalue()


with tempfile.TemporaryDirectory() as scratch:
    puzzle_paths.PUZZLE_DIR = Path(scratch) / "puzzles"
    clues_only.DIR = Path(scratch) / "clues_only"
    record = stripped(source)
    path = clues_only.write(record)

    # The half states the schema has no room for.
    for key, value in (("number", 1), ("position", {"x": 0, "y": 0}), ("solution", "X")):
        bad = json.loads(json.dumps(record))
        bad["clues"]["across"][0][key] = value
        refused(bad, f"a light's {key}")
    refused({**record, "entries": [{"number": 1}]}, "an entries list")
    refused({**record, "source": {**record["source"], "acquiredBy": "tools/fetch_puzzle.py"}},
            "a filer with no builder")
    # A Listener book's grid is barred, and is worked out from the clue numbers: a list without them is refused
    # when filed, and no solve queue takes one already held.
    barred = {**record, "id": "book-31039", "number": 31039}
    refused(barred, "a barred list with no numbers")
    held = clues_only.path_for("book-31039")
    held.write_text(json.dumps(barred))
    if [r["id"] for r in clues_only.solvable()] != ["book-8001"]:
        fails.append(f"solvable() = {[r['id'] for r in clues_only.solvable()]}, "
                     f"want only book-8001: a barred record would be queued")
    held.unlink()

    # A wrong answer: no grid holds it, nothing is written.
    wrong = answers(source)
    wrong["across"][0] = {"answer": "Q" * len(wrong["across"][0]["answer"]),
                      "definition": wrong["across"][0]["definition"]}
    code, said = apply("book-8001", wrong, scratch)
    if code == 0 or not path.exists() or any(puzzle_paths.PUZZLE_DIR.rglob("*.json")):
        fails.append(f"a fill no grid holds was applied: {said}")

    # As a puzzle's own session may type it, with no flag: the index of the whole corpus is its caller's.
    whole, apply_solution.reindex = apply_solution.reindex, lambda: fails.append("a puzzle's session rebuilt the index")
    os.environ["CT_TASK_PUZZLE"] = "book-8001"
    code, said = apply("book-8001", answers(source), scratch, flags=())
    del os.environ["CT_TASK_PUZZLE"]
    apply_solution.reindex = whole
    if code != 0:
        fails.append(f"the right answers were refused: {said}")
    else:
        filed = puzzle_paths.find("book-8001")
        got = json.loads(filed.read_text()) if filed else None
        if got is None:
            fails.append("nothing filed in puzzles/")
        else:
            if grid_of(got) != grid_of(source):
                fails.append("the derived grid is not the published one")
            want = {entry_id(e): e["solution"] for e in source["entries"]}
            have = {entry_id(e): e.get("solution") for e in got["entries"]}
            if have != want:
                fails.append("numbering or answers differ from the published puzzle")
            if got["source"].get("gridOrigin") != "reconstructed":
                fails.append(f"gridOrigin is {got['source'].get('gridOrigin')}")
        if path.exists():
            fails.append("the clues-only copy outlived its grid puzzle")
        # One id, one state.
        refused(record, "an id already filed with its grid")

# A book jigsaw: one clue list under "Method:", no numbers, no across or
# down. The parser keeps the instruction as its preamble, acquire_book holds
# it clues-only as `unplaced` with `cluesUnplaced`, and the solve queue takes it.
import acquire_book
import parse_penguin_book
import puzzle_schema
leaf = ("17\n\nMethod: Solve the clues and fit the solutions into the diagram jigsaw-\n"
        "wise, wherever they will go.\n\n"
        + "".join(f"Clue number {w} for the jigsaw here ({n})\n\n" for w, n in
                  zip("one two three four five six seven eight nine ten eleven twelve "
                      "thirteen".split(), [5, 7, 4, 6, 8, 5, 3, 9, 6, 7, 4, 5, 6])))
jig = parse_penguin_book.build_puzzle(28, 0, [], [leaf])
want = "Solve the clues and fit the solutions into the diagram jigsaw-wise, wherever they will go."
if jig.get("mode") != "jigsaw" or jig.get("preamble") != want or len(jig.get("clues") or []) != 13:
    fails.append(f"the Method: leaf parsed as {jig.get('mode')}, preamble "
                 f"{jig.get('preamble')!r}, {len(jig.get('clues') or [])} clues")
if not acquire_book.is_jigsaw(jig) or acquire_book.is_jigsaw({**jig, "preamble": None}):
    fails.append("is_jigsaw: a Method: list is one, a guessed list without the line is not")
with tempfile.TemporaryDirectory() as scratch:
    root = Path(scratch)
    row = acquire_book.file_jigsaw(jig, "isbn_9780140277500", root)
    held = clues_only.files(root)
    rec = json.loads(held[0].read_text()) if held else {}
    if row.get("status") != "held-clues-only-jigsaw" or len(held) != 1:
        fails.append(f"the jigsaw was not held clues-only: {row}")
    elif not (rec.get("cluesUnplaced") is True and rec.get("preamble") == want
              and len(rec["clues"].get("unplaced", [])) == 13 and "across" not in rec["clues"]
              and rec["clues"]["unplaced"][0] == {"clue": {"text": "Clue number one for the jigsaw here",
                                                            "enumeration": "5"}, "length": 5}):
        fails.append(f"the held jigsaw is shaped {json.dumps(rec)[:300]}")
    if rec and (puzzle_schema.validate_clues_only(rec)
                or clues_only.builder(rec) is not clues_only._jigsaw_build
                or [r["id"] for r in clues_only.solvable(root)] != [rec["id"]]):
        fails.append("a held jigsaw breaks the schema, or the jigsaw builder or queue "
                     "does not take it (tests/test_jigsaw.sh files one)")
    bad = {**jig, "clues": jig["clues"][:-1] + [{"number": None, "clue": "Wqxzt brlk", "enumeration": "5"}]}
    row = acquire_book.file_jigsaw(bad, "isbn_9780140277500", Path(scratch) / "other")
    if row.get("status") != "rejected-before-search" or clues_only.files(Path(scratch) / "other"):
        fails.append(f"a jigsaw with a clue unfit to file was held: {row}")
# Before a cold solve is paid for: a clue list no symmetric grid can hold.
def lights(across, down):
    return {"clues": {"across": [{"length": n} for n in across],
                      "down": [{"length": n} for n in down]}}
for across, down, bad, what in (
        ([6, 8, 11, 8, 6], [8, 3, 7, 7, 3, 8, 5], False, "a symmetric list"),
        ([6, 8, 11, 7, 6], [8, 3, 3, 8], True, "across lengths out of mirror"),
        ([6, 8, 6], [8, 3, 7, 3, 8, 14], True, "a down light with no partner"),
        ([6, None, 6], [8, 3, 7, 3, 8, None, 14], False, "an unknown length partners it"),
        ([6, 6], [8, 8, 4, 4, 7, 7], False, "pairs only")):
    if bool(clues_only.implausible(lights(across, down))) != bad:
        fails.append(f"implausible() misjudged {what}: {clues_only.implausible(lights(across, down))}")
if clues_only.implausible({"clues": {"unplaced": [{"length": 5}]}, "cluesUnplaced": True}) is not None:
    fails.append("implausible() judged a jigsaw, which has no grid to argue from")

# A linked answer: the book prints the whole count over the leader, "See N" at the other light, and the
# list may give the leader the total as its length. Linked here: two published lights under the first's number.
def keyed(puzzle, d):
    return sorted((e for e in puzzle["entries"] if e["direction"] == d), key=lambda e: e["number"])


linked = stripped(source)
lead, tail = keyed(source, "across")[0], keyed(source, "down")[-1]
total = lead["length"] + tail["length"]
linked["clues"]["across"][0] = {"clue": {"text": lead["clue"]["text"],
                                         "enumeration": f"{lead['length']},{tail['length']}"}, "length": total}
linked["clues"]["down"][-1] = {"clue": {"text": f"See {lead['number']}"}, "length": tail["length"]}
if clues_only.implausible(linked):
    fails.append(f"implausible() refused a leader given its linked total: {clues_only.implausible(linked)}")
whole = answers(source)
whole["across"][0]["answer"] = lead["solution"] + tail["solution"]
for what, fill in (("each light its share", answers(source)), ("the leader the whole answer", whole)):
    puzzle, by_id, problems = apply_solution.promote_clues_only(linked, fill)
    if problems:
        fails.append(f"a linked list answered with {what} was not promoted: {problems}")
        continue
    got = {entry_id(e): e for e in puzzle["entries"]}
    group = [entry_id(lead), entry_id(tail)]
    if got[group[0]].get("group") != group:
        fails.append(f"with {what}, the leader's group is {got[group[0]].get('group')}, want {group}")
    said = [apply_solution.split_fill(by_id)[0][i] for i in group]
    if [apply_solution.normalise(a) for a in said] != [lead["solution"], tail["solution"]]:
        fails.append(f"with {what}, the linked lights were answered {said}")
# An answer that is not its light's length is a refusal, not a crash in the search.
long = answers(source)
long["down"][0]["answer"] += "ABSURDLYLONG"
problems = apply_solution.promote_clues_only(stripped(source), long)[2]
if not problems or "letters" not in problems[0]:
    fails.append(f"an answer longer than its light was not refused: {problems}")
for text, length, count, scrap in (("mortahwn-=", None, None, True), ("won =", None, None, True),
                                   ("m ONAN", None, None, True), ("See 22", None, None, False),
                                   ("Quiet place", None, None, False), ("mortahwn-=", 6, None, False),
                                   ("m ONAN", None, "5", False)):
    if clues_only.is_scrap(text, length, count) is not scrap:
        fails.append(f"is_scrap({text!r}, {length}, {count}) is not {scrap}")
for text, count, junk in (("Quiet place", "5", False), ("1 1 Speed with cap?", "4", True),
                          ("ry PAST)", None, True), ("Quiet place", "0", True)):
    got = clues_only.junk_in_clue({"clues": {"across": [{"clue": {"text": text, "enumeration": count}}]}})
    if bool(got) is not junk:
        fails.append(f"junk_in_clue({text!r}, {count}) = {got}")
spec = [[1, 5, "x", {"clue": "Quiet place", "enumeration": "5"}], [None, None, "x", {"clue": "m ONAN"}]]
if len(clues_only.lights_from_spec(spec, spec)[0]["down"]) != 1:
    fails.append("lights_from_spec kept an OCR scrap as the last light of a direction")

# copy_of: a book puzzle whose OCR garbled a quarter of a held puzzle's clues is
# that puzzle; one sharing a few clues with it is not.
import clue_index
held_clues = [
    "Sailor takes a short break in the hot sun", "Cheers for a wicked old queen of the north",
    "Dog chased by hard-up poet on the river", "Turn up at the end of the street for a bite",
    "Tree sheds one leaf after storm in October", "Revolutionary leader holds forth about nothing",
    "Mother's ruin put to the test by bishop", "Mostly cold spirit found in a Scottish glen",
    "Thin copper wire sent back for a comfortable seat", "Fruit one stuffs in a vase at night",
    "Painter's first stroke is spotted by a doctor", "Poor ship in trouble with an unruly mob",
    "Girl hides in the middle of Spanish castle", "Pale river runs through the French capital",
    "Boxer's final round hits the nail on the head", "Rare bird ordered a drink at the bar",
    "Soldiers entering county for a feast of lamb", "Cook sees red after losing the head",
    "Number two on the list is upset by a rule", "Strange hero returns with a nice reward",
    "Quiet worker backs out of a deal in the dark", "Drunk with power as a king overturns it",
    "Heartless cad got the better of a clergyman", "Old flame takes up a place in the choir",
    "Deer goes round a large hill for a short while", "Speaker gets a hand from a clever fellow",
    "Alien lands in my garden with a loud bang", "Fish finally caught by a young lad at sea",
    "Stout fellow wearing a coat for the opening", "Bring up some crumbs from the tables of the rich"]
elsewhere = [
    "Gloomy hat worn by a tall person in London", "Capital offence for one in the army",
    "Eastern bloc's entry in the festival of lights", "Unusual feature of a lasting storm"]


def book_record(texts):
    return {"id": "book-99999", "clues": {"across": [{"clue": {"text": t, "enumeration": "5"}} for t in texts]}}


held_index = clue_index.ClueIndex()
held_index.add("times-1", {"entries": [{"clue": t} for t in held_clues]})
garbled = ([f"{n} {t}" for n, t in enumerate(held_clues[:3], 3)]            # a stray clue number
           + [t[:len(t) - 12] for t in held_clues[3:8]]                      # a cut tail
           + held_clues[8:26] + elsewhere)                                   # 18 exact, 4 other
if len(clue_index.clue_keys({"entries": [{"clue": t} for t in garbled]})
       & clue_index.clue_keys({"entries": [{"clue": t} for t in held_clues]})) >= 0.8 * 30:
    fails.append("the garbled copy fixture shares too many exact clues to test anything")
got = clues_only.copy_of(book_record(garbled), held_index)
if not got or got[0] != "times-1":
    fails.append(f"copy_of missed a copy whose clues the OCR garbled: {got}")
few = held_clues[:7] + [f"Unrelated filler {w} here" for w in "abcdefghijklmnopqrstuvw"]
if got := clues_only.copy_of(book_record(few), held_index):
    fails.append(f"copy_of called a puzzle sharing 7 of its clues a copy: {got}")
if not clues_only.copy_of(book_record(held_clues), held_index):
    fails.append("copy_of missed an exact copy")

# fold_copies: the id of a book list that is a newspaper puzzle printed again leads to the newspaper's; so does one
# another book holds, and one that is no copy has no row. No clue file is ever deleted.
kept = (puzzle_paths.PUZZLE_DIR, clues_only.DIR, puzzle_write._CLUE_INDEX)
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    puzzle_paths.PUZZLE_DIR, clues_only.DIR, puzzle_write._CLUE_INDEX = root / "puzzles", root / "clues_only", None
    try:
        for pid, texts in (("times-1", held_clues), ("book-2", [f"{t} again" for t in few])):
            path = root / "puzzles" / pid.split("-")[0] / "2000" / f"{pid}.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"id": pid, "number": int(pid.split("-")[1]),
                                        "entries": [{"clue": {"text": t}} for t in texts]}))
        (root / "clues_only" / "book").mkdir(parents=True)
        for n, texts in ((22001, garbled), (22002, few), (22003, [f"{t} again" for t in few])):
            record = {**book_record(texts), "id": f"book-{n}", "series": "book", "number": n}
            (root / "clues_only" / "book" / f"book-{n}.json").write_text(json.dumps(record))
        want = [("book-22001", "times-1"), ("book-22003", "book-2")]
        if (got := clues_only.fold_copies(write=False)) != want or len(clues_only.files()) != 3:
            fails.append(f"a dry run of fold_copies found {got}, want {want}, and must write nothing")
        if (got := clues_only.fold_copies()) != want:
            fails.append(f"fold_copies found {got}, want {want}")
        if (got := [p.stem for p in clues_only.files()]) != ["book-22001", "book-22002", "book-22003"]:
            fails.append(f"fold_copies must keep every clue file, left {got}")
        table = root / "tools" / "data" / "renamed_ids.json"
        if (renamed := renamed_ids.read(table)) != dict(want):
            fails.append(f"fold_copies wrote no row to the original: {renamed}")
        # An older read's row at a number whose list is now no copy goes; a corrected position in the book stays.
        renamed_ids.write({**renamed, "book-22002": "times-1"}, table)
        if clues_only.fold_copies() != want or renamed_ids.read(table) != dict(want):
            fails.append(f"a second fold_copies left {renamed_ids.read(table)}")
        renamed_ids.write({**renamed, "book-22002": "book-22009"}, table)
        clues_only.fold_copies()
        if "book-22002" not in renamed_ids.read(table):
            fails.append("fold_copies dropped a position corrected inside its book")
    finally:
        puzzle_paths.PUZZLE_DIR, clues_only.DIR, puzzle_write._CLUE_INDEX = kept

# One count over three lights, one with two words in it, does not print whose they are: the reader's break and the
# answers' own break are both ways to cut it; a count of each light's own, or answers at the reader's break, leave one.
_line = {"clue": {"enumeration": "4,2,3,4"}}
for given, lengths, want in ((["TALK", "OFTHE", "TOWN"], [4, 2, 7], [["TALK", "OF", "THETOWN"], ["TALK", "OFTHE", "TOWN"]]),
                             (["TALK", "OFTHE", "TOWN"], [4, 5, 4], [["TALK", "OFTHE", "TOWN"]]),
                             (["TALKO", "FTHE", "TOWN"], [4, 2, 7], [["TALK", "OF", "THETOWN"]])):
    if (got := clues_only._cuts(_line, 13, lengths, given)) != want:
        fails.append(f"_cuts of {given} with lengths {lengths} gave {got}, want {want}")

# A figure the clue's asPrinted keeps is the clue's own word, and no count that ran in.
_figure = {"text": "Could, eg, 1 Centigrade be right for melting this?", "enumeration": "7"}
if not clues_only.junk_in_clue({"clues": {"down": [{"clue": _figure}]}}):
    fails.append("junk_in_clue took a clue holding a stray number")
if why := clues_only.junk_in_clue({"clues": {"down": [{"clue": {**_figure, "asPrinted": ["1"]}}]}}):
    fails.append(f"junk_in_clue refused a number asPrinted keeps: {why}")

# An "&" among a perimeter's words takes one square and counts as "and", where the preamble uses ampersands.
_ring = {"preamble": "Around the perimeter, clockwise from the top left, go (3,3,3). Two ampersands are used."}
if (got := clues_only.perimeter(_ring, {"perimeter": "PAT & HIS"})) != ("PAT&HIS", None):
    fails.append(f"perimeter lost an ampersand: {got}")

# keep_grid: a re-read of the page states no grid, and must not take away the one proved for the record
_rec = lambda text, n, **more: {"dimensions": {"cols": 3, "rows": 3}, "clues": {"across": [{"clue": {"text": text}, "length": n}], "down": []}, **more}
_held = _rec("old words", 3, grid=["...", "#.#", "..."], bars=["x"])
_short = {**_rec("", 3), "clues": {"across": [], "down": []}}
for _new, _want in ((_rec("new words", 2), {**_held, "clues": _rec("new words", 3)["clues"]}), (_short, _held)):
    if (got := clues_only.keep_grid(_held, _new)) != _want:
        fails.append(f"keep_grid gave {got}, want {_want}")
if clues_only.keep_grid(_rec("old words", 3), _new) != _new:
    fails.append("keep_grid changed a re-read of a record with no grid")

if fails:
    print("FAIL test_clues_only:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok test_clues_only: clues-only book-8001 promoted to its published grid; "
      "half states and a barred grid refused")
