#!/usr/bin/env python3
"""Write a solved grid into a puzzle file — but only if the grid checks out.

Saturday prize puzzles publish without answers and only get them about a week
later, and until then they cannot be annotated. This is the other route in:
a model solves the puzzle cold and the fill lands here, where it is checked
against the grid before anything is written.

The check is the whole point. There is no answer key for these puzzles — that
is why we are solving them — so correctness cannot be verified directly. What
CAN be verified is self-consistency, mechanically and completely:

  * the grid itself coherent — every light on the board, no two lights in one
    direction on the same cell, one clue number per square, nothing uncrossed
    (check_geometry, which needs no fill and is what puzzle_integrity's GRID
    flag runs over the corpus)
  * every entry answered (a partial fill would publish a half-solved puzzle)
  * every answer the length the grid wants
  * letters only, so "?" and "TBC" can't sneak in as an answer
  * every answer's stated definition words of its clue, at one end of it
    (check_definitions), unless the hint on file proves the answer and files
    that definition (hint_proves)
  * every crossing cell agreeing between its across and its down, but for the squares a preamble
    says take several letters, where the whole fill proves which they are (full_squares.worked_out)
  * every answer the paper printed, where it printed some: a scan that kept
    half its answer grid is filled around them, never over them. Excepted: a
    scan's held set the whole fill shows to be another puzzle's grid
    (foreign_grid), which is blanked, pinned and filed over as unsolved
  * every answer a blog we hold for the puzzle names (tools/corroborate.py's
    sources), where it names one: a cell no down word crosses is checked by
    nothing else, and a blog that wrote the puzzle up is the answer key we
    were solving without

A 15x15 has around 60 crossings. A fill that satisfies all of them is not
proven right, but it cannot be casually wrong either: one bad answer normally
breaks three or four crossings. Anything short of a clean sheet writes nothing
at all and exits non-zero, because a puzzle with no answers is honest and a
puzzle with wrong answers is worse than useless to someone learning.

Solutions written this way are marked in the file's `solutions` detail, so the
site can say whose answers these are, refresh_unsolved keeps re-fetching until
the paper publishes, and the official key — when it lands — grades this fill
automatically instead of quietly replacing it.

Usage:
  python3 tools/apply_solution.py 30080 --fill fill.json --model opus
  python3 tools/apply_solution.py 30080 --fill fill.json --check-only

A fill file's `<fill>.patch` beside it ({"8-across": {"definition": "..."}}) is merged
into it first: a field given replaces it, null removes it, an entry given as null is
dropped; the fill is written back and the patch deleted. Fixing a few entries is one
Write of that file and a re-run, never a script (the runs' shell refuses inline
scripts holding quotes and braces). `--patch FILE` merges any other file the same way.
"""
import regex_cache  # before the heavy imports: their patterns come compiled
import argparse
import copy
import datetime
import functools
import gzip
import itertools
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from fetch_puzzle import resolve_puzzle
from puzzle_write import write_puzzle_file
from source_rows import (SYMBOL_NAMES, count_waived, digits_stated, digits_waived, held_letters, high_figures, is_sum, mixed_alphabet, mixed_letters, no_prose, own_alphabet, punctuated,
                         punctuation_squares, respelt, said_letters, symbols_stated, symbols_waived)
from index_build import reindex
from puzzle_io import WITHHELD, withheld_note, read_puzzle_file, withheld_recorded
from grid_fill import MIN_CHECKED_RATIO  # the authoring rulebook's floor
from series import official_key, of as series_of
import annex
import annotation
import barred_lights
import built_grid
import chess_lights
import clash_numbers
import clue_reads
import clue_text
import clues_only
import cuboid
import corroborate
import cube
import puzzle_paths
import answer_typo
import enumeration
import sharded_table
import definitions
import full_squares
import half_columns
import preamble_grants
import preamble_rows
import puzzle_schema
from definitions import LOOKALIKES, both_elsewhere, definition_anywhere, definition_elsewhere, fallen, fallen_near, misplaced_beside, misplaced_definitions, misplaced_owed, misplaced_phrases, swap_pairs
import provenance
import head_letters
import index_marks
import open_grid
import paired_squares
import lettered
import magic_square
import nets
import ring_lights
import this_clue
import two_routes
import see_clue
import shared_signs
import letter_sums
import square_values
import stirred_lights
import stowaways
import groups
import heading_code
import listed_routes
import entry_marks
import entry_instructions
import entry_method
import tiles
import wordplay
from groups import entry_id


def normalise(answer, numeric=False, digits=False, symbols=False):
    """"POPULAR FRONT" -> "POPULARFRONT". Solutions are stored as bare letters;
    the word breaks live in the clue's separators, which come from the paper.
    A numerical puzzle's (`numeric: true`) are bare digits instead, and a
    themed puzzle whose preamble waives digits (`digits`, see
    source_rows.digits_waived) keeps its digits beside the letters, and one
    that waives symbols (`symbols`, source_rows.symbols_waived) those of
    SYMBOL_NAMES."""
    if numeric:
        return re.sub(r"[^0-9]", "", str(answer).upper())
    kept = "A-Z" + ("0-9" if digits else "") + (re.escape("".join(SYMBOL_NAMES)) if symbols else "")
    return re.sub(f"[^{kept}]", "", str(answer).upper())


def as_held(puzzle, answer):
    """normalise() as this puzzle's grid holds it."""
    if square_values.KEY in puzzle:
        return square_values.held(puzzle, answer)
    if own_alphabet(puzzle):
        return held_letters(puzzle, answer, normalise)
    if mixed_alphabet(puzzle):
        return mixed_letters(puzzle, answer)
    if respelt(puzzle):
        return said_letters(answer)
    if punctuation_squares(puzzle):
        return punctuated(answer)
    if digits_waived(puzzle) and symbols_waived(puzzle) and clash_numbers.stated(puzzle):
        answer = str(answer).replace("/", "")    # between squares, never a sign, on a page of numbers of two digits
    if high_figures(puzzle):
        return re.sub(f"[^0-9{high_figures(puzzle)}]", "", str(answer).upper())
    return normalise(answer, puzzle.get("numeric") is True, digits_waived(puzzle), symbols_waived(puzzle))


def off_board(entry, cols, rows):
    """The finding for a placed light that does not lie whole on a cols x rows
    board, or None. Its own function so tools/puzzle_integrity.py can tell
    this finding from the rest: no exception table forgives it, because a cell
    off the board is a cell no reader of the file can draw."""
    pos = entry.get("position") or {}
    x, y = pos.get("x"), pos.get("y")
    length, direction = entry.get("length"), entry.get("direction")
    if entry.get("cells"):
        out = [(cx, cy) for cx, cy in groups.cells(entry)
               if cx < 0 or cy < 0 or (cols and cx >= cols) or (rows and cy >= rows)]
        return (f"{entry_id(entry)}: square {out[0]} is off a {cols}x{rows} grid") if out else None
    if not all(isinstance(v, int) for v in (x, y, length)):
        return None             # not placed at all, which check_geometry reports
    far_x, far_y = (x + length - 1, y) if direction == "across" else (x, y + length - 1)
    if x < 0 or y < 0 or (cols and far_x >= cols) or (rows and far_y >= rows):
        return (f"{entry_id(entry)}: {length} cells {direction} from ({x},{y}) "
                f"runs off a {cols}x{rows} grid")
    return None


def check_geometry(puzzle):
    """Do the entries describe a COHERENT GRID? Returns a list of problems.

    There is no block map in the puzzle format. The geometry IS the entry list:
    a start cell, a direction and a length per light, inside the puzzle's stated
    dimensions, and the shape of the grid has to be read back out of that. So a
    grid that was guessed or built off the wrong template can satisfy every
    length and every crossing and still be nonsense, and nothing else here would
    say so.

    The rules, each of which holds in every one of the 13,397 grids in puzzles/:

      * every light lies on the board, whole
      * no two lights in the same direction share a cell — two acrosses on one
        row means a template with the wrong blocks or a light split in two —
        unless the puzzle is `sharedLights` (answers running into each other,
        neither inside the other), or the page names one of them by the
        letters beside the board where it starts and ends (tiles.span_fault)
      * lights starting in the same square carry the same clue number, because
        they are the same numbered square
      * every light longer than one cell is crossed by a light in the other
        direction; a cryptic has no unchecked word
        (an unclued light too, bent or straight). An `openGrid` is not asked this or the next: it lists no lights
      * checked cells are at least MIN_CHECKED_RATIO of the grid, the floor
        grid_fill applies to a grid we author ourselves. Imported rather than
        restated: one number, whether the grid arrived from a paper or from us.
        Let off: a round page of radii alone, and a page whose clues each fill
        half a column, its grid typed alike by two readers (half_columns.read_alike)

    A puzzle with `lightPaths` is asked these of its lights turned back into
    plain runs (groups.unturned); where one bends or jumps the rules about runs
    cannot apply, and only that every square is on the board is asked. One light
    read up and one read down may start in the same square. Its
    numbers are the page's (puzzle_integrity.check_paths).

    Fill-independent on purpose. An unsolved puzzle has a grid too, and the
    model-solve gate has to settle whether the grid is real BEFORE it weighs a
    fill against it — a fill checked against an incoherent grid proves nothing.
    """
    problems, filed = [], puzzle
    dims = puzzle.get("dimensions") or {}
    cols, rows = dims.get("cols"), dims.get("rows")
    if not cols or not rows:
        problems.append("the puzzle states no grid dimensions")

    # Where each vertical light begins, and whether it is read up the grid: two such may start in one square.
    heads = {}
    # Lights the page names by the letters beside the board where they start and end (Listener 2095's "Aa-Af"): such a
    # stretch of a row may lie along the row's own light.
    spans = {e["label"] for e in puzzle.get("entries") or [] if e.get("label")
             and tiles.span_fault(puzzle, groups.cells(e), e["label"]) == ""} if (puzzle.get("board") or {}).get("shape") == "tiles" else set()
    measured = lettered.measured(puzzle)   # each light says its own length, so one may lie along another
    if groups.has_paths(puzzle):
        # An openGrid entry is a row of squares that crosses nothing (open_grid.faults).
        plain = None if "openGrid" in puzzle else groups.unturned(puzzle)
        if plain is None:
            return problems + [off for e in puzzle.get("entries") or [] if (off := off_board(e, cols, rows))]
        for e, run in zip(puzzle.get("entries") or [], plain["entries"]):
            if len(squares := groups.cells(e) if e.get("cells") else []) > 1 and run["direction"] == "down":
                heads[entry_id(run)] = (squares[0], squares[1][1] < squares[0][1])
        puzzle = plain

    placed, cells, starts = [], defaultdict(list), defaultdict(list)
    for entry in puzzle.get("entries") or []:
        eid = entry_id(entry)
        pos = entry.get("position") or {}
        x, y = pos.get("x"), pos.get("y")
        length, direction = entry.get("length"), entry.get("direction")
        if (direction not in ("across", "down")
                or not all(isinstance(v, int) for v in (x, y, length)) or length < 1):
            problems.append(f"{eid}: position {pos}, length {length!r}, "
                            f"direction {direction!r} does not place a light")
            continue
        across = direction == "across"
        if off := off_board(entry, cols, rows):
            problems.append(off)
            continue
        placed.append(entry)
        starts[(x, y)].append(entry)
        for i in range(length):
            cells[(x + i, y) if across else (x, y + i)].append(entry)

    # A puzzle whose answers run into each other along a light
    # (`sharedLights`, jigsaw_fit.fit_shared: Genius No 267) has two lights
    # of one direction share cells, overlapping, neither inside the other.
    shared = puzzle.get("sharedLights") is True
    overlapped = False

    def span(e):
        start = e["position"]["x" if e["direction"] == "across" else "y"]
        return start, start + e["length"]

    for cell, occupants in sorted(cells.items()):
        for direction in ("across", "down"):
            here = [e for e in occupants if e["direction"] == direction]
            same = sorted(entry_id(e) for e in here)
            if len(same) > 1 and shared and not any(
                    span(a)[0] <= span(b)[0] and span(b)[1] <= span(a)[1]
                    for a in here for b in here if a is not b):
                overlapped = True
                continue
            if (direction == "down" and len(same) == 2 and all(heads.get(i, (None,))[0] == cell for i in same)
                    and heads[same[0]][1] != heads[same[1]][1]):
                continue
            if sum(e.get("label") not in spans for e in here) > 1 and not measured:
                problems.append(f"cell {cell}: {len(same)} {direction} lights "
                                f"share it — " + ", ".join(same))
    if shared and not overlapped and placed:
        problems.append("sharedLights, but no two lights of one direction share a cell")

    for cell, here in sorted(starts.items()):
        # an `unnumbered` light has a number of our own (puzzle_integrity.no_number_faults), whatever its square prints
        if not groups.has_paths(puzzle) and len({e.get("number") for e in here if not e.get("unnumbered")}) > 1:
            detail = ", ".join(f"{entry_id(e)} is numbered {e.get('number')}"
                               for e in sorted(here, key=lambda e: entry_id(e)))
            problems.append(f"cell {cell}: one square, {len(here)} clue "
                            f"numbers — {detail}")

    if "openGrid" in puzzle:
        return problems  # its entries are its rows (open_grid.faults); which lights cross where is the solver's to find
    if "columnsOnly" in puzzle:
        return problems  # its lights are its columns, which cross nothing (puzzle_integrity.columns_fault)
    if "cardHands" in puzzle:
        return problems  # its lights are the suits of four hands of cards, which cross nothing (tiles.hands_fault)
    if puzzle.get("noClueList"):
        return problems  # its lights are what the preamble says of the diagram, and need cross nothing
    if lettered.measured(puzzle):
        return problems  # only the lights its clues use are entries, and one may cross only shaded squares or rows no clue names (Listener 4114)
    if "columnWords" in puzzle:
        return problems  # each square is also in a word down its column or in the sentence left over, somewhere the page does not say: column_words.faults

    if square_values.KEY in puzzle and placed and all(e["length"] == 1 for e in placed):
        return problems  # the page names each of its squares, and has no lights (Listener 2341)

    met = cube.alike(puzzle)   # squares that hold the same as another check each other (`edgesMatch`)
    alone = {entry_id(e) for e in placed if not any((y, x) in met for x, y in groups.cells(e))} & groups.crossing_nothing(puzzle, placed)
    # The radii of a dome are jumbles between a letter and a space, and cross only what the page does not clue (nets.named).
    figure = nets.named(puzzle.get("board") or {}, cols, rows) if (puzzle.get("board") or {}).get("net") == "dome" else {}
    for entry in placed:
        if entry["length"] < 2 or entry.get("label") in figure:
            continue
        x, y = entry["position"]["x"], entry["position"]["y"]
        crossed = entry_id(entry) not in alone
        # `uncrossed`: the page walls off the light, as the bars or black squares of the grid itself show.
        if walled := "uncrossed" in entry:
            if entry["uncrossed"] is not True or crossed:
                problems.append(f"{entry_id(entry)}: `uncrossed` is true, and for a light nothing crosses")
        # The letters of a head light are the names of the rows or columns they head, which checks them (head_letters).
        if not crossed and not walled and not ("headLetters" in puzzle and head_letters.head_square(puzzle, entry) is None):
            problems.append(f"{entry_id(entry)}: {entry['length']} cells "
                            f"{entry['direction']} from ({x},{y}), crossing nothing")

    if cells:
        # An unclued light is a light: a cell it shares with an entry is checked,
        # and a cell only it covers is a grid cell that nothing else checks.
        lights_at = {cell: len({e["direction"] for e in occ}) for cell, occ in cells.items()}
        for light in puzzle.get("unclued") or []:
            for c in light.get("cells") or []:
                cell = (c.get("x"), c.get("y"))
                lights_at[cell] = lights_at.get(cell, 0) + 1
        for at in {c for run in figure.values() for c in run}:
            lights_at.pop(at, None)
        for at in annex.squares(puzzle):    # its rows cross nothing: the rule is of the numbered grid
            lights_at.pop(at, None)
        checked = sum(1 for (x, y), n in lights_at.items() if n > 1 or (y, x) in met)
        ratio = checked / len(lights_at)
        # A round page of radii alone is checked by its circles, and it is the page that says how few of them hold words.
        spokes = (puzzle.get("board") or {}).get("shape") == "round" and all(e["direction"] == "down" for e in placed)
        if ratio < MIN_CHECKED_RATIO and not spokes and not half_columns.read_alike(filed):
            problems.append(f"only {ratio:.0%} of the {len(lights_at)} cells are "
                            f"checked, under the {MIN_CHECKED_RATIO:.0%} a grid needs")
    return problems


def check_fill(puzzle, fill, unsolved=()):
    """Return (cells, crossings, problems). Never raises on bad input — the caller decides
    what to do with the list, and an empty list is the only thing that writes. `unsolved`: lights the fill
    says it leaves blank (unsolved_lights)."""
    problems = []
    by_id = {entry_id(e): e for e in puzzle["entries"]}

    off = {**dict(groups.off_grid(puzzle)), **dict(groups.unclued(puzzle))}
    for key in fill:
        if key not in by_id and key not in off:
            problems.append(f"{key}: not an entry in this puzzle")

    cells = {}
    for entry in puzzle["entries"]:
        raw = fill.get(entry_id(entry))
        if entry_id(entry) in unsolved:
            continue
        bare = "openGrid" in puzzle and full_squares.left_bare(entry, raw) and full_squares.fill_finds(puzzle)
        if raw is None or not str(raw).strip() and not bare:
            problems.append(f"{entry_id(entry)}: no answer given")
            continue
        answer = as_held(puzzle, raw)
        if not answer and not bare:
            problems.append(f"{entry_id(entry)}: {raw!r} has no letters in it")
            continue
        # Before any square is listed, a row left empty is still one (laid reads a cut only of a page that lists them).
        laid = [""] * entry["length"] if bare else full_squares.laid(puzzle, entry, raw, lambda a: as_held(puzzle, a))
        if len(laid) != entry["length"]:
            hint = ""
            if len(answer) > entry["length"] and puzzle.get("preamble"):
                hint = (". If the preamble drops letters from answers before entry, give the "
                        "letters entered as `answer` and the answer as the clue counts it as "
                        '`from`: {"answer": "FORCES", "from": "FORCEPS", "definition": ...}')
            if full_squares.KEY in puzzle:
                hint += '. Letters that share a square are cut a part a square: "DO/U/B/LE" over four'
            problems.append(
                f"{entry_id(entry)}: {raw!r} is {len(answer)} letters, grid wants {entry['length']}{hint}")
            continue
        for cell, ch in zip(groups.cells(entry), laid):
            held = cells.setdefault(cell, {}).setdefault(entry_id(entry), ch)
            if held != ch:
                problems.append(f"cell {cell}: {entry_id(entry)} passes it twice, with {held} and {ch}")

    crossings = 0
    full = full_squares.listed(puzzle)
    if full_squares.KEY in puzzle:
        problems += full_squares.faults(puzzle, cells)
    for cell, occupants in sorted(cells.items()):
        if len(occupants) < 2:
            continue
        crossings += 1
        if cell not in full and len(set(occupants.values())) > 1:
            detail = ", ".join(f"{k}={v}" for k, v in sorted(occupants.items()))
            problems.append(f"cell {cell}: crossing letters disagree — {detail}")
    if "edgesMatch" in puzzle:
        problems += cube.unlike(puzzle, {(y, x): next(iter(occupants.values())) for (x, y), occupants in cells.items()})
    return cells, crossings, problems


def find_squares(puzzle, fill, defs, wholes=None):
    """(the squares of several letters the fill proves, [why it proves none]): full_squares.worked_out of a fill."""
    opened = {**puzzle, full_squares.KEY: puzzle.get(full_squares.KEY) or []}   # so a cut answer is read as one
    laid = {entry_id(e): full_squares.laid(opened, e, fill.get(entry_id(e)) or "", lambda a: as_held(puzzle, a))
            for e in puzzle["entries"]}
    squares, why = full_squares.worked_out(puzzle, laid, {eid for eid, d in defs.items() if str(d or "").strip()},
                                           wholes)
    return squares, [f"{full_squares.KEY}: the clashes are not proved the setter's: {why}. {full_squares.BY_HAND}"] if why else []


def with_split(puzzle, entry, raw):
    """`entry` holding the answer `raw`, and the cut it was given with when it puts several letters in a square."""
    laid = full_squares.laid(puzzle, entry, raw, lambda a: as_held(puzzle, a))
    out = {**{k: v for k, v in entry.items() if k != "split"}, "solution": "".join(laid)}
    return {**out, "split": "/".join(laid)} if square_values.KEY in puzzle or any(len(p) != 1 for p in laid) else out


def figures_throughout(puzzle, fill, froms=None):
    """Whether the fill shows a Listener to be a numerical its clues and preamble do not (source_rows.number_clues):
    every light has an answer, each is bare figures of its light's length, every crossing agrees, and none is made
    from a word (`froms`) or a letter's number (`letterValue`). One slip among words leaves the rest in letters, so
    it never looks like this (Listener 1023: bare letters of algebra beside seven sums). Fewer than eight lights are too few
    to show that alone, so each must also have a clue in no prose, half of them sums (Listener 942's six)."""
    import puzzle_integrity
    entries = puzzle.get("entries") or []
    if (puzzle_integrity.series_meta.of(puzzle) != "listener" or puzzle.get("numeric") is True or froms or puzzle.get("letterValue")):
        return False
    texts = [((e.get("clue") or {}).get("text") or "").strip() for e in entries]
    if len(entries) < 8 and not (texts and all(t and no_prose(t) for t in texts)
                                 and 2 * sum(map(is_sum, texts)) >= len(texts)):
        return False
    bare = {entry_id(e): str(fill.get(entry_id(e)) or "") for e in entries}
    if not all(re.fullmatch("[0-9]+", a) for a in bare.values()):
        return False
    return not check_fill({**puzzle, "numeric": True}, bare)[2]


def crossed_characters(puzzle, fill, froms=None):
    """The digits and symbols the fill's grid holds, when every one stands in a square that two answers both
    give it (check_fill refuses them if they differ): a slip is one answer's, so these are meant. Empty when
    any is given by one answer only, for a numerical, and for a digit without a preamble to explain it: a symbol
    needs none, as an answer is printed with its own ("ROMEO & JULIET" across "TOM COBLEY & ALL", Listener 532).
    An answer whose letters alone fill its light holds none ("TWO-FOLD").
    A 1 or 0 that one answer gives is not returned, but is no slip, where the answer as clued (`froms`) has an I or O for it and another of its
    figures is crossed (E1STRB6, whose 6 is, Listener 3507).
    An unclued light the fill answers is a second answer too (Listener 4248: the 4468 across 4FLUSH, 4BYTWO, 6AINE and
    UNDERW8). No clue proves it, so a figure it shares must stand for a number word in the clued answer (`froms`, entry id -> the
    whole answer: FOURFLUSH)."""
    import puzzle_integrity
    if puzzle.get("numeric") is True or punctuation_squares(puzzle):    # whose marks are no symbols: as_held keeps them
        return set()
    held, lights = {}, dict(groups.unclued(puzzle))
    for eid, entry in [*((entry_id(e), e) for e in puzzle["entries"]), *lights.items()]:
        raw = fill.get(eid)
        if raw is not None and len(normalise(raw)) != len(groups.cells(entry)):
            held[eid] = raw
    letters = {eid: held.get(eid, normalise(raw)) for eid, raw in fill.items()}
    cells, _, _ = check_fill({**puzzle, "digits": True, "symbols": True}, letters)
    for uid, light in lights.items():
        laid = normalise(held.get(uid) or "", digits=True, symbols=True)
        for cell, ch in zip(groups.cells(light), laid) if len(laid) == len(groups.cells(light)) else ():
            cells.setdefault(cell, {})[uid] = ch
    figures = set("0123456789")
    special = figures | set(SYMBOL_NAMES)
    named = {eid for eid in held if puzzle_integrity.figures_named(
        normalise((froms or {}).get(eid) or ""), normalise(held[eid], digits=True))}
    found = set()
    for eid, raw in held.items():
        if not special & set(str(raw)):
            continue
        mine = [occupants for occupants in cells.values() if eid in occupants and occupants[eid] in special]
        proved = [o for o in mine if len(o) > 1 and len(set(o.values())) == 1 and o[eid] in figures]
        whole = normalise((froms or {}).get(eid) or "")
        if proved:      # a lone 1 or 0 for the I or O of its answer, beside a figure that is crossed
            mine = [o for o in mine if len(o) > 1 or {"1": "I", "0": "O"}.get(o[eid], "-") not in whole]
        if not mine or any(len(o) < 2 or len(set(o.values())) > 1 for o in mine):
            return set()
        if any(o[eid] in figures and len(clued := o.keys() - lights.keys()) < 2 and not clued <= named for o in mine):
            return set()
        found |= {o[eid] for o in mine}
    return found if (puzzle.get("preamble") or "").strip() or found <= set(SYMBOL_NAMES) else set()


def check_off_grid(puzzle, fill, froms=None):
    """Problems for each clue entered off the grid (offGrid) whose answer is
    missing or not its enumeration's length: it crosses nothing, so its count
    is all there is to check. On an `openGrid` whose preamble alters answers before entry, a line of another length than its
    count gives the answer it was altered from (`froms`, entry id -> that answer), and the count is that one's."""
    import puzzle_integrity
    problems, froms = [], dict(froms or {})
    for cid, _ in groups.off_grid(puzzle):
        answer = as_held(puzzle, fill.get(cid) or "")
        want = groups.as_entry(puzzle, cid)["length"]
        if puzzle.get("looseClues") and (not (count := groups.off_grid_count(puzzle, cid))
                                         or open_grid.counts_squares(puzzle) or index_marks.filed(puzzle)
                                         or count_waived(puzzle, cid, [count], len(answer))):
            # Its lights count it (loose_fill).
            problems += [] if answer else [f"{cid}: no answer given, by a light that names the line or by itself"]
            if answer and count and (why := puzzle_integrity.line_miscount(puzzle, count, answer, froms.get(cid), cid)):
                problems.append(f"{cid}: {why}")
            continue
        if len(answer) != want:
            problems.append(f"{cid}: {fill.get(cid)!r} is {len(answer)} letters, its clue counts {want}")
    return problems


def check_unclued(puzzle, fill, cells):
    """Problems for each unclued light the fill answers ("1-unclued"): a letter for each of its squares, the one the
    answer crossing it there has, and no other than the file's own answer for it. One the fill leaves out stays as it is.
    `cells`: check_fill's, {square: {entry id: its letters there}}."""
    problems, full = [], full_squares.listed(puzzle)
    for uid, light in groups.unclued(puzzle):
        if not str(fill.get(uid) or "").strip():
            continue
        laid, squares = full_squares.laid(puzzle, light, fill[uid], lambda a: as_held(puzzle, a)), groups.cells(light)
        if len(laid) != len(squares):
            problems.append(f"{uid}: {fill[uid]!r} fills {len(laid)} squares, the light has {len(squares)}")
            continue
        if light.get("solution") not in (None, "", "".join(laid)):
            problems.append(f"{uid}: the file has {light['solution']}, the fill {''.join(laid)}")
        for at, part in zip(squares, laid):
            wrong = sorted(f"{eid}={ch}" for eid, ch in cells.get(at, {}).items() if ch != part)
            if wrong and at not in full:
                problems.append(f"cell {at}: crossing letters disagree — {uid}={part}, {', '.join(wrong)}")
    return problems


def check_printed(puzzle, fill, typos=()):
    """Problems for every answer the fill gives that differs from one the paper
    printed (provenance.printed_answers), or a write-up gave
    (provenance.writeup_answers). A previous model fill's own answers may be
    replaced; those it was filled around may not, except an entry id in `typos`
    (answer_typos: a misprint the fill corrects)."""
    printed = provenance.printed_answers(puzzle)
    credit = provenance.writeup_answers(puzzle)
    held = {**{entry_id(e): e["solution"] for e in puzzle.get("entries") or [] if entry_id(e) in credit},
            **printed}
    return [f"{eid}: {f'the write-up ({credit[eid]}) gave' if eid in credit else 'the paper printed'} {answer}, "
            f"the fill has {held_letters(puzzle, fill.get(eid, ''), normalise) or 'nothing'}"
            for eid, answer in held.items()
            if eid not in typos and held_letters(puzzle, fill.get(eid, ""), normalise) != held_letters(puzzle, answer, normalise)]


def blog_served(filled, eid, fixed, sources=None):
    """The one answer a cached write-up (corroborate's sources) gives `eid` of
    `filled` that is not `fixed`, for a light the paper printed nothing of (an
    unsolved grid): what the blog's typo is judged as. None unless every
    disagreeing write-up of the right length gives the same letters."""
    entry = {entry_id(e): e for e in filled["entries"]}[eid]
    got = {rec.answers.get((entry["number"], entry["direction"]))
           for rec in corroborate.records_for(filled, sources)}
    got = {g for g in got if g and g != fixed and len(g) == entry.get("length")}
    return got.pop() if len(got) == 1 else None


def credit_typos(puzzle, kept, credit, typos, sources=None):
    """(kept, credit, url) with the accepted `typos` filed under whoever printed the misprint. `kept` is what
    the paper printed before this fill and `credit` what a write-up gave: a light of the paper's takes its
    correction there. A light the paper printed nothing of (an unsolved grid) was misprinted by a cached
    write-up, so it joins `credit` under that write-up, `url` being a post read (None when none was); it
    is never listed as the paper's. With no write-up to name, the answer is the model's own."""
    kept, credit, url = dict(kept), dict(credit), None
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for eid, (served, fixed, _) in typos.items():
        if eid in kept:
            kept[eid] = fixed
            continue
        if eid in credit:
            continue
        light = (by_id[eid]["number"], by_id[eid]["direction"])
        said = [r for r in corroborate.records_for(puzzle, sources)
                if r.origin in provenance.WRITEUP_KINDS and r.answers.get(light) == served]
        if said:
            credit[eid] = "+".join(sorted({r.origin for r in said}))
            url = url or next((r.url for r in said if r.url), None)
    return kept, credit, url


def answer_typos(puzzle, raw, fill, sources=None, aside=None):
    """({entry id: (printed, corrected, evidence)}, problems) for the `answerTypo`
    fields of the fill `raw` (entry id -> {"answer", "definition", "answerTypo":
    [corrected, evidence]}), `fill` being its answers: a held answer read wrong
    off a scan is corrected in the fill, judged by answer_typo.judge as an
    annotation's is. Only a scan's (provenance.OCR_CHANNELS) held answers can be
    misread; the answer must equal the correction; the crossings are judged
    against the fill's letters where the light is blank. A light the paper
    printed nothing of (an unsolved grid) is a cached write-up's typo to
    correct (blog_served), judged the same. Writes nothing.

    `aside`, a dict {entry id: the scan's misread} of the lights already set aside (set_aside_lights),
    is added to: each claim on a scan's own answer that is refused only for its length while a crossing
    contradicts that answer (answer_typo.too_long_alone), at most MAX_SET_ASIDE lights. That is then no
    problem: the light is filed blank, neither word in it, until its hint proves one (file_proven) or
    the scan is read again (annotate_check.misread)."""
    claims = {eid: v["answerTypo"] for eid, v in raw.items()
              if isinstance(v, dict) and "answerTypo" in v}
    if not claims:
        return {}, []
    source = (puzzle.get("source") or {}).get("retrievedFrom")
    if source not in provenance.OCR_CHANNELS:
        return {}, [f"{eid}: answerTypo is for an answer misread off a scan; this puzzle's source "
                    f"is {source}, whose printed answers are not misread" for eid in claims]
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    rows = sharded_table.of_puzzle("source_answer_wrong", puzzle.get("id"))
    printed = provenance.printed_answers(puzzle)
    problems, fixes = [], {}
    for eid, v in claims.items():
        if eid not in by_id:
            problems.append(f"{eid}: answerTypo names no entry of {puzzle['id']}")
        elif not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) and x.strip() for x in v)):
            problems.append(f'{eid}: answerTypo must be ["<letters the wordplay builds>", "<evidence>"]')
        else:
            fixes[eid] = held_letters(puzzle, v[0], answer_typo.letters)
    # A light the paper printed keeps its held letters; any other light's held letters are an
    # earlier model fill (times-2425 1-down TWOFRANC), so the new fill's letters judge the crossings.
    filled = {**puzzle, "entries": [
        {**e, "solution": (e.get("solution") if entry_id(e) in printed else None)
         or held_letters(puzzle, fill.get(entry_id(e), ""), normalise) or e.get("solution")}
        for e in puzzle["entries"]]}
    # An answer a person read or stood behind, or a write-up gave, is not the scan's reading: never set aside.
    typed = {*provenance.hand_lights(puzzle), *provenance.restored_lights(puzzle),
             *(by_id if "blog" in provenance.solution_detail(puzzle) else ())}
    accepted, doubted = {}, {}
    for eid, fixed in fixes.items():
        if eid in (aside or ()):
            continue
        if held_letters(puzzle, fill.get(eid, ""), normalise) != fixed:
            problems.append(f"{eid}: the answer {held_letters(puzzle, fill.get(eid, ''), normalise) or 'nothing'} is not its "
                            f"answerTypo's {fixed}: the fill gives the corrected letters")
            continue
        key = f"{puzzle['id']}/{eid}"
        served = (rows[key][0] if key in rows else held_letters(puzzle, printed.get(eid), answer_typo.letters)
                  or blog_served(filled, eid, fixed, sources))
        if served == fixed:   # printed as claimed (a re-solve repeating it): only a write-up's typo is left to file
            served = blog_served(filled, eid, fixed, sources)
            if not served:
                continue
        # A correction on file already (a hand's, or an earlier run's) is not judged again: a fill may repeat it.
        filed = key in rows and rows[key][1] == fixed
        found = [] if filed else answer_typo.judge(filled, eid, claims[eid], served, fixes, misread=bool(printed.get(eid)))
        if not found:
            accepted[eid] = (served, fixed, rows[key][2] if filed else claims[eid][1])
        elif (aside is not None and printed.get(eid) and key not in rows and eid not in typed
                and answer_typo.too_long_alone(filled, eid, claims[eid], served, fixes)):
            doubted[eid] = (served, found)
        else:
            problems += [f"{eid}: answerTypo {p}" for p in found]
    few = len(doubted) <= MAX_SET_ASIDE and len(doubted) * 4 <= len(by_id)
    for eid, (served, found) in doubted.items():
        # What contradicts a set-aside answer is an answer this fill files, not another set aside.
        if few and answer_typo.too_long_alone(filled, eid, claims[eid], served, fixes, without=set(doubted) - {eid}):
            aside[eid] = served
        else:
            problems += [f"{eid}: answerTypo {p}" for p in found]
    return accepted, problems


def set_aside_lights(puzzle):
    """{entry id: misread} of the lights an earlier fill set aside (answer_typos) that are still blank: no later
    fill puts a word there."""
    blank = {entry_id(e) for e in puzzle["entries"] if not e.get("solution")}
    return {eid: word for eid, word in provenance.set_aside(puzzle).items() if eid in blank}


#: A held set of fewer answers is never judged another puzzle's (check_rewrite's own floor).
GRID_HELD = 4
#: ... and at most one in this many of it may be the fill's (to a slip of answer_typo.TYPO_LETTERS).
GRID_OWN = 8


def foreign_grid(puzzle, raw):
    """{entry id: held answer} of the printed answers of `puzzle` that the fill `raw` (entry id ->
    {"answer", "definition", "answerTypo"}) shows to be another puzzle's solution grid, and replaces;
    {} otherwise. A scan can read the neighbouring puzzle's grid over this one's clues
    (ftcryptic-10413 held 12 answers of 10414's), and no answerTypo can mend that. All of:

      * a scan's puzzle (provenance.OCR_CHANNELS) whose GRID_HELD or more answers are the
        paper's as served: no model, blog or hand-read record of them
      * the fill answers every light, at its length, with every crossing agreeing
      * at most one held answer in GRID_OWN is the fill's, or a slip from it (TYPO_LETTERS
        letters): near that is a misread, which answerTypo corrects light by light
      * the fill claims every held answer it changes, with an `answerTypo` giving its answer
      * no hint on file for a changed light
    """
    if (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
        return {}
    if provenance.solution_detail(puzzle) or provenance.hand_lights(puzzle):
        return {}
    held = provenance.printed_answers(puzzle)
    if len(held) < GRID_HELD:
        return {}
    fill = split_fill(raw)[0]
    if check_fill(puzzle, fill)[2] or check_off_grid(puzzle, fill):
        return {}
    given = {eid: as_held(puzzle, fill[eid]) for eid in held}
    own = [eid for eid, was in held.items() if len(was) == len(given[eid])
           and sum(a != b for a, b in zip(was, given[eid])) <= answer_typo.TYPO_LETTERS]
    if len(own) * GRID_OWN > len(held):
        return {}
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    replaced = {eid: was for eid, was in held.items() if given[eid] != was}
    for eid in replaced:
        claim = raw[eid].get("answerTypo") if isinstance(raw[eid], dict) else None
        if not (isinstance(claim, list) and claim and isinstance(claim[0], str)
                and held_letters(puzzle, claim[0], answer_typo.letters) == given[eid]) or by_id[eid].get("annotation"):
            return {}
    return replaced


def foreign_reason(puzzle, replaced):
    """The pin's reason for `replaced` (foreign_grid's), naming the puzzle that holds them when
    one of the series does (puzzle_integrity.foreign_answers)."""
    import puzzle_integrity  # lazy: it imports this module

    def load(pid):
        path = puzzle_paths.find(pid)
        return json.loads(Path(path).read_text(encoding="utf-8")) if path else None
    held = len(provenance.printed_answers(puzzle))
    owner = puzzle_integrity.foreign_answers(puzzle, load)
    return (f"Another puzzle's solution grid: the complete fill, every crossing agreeing, replaces "
            f"{len(replaced)} of its {held} held answers"
            + (f" ({owner[0]} holds {len(owner[1])} of them at the same lights)" if owner else ""))


def file_typos(puzzle, typos):
    """File what answer_typos accepted: the corrected letters into the grid
    and the rows of source_answer_wrong, through answer_typo.file_row as
    annotate_check does. Returns those rows, for the caller to file
    (sharded_table.update) once the puzzle file is written."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    rows = {}
    for eid, (served, fixed, why) in typos.items():
        answer_typo.file_row(puzzle["id"], by_id[eid], served, fixed, why, rows)
    return rows


def check_filed(puzzle, fill):
    """Problems for a retry of a model's partial solve (provenance.model_partial): it asks only for
    the blank lights, so every answer the first solve filed must come back as it was, and a light
    still mid-clue is refused like any other, never set aside a second time."""
    if not provenance.model_partial(puzzle):
        return []
    return [f"{entry_id(e)}: the earlier solve filed {e['solution']}, the fill has "
            f"{held_letters(puzzle, fill.get(entry_id(e), ''), normalise) or 'nothing'}: a retry fills the blank lights only"
            for e in puzzle["entries"]
            if (e.get("solution") or "").strip()
            and held_letters(puzzle, fill.get(entry_id(e), ""), normalise) != held_letters(puzzle, e["solution"], normalise)]


def check_writeup(puzzle):
    """A grid whose answers a blog's write-up printed is never solved over: the
    write-up is the answer key, so a light it left blank is one its parser
    could not read, and a model's fill there would turn every answer the blog
    printed into "unverified". The parser is what gets mended.

    A partial key (solutions.partial: the blog left those lights out on
    purpose) is let through, because writeup_keyed is false for it. The fill
    then goes into the listed lights only: every blog answer is a printed
    answer to check_printed, which refuses a fill that changes one. The file
    then lists them in solutions.leftOut and credits the rest to the blog."""
    if not provenance.writeup_keyed(puzzle):
        return []
    blank = [entry_id(e) for e in puzzle["entries"] if not (e.get("solution") or "").strip()]
    url = (puzzle.get("solutions") or {}).get("url")
    return [f"answers are {url}'s write-up, which the blog parser read no answer from "
            f"for {', '.join(blank) or 'no light'}: mend the parser and re-file, "
            "do not solve over a published key"]


def check_sources(puzzle, fill, sources=None, typos=()):
    """Every answer another source prints for this puzzle that the fill does
    not have, as problems. A fill that agrees with its own crossings can still
    differ from the blog in an unchecked cell, and a written fill outranks a
    blog when corroborate settles the two, so a disagreement is refused here,
    before it is written, or it ships. A blog answer the fill's own crossings
    rule out (corroborate's grid rule) is the blog's misparse and is let go."""
    filled = {**puzzle, "entries": [{**e, "solution": as_held(puzzle, fill.get(entry_id(e), ""))}
                                    for e in puzzle["entries"]]}
    problems = []
    for d in corroborate.resolve(filled, sources):
        if d.field != "answer" or d.rule == "grid":
            continue
        for value, src in d.candidates.items():
            if value != d.primary and not (d.entry in typos and value == typos[d.entry][0]):
                problems.append(f"{d.entry}: the fill has {d.primary}, but "
                                f"{' and '.join(sorted(src))} gives {value}. A blog that wrote the "
                                "puzzle up is right far more often than a cold solve: re-parse this clue")
    return problems


#: Words that may stand between a definition and its end of the clue: link
#: words ("As theatre patron, agree: poor play") and example markers.
LINK_WORDS = {
    "a", "an", "the", "as", "to", "with", "such", "being", "in", "its", "it", "this",
    "so", "and", "for", "of", "from", "by", "is", "are", "be", "gets", "get", "that",
    "what", "here", "one", "ones", "perhaps", "say", "maybe", "possibly", "or", "at",
    "on", "s", "i", "im", "you", "we", "these", "those", "thus", "how", "when",
    "where", "which", "who", "like", "given", "giving", "makes", "make", "making",
    "can", "could", "may", "might", "would", "will", "ive", "youre", "theyre", "hes",
    "shes", "theres", "heres", "whats"}
#: At most this many link words between a definition and its end.
MAX_LINK = 3
#: A clue that only points at another entry's ("See 5"), and the "(& 6dn.)"
#: some papers print before the head of a linked clue.
SEE_CLUE = re.compile(r"(?i)\s*see\b")
#: What a clue prints before its own words: a linked clue's "& 12", or a lettered jigsaw's label "(A) ",
#: with what ftcryptic-5398 says after it as an alphabet book would, "(A) A is for agony", "(J,W) JW is for sorcerer".
LINKED_PREFIX = re.compile(r"(?i)^\s*(?:\(?&\s*\d+\s*(?:ac|dn|across|down)?\.?\)?\s*|(?-i:" + clue_text.LETTER_LABEL.pattern[1:] + r")(?-i:(?<=\)\s)[A-Z]{1,2} is for (?=\S))?)")


def _fold(s):
    return re.sub(r"\s+", " ", str(s).translate(LOOKALIKES).lower()).strip()


def _only_links(s):
    words = re.findall(r"[a-z]+", s.replace("'", ""))
    return len(words) <= MAX_LINK and all(w in LINK_WORDS for w in words)


#: The words of "said Spooner", "according to Rev Spooner": who says the swapped sounds.
SPOONER_SAYS = set("said says saying say would according to for by per as from the rev reverend dr doctor".split())
#: What leads from the wordplay into a definition. Not every LINK_WORDS: "a boot, said Spooner" is wordplay.
LEADS_IN = {"for", "from", "is", "are", "as", "gives", "giving", "makes", "make", "making", "gets", "get"}


def _spooner_after(before, after):
    """Whether only an attribution to Spooner follows the definition, and a link word leads into it ("A fool
    mends boots for butterflies, said Spooner"). With no link word, the words before Spooner are his wordplay."""
    words, lead = re.findall(r"[a-z]+", after.replace("'", "")), re.findall(r"[a-z]+", before.replace("'", ""))
    return (len(words) <= 5 and words.count("spooner") == 1 and set(words) - {"spooner"} <= SPOONER_SAYS
            and bool(lead) and lead[-1] in LEADS_IN)


def _hidden_in(answer, text):
    """Whether `text` hides `answer` (four letters or more), forwards or backwards, across a word break."""
    words = re.findall(r"[a-z]+", text.replace("'", ""))
    run, want = "".join(words), answer.lower()
    return len(want) >= 4 and any(w in run and not any(w in x for x in words) for w in (want, want[::-1]))


def _hidden_beside(answer, before, after):
    """Whether the clue hides the answer on one side of the definition and has only an indicator's few words
    on the other ("Cathedral songsters too taken in" = ALSO): a mid-clue definition the letters prove."""
    few = lambda s: len(re.findall(r"[a-z]+", s.replace("'", ""))) <= MAX_LINK
    return (few(after) and _hidden_in(answer, before)) or (few(before) and _hidden_in(answer, after))


def _anagram_in(answer, text):
    """Whether consecutive whole words of `text`, link words between them skippable, are an anagram of `answer`
    (six letters or more) and not the answer itself."""
    words, want = re.findall(r"[a-z]+", text.replace("'", "")), sorted(answer.lower())
    if len(want) < 6:
        return False
    for i in range(len(words)):
        runs = {words[i]}
        for w in words[i + 1:] + [""]:
            if any(sorted(r) == want and r != answer.lower() for r in runs):
                return True
            runs = {r + w for r in runs if len(r + w) <= len(want)} | (runs if w in LINK_WORDS else set())
    return False


def _short_anagram(answer, letters, said):
    """Whether one whole word of `letters` is an anagram of the five-letter `answer`, and not the answer itself, and
    `said` holds a known anagram indicator: letters that few come by chance, so both must be there ("Horne-initially
    a French runner, and anagrammatically too" = RHONE)."""
    want = answer.lower()
    if len(want) != 5 or not any(w != want and sorted(w) == sorted(want)
                                 for w in re.findall(r"[a-z]+", re.sub(r"[a-z]+'[a-z]*|'[a-z]+", " ", letters))):
        return False
    import lesson_checks  # lazy: few clues get here
    words, known = re.findall(r"[A-Z]+", said.upper()), lesson_checks._anagram_indicators() or ()
    return any(" ".join(words[i:j]) in known for i in range(len(words)) for j in range(i + 1, len(words) + 1))


def _anagram_beside(answer, before, after):
    """As _hidden_beside, for an anagram's letters ("Una and Cliff in imaginative dance" = FANCIFUL); five letters
    ask more (_short_anagram)."""
    few = lambda s: len(re.findall(r"[a-z]+", s.replace("'", ""))) <= MAX_LINK
    return any(few(said) and (_anagram_in(answer, letters) or _short_anagram(answer, letters, said))
               for letters, said in ((before, after), (after, before)))


def _whole_anagram_beside(answer, before, after):
    """Whether the definition parts a four- or five-letter answer's anagram from its indicator with no word over: one side is
    just the letters, in whole words (a 's aside), and the other just a known anagram indicator, links aside ("No, it's not
    retreating in disguise" = OTNI, Listener 601). Letters so few come by chance in part of a side, so all of both must fit."""
    want = answer.lower()
    if len(want) not in (4, 5):
        return False
    for letters, said in ((before, after), (after, before)):
        run = "".join(re.findall(r"[a-z]+", re.sub(r"'s\b", "", letters).replace("'", "")))
        if run != want and sorted(run) == sorted(want):
            import lesson_checks  # lazy: few clues get here
            words, known = re.findall(r"[a-z]+", said.replace("'", "")), lesson_checks._anagram_indicators() or ()
            if any(" ".join(w).upper() in known for w in (words, _less_links(words)) if w):
                return True
    return False


#: A clue that ends by naming its own kind: "(anag.)", "(hidden)".
KIND_SAID = re.compile(r"\(\s*(anag|anagram|hidden)\b\.?\s*\)\W*$")


def _kind_said(answer, text):
    """Whether the clue ends by naming its kind and its words, the definition's among them, give the answer that way:
    all of them an anagram of it ('"Tar gate" (anag.)' = REGATTA), or the answer hidden across a word break."""
    m = KIND_SAID.search(text)
    if not m:
        return False
    if m[1] == "hidden":
        return _hidden_in(answer, text[:m.start()])
    run, want = "".join(re.findall(r"[a-z]+", text[:m.start()])), answer.lower()
    return run != want and sorted(run) == sorted(want)


@functools.lru_cache(maxsize=1)
def _held_readings():
    """Clue phrase -> {the letters clues have used it for: how many clues} (lexicons/blocks.json)."""
    path = Path(__file__).resolve().parent / "data" / "lexicons" / "blocks.json"
    return json.loads(path.read_text(encoding="utf-8"))


@functools.cache
def _held_indicators(kind):
    path = Path(__file__).resolve().parent / "data" / "lexicons" / "indicators.json"
    return frozenset(json.loads(path.read_text(encoding="utf-8"))[kind])


def _less_links(words, links=LINK_WORDS):
    """`words` without the `links` at either end."""
    words = list(words)
    while words and words[0] in links:
        words.pop(0)
    while words and words[-1] in links:
        words.pop()
    return words


#: Beside LINK_WORDS, the words that say what is left of a cut answer: "makes him Y", "and have it Y", "one finds Y".
LEFT_WORDS = LINK_WORDS | {"him", "her", "them", "things", "if", "have", "has", "find", "finds", "leave", "leaves"}
_LOSES = r"(?:without|(?:has |had )?los(?:t|es|e|ing)) (?:its|his|her|their|the)"


def _off(part):
    """How a clue takes `part` ("head", "tail") off the answer, X being "this" and the definition."""
    return rf"(?:(?:tak|cut|chop)[a-z]* )?the {part} off X|(?:tak|cut|chop)[a-z]* X s {part} off|X {_LOSES} {part}"


#: "Behead this X and get Y": the words that take letters off the answer, and what is left of the answer.
CUTS = tuple((re.compile(rf"\b(?:{how})\b"), keep) for how, keep in (
    (rf"behead(?:s|ed|ing)?|headless|{_off('head')}", lambda a: a[1:]),
    (rf"curtail(?:s|ed|ing)?|tailless|cut short X|X (?:is )?cut short|{_off('tail')}", lambda a: a[:-1]),
    (_off("head and(?: the| its| his| her)? tail"), lambda a: a[1:-1])))
#: "Deprive this X of Z and get Y": the clue names the letters it takes out, in one word.
NAMED_CUT = re.compile(r"\b(?:(?:depriv|rob|strip)[a-z]* X of ((?:(?:an?|the) )?[a-z]+)|short of ((?:(?:an?|the) )?[a-z]+) X)\b")


def _reads(letters, words):
    """Whether the held readings give `letters` for the whole of `words`, as one phrase or as two in order."""
    held = lambda ws: _held_readings().get(" ".join(ws).upper(), {})
    return bool(words) and (letters in held(words) or any(
        letters.startswith(one) and letters[len(one):] in held(words[i:])
        for i in range(1, len(words)) for one in held(words[:i])))


def _cut_beside(answer, before, after):
    """Whether the clue takes letters off "this", the definition just after that word, and says what is left:
    letters the held readings give for its other words, which all have a job then ("Behead this fruit and get a
    lake" = PEAR would need EAR read from "a lake", and is refused). The letters go from an end (CUTS) or are a held
    reading of the words that name them (NAMED_CUT)."""
    first, last = (re.findall(r"[a-z]+", re.sub(r"['\u2019]s\b", " s", s).replace("'", "")) for s in (before, after))
    if not first or first[-1] not in ("this", "these"):
        return False
    text, answer = " ".join([*first[:-1], "X", *last]), answer.upper()
    cuts = [(m, {keep(answer)}) for how, keep in CUTS for m in how.finditer(text)]
    cuts += [(m, {answer[:i] + answer[i + len(gone):]
                  for gone in _held_readings().get((m[1] or m[2]).upper(), {})
                  for i in range(len(answer)) if answer.startswith(gone, i)}) for m in NAMED_CUT.finditer(text)]
    if len(cuts) != 1:
        return False
    (m, left), = cuts
    # What is left stands on one side of the cutting words, or beyond the definition.
    parts = [part.split() for side in (text[:m.start()], text[m.end():]) for part in side.split("X")]
    parts = [p for p in parts if _less_links(p, LEFT_WORDS)]
    return len(parts) == 1 and any(
        len(x) >= 3 and _reads(x, parts[0][i:j]) for x in left
        for i in range(len(parts[0])) for j in range(i + 1, len(parts[0]) + 1)
        if not _less_links(parts[0][:i], LEFT_WORDS) and not _less_links(parts[0][j:], LEFT_WORDS))


def _composite_beside(answer, before, after):
    """Whether the clue makes a composite anagram about "this", the definition after it with one word at most between: a run of
    whole words on one side is an anagram of the answer and a run on the other, nine letters or more in all, and a word outside both is a known
    anagram indicator ("With fantastic string, this snobby horsey family dig equestrian racing results": STRING and EQUIDAE are DIG
    EQUESTRIAN mixed, Listener 4253)."""
    first, last = (re.findall(r"[a-z]+", s.replace("'", "")) for s in (before, after))
    at = next((i for i in (len(first) - 1, len(first) - 2) if i >= 0 and first[i] in ("this", "these")), None)
    if at is None or len(answer) < 4:
        return False
    first, want = first[:at], sorted(answer.lower())

    def runs(words):
        return [("".join(words[i:j]), [*words[:i], *words[j:]]) for i in range(len(words)) for j in range(i + 1, len(words) + 1)]
    for given, given_rest in runs(first):
        for made, made_rest in runs(last):
            more, less = (made, given) if len(made) > len(given) else (given, made)
            if len(less) >= 3 and len(more) >= 9 and len(more) == len(less) + len(want) and sorted(more) == sorted([*less, *want]) \
                    and any(w.upper() in _held_indicators("anagram") for w in (*given_rest, *made_rest)):
                return True
    return False


def _wrapped_beside(answer, before, after):
    """Whether the clue mixes letters on one side of the definition and names on the other the word they go round, the two
    making the whole answer ("There's a bent nail, but this kind of evidence is provided by a gull" = I-N(TERN)AL): three
    letters or more of whole words, a known anagram indicator next to them, round a held reading of three or more that
    ends its side, and only a few words over on each (MAX_LINK, and the anagram indicator)."""
    want = answer.lower()
    sides = [re.findall(r"[a-z]+", s.replace("'", "")) for s in (before, after)]
    for mixed, named in (sides, sides[::-1]):
        inner = {r.lower() for i in range(min(len(named), MAX_LINK + 1))
                 for r in _held_readings().get(" ".join(_less_links(named[i:])).upper(), ()) if 3 <= len(r) <= len(want) - 3}
        outer = {"".join(sorted(want[:at] + want[at + len(r):])) for r in inner
                 for at in range(1, len(want) - len(r)) if want.startswith(r, at)}
        if not outer:
            continue
        for i in range(len(mixed)):
            for j in range(i + 1, len(mixed) + 1):
                if "".join(sorted("".join(mixed[i:j]))) not in outer or len(mixed) - (j - i) > MAX_LINK + 1:
                    continue
                if any(" ".join(said).upper() in _held_indicators("anagram")
                       for k in range(1, MAX_LINK + 1) for said in (mixed[max(0, i - k):i], mixed[j:j + k]) if said):
                    return True
    return False


def _filled_beside(answer, before, after):
    """The other way round from _wrapped_beside: whether the clue mixes letters on one side of the definition and on the other says
    that a word goes round them ("Poor Bella's liable to be beaten when he's around" = MA(LLEAB)LE, Listener 2807): four letters or
    more of whole words (a possessive's S may drop) and nothing else there but a known anagram indicator, inside the answer, whose
    other letters are a word of the lexicon; and on the other side a known container indicator at one end and the few words that name it."""
    want = answer.lower()
    sides = [re.findall(r"[a-z]+", re.sub(r"['\u2019]s\b", " s", s).replace("'", "")) for s in (before, after)]
    for mixed, round_it in (sides, sides[::-1]):
        says = any(" ".join(said).upper() in _held_indicators("container") and 1 <= len(_less_links(rest)) <= MAX_LINK
                   for k in range(1, min(MAX_LINK + 1, len(round_it)))
                   for said, rest in ((round_it[-k:], round_it[:-k]), (round_it[:k], round_it[k:])))
        if not says:
            continue
        for i in range(len(mixed)):
            for j in range(i + 1, len(mixed) + 1):
                rest = [r for r in (_less_links(mixed[:i], LINK_WORDS | {"s"}), _less_links(mixed[j:], LINK_WORDS | {"s"})) if r]
                if len(rest) != 1 or " ".join(rest[0]).upper() not in _held_indicators("anagram"):
                    continue
                letters = "".join(mixed[i:j])
                n = len(letters)
                if 4 <= n <= len(want) - 2 and any(
                        sorted(want[at:at + n]) == sorted(letters) and want[at:at + n] != letters
                        and (want[:at] + want[at + n:]).upper() in wordplay._lexicon_words()
                        for at in range(1, len(want) - n)):
                    return True
    return False


#: "Produce becomes unproductive without one": what stands between the longer word and the definition of what is left of it,
#: and the words after the definition that say letters go, before the words for those letters or after them.
TURNS = {"becomes", "become", "becoming", "turns", "turning"}
GOES_WITHOUT = {"without", "lacking", "losing", "missing", "minus", "sans"}
GOES_OFF = {"leaves", "leaving", "departs", "departing", "goes", "going", "removed", "lost", "dropped", "gone"}


def _lost_beside(answer, before, after):
    """Whether the clue says that a word becomes the definition when it loses letters ("Produce becomes unproductive without
    one" = Y(I)ELD, Listener 1839): the longer word's clue and then one of TURNS before the definition, and after it only the
    loss and a usual reading of what is lost (one in twenty of its clues or more), which put back into the answer makes a
    word of the lexicon."""
    first, last = (re.findall(r"[a-z]+", s.replace("'", "")) for s in (before, after))
    while last and last[0] in ("when", "if", "on", "after", "by", "with"):
        last = last[1:]
    if len(first) < 2 or first[-1] not in TURNS or len(last) < 2 or len(answer) < 3:
        return False
    gone = last[1:] if last[0] in GOES_WITHOUT else last[:-1] if last[-1] in GOES_OFF else []
    held, answer = _held_readings().get(" ".join(gone).upper(), {}), answer.upper()
    return any(answer[:i] + lost + answer[i:] in wordplay._lexicon_words()
               for lost, uses in held.items() if 20 * uses >= sum(held.values()) for i in range(len(answer) + 1))


def _joined_beside(joined, text, d, spots):
    """Whether the clue is two clues run together, to two words that `joined` (an altered light's answer before its change) holds
    end to end, and the definition `d` is the one of its anagram: known words both, one of them six letters or more and made of
    all the clue's words between its own end and `d` but for a known anagram indicator and links ("Can't leap off Baby's Bridge to
    smother | fish - cut back and use a grapple" = PLACENTA + POLLOCK, Listener 3526). Both definitions may meet mid-clue then."""
    lexicon = wordplay._lexicon_words()
    known = [(joined[:k], joined[k:]) for k in range(3, len(joined) - 2)
             if joined[:k] in lexicon and joined[k:] in lexicon]
    for at in spots if known else ():
        for side, word_at in ((text[:at], 0), (text[at + len(d):], 1)):
            words = re.findall(r"[a-z]+", side.replace("'", ""))
            for i, j in itertools.combinations(range(len(words) + 1), 2):
                run = "".join(words[i:j]).upper()
                rest = [r for r in (_less_links(words[:i]), _less_links(words[j:])) if r]
                if (len(run) >= 6 and len(rest) == 1 and " ".join(rest[0]).upper() in _held_indicators("anagram")
                        and any(run != pair[word_at] and sorted(run) == sorted(pair[word_at]) for pair in known)):
                    return True
    return False


#: "If ye cut a wee lump in twa": the words that say the answer, X being its definition, parts in two. Not "X if cut in two":
#: what stands just before that is mostly wordplay ("Ruminant makes attack if cut in two" = GOAT).
CLEFT = re.compile(r"\b(?:if|when|once) (?:(?:you|ye|we|one|they) )?(?:cut|split|divide|break|chop|slice|tear)s? "
                   r"(?:(?:an?|the|this) )?X (?:in|into) (?:two|twa|twain|half|halves)\b")


def _cleft_beside(answer, text, d, spots):
    """Whether the clue says that the definition's word, cut in two, gives what its other words say, and `answer` (an altered light's
    before its change) is two known words end to end ("There'll be nae grief in Auld Reekie if ye cut a wee lump in twa" =
    NO + DULE, Listener 965). The condition is asked for: "carriage cutting horse in two" cuts a word of the wordplay."""
    lexicon, words = wordplay._lexicon_words(), lambda s: re.findall(r"[a-z]+", s.replace("'", ""))
    if not any(answer[:k] in lexicon and answer[k:] in lexicon for k in range(2, len(answer) - 1)):
        return False
    for at in spots:
        said = " ".join([*words(text[:at]), "X", *words(text[at + len(d):])])
        m = CLEFT.search(said)
        if m and _less_links(words(said[:m.start()] + said[m.end():])):
            return True
    return False


#: "3 down this hurry years": a clue that opens on another light and goes on to "this", which stands where the answer does.
SENTENCE_OF = re.compile(r"\s*(\d+)\s*(across|down|ac|dn|a|d)\b\.?\s*this\s*", re.IGNORECASE)
#: How many clues must have used a definition for the answer before it is taken as one here.
ATTESTED = 3


def said_in_place(puzzle, eid, definition, answer):
    """Whether the clue `eid` puts its answer into a sentence about another light, "this" and the definition where the answer stands
    ("3 down this hurry years": 3 down is DECADE, and a DECADE HAS TEN years, telegraph-5729), and `answer` is proved to be it. The pun is taken
    on nobody's word: the light named is solved; the definition is one the held clues have used for `answer` (ATTESTED); the
    crossings give half the letters or more; and of all the answers that definition was ever used for, only this one fits them."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    entry = by_id.get(eid)
    text = ((entry or {}).get("clue") or {}).get("text") or ""
    m, said = SENTENCE_OF.match(text), " ".join(str(definition or "").split())
    if not m or not said or entry.get("group") or entry.get("alteration"):
        return False
    named, rest = by_id.get(f"{m[1]}-{'across' if m[2][0].lower() == 'a' else 'down'}"), text[m.end():]
    if named is None or named is entry or not named.get("solution") or not re.match(re.escape(said) + r"\s+[A-Za-z]", rest, re.IGNORECASE):
        return False
    held = {c: ch for e in puzzle["entries"] if e is not entry and e.get("solution") for c, ch in zip(groups.cells(e), e["solution"])}
    known = [held.get(c) for c in groups.cells(entry)]
    fits = [w for w in _held_readings().get(re.sub(r"[^A-Z ]", "", said.upper()), {})
            if len(w) == len(known) and all(ch in (None, w[i]) for i, ch in enumerate(known))]
    return fits == [answer] and 2 * sum(ch is not None for ch in known) >= len(known) \
        and _held_readings()[re.sub(r"[^A-Z ]", "", said.upper())][answer] >= ATTESTED


#: The words that say the letters are only the answer's first, or its last.
OPENS, CLOSES = {"start", "beginning", "opening"}, {"end", "ending", "finish"}


def _part_beside(answer, before, after):
    """Whether the clue says, just after the definition, that its letters make only the start (or the end) of the
    answer, and they do: more than half of it and four at least, a clue phrase's own or a held reading's,
    mixed or reversed as a known indicator says, no word over ("Mixed dates make a firm beginning" = STEADFAST)."""
    said = _less_links(re.findall(r"[a-z]+", after.replace("'", "")))
    if len(said) != 1 or said[0] not in OPENS | CLOSES:
        return False
    words, want = re.findall(r"[a-z]+", before.replace("'", "")), answer.lower()
    for i in range(len(words)):
        for j in range(i + 1, len(words) + 1):
            rest = [r for r in (_less_links(words[:i]), _less_links(words[j:])) if r]
            if len(rest) != 1:
                continue
            how = " ".join(rest[0]).upper()
            mixed, turned = how in _held_indicators("anagram"), how in _held_indicators("reversal")
            if not (mixed or turned):
                continue
            for piece in {"".join(words[i:j]), *(r.lower() for r in _held_readings().get(" ".join(words[i:j]).upper(), ()))}:
                n = len(piece)
                if n < 4 or not n < len(want) < 2 * n:
                    continue
                part = want[:n] if said[0] in OPENS else want[-n:]
                if part != piece and (mixed and sorted(part) == sorted(piece) or turned and part == piece[::-1]):
                    return True
    return False


def _at_an_end(text, d, spots, answer):
    """Whether the definition `d`, found in the clue `text` at `spots`, sits at an end of it, or mid-clue where the
    letters beside it prove it. A count kept in the clue's words, "(6, two words)", is no words after it, nor is a page's
    "(middle letter missing)". A "this" that opens the definition is the clue's word for the answer, so it is read
    without it too ("this old defence" as "old defence", Listener 2864)."""
    text = entry_marks.MIDDLE.sub("", enumeration.unworded(text))
    if _kind_said(answer, text):
        return True
    if (this := re.match(r"(?:this|these) (?=\S)", d)) and _at_an_end(text, d[this.end():], [i + this.end() for i in spots], answer):
        return True
    return any(_only_links(text[:i]) or _only_links(text[i + len(d):])
               or _spooner_after(text[:i], text[i + len(d):])
               or _hidden_beside(answer, text[:i], text[i + len(d):])
               or _anagram_beside(answer, text[:i], text[i + len(d):])
               or _whole_anagram_beside(answer, text[:i], text[i + len(d):])
               or _cut_beside(answer, text[:i], text[i + len(d):])
               or _part_beside(answer, text[:i], text[i + len(d):])
               or _composite_beside(answer, text[:i], text[i + len(d):])
               or _wrapped_beside(answer, text[:i], text[i + len(d):])
               or _filled_beside(answer, text[:i], text[i + len(d):])
               or _lost_beside(answer, text[:i], text[i + len(d):])
               for i in spots)


def _past_spoken_label(clue, d):
    """Whether `d` sits at an end of `clue` once the letter a lettered jigsaw's setter says again after the label
    is set aside: "(C) C circle-measuring tools — ..." defines from "circle"."""
    m = re.match(r"\(([A-Z])\)\s+\1(?![\w'])[.,]?\s+", clue)
    if not m:
        return False
    rest = _fold(clue[m.end():])
    return rest.startswith(d) or (d in rest and _only_links(rest[rest.rfind(d) + len(d):]))


#: The letter an alphabetical jigsaw opens a clue with, in place of a number: "D, depository of the French politician". The
#: letter may be the clue's own first word instead, with no comma: "V is extremely light, and true of old" (book-9104).
INITIAL_LABEL = re.compile(r"([A-Z])(?:,\s+|\s+)")


def _initial_labels(puzzle, answers):
    """Whether every clue of an unnumbered list opens with its answer's own first letter and a comma: labels, though
    printed without the brackets of clue_text.LETTER_LABEL. One clue that does not, and they are read as its words."""
    said = [(e, m) for e in puzzle["entries"] if not SEE_CLUE.match(text := e["clue"].get("text", ""))
            for m in [INITIAL_LABEL.match(text)]]
    return bool(puzzle.get("cluesUnplaced") and said) and all(
        m and (answers.get(entry_id(e)) or "")[:1].upper() == m.group(1) for e, m in said)


def _unplaced(homes):
    """The keys of `homes`, entry id -> the clues that can be its own, left when each clue is one entry's: a matching."""
    taken = {}

    def place(eid, seen):
        for src in sorted(homes[eid]):
            if src not in seen:
                seen.add(src)
                if src not in taken or place(taken[src], seen):
                    taken[src] = eid
                    return True
        return False

    return [eid for eid in homes if not place(eid, set())]


#: Ops the checker takes on the model's word: a tree holding one does not show its letters are the clue's.
UNPROVING_OPS = frozenset({"cryptic", "rebus", "reverse", "phrase"})


def _letters_checked(node):
    return (not node.get("unchecked") and node.get("op") not in UNPROVING_OPS
            and all(map(_letters_checked, wordplay.parts_of(node))))


def clue_lights(puzzle, entry):
    """The entries the clue on `entry` fills, in order, each as that answer reads it (groups.read_in): its group's, else
    itself; None when one is not there."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    lights = [by_id.get(i) for i in entry.get("group") or [entry_id(entry)]]
    return [groups.read_in(entry, x) for x in lights] if all(lights) else None


def as_stored(entry, light, share):
    """The letters `share`, which `entry`'s answer reads in `light`, as the light is stored."""
    return share[::-1] if entry_id(light) in (entry.get("backwards") or ()) else share


#: Steps that put no letter of their own in: what is entered is all the clue's answer's.
ADDS_NONE = frozenset({"deletion", "move", "reversal", "anagram"})


def page_vouches(puzzle, light, words):
    """Whether the page's answered lights show the steps of `light`'s `alteration`, through `words`, where its preamble words them
    past reading (Listener 2191 is itself scrambled: "econtad in the deremar"): two steps or more, none adding a letter (ADDS_NONE),
    each true of its two words, and the same steps in order as over half of the other altered lights take, three at least."""
    import puzzle_integrity
    chain = lambda e: [s.get("op") for s in e["alteration"].get("steps") or []]
    steps, ops = chain(light), puzzle_integrity.alteration_ops(puzzle)
    if len(steps) < 2 or not ADDS_NONE.issuperset(steps) or light["alteration"].get("builds") \
            or definitions.wordplay_builds_entry(puzzle, entry_id(light)):
        return False
    others = [chain(e) == steps for e in puzzle["entries"]
              if entry_id(e) != entry_id(light) and e.get("solution") and e.get("alteration")]
    return sum(others) >= 3 and 2 * sum(others) > len(others) and all(ops[op](a, b) for op, a, b in zip(steps, words, words[1:]))


def builds_either(puzzle, eid):
    """Whether the wordplay of clue `eid` may build the letters entered or the answer they are made from: every `buildsEntry`
    grant that reaches it counts its clues ("Twelve of the clues, to be determined by the solver"), so holds for some alone."""
    grants = [g for g in preamble_grants.of_entry(puzzle, eid) if preamble_grants.BUILDS_ENTRY in g["grants"]]
    return bool(grants) and all("count" in g for g in grants)


def alteration_stands(puzzle, light, entered):
    """Whether the `alteration` a hint gave `light` is the one the preamble makes of its `from` to enter `entered`:
    worked out again (altered), or shown by the page's other lights (page_vouches), never taken on the hint's word. Where
    only some clues build the letters entered (builds_either), the hint says whether this one does, and its wordplay has to
    build the word it says (Listener 2925: IYNX, entered IPNX)."""
    alt = light["alteration"]
    steps = alt.get("steps") if isinstance(alt, dict) else None
    if not steps or not all(isinstance(s, dict) for s in steps):
        return False
    frm = as_held(puzzle, alt.get("from") or "")
    via = [as_held(puzzle, s.get("gives") or "") for s in steps[:-1]]
    if not frm or frm == entered or not all(via):
        return False
    plain = not alt.get("builds") and builds_either(puzzle, entry_id(light))
    made, _ = altered(puzzle, entry_id(light), frm, entered, via or None, builds=False if plain else None)
    if not made:
        return page_vouches(puzzle, light, [frm, *via, entered])
    return [s["op"] for s in made["steps"]] == [s.get("op") for s in steps] and made.get("builds") == alt.get("builds")


def hint_proves(puzzle, eid, answer, definition=None):
    """Whether the hint on file for `eid` proves `answer`, the whole of its clue's (every light of a linked
    one, a clue's two answers together): its wordplay (an op, none of UNPROVING_OPS) passes the hints' own
    check with that answer in the grid, its spelling is that answer at the lights' length (lights already
    holding it may have dropped the spelling, puzzle_schema.drop_carried_spellings), and every filled
    crossing agrees. A double or cryptic definition has no such wordplay. With `definition`, the hint must
    also file that very definition. An altered light is proved only when it is the clue's one light, `answer` being the
    letters entered: the wordplay builds its `alteration.from`, and the alteration is the preamble's (alteration_stands)."""
    import validate_annotations
    entry = next((e for e in puzzle["entries"] if entry_id(e) == eid), None)
    if entry is None:
        return False
    answer = as_held(puzzle, answer or "")
    puzzle = two_routes.settled(ring_lights.settled(puzzle, eid, answer), eid, answer)
    if puzzle is None:    # the crossings leave its light both of its ways, or neither
        return False
    entry = next(e for e in puzzle["entries"] if entry_id(e) == eid)
    lights = clue_lights(puzzle, entry)
    ann = entry.get("annotation") if isinstance(entry.get("annotation"), dict) else {}
    tree = ann.get("wordplay")
    in_place = any(said_in_place(puzzle, eid, d.get("text"), answer) for d in ann.get("definitions") or [])
    if (not isinstance(tree, dict) or not tree.get("op") or not (_letters_checked(tree) or in_place)
            or not lights or len(lights) > 1 and any(x.get("alteration") for x in lights)):
        return False
    if lights[0].get("alteration") and not alteration_stands(puzzle, lights[0], answer):
        return False
    shares = groups.answer_shares(lights, answer, lambda s: as_held(puzzle, s))
    held = "".join(x.get("solution") or "" for x in lights) if all(x.get("solution") for x in lights) else ""
    if shares is None or as_held(puzzle, ann.get("spelling") or held) != answer:
        return False
    if definition is not None and _fold(definition) not in {_fold(d["text"]) for d in ann.get("definitions") or []}:
        return False
    mine, ids = {}, {entry_id(x): share for x, share in zip(lights, shares)}
    for x, share in zip(lights, shares):
        if any(mine.setdefault(cell, ch) != ch for cell, ch in zip(groups.cells(x), share)):
            return False
    if any(mine.get(cell, ch) != ch for other in puzzle["entries"]
           if entry_id(other) not in ids and other.get("solution")
           for cell, ch in full_squares.single(puzzle, other)):
        return False
    entries = [{**e, "solution": as_stored(entry, e, ids[entry_id(e)])} if entry_id(e) in ids else e for e in puzzle["entries"]]
    errors = validate_annotations.validate_puzzle({**puzzle, "entries": entries})[1]
    tag = f"{entry['number']}{'A' if entry['direction'] == 'across' else 'D'}:"
    return not any(e.startswith(tag) for e in errors)


#: What solutions.check says of the lights a solve left blank (partial_plan's, then answer_typos' set aside).
MID_CLUE_NOTE, ASIDE_NOTE, UNSOLVED_NOTE = "its definition is mid-clue", "the scan's answer is misread", "not solved"
BLANK_NOTE = re.compile(rf"(?:, \d+-(?:across|down))+ left blank \((?:{MID_CLUE_NOTE}|{ASIDE_NOTE}|{UNSOLVED_NOTE})\)")


def blank_note(ids, aside=(), unsolved=()):
    by_why = (([i for i in ids if i not in aside and i not in unsolved], MID_CLUE_NOTE), ([i for i in ids if i in aside], ASIDE_NOTE),
              ([i for i in ids if i in unsolved], UNSOLVED_NOTE))
    return "".join(f", {', '.join(g)} left blank ({why})" for g, why in by_why if g)


def file_proven(puzzle):
    """File, in place, the answer of every blank light of a model's partial solve (solutions.partial) whose
    clue's hint proves it (hint_proves), every light of the clue together: entry id -> answer filed.
    apply_annotations calls it on every write."""
    filed, proven = {}, set()
    for eid in provenance.model_partial(puzzle):
        entry = next(e for e in puzzle["entries"] if entry_id(e) == eid)
        ann = entry.get("annotation")
        answer = as_held(puzzle, (ann.get("spelling") or "") if isinstance(ann, dict) else "")
        if hint_proves(puzzle, eid, answer):
            lights = clue_lights(puzzle, entry)
            shares = groups.answer_shares(lights, answer, lambda s: as_held(puzzle, s))
            proven.add(eid)
            stored = {entry_id(e): e for e in puzzle["entries"]}
            for light, share in ((stored[entry_id(x)], as_stored(entry, x, s)) for x, s in zip(lights, shares)):
                if not light.get("solution"):
                    if "startHidden" in puzzle:
                        laid = ring_lights.settled(puzzle, entry_id(light), share)["entries"]
                        ring_lights.set_cells(light, groups.cells(next(e for e in laid if entry_id(e) == entry_id(light))))
                    elif two_routes.KEY in light and (laid := two_routes.settled(puzzle, entry_id(light), share)):
                        two_routes.lay(light, groups.cells(next(e for e in laid["entries"] if entry_id(e) == entry_id(light))))
                    light["solution"] = filed[entry_id(light)] = share
                    light.pop(WITHHELD, None)
    if filed:
        # The spelling that proved the answer is derived now; a write refuses one stored (format_problems).
        for _, held, ann in list(puzzle_schema.derived_spellings(puzzle)):
            if entry_id(held) in proven:
                del ann["spelling"]
        solutions = puzzle["solutions"]
        left = [i for i in solutions["partial"] if i not in filed]
        said = re.search(rf"((?:, \d+-(?:across|down))+) left blank \({UNSOLVED_NOTE}\)", solutions["check"])
        note = [blank_note(left, provenance.set_aside(puzzle), re.findall(r"[\w-]+", said[1]) if said else ())]   # where the first note stood
        solutions["check"] = BLANK_NOTE.sub(lambda m: note.pop() if note else "", solutions["check"])
        if left:
            solutions["partial"] = left
        else:
            del solutions["partial"]
        answer_typo.drop_stale_linked(puzzle, set(filed))
    return filed


def without_removed(puzzle, eid, clue, word):
    """(the clue less the superfluous `word` a fill names as its "removedWord", None), or (the clue, why it may not be left
    out): only a puzzle whose preamble says clues hold such a word, and only a whole word the clue prints once."""
    if not definitions.removed_word_device(puzzle, eid):
        return clue, "its removedWord is given, but the preamble does not say this clue holds a superfluous word"
    found = list(re.finditer(r"(?<![\w'])" + re.escape(word.strip()) + r"(?![\w'])", clue, re.I)) \
        if isinstance(word, str) and word.strip() else []
    if len(found) != 1:
        return clue, f"its removedWord {word!r} is not one whole word the clue prints once"
    return re.sub(r"\s{2,}", " ", clue[:found[0].start()] + clue[found[0].end():]).strip(), None


def check_definitions(puzzle, definitions, middle=None, deferred=None, answers=None, asked=None, froms=(), this=None, removed=None):
    """Every answer's stated definition as problems: missing, not words of its
    clue, or in the middle of it. A definition sits at one end of a cryptic
    clue (unless the preamble misplaces it: misplaced_definitions); words stated as the definition from the middle are wordplay, and an
    answer fitting them is usually the word the wordplay starts from, before
    its change is applied (HALLWAY for "At midpoint of entrance area, having
    change of heart", which is HALFWAY). Over the corpus's 85,199 annotated
    clues the rule refuses 111 correct definitions (0.13%, one puzzle in 25),
    most of them written short of their end, which the refusal says to state
    whole.

    `answers`, entry id -> the answer the clue gives, lets a mid-clue definition stand where the clue hides the answer beside
    it (_hidden_beside), has its anagram there (_anagram_beside), says what the answer is less some letters (_cut_beside),
    makes most of it from one end (_part_beside), mixes it with other words into the rest (_composite_beside), mixes letters round a word it names (_wrapped_beside), or puts them inside one (_filled_beside), says a word becomes it by losing letters (_lost_beside) or names its own kind (_kind_said), is two clues to an altered light's two words (_joined_beside), says its word cut in two is two others (_cleft_beside), or where the hint on file
    proves the answer and files that definition (hint_proves), or "this" and the definition stand where the answer does in a sentence about another
    light, and the crossings leave no other answer (said_in_place).

    `middle`, a list, collects the entry ids refused for a definition in the
    middle of the clue (the one refusal partial_plan may set aside).

    `deferred`, a list, is given only for a clues-only puzzle's first fill (it has no clue numbers, so
    no one can have read its preamble yet: tools/puzzle_worker.sh worker_file_unread). On a puzzle that
    prints a preamble no one has read, a blank definition is then not refused but collected in it: the
    preamble may supply it, and the file keeps no definition from a fill, so the hints' own check
    refuses it once the reading is filed if the grants do not cover it. A read preamble, or none, refuses
    the blank as ever.

    `asked`: the entry ids whose definitions are judged, all of them when None (fill_problems).

    `this`, entry id -> the wordplay the fill gives as "answerIsThis": a definition after "this", or against the words saying
    what the answer loses, stands where that proves the clue's claim (tools/this_clue.py), and nowhere else.

    `removed`, entry id -> the word the fill gives as "removedWord": where the preamble says clues hold a superfluous word
    (definitions.removed_word_device), the definition is judged in the clue less that word (without_removed), so one printed
    beside it still sits at the end.

    `froms`: entry id -> the answer an altered light was made from, which is what a wrongly numbered clue's count counts
    (Listener 2386: INFANT is entered, INFANTA clued (7) at another number)."""
    problems = []
    froms = dict(froms)
    waits = deferred is not None and preamble_grants.unread(puzzle)
    # A preamble that misplaces each clue (its definition of its own entry is one word
    # from anywhere in a clue that belongs to another) leaves no end to hold it to. It may say so of one list alone.
    phrases = misplaced_phrases(puzzle)
    normal = misplaced_beside(puzzle)   # how many of its clues it does not speak of (Listener 3602: 26 of 72 are misplaced)
    # A preamble that says a definition belongs to another word of the puzzle (Listener 2310's bluffs): one not
    # in the entry's own clue stands when another entry of the same length prints those words (its
    # `definitionSource`, which the hints file); strict everywhere else.
    # Where its wordplay is a third clue's (Listener 3105), any length.
    elsewhere, any_length = definition_elsewhere(puzzle), both_elsewhere(puzzle)
    # Where it has fallen to the next clue of its set (Listener 3816), it is there and nowhere else.
    fell = fallen(puzzle)
    # Nor does one that defines the answer itself leave a definition to state (nation-3331's colours).
    # The clues a preamble says are wrongly numbered (Listener 1591): each one's definition is in a clue printed at one
    # of their numbers, with its letter count, and no two answers take the same clue.
    moved, homes = preamble_grants.misnumbered(puzzle), {}
    wrong_lengths = bool(moved) and preamble_grants.lengths_wrong(puzzle)
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    # A person read in the preamble that the clues' definitions are swapped in pairs (Listener 3886): none is in its own clue.
    traded, printed_in = preamble_grants.swapped(puzzle), {}
    mid_clue = []
    labelled = _initial_labels(puzzle, answers or {})
    left_out, or_none = [], "; if the preamble defines this answer and the clue does not, give none"
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        clue = LINKED_PREFIX.sub("", entry["clue"].get("text", ""))
        if labelled:
            clue = INITIAL_LABEL.sub("", clue, count=1)
        if (asked is not None and eid not in asked) or not clue.strip() or SEE_CLUE.match(clue):
            continue
        d = _fold(definitions.get(eid) or "")
        undefined = preamble_grants.allows(puzzle, preamble_grants.NO_DEFINITION, eid)
        if not d:
            if preamble_grants.pointed_at(puzzle, entry):
                continue    # "See preamble" is all the paper prints: there is no definition to state
            if undefined:
                left_out.append(eid)
            elif waits:
                deferred.append(eid)
            else:
                problems.append(f"{eid}: no definition given")
            continue
        if eid in (removed or {}):
            clue, fault = without_removed(puzzle, eid, clue, removed[eid])
            if fault:
                problems.append(f"{eid}: {fault}")
                continue
        if eid in moved:
            printed = {i: _fold(LINKED_PREFIX.sub("", x["clue"].get("text", ""))) for i, x in moved.items()
                       if preamble_grants.clue_fits(entry, x, froms.get(eid), wrong_lengths)}
            held = {i: [m.start() for m in re.finditer(re.escape(d), t)] for i, t in printed.items() if d in t}
            homes[eid] = {i for i, spots in held.items()
                          if definition_anywhere(puzzle, eid)
                          or _at_an_end(printed[i], d, spots, held_letters(puzzle, (answers or {}).get(eid) or "", normalise))}
            if not homes[eid]:
                del homes[eid]
                problems.append(f"{eid}: the definition {definitions[eid]!r} is not "
                                + (f"at an end of the clue it is in ({', '.join(sorted(held))}): state all of it, or reparse"
                                   if held else f"words of any clue of {'another' if wrong_lengths else 'its'} letter count that the preamble says is "
                                   "wrongly numbered; give them verbatim"))
            continue
        if eid in traded:
            texts = {i: _fold(LINKED_PREFIX.sub("", x["clue"]["text"])) for i, x in traded.items()
                     if i != eid and x.get("length") == entry.get("length")}
            printed_in[eid] = {i for i, t in texts.items() if d in t and _at_an_end(
                t, d, [m.start() for m in re.finditer(re.escape(d), t)], "")}
            if not printed_in[eid]:
                problems.append(f"{eid}: the definition {definitions[eid]!r} is not at an end of another clue of {entry['length']} "
                                "letters. By the preamble's reading (definitionSwapped) no clue defines its own answer: it is defined "
                                "in the clue whose answer its own clue defines; give those words verbatim")
            continue
        text = _fold(clue)
        spots = [m.start() for m in re.finditer(re.escape(d), text)]
        if fell:
            texts = {i: _fold(LINKED_PREFIX.sub("", by_id[i]["clue"].get("text", ""))) for i in fallen_near(puzzle, eid)}
            if not any(d in t and _at_an_end(t, d, [m.start() for m in re.finditer(re.escape(d), t)], "") for t in texts.values()):
                problems.append(f"{eid}: the definition {definitions[eid]!r} is not at an end of a clue it may have fallen to by the preamble "
                                f"({', '.join(texts)}): quote it from the next clue of the {fell}, or give none")
            continue
        if not spots and elsewhere and any(
                x is not entry and (any_length or x.get("length") == entry.get("length"))
                and d in _fold(LINKED_PREFIX.sub("", x["clue"].get("text", "")))
                for x in puzzle["entries"]):
            continue    # the definition is printed in another clue of the same length
        if not spots:
            problems.append(f"{eid}: the definition {definitions[eid]!r} is not "
                            f"words of the clue {clue!r}; give them verbatim{or_none if undefined else ''}"
                            + (f" ({misplaced_owed(puzzle)})" if misplaced_definitions(puzzle, eid) else ""))
        elif misplaced_definitions(puzzle, eid):
            # a hyphened word is one ("curtain-rods"); a dash between two is not
            many = len(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.sub(
                    r"['\u2018\u2019]", "", str(definitions[eid]).lower()))) != 1
            if not phrases and many and normal > 0 and _at_an_end(text, d, spots, ""):
                normal -= 1     # a definition of one of the clues the preamble leaves as they are
            elif not phrases and many:
                problems.append(
                    f"{eid}: the preamble says each clue holds a ONE-word definition of its own "
                    f"entry, but {definitions[eid]!r} is more than one word: give that one word, "
                    f"verbatim from the clue, wherever it sits in it ({misplaced_owed(puzzle)})")
        elif (_at_an_end(text, d, spots, held_letters(puzzle, (answers or {}).get(eid) or "", normalise))
              or _past_spoken_label(entry["clue"].get("text", ""), d)
              or froms.get(eid) and _joined_beside(held_letters(puzzle, froms[eid], normalise), text, d, spots)
              or _cleft_beside(held_letters(puzzle, froms.get(eid) or (answers or {}).get(eid) or "", normalise), text, d, spots)):
            pass
        elif definition_anywhere(puzzle, eid):
            # the preamble puts the definition anywhere in the clue; it was found verbatim above
            if preamble_grants.allows(puzzle, preamble_grants.DEFINITION_ANYWHERE, eid):
                mid_clue.append(eid)
        elif hint_proves(puzzle, eid, "".join(as_stored(entry, by_id[i], (answers or {}).get(i) or "") if i in by_id else ""
                                              for i in entry.get("group") or [eid]),
                         definitions[eid]) or said_in_place(puzzle, eid, definitions[eid], as_held(puzzle, (answers or {}).get(eid) or "")):
            pass
        elif eid in (this or {}) and not (unproved := this_clue.fill_fault(
                clue, definitions[eid], this[eid], froms.get(eid) or held_letters(puzzle, (answers or {}).get(eid) or "", normalise))):
            pass
        else:
            if middle is not None:
                middle.append(eid)
            problems.append(
                f"{eid}: the definition {definitions[eid]!r} sits in the middle of "
                f"{clue!r}, but a definition sits at one end. Middle words are wordplay, "
                "so this answer is probably the word the wordplay starts from: reparse "
                "until every clue word has a job. If the definition does reach an end, "
                f"state all of it{or_none if undefined else ''}"
                + (f". Its {this_clue.KEY!r} is not proved: {unproved}" if eid in (this or {}) else
                   ". If \"this\" stands for the answer here and the clue says what the answer turns into (\"Taking dollar this "
                   "waitress is stingy\": NIPPY, taking S, is SNIPPY), give the wordplay from that other word back to the answer: "
                   "\"answerIsThis\": \"del<Taking>([stingy]SNIPPY, [dollar]S)\""
                   if any(this_clue.THIS.search(text[:i]) for i in spots) else "")
                + (". If the clue says what is left of the answer once it loses letters (\"If beheaded this room would measure very little\"), "
                   "give that wordplay with the lost letters bare: \"answerIsThis\": \"C +<If beheaded> [measure very little]ELL\""
                   if eid not in (this or {}) and this_clue.LOSES_WORDS.search(clue) else "")
                + (". If the clue is two clues run together, to two words, state the definition that reaches an end of the clue, "
                   "or the one beside its word's anagram" if froms.get(eid) else ""))
    if traded and asked is None and len(printed_in) == len(traded) and all(printed_in.values()):
        partners = {i: {j for j in at if i in printed_in[j]} for i, at in printed_in.items()}
        problems += [f"{i}: its definition is in the clue of {' or '.join(sorted(printed_in[i]))}, whose own is not in the clue of {i}: "
                     f"the definitions are swapped in pairs" for i, at in partners.items() if not at] or (
                         ["the clues do not go in pairs that hold each other's definition, each in one pair"] if swap_pairs(partners) is None else [])
    problems += [f"{eid}: the definition {definitions[eid]!r} is only in a clue another answer's definition takes "
                 f"({', '.join(sorted(homes[eid]))}): each wrongly numbered clue belongs to one answer"
                 for eid in _unplaced(homes)]
    # A line of an `openGrid`, which no light holds, owes one too where the preamble counts the clues that have none.
    if asked is None and "openGrid" in puzzle and any(
            "count" in g and preamble_grants.NO_DEFINITION in g["grants"] for g in puzzle.get("preambleGrants") or []):
        left_out += [cid for cid, _ in groups.off_grid(puzzle) if not _fold(definitions.get(cid) or "")]
    return problems + preamble_grants.over(puzzle, {preamble_grants.NO_DEFINITION: left_out,
                                                  preamble_grants.DEFINITION_ANYWHERE: mid_clue})


def check_hidden(puzzle, fill, defs, cells, rejects=None, skip=(), laid=None):
    """Answers that a word hidden in the clue would displace, as problems: the clue, outside the definition,
    hides across a word break a lexicon word of the answer's length that fits every crossing, so the two differ
    only in unchecked cells (SUIT for "Pursuit from which untold arguments spring", which is HUNT). Over a
    sample of 658 puzzles it fires on 5 of 18,424 correct answers. A definition that is the whole clue is
    searched too, as an &lit hides its answer there (SIMP for "One responsible for some foolish moments?", which is
    SHMO): 6 firings on 87,680 correct answers of 3,000 puzzles. One that opens a word and stops inside another counts
    (SOUSE for "Not a purse from a sow's ear but pickled pork", which is SOWSE): 16 firings more on 69,531 correct answers of
    2,796 puzzles. `rejects`, entry id -> the hidden word
    (the fill's "notHidden"), lets such an answer stand. `skip`: entry ids whose answer is already known. `laid`: `cells`
    with the squares of several letters too, where the preamble's rule for them may turn a word away (paired_squares.turns_away)."""
    problems, lexicon = [], None
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, d = held_letters(puzzle, fill.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        text = _fold(LINKED_PREFIX.sub("", entry["clue"].get("text", "")))
        size, at = len(answer), text.find(d) if d else -1
        if eid in skip or size < 4 or size != entry["length"] or at < 0:
            continue
        checked = [len(cells.get(at, ())) > 1 for at in groups.cells(entry)]
        outside = (text[:at], text[at + len(d):])
        for part in (text,) if all(map(_only_links, outside)) else outside:
            words = re.findall(r"[a-z]+", part.replace("'", ""))
            run, starts, n = "".join(words).upper(), set(), 0
            for w in words:
                starts.add(n)
                n += len(w)
            for k in range(len(run) - size + 1):
                word = run[k:k + size]
                # Across a word break, and one end mid-word: whole words are not hidden.
                if (word == answer or k in starts and k + size in starts | {n} or not any(k < b < k + size for b in starts)
                        or any(c and a != b for a, b, c in zip(word, answer, checked))
                        or paired_squares.turns_away(puzzle, eid, dict(zip(groups.cells(entry), word)), laid or {})
                        or word in {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}):
                    continue
                if lexicon is None:
                    path = Path(__file__).resolve().parent / "data" / "lexicon.tsv"
                    lexicon = {line.split("\t")[0] for line in path.read_text(encoding="utf-8").splitlines()}
                if word in lexicon:
                    problems.append(
                        f"{eid}: the clue hides {word}, which fits every crossing as well as {answer}. Reparse it "
                        f"as a hidden word; if {answer} has full wordplay and {word} does not fit the "
                        f'definition, keep it and add "notHidden": "{word}" to the entry')
    return problems


def printed_unchecked(preamble):
    """The phrases in capitals that a preamble prints after "unchecked letters", as letters: "Unchecked letters occur in A
    REFUGE, ... UNA. R = reversed" gives AREFUGE...UNA."""
    phrases = []
    for m in re.finditer(r"(?i)\bunchecked letters\b", preamble or ""):
        rest = re.sub(r"\b[A-Z]\s*=\s*\w+", " | ", preamble[m.end():])     # "R = reversed" is the page's key
        run = ""
        for word in [*re.findall(r"[A-Za-z]+|\|", re.sub(r"['\u2019]", "", rest)), "|"]:
            if word.isupper():
                run += word
            elif run:
                phrases.append(run)
                run = ""
    return phrases


def check_unchecked(puzzle, fill, cells, rejects=None, skip=()):
    """Answers with an unchecked letter the page does not have, as problems: the preamble prints the unchecked letters as a
    phrase (printed_unchecked), the grid has just as many unchecked squares, and the fill puts other letters in them (SOUSE,
    whose U is one too many where the phrase wants a W, which is SOWSE). A phrase of another length is of some lights only,
    and is not asked. Of the 198 filled Listeners that speak of unchecked letters, 63 print as many as the grid has: 62 agree,
    and the other is a model's fill (listener-1874). `rejects`, entry id -> the letters missing (the fill's "notPhrase"),
    lets the fill stand, for a phrase misprinted."""
    alone = {at: next(iter(held.items())) for at, held in cells.items() if len(held) == 1}
    got = Counter("".join(ch for _, ch in alone.values()))
    wants = [Counter(p) for p in printed_unchecked(puzzle.get("preamble")) if len(p) >= 5 and len(p) == sum(got.values())]
    if full_squares.KEY in puzzle or not wants or got in wants:
        return []
    over, missing = got - wants[0], "".join(sorted((wants[0] - got).elements()))
    if any(as_held(puzzle, w) == missing for w in (rejects or {}).values()):
        return []
    suspects = {}
    for eid, ch in alone.values():
        if ch in over and eid not in skip:
            suspects.setdefault(eid, set()).add(ch)
    if not suspects:
        return []
    named = ", ".join(f"{eid} {as_held(puzzle, fill[eid])} ({'/'.join(sorted(chs))})" for eid, chs in sorted(suspects.items()))
    return [f"the preamble prints the {sum(got.values())} unchecked letters, and the fill's are not those: "
            f"{''.join(sorted(over.elements()))} too many, {missing} missing. At least one of these holds a wrong letter in a square nothing "
            f"crosses: {named}. Reparse each with a missing letter there, looking for another spelling the wordplay gives. If every "
            f'answer has full wordplay and the phrase is misprinted, add "notPhrase": "{missing}" to one of them']


#: "A replacing B": the words just after it spell the letter that goes out.
REPLACING = re.compile(r"\breplac(?:ing|es)\b((?:[^a-z]+[a-z']+){1,4})")
#: "changing sides", "switching to the other side", "change of hands": an R becomes L, or an L becomes R.
SIDE_SWAP = re.compile(r"\b(?:chang|switch|swap|exchang)(?:e|es|ed|ing|ping|ped|s)?\b(?:[^a-z]+[a-z']+){0,3}?"
                       r"[^a-z]+(?:sides?|hands?)\b")
#: "fifth part upset", "its first bit turned over": an M becomes W, or a W becomes M.
TURNED_OVER = re.compile(r"\b(?:upset|invert|overturn|capsiz|flip|up-?end)[a-z]*\b|\b(?:turn(?:s|ed|ing)?|knocked) over\b|"
                         r"\bupside[- ]down\b|\bon (?:its|his|her|their) head\b")


def clue_said(puzzle, entry):
    """The words of the clue of `entry`, folded: its own, or those of the lines it shares with other lights (`clue.lines`),
    which loose_fill leaves on no light."""
    text, lines = entry["clue"].get("text") or "", puzzle.get("offGrid") or []
    if not text:
        text = " / ".join((lines[k - 1].get("clue") or {}).get("text") or "" for k in entry["clue"].get("lines") or []
                          if type(k) is int and 1 <= k <= len(lines))
    return _fold(LINKED_PREFIX.sub("", text))


def check_replaced(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Answers that look like the word a letter swap starts from, as problems: the clue says "A replacing B",
    and the answer still has, in an unchecked cell, the first letter of a word of B, where another letter makes a
    lexicon word (PRIMATES for "Churchmen against replacing first of medieval organs", which is PRIVATES).
    Over the corpus it fires on 60 of 2,846,373 annotated answers (1,238 of their clues say it).
    So too where the clue changes sides or hands and one unchecked R for L, or L for R, makes a lexicon word
    (CEREBRATED for "Thought changing one side would make one famous here", which is CELEBRATED): over a sample of
    2,632 puzzles that fires on 6 of 113,101 correct answers (36 of their clues say it).
    And where the clue turns something over and one unchecked M for W, or W for M, makes a known word (DELAMARE for "Walter
    wanting fifth part upset", which is DELAWARE; the lexicon lacks it, so _known_words is asked too): over a sample of 4,150
    puzzles that fires on 5 of 128,491 filed answers (1,221 of their clues say it), 3 of them the result of such a turn.
    `rejects`, entry id -> the other words (the fill's "notSwap"), lets such an answer stand."""
    problems, lexicon = [], None
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, d = held_letters(puzzle, fill.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        text = clue_said(puzzle, entry)
        # The definition's own words are not B.
        rest = text.replace(d, " ", 1) if d else text
        m, sides, over = REPLACING.search(rest), SIDE_SWAP.search(rest), TURNED_OVER.search(rest)
        if not (m or sides or over) or eid in skip or len(answer) != entry["length"]:
            continue
        out = {w[0].upper() for w in re.findall(r"[a-z]+", m[1].replace("'", "") if m else "")
               if w not in ("a", "the", "of", "in", "first")}
        spots = groups.cells(entry)
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        rivals = []
        for i, letter in enumerate(answer):
            into = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ" if letter in out
                    else {"L": "R", "R": "L"}.get(letter, "") if sides else "")
            turned = {"M": "W", "W": "M"}.get(letter, "") if over else ""
            if not (into or turned) or len(cells.get(spots[i], ())) > 1:
                continue
            if lexicon is None:
                path = Path(__file__).resolve().parent / "data" / "lexicon.tsv"
                lexicon = {line.split("\t")[0] for line in path.read_text(encoding="utf-8").splitlines()}
            rivals += [w for w in (answer[:i] + c + answer[i + 1:] for c in into)
                       if w != answer and w in lexicon and w not in kept]
            rivals += [w for w in (answer[:i] + c + answer[i + 1:] for c in turned)
                       if w not in kept and w not in rivals and (w in lexicon or w in _known_words())]
        if rivals:
            problems.append(
                f"{eid}: the clue swaps a letter, and {answer} may be the word before the swap: "
                f"{', '.join(rivals)} also fits every crossing. In \"A replacing B\" B goes out, A comes in; "
                f"\"changing sides\" (or hands) turns an R into L or an L into R; a letter \"upset\" or turned over makes an "
                f"M a W or a W an M. In each the definition is of the "
                f"word that results, not the one the swap starts from. Reparse it; if {answer} is that result, keep it and add "
                f'"notSwap": "{",".join(rivals)}" to the entry')
    return problems


#: A gap with an ending printed hard against it, "she ——'d", "a ——ed ox": the answer is what stands before the ending.
GAP_ENDING = re.compile(r"(?:[\u2013\u2014]+|-{2,}|_{2,}|\.{2,}|\u2026)((?:['\u2019]d|ed|er|est)\b)")


def check_gap_ending(puzzle, fill, rejects=None, skip=()):
    """Answers that do not join the ending printed after the clue's gap, as problems: a word in E has dropped it before
    'd, ed, er or est (PAUSE for "And at every close she ——'d", which is BLUSH: "pause'd" is no spelling). 62 year
    folders of Listener, Times, Telegraph, Guardian and Azed puzzles have 13 such clues with an unaltered answer; it fires on none.
    `rejects`, entry id -> the ending (the fill's "notJoined"), lets such an answer stand. A linked answer is not asked."""
    problems = []
    for entry in puzzle["entries"]:
        eid, answer = entry_id(entry), held_letters(puzzle, fill.get(entry_id(entry)) or "", normalise)
        m = GAP_ENDING.search(entry["clue"].get("text") or "")
        if not m or eid in skip or entry.get("group") or eid in (rejects or {}) or not answer.endswith("E"):
            continue
        problems.append(
            f"{eid}: the clue prints {m[1]!r} straight after its gap, and {answer} does not join it: {answer}{m[1].upper()} is no "
            f"spelling, as a word loses its E there. Reparse it: which word, with {m[1]!r} added as printed, completes the line? "
            f"Doubt the answers that cross it too, if they are gaps filled by sense alone. If the page does print the ending so "
            f'after {answer}, keep it and add "notJoined": "{m[1]}" to the entry')
    return problems


#: A preamble's rule of a word ladder: "each rung has five of its letters in common with the next" (Listener 664).
LADDER_COUNTS = {"all but one": None, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
LADDER_STATED = re.compile(rf"(?i)\b({'|'.join(LADDER_COUNTS)}) (?:of its (?:\w+ )?)?letters in common with "
                           r"(?:the next|its predecessor|(?:each of )?its neighbours)\b")


def check_ladder(puzzle, fill, rejects=None):
    """Neighbouring rungs of a word ladder that do not share as many letters as the preamble says (LADDER_STATED), as
    problems: the clue list is the ladder, so each rung checks the two beside it where no square does (ΚΡΑΜΝΑ beside ΚΡΗΝΑΙ
    in Listener 664, which is ΚΡΗΜΝΑ). Rungs of two lengths are two series, and are not compared.
    In the 12 such Listeners held (252 to 3083) it fires on none of the 1,024 pairs of neighbours, 529 of them from published keys.
    `puzzle`: the puzzle itself, whose lights name their lines. `rejects`, entry id -> the answer itself (the fill's
    "notListed"), lets that rung stand."""
    said = LADDER_STATED.search(puzzle.get("preamble") or "")
    if not said or not puzzle.get("looseClues"):
        return []
    lights, rungs, problems = groups.line_lights(puzzle), {}, []
    for k in range(1, len(puzzle.get("offGrid") or []) + 1):
        eid = entry_id(lights[k][0]) if len(lights.get(k) or []) == 1 else f"{k}-{groups.OFF_GRID}"
        if word := as_held(puzzle, fill.get(eid) or ""):
            rungs[k] = (eid, word)
    for k, (eid, word) in rungs.items():
        after, other = rungs.get(k + 1, ("", ""))
        want = LADDER_COUNTS[said[1].lower()] or len(word) - 1
        shared = sum((Counter(word) & Counter(other)).values())
        if (len(other) != len(word) or shared == want
                or any(w in re.split(r"[,/]", str((rejects or {}).get(at) or "")) for at, w in ((eid, word), (after, other)))):
            continue
        problems.append(
            f"{eid} {word} and {after} {other}: rungs {k} and {k + 1} of the ladder share {shared} letters, and the preamble says "
            f"{said[0]!r}, so one is wrong. A rung that fails with both its neighbours is the likely one: find the word, or the "
            f"other spelling of it, that its clue, its crossings and both neighbours allow. If both are right, add "
            f'"notListed" with its own answer to one of them')
    return problems


def check_traded(puzzle, fill, froms=(), rejects=None):
    """Pairs of answers of a `looseClues` puzzle that could trade lights, as problems: the page does not say which light a clue
    is for, each answer fits the other's light at every letter a clued light crosses, and the two differ only where unclued
    lights cross, each of which some listed word would still fill (listener-1190: BLOND in the light of BLUED, held there by
    BLOOD, a guess, in BLOND's own, and by DON and HOO, which have no clue). Over the 245 answered Listeners with such
    lines it fires on 2 pairs, both in listener-3731, of 9,810 answers, and on none of the 42 with a published key.
    `rejects`, entry id -> the other light (the fill's "notTraded"), lets a pair stand. An altered answer is not asked."""
    if not puzzle.get("looseClues"):
        return []
    entries = {entry_id(e): e for e in puzzle["entries"]}
    words = {eid: held_letters(puzzle, fill.get(eid) or "", normalise) for eid in entries}
    spots = {eid: groups.cells(e) for eid, e in entries.items()}
    clued = {eid for eid, e in entries.items() if e["clue"].get("text") or e["clue"].get("lines")}
    lines = puzzle.get("offGrid") or []
    loose = [entry_id(at[0]) for k, at in groups.line_lights(puzzle).items()
             if len(at) == 1 and k <= len(lines) and not {"lights", "among"} & lines[k - 1].keys()
             and at[0]["clue"].get("lines") == [k]]
    loose = [eid for eid in loose if eid not in froms and words[eid] and len(words[eid]) == len(spots[eid])]
    crossing = defaultdict(dict)
    for eid, squares in spots.items():
        if len(words[eid]) == len(squares):
            for i, square in enumerate(squares):
                crossing[square][eid] = i

    def pattern(eid, held):
        """`eid`'s letters as the clued lights that cross it give them, `held` in place of the fill's; "?" where none does."""
        out = ""
        for square in spots[eid]:
            by = [(o, i) for o, i in crossing[square].items() if o != eid and o in clued]
            out += held.get(by[0][0], words[by[0][0]])[by[0][1]] if by else "?"
        return out

    problems = []
    for a, b in itertools.combinations(loose, 2):
        if (len(words[a]) != len(words[b]) or words[a] == words[b] or set(spots[a]) & set(spots[b])
                or b in str((rejects or {}).get(a) or "") or a in str((rejects or {}).get(b) or "")):
            continue
        traded = {a: words[b], b: words[a]}
        gaps = {eid: pattern(eid, {}) for eid in traded}
        if any(c not in ("?", letter) for eid in traded for c, letter in zip(gaps[eid], traded[eid])):
            continue
        moved = sorted({o for eid in traded for i, square in enumerate(spots[eid]) if traded[eid][i] != words[eid][i]
                        for o in crossing[square] if o != eid})
        shapes = [pattern(o, traded).replace("?", ".") for o in moved]
        if not moved or not all(any(len(w) == len(shape) and re.fullmatch(shape, w) for w in wordplay._lexicon_words())
                                for shape in shapes):
            continue
        problems.append(
            f"{a} {words[a]} and {b} {words[b]} could trade lights: each fits the other's at every clued crossing, and only "
            f"{', '.join(moved)}, with no clue, would change. So no crossing proves which goes where. Take the one whose "
            f"wordplay gives every letter, put it in the other light, and reparse the other's clue for the light that frees "
            f"({a} is {gaps[a]}, {b} is {gaps[b]}): which word there means the definition? If both answers are fully "
            f'parsed, keep the better placing and add "notTraded": "{b}" to {a}')
    return problems


def _anagram_fodder(answer, text):
    """The consecutive words of `text` that spell the letters of `answer` in another order, all of them or all but
    one or two that are initials of other words there ("first in pool, finishes" = SNIPEFISH), or None."""
    words, want = re.findall(r"[a-z]+", text.replace("'", "")), Counter(answer.lower())
    for i in range(len(words)):
        for j in range(i + 1, len(words) + 1):
            run = "".join(words[i:j])
            if len(run) > len(answer) or Counter(run) - want:
                break
            missing = want - Counter(run)
            if (len(answer) - len(run) <= 2 and run not in answer.lower()
                    and not missing - Counter(w[0] for w in words[:i] + words[j:])):
                return " ".join(words[i:j])
    return None


def check_anagram(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Compounds no word list holds that may be made up, as problems: the clue gives the letters as an anagram
    (_anagram_fodder), and reordering one half in the unchecked cells makes another compound of two words
    (SPINEFISH for "Swimmer, first in pool, finishes exercises", which is SNIPEFISH).
    Over a sample of 2,821 puzzles it fires on 37 of 82,751 correct answers.
    `rejects`, entry id -> the other compounds (the fill's "notCompound"), lets such an answer stand."""
    problems, by_letters = [], None
    for entry in puzzle["entries"]:
        eid, clue = entry_id(entry), entry["clue"]
        answer, d = held_letters(puzzle, fill.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        text = _fold(LINKED_PREFIX.sub("", clue.get("text", "")))
        if (eid in skip or len(answer) < 6 or len(answer) != entry["length"] or not d or d not in text
                or str(clue.get("enumeration") or "").strip() != str(len(answer))):
            continue
        fodder = _anagram_fodder(answer, text.replace(d, " ", 1))
        lexicon = wordplay._lexicon_words() if fodder else ()     # cached
        if not lexicon or answer in lexicon:
            continue
        if by_letters is None:
            by_letters = defaultdict(list)
            for w in lexicon:
                by_letters["".join(sorted(w))].append(w)
        checked = [len(cells.get(at, ())) > 1 for at in groups.cells(entry)]
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        rivals = set()
        for k in range(3, len(answer) - 2):
            a, b = answer[:k], answer[k:]
            if a in lexicon and b in lexicon:
                rivals |= {w + b for w in by_letters["".join(sorted(a))]} | {a + w for w in by_letters["".join(sorted(b))]}
        rivals = sorted(w for w in rivals - kept - {answer}
                        if not any(c and p != q for p, q, c in zip(w, answer, checked)))
        if rivals:
            problems.append(
                f"{eid}: no word list here has {answer}, and {', '.join(rivals)} is the same anagram ({fodder!r}) and "
                f"fits every crossing too. Reparse it: enter the one that is a real word for the definition; if that "
                f'is {answer}, keep it and add "notCompound": "{",".join(rivals)}" to the entry')
    return problems


#: How many clues must read a word as a piece for check_charade to build a rival from it.
CHARADE_CLUES = 10


def _charades(options, answer, checked, slips):
    """The strings made by laying pieces of `options`, (first word, word after the last, letters), end to end in any
    order, two or more of them and no clue word used twice, that differ from `answer` in exactly `slips` letters, none
    of them `checked`."""
    at_cell = defaultdict(list)
    for i, j, piece in options:
        for at in range(len(answer) - len(piece) + 1):
            off = [at + k for k, c in enumerate(piece) if c != answer[at + k]]
            if len(off) <= slips and not any(checked[k] for k in off):
                at_cell[at].append((i, j, piece, len(off)))
    found, stack = set(), [("", (), 0)]
    while stack:
        run, used, slipped = stack.pop()
        for i, j, piece, off in at_cell[len(run)]:
            if slipped + off > slips or any(i < b and a < j for a, b in used):
                continue
            if len(run) + len(piece) < len(answer):
                stack.append((run + piece, (*used, (i, j)), slipped + off))
            elif used and slipped + off == slips:
                found.add(run + piece)
    return found


def check_charade(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Answers the clue's words are not known to spell where they spell a rival, as problems: readings of two or more
    clue words outside the definition (blocks.json, each forwards or reversed) laid end to end make an answer
    one unchecked letter away (TUNING UP for "Popular boxer knocked over by heavyweight, training", which is
    TON + IN + PUG reversed). Over a sample of 452 puzzles it fires on 4 of 13,386 correct answers.
    `rejects`, entry id -> the rivals (the fill's "notCharade"), lets such an answer stand."""
    problems, blocks = [], None
    for entry in puzzle["entries"]:
        eid, clue = entry_id(entry), entry["clue"]
        answer, d = held_letters(puzzle, fill.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        text = _fold(LINKED_PREFIX.sub("", clue.get("text", "")))
        size = len(answer)
        # Under six letters, chance spellings are most of what it finds.
        if eid in skip or size < 6 or size != entry["length"] or not d or d not in text:
            continue
        checked = [len(cells.get(at, ())) > 1 for at in groups.cells(entry)]
        breaks = [int(n) for n in re.findall(r"\d+", str(clue.get("enumeration") or ""))]
        if all(checked) or sum(breaks) != size:
            continue
        if blocks is None:
            path = Path(__file__).resolve().parent / "data" / "lexicons" / "blocks.json"
            blocks = json.loads(path.read_text(encoding="utf-8"))
        # The definition's place is kept as a mark no reading has, so no piece runs across it.
        words = re.findall(r"[a-z]+|\|", text.replace(d, " | ", 1).replace("'", ""))
        options = {(i, j, piece, clues) for i in range(len(words)) for j in range(i + 1, min(i + 3, len(words)) + 1)
                   for reading, clues in blocks.get("".join(words[i:j]).upper(), {}).items()
                   if reading.isalpha() and len(reading) > 1 for piece in (reading, reading[::-1])}
        # A rival needs readings many clues use; any reading at all is enough to clear the answer.
        rivals = _charades([o[:3] for o in options if o[3] >= CHARADE_CLUES], answer, checked, 1)
        if not rivals or _charades([o[:3] for o in options], answer, checked, 0):
            continue
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        ends = [sum(breaks[:n + 1]) for n in range(len(breaks))]
        rivals = sorted(w for w in rivals - kept
                        if all(w[e - n:e] in wordplay._lexicon_words() for n, e in zip(breaks, ends)))
        if rivals:
            problems.append(
                f"{eid}: the clue's words spell {', '.join(rivals)} piece by piece, which fits every crossing as well as "
                f"{answer}, and no such spelling of {answer} is known. Reparse it, letter by letter; if {answer} has full "
                f'wordplay, keep it and add "notCharade": "{",".join(rivals)}" to the entry')
    return problems


#: How many clues must use a phrase as a homophone indicator for check_sound to read it as one.
SOUND_CLUES = 100


@functools.lru_cache(maxsize=None)
def _sound_data():
    """(the homophone indicators, lexicon word -> its sounds, sound -> the words that have it)."""
    data = Path(__file__).resolve().parent / "data"
    heard = json.loads((data / "lexicons" / "indicators.json").read_text(encoding="utf-8"))["homophone"]
    sounds, alike = {}, defaultdict(set)
    for line in (data / "lexicon.tsv").read_text(encoding="utf-8").splitlines():
        row = line.split("\t")
        if len(row) > 4 and row[4]:
            sounds[row[0]] = row[4].split("|")
            for sound in sounds[row[0]]:
                alike[sound].add(row[0])
    return frozenset(phrase for phrase, clues in heard.items() if clues >= SOUND_CLUES), sounds, alike


def check_sound(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Answers that may be the word a homophone is heard from, as problems: the clue has a homophone indicator, and
    a lexicon word that sounds the same differs from the answer only in unchecked cells (AUGERS for "Soothsayer's
    tools it is said", which is AUGURS). The definition is searched for the indicator too, as a solver who takes the
    heard word for the answer states both together ("tools it is said"). Over a sample of 5,934 puzzles it
    fires on 125 of 177,334 correct answers, 97 of them homophones.
    `rejects`, entry id -> the other spellings (the fill's "notSound"), lets such an answer stand."""
    problems = []
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer = held_letters(puzzle, fill.get(eid) or "", normalise)
        if eid in skip or not answer or len(answer) != entry["length"]:
            continue
        checked = [len(cells.get(at, ())) > 1 for at in groups.cells(entry)]
        if all(checked):
            continue
        words = re.findall(r"[A-Z]+", _fold(LINKED_PREFIX.sub("", entry["clue"].get("text", ""))).replace("'", "").upper())
        known, sounds, alike = _sound_data()
        said = next((run for i in range(len(words)) for j in range(min(i + 4, len(words)), i, -1)
                     if (run := " ".join(words[i:j])) in known), None)
        if not said:
            continue
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        rivals = sorted({w for sound in sounds.get(answer, ()) for w in alike[sound]
                         if len(w) == len(answer) and not any(c and a != b for a, b, c in zip(w, answer, checked))}
                        - kept - {answer})
        if rivals:
            problems.append(
                f"{eid}: {said.lower()!r} can mark a homophone, and {', '.join(rivals)} sounds like {answer} and fits "
                f"every crossing too. Reparse it: the word beside the indicator is only heard, and the answer is the "
                f"spelling that means the definition at the other end. If that is {answer}, keep it and add "
                f'"notSound": "{",".join(rivals)}" to the entry')
    return problems


#: Irregular pasts as long as the verb's base form: past -> base.
PAST_OF = {past: base for base, past in (pair.split() for pair in (
    "GET GOT,RUN RAN,COME CAME,BECOME BECAME,SING SANG,RING RANG,SIT SAT,WIN WON,HOLD HELD,FALL FELL,DRAW DREW,GROW GREW,"
    "BLOW BLEW,KNOW KNEW,THROW THREW,WRITE WROTE,RIDE RODE,DRIVE DROVE,RISE ROSE,GIVE GAVE,MAKE MADE,BEGIN BEGAN,DRINK DRANK,"
    "SWIM SWAM,SINK SANK,SPRING SPRANG,HANG HUNG,DIG DUG,STICK STUCK,SEND SENT,LEND LENT,SPEND SPENT,BEND BENT,BUILD BUILT,"
    "LOSE LOST,SHINE SHONE,WAKE WOKE,SWING SWUNG,CLING CLUNG,SPIN SPUN,FORGET FORGOT,SPIT SPAT,STINK STANK,SHRINK SHRANK"
).split(","))}


@functools.lru_cache(maxsize=1)
def _parts_of_speech():
    """WordNet's word -> the letters of its parts of speech ("v" a verb only, "nv" a noun too)."""
    with gzip.open(Path(__file__).resolve().parent / "data" / "wordnet_pos.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def check_tense(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Answers in the past tense to a clue that wants the verb's base form, as problems: the first word is an irregular
    past, its base form differs only in unchecked cells, and the definition has "to" and a verb, follows "to", or opens
    with a word that is only a verb (GOT AWAY WITH MURDER for "Jack the Ripper managed to do absolutely anything", which
    is GET). Over a sample of 4,000 puzzles it fires on 6 of 129,351 correct answers (SENT for "Told to go").
    `rejects`, entry id -> the base forms (the fill's "notSwap"), lets such an answer stand."""
    problems = []
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, d = held_letters(puzzle, fill.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        sizes = re.findall(r"\d+", str(entry["clue"].get("enumeration") or ""))
        if eid in skip or not d or not sizes or len(answer) != entry["length"]:
            continue
        past = answer[:int(sizes[0])]
        base = PAST_OF.get(past)
        if not base or any(a != b and len(cells.get(at, ())) > 1
                           for a, b, at in zip(past, base, groups.cells(entry), strict=False)):
            continue
        rival = base + answer[len(past):]
        if rival in {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}:
            continue
        pos, before = _parts_of_speech(), clue_said(puzzle, entry).partition(d)[0].split()
        opens = (re.findall(r"^[a-z]+", d) or [""])[0]
        wants = next((m[0] for m in re.finditer(r"\bto ([a-z]+)", d) if "v" in pos.get(m[1], "")), None)
        if not wants and before[-1:] == ["to"] and "v" in pos.get(opens, ""):
            wants = f"to {opens}"
        if wants or pos.get(opens) == "v":
            problems.append(
                f"{eid}: {answer} is in the past tense, but {wants or opens!r} in the clue is a verb's base form, and {rival} "
                f"fits every crossing too. Reparse the definition: words after \"to\" (\"managed to do\") define the base form, "
                f"whatever the tense of the verb before. If {answer} is right, keep it and add "
                f'"notSwap": "{rival}" to the entry')
    return problems


@functools.lru_cache(maxsize=1)
def _known_words():
    """What the word lists lack but the repo's other data holds, mostly names: cmudict's words, WordNet's, and the clue
    phrases of blocks.json."""
    data = Path(__file__).resolve().parent / "data"
    with gzip.open(data / "cmudict.txt.gz", "rt", encoding="utf-8") as f:
        words = {normalise(line.split("\t")[0]) for line in f if line[:1] != "#"}
    with gzip.open(data / "wordnet.json.gz", "rt", encoding="utf-8") as f:
        words.update(map(normalise, json.load(f)["words"]))
    return frozenset(words | set(map(normalise, _held_readings())))


def undefined_cells(puzzle, defs, cells, sure=()):
    """{square: the light} for each square where two lights cross and one of them has no definition, as the preamble
    supplies it: a solver fits such a light to its crossings, so it does not check the other's letter. A linked light's
    definition is its leader's, and `sure` are the entry ids whose answers are known."""
    bare = {entry_id(e) for e in puzzle["entries"] if not defs.get(entry_id(e)) and not e.get("group")
            and not SEE_CLUE.match(e["clue"].get("text") or "")} - set(sure)
    return {cell: next(iter(held)) for cell, at in cells.items() if len(at) == 2 and len(held := bare & at.keys()) == 1}


def check_listed(puzzle, fill, cells, rejects=None, skip=(), loose=None):
    """One-word answers that may be no word at all, as problems: neither the word lists nor _known_words have it, and
    changing one unchecked letter makes a listed word (PERY for "Peer within sounds like Beveridge", which is PERK:
    PERKIN, a beverage, less IN). Over a sample of 2,216 puzzles it fires on 147 of 66,109 correct answers, nearly all
    of them rare words and names.
    A letter only a light with no definition crosses is as good as unchecked (`loose`, undefined_cells: SNAR for "Growl and
    row back", held up by TSKRAI, a snake cycled, which are KNAR and TKARAI). Over 377
    Listener, Genius and Azed puzzles, 47 with such squares, that adds 14 firings, in 10 puzzles, to 144 on 12,881 correct answers.
    `rejects`, entry id -> the listed words (the fill's "notListed"), lets such an answer stand."""
    problems = []
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer = held_letters(puzzle, fill.get(eid) or "", normalise)
        if (eid in skip or len(answer) < 4 or len(answer) != entry["length"] or not answer.isalpha() or entry.get("group")
                or str(entry["clue"].get("enumeration") or "").strip() != str(len(answer))):
            continue
        lexicon = wordplay._lexicon_words()     # cached
        if answer in lexicon:
            continue
        spots = groups.cells(entry)
        by = {i: light for i, at in enumerate(spots) if (light := (loose or {}).get(at)) and light != eid}
        near = {w: i for i, held in enumerate(answer) if i in by or len(cells.get(spots[i], ())) < 2
                for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c != held and (w := answer[:i] + c + answer[i + 1:]) in lexicon}
        rivals = sorted(near)
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        if set(rivals) - kept and answer not in _known_words():
            props = sorted({by[i] for i in near.values() if i in by})
            but = (f" but {' and '.join(props)}, which has no definition to prove it: with the new letter there, reparse that "
                   f"too, trying other spellings of its word" if props else "")
            problems.append(
                f"{eid}: no word list here has {answer}, and {', '.join(rivals)} fits every crossing too{but}. Reparse the clue "
                f"for each of these: which one means the definition, with wordplay for every letter? If {answer} is a real "
                f'word or name that does, keep it and add "notListed": "{",".join(rivals)}" to the entry')
    return problems


def check_one_word(puzzle, fill, rejects=None, skip=()):
    """Answers that are no word to a clue of one word, as problems: such a clue is all definition, so with no preamble or label
    to alter the light its answer has to be a word. Neither the word lists nor _known_words have it, and changing one letter, a
    crossed one too, makes a listed word (ROAE for "Spendthrift", which is ROUE: the A was the wrong CADET's, and check_listed
    asks only unchecked letters). Over all 3,098 Listeners on file it fires on 6 of 131,634 answers, and over 3,000
    sampled puzzles of other series on 1 of 92,333, rare and foreign words all (NIDOS for "Nests").
    `rejects`, entry id -> the listed words (the fill's "notListed"; any one of them will do), lets such an answer stand."""
    if puzzle.get("preamble"):
        return []
    problems, lexicon = [], wordplay._lexicon_words()     # cached
    for entry in puzzle["entries"]:
        eid, text = entry_id(entry), entry["clue"].get("text") or ""
        answer = held_letters(puzzle, fill.get(eid) or "", normalise)
        if (eid in skip or len(answer) < 4 or len(answer) != entry["length"] or not answer.isalpha() or entry.get("group")
                or entry.get("label") or re.search(r"\d", text) or len(re.findall(r"[^\W\d_]+", text)) != 1
                or normalise(text) not in lexicon or answer in lexicon or answer in _known_words()):
            continue
        rivals = sorted({w for i, held in enumerate(answer) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                         if c != held and (w := answer[:i] + c + answer[i + 1:]) in lexicon})
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        if rivals and not kept & set(rivals):
            problems.append(
                f"{eid}: no word list here has {answer}, and a clue of one word is all definition, so its answer must be a word. "
                f"One letter away: {', '.join(rivals)}. Reparse it: if one of these, or another word, means {text!r}, a crossing "
                f"that refuses it is wrong too, so reparse that clue without the shared letter. If {answer} is a real word that "
                f'means it, keep it and add "notListed": "{",".join(rivals)}" to the entry')
    return problems


#: "(35, 40A) Verse with short measure": a clue that opens by listing the lights its one answer fills.
LIGHTS_LISTED = re.compile(r"\(\s*(\d+\s*[a-z]*(?:\s*[,&]\s*\d+\s*[a-z]*)+)\s*\)\s*(?=\S)", re.IGNORECASE)


def joined_lights(puzzle, entry):
    """The lights that the one answer of `entry`'s clue fills, in order: its group's, or, where the file links none, those the
    clue opens by listing (LIGHTS_LISTED), itself first and each other a bare "See N" back at it. [] for a light that
    stands alone, and for a list that says more of a light than its number and direction ("38 rev., 41")."""
    if len(entry.get("group") or []) > 1:
        return clue_lights(puzzle, entry) or []
    m, lights = LIGHTS_LISTED.match(entry["clue"].get("text") or ""), []
    for said in re.split(r"[,&]", m[1]) if m else ():
        at = re.fullmatch(r"\s*(\d+)\s*(across|down|ac|dn|a|d)?\s*", said, re.IGNORECASE)
        way = {"a": "across", "d": "down"}.get((at[2] or "")[:1].lower()) if at else None
        found = [e for e in puzzle["entries"] if at and e.get("number") == int(at[1]) and way in (None, e["direction"])
                 and (e is entry if not lights else see_clue.pointer(e) in (
                     (entry["number"], None), (entry["number"], entry["direction"])))]
        if len(found) != 1:
            return []
        lights += found
    return lights


def check_joined(puzzle, fill, cells, rejects=None, skip=()):
    """Answers over several lights (joined_lights) that make no word end to end, as problems: each light agrees with its
    crossings and no other check reads them together (MID and ODO for "(35, 40A) Verse with short measure from a noted
    animal", which is MIURUS: MIU, RUS). The word lists and _known_words lack the whole, and have words that fit every
    letter another light checks. One whose count says several words is not asked, nor is one with a light in `skip`. Over 23
    year folders of 7 series, 3,122 puzzles, it fires on 13 of 1,042 filed linked answers, all in 12 old Listeners and nearly
    all names (TITMARSH); of the 414 the paper's key gives, on 2.
    `rejects`, entry id -> the listed words (the fill's "notListed"), lets such an answer stand."""
    problems = []
    for entry in puzzle["entries"]:
        eid, lights = entry_id(entry), joined_lights(puzzle, entry)
        ids = [entry_id(x) for x in lights]
        parts = [as_stored(entry, x, held_letters(puzzle, fill.get(i) or "", normalise)) for i, x in zip(ids, lights)]
        whole = "".join(parts)
        count = str(entry["clue"].get("enumeration") or "").strip()
        if (not lights or set(ids) & set(skip) or not (whole.isascii() and whole.isalpha())
                or any(len(part) != x["length"] for part, x in zip(parts, lights))
                or count not in ("", str(len(whole)), *([] if entry.get("group") else [str(entry["length"])]))):
            continue
        lexicon = wordplay._lexicon_words()     # cached
        if whole in lexicon or whole in _known_words():
            continue
        # Two long words are a phrase whose count the page does not print (GARLIC LEAVES, Listener 211).
        if any(whole[:i] in lexicon and whole[i:] in lexicon for i in range(4, len(whole) - 3)):
            continue
        spots = [at for x in lights for at in groups.cells(x)]
        checked = [bool(cells.get(at, {}).keys() - set(ids)) for at in spots]
        again = [(spots.index(at), i) for i, at in enumerate(spots) if spots.index(at) < i]     # where two of its lights cross
        rivals = sorted(w for w in lexicon if len(w) == len(whole)
                        and not any(c and a != b for a, b, c in zip(w, whole, checked)) and all(w[i] == w[j] for i, j in again))
        if set(rivals) - {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}:
            problems.append(
                f"{eid}: its clue has one answer, which fills {' then '.join(ids)}, and {' + '.join(parts)} makes {whole}, which no "
                f"word list here has. {', '.join(rivals)} fits every crossing. Reparse the clue for the whole {len(whole)} letters, "
                f"never for one light alone, and divide the answer between the lights. If {whole} is a real word, name or phrase "
                f'that the wordplay gives, keep it and add "notListed": "{",".join(rivals)}" to {eid}')
    return problems


#: Words that join a clue's wordplay to its definition, beside LINK_WORDS ("A tot found in Sudanese river").
JOINS = LINK_WORDS | {"found", "seen", "into"}


def _spelt_out(words, size, clues):
    """The strings of `size` letters that readings `clues` clues or more use (blocks.json) spell, laid in clue order, two
    or more of them, with no word of `words` over but JOINS."""
    runs = [set() for _ in range(len(words) + 1)]     # runs[i]: (letters so far, pieces) once words[:i] are read
    runs[0].add(("", 0))
    for i, word in enumerate(words):
        if word in JOINS:
            runs[i + 1] |= runs[i]
        for j in range(i + 1, min(i + 3, len(words)) + 1) if runs[i] else ():
            for piece, n in _held_readings().get(" ".join(words[i:j]).upper(), {}).items():
                if n >= clues and piece.isalpha():
                    runs[j] |= {(run + piece, min(k + 1, 2)) for run, k in runs[i] if len(run) + len(piece) <= size}
    return {run for run, k in runs[-1] if k == 2 and len(run) == size}


def check_spelt(puzzle, fill, defs, froms, cells, rejects=None, skip=()):
    """Answers in no word list where the clue's words, every one used, spell another string, as problems: one letter apart
    from the answer, in an unchecked cell, and no known reading of the words spells the answer (ASUA, entered SUAA, for "A tot
    found in Sudanese river", which is A + SUM, entered SUMA). The rival need be in no list either, which check_listed asks,
    and an altered light is asked too, by the answer its clue gives (`froms`): the rival has to go in by the same alteration.
    One-word answers only. Over a sample of 3,979 puzzles it fires on 2 of 118,278 correct answers; over 3,055 Listener, Genius
    and Azed ones, on 4 of 116,497 (26,842 of them altered).
    `rejects`, entry id -> the other strings (the fill's "notListed"), lets such an answer stand."""
    problems, froms = [], dict(froms)
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        entered = held_letters(puzzle, fill.get(eid) or "", normalise)
        answer, d = held_letters(puzzle, froms.get(eid) or "", normalise) or entered, _fold(defs.get(eid) or "")
        text = _fold(LINKED_PREFIX.sub("", entry["clue"].get("text", "")))
        if (eid in skip or len(answer) < 4 or len(entered) != entry["length"] or len(answer) != len(entered) or not answer.isalpha()
                or entry.get("group") or str(entry["clue"].get("enumeration") or "").strip() != str(len(answer))
                or not d or d not in text or answer in wordplay._lexicon_words() or answer in _known_words()):
            continue
        words = re.findall(r"[a-z]+", text.replace(d, " ", 1).replace("'", ""))
        near = {w: next(i for i, c in enumerate(w) if c != answer[i]) for w in _spelt_out(words, len(answer), CHARADE_CLUES)
                if sum(a != b for a, b in zip(w, answer)) == 1}
        if not near or answer in _spelt_out(words, len(answer), 1):
            continue
        spots, rivals = groups.cells(entry), {}
        steps = (altered(puzzle, eid, answer, entered)[0] or {}).get("steps") if answer != entered else None
        for w, at in near.items():
            for i, held in enumerate(entered):
                laid = entered[:i] + w[at] + entered[i + 1:]
                if held == answer[at] and len(cells.get(spots[i], ())) < 2 and (
                        laid == w if answer == entered else
                        steps and (altered(puzzle, eid, w, laid)[0] or {}).get("steps") == steps):
                    rivals[w] = laid
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        if rivals.keys() - kept:
            named = ", ".join(w if w == laid else f"{w} (entered {laid})" for w, laid in sorted(rivals.items()))
            problems.append(
                f"{eid}: no word list here has {answer}, and the clue's words spell {named}, which fits every crossing too. "
                f"Reparse it letter by letter: a rare name is the one the wordplay spells, not one known to fit the "
                f'definition. If {answer} has full wordplay, keep it and add "notListed": "{",".join(sorted(rivals))}" to the entry')
    return problems


def _spelt_back(words, size, clues):
    """The strings of `size` letters that `words` spell read backwards: a known reversal indicator, with at most one word more
    after it ("backward appearance"), has nothing but JOINS on one side, and every word on the other is a reading `clues`
    clues or more use, one of JOINS, or stands for itself if of three letters or fewer ("An animal of": ASS + OF)."""
    found = set()
    for i in range(len(words)):
        for j in range(i + 1, min(i + 4, len(words)) + 1):
            if " ".join(words[i:j]).upper() not in _held_indicators("reversal"):
                continue
            for end in {j, min(j + 1, len(words))}:
                for said, other in ((words[:i], words[end:]), (words[end:], words[:i])):
                    if not said or not JOINS.issuperset(other):
                        continue
                    runs = [{""}, *(set() for _ in said)]     # runs[k]: the letters so far once said[:k] are read
                    for k, word in enumerate(said):
                        if word in JOINS:
                            runs[k + 1] |= runs[k]
                        pieces = [(k + 1, word.upper())] if len(word) <= 3 else []
                        pieces += [(m, piece) for m in range(k + 1, min(k + 3, len(said)) + 1)
                                   for piece, n in _held_readings().get(" ".join(said[k:m]).upper(), {}).items()
                                   if n >= clues and piece.isalpha()]
                        for m, piece in pieces:
                            runs[m] |= {run + piece for run in runs[k] if len(run) + len(piece) <= size}
                    found |= {run[::-1] for run in runs[-1] if len(run) == size}
    return found


def check_turned(puzzle, fill, defs, froms, rejects=None, skip=()):
    """Altered lights whose word the clue does not give, as problems: the clue's words, every one used, spell another listed
    word of its length backwards (_spelt_back), and no known reading of them spells the `froms` word so (RASSE, entered ASSE, for
    "An animal of backward appearance is a civet", which is FOSSA, entered OSSA). Both may mean the definition, and the
    alteration hides which is meant, so the crossings are not asked: one that disagrees with the rival may be wrong too, as
    two were there. Over 28 year folders of Listener, Genius and Azed puzzles it fires on 2 of 875 altered answers with a
    published key, and on 8 of 7,098 of a model's.
    `rejects`, entry id -> the other words (the fill's "notListed"), lets such an answer stand."""
    problems, froms = [], dict(froms)
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        whole, d = held_letters(puzzle, froms.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        text = _fold(LINKED_PREFIX.sub("", entry["clue"].get("text", "")))
        if (eid in skip or len(whole) < 4 or whole == held_letters(puzzle, fill.get(eid) or "", normalise) or entry.get("group")
                or not d or d not in text):
            continue
        words = re.findall(r"[a-z]+", text.replace(d, " ", 1).replace("'", ""))
        rivals = {w for w in _spelt_back(words, len(whole), CHARADE_CLUES) if w in wordplay._lexicon_words()} - {whole}
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        if rivals - kept and whole not in _spelt_back(words, len(whole), 1):
            named = ", ".join(sorted(rivals))
            problems.append(
                f"{eid}: the clue's words, read backwards, spell {named}, and no such spelling of {whole} is known. Reparse it: a "
                f"word that only fits the definition is not proved, and short words (\"of\", \"to\") can be letters of the wordplay. If "
                f"{named} means the definition, alter that instead, and doubt any crossing it breaks, first those with no "
                f'wordplay. If {whole} has full wordplay, keep it and add "notListed": "{",".join(sorted(rivals))}" to the entry')
    return problems


#: Words that set one piece beside another, which give no letters in a reading of _jumbled_out.
BESIDE = JOINS | {"follows", "following", "after", "before", "by", "on", "with", "has", "having", "gets", "getting",
                  "takes", "taking", "to", "and"}


@functools.lru_cache(maxsize=None)
def _listed_by_letters():
    found = defaultdict(list)
    for w in wordplay._lexicon_words():
        found["".join(sorted(w))].append(w)
    return found


def _jumbled_out(words, size, clues):
    """{listed word of `size` letters: (the definition left over, the words jumbled)} that `words` give as an anagram: a known
    indicator beside the consecutive words jumbled, four letters or more, and at most one reading `clues` clues or more use
    on each side of them, set at the ends of the word. Every word is used but BESIDE, and the definition is the rest, at one end."""
    def read(said):
        said = [w for w in said if w not in BESIDE]
        return {""} if not said else {piece for piece, n in _held_readings().get(" ".join(said).upper(), {}).items()
                                      if n >= clues and piece.isalpha()}
    found, n = {}, len(words)
    for i in range(n):
        for j in range(i + 1, min(i + 3, n) + 1):
            if " ".join(words[i:j]).upper() not in _held_indicators("anagram"):
                continue
            # (the words jumbled, from and to; what they and the indicator cover)
            for a, b, lo, hi in [(j, k, i, k) for k in range(j + 1, n + 1)] + [(k, i, k, j) for k in range(i)]:
                fodder = "".join(words[a:b]).upper()
                if not 4 <= len(fodder) <= size:
                    continue
                for start, end in [(at, n) for at in range(1, lo + 1)] + [(0, at) for at in range(hi, n)]:
                    for x, y in itertools.product(read(words[start:lo]), read(words[hi:end])):
                        if len(fodder + x + y) != size:
                            continue
                        for w in _listed_by_letters().get("".join(sorted(fodder + x + y)), ()):
                            if any(w.startswith(u) and w.endswith(v) and w[len(u):size - len(v)] != fodder
                                   for u, v in ((x, y), (y, x), (x + y, ""), (y + x, ""), ("", x + y), ("", y + x))):
                                found[w] = " ".join(words[:start] or words[end:]), " ".join(words[a:b])
    return found


def check_mixed(puzzle, fill, froms, cells, rejects=None, skip=(), unsolved=(), guesses=()):
    """Lights answered with another word, or given up (`unsolved`), where the clue gives a listed word as an anagram with
    every word of it used (_jumbled_out), as problems: "South Island follows crazy dance" given up as WATUSI, a dance, which is
    DECANI, South: DANCE jumbled, then I. The definition the fill read is not asked, as that is what was misread.
    The rival has to fit every crossing. Where the preamble misprints a letter of each light it may miss one, its own misprint,
    and on a light given up or marked as a guess (`guesses`) a second, a crossing letter that is wrong too. Other altered
    lights are not asked.
    Over a sample of 2,978 puzzles it fires on 7 of 92,907 correct answers; over 293 Listener, Genius and Azed puzzles with
    misprints, on 10 of 12,265 (41 if all were guesses).
    `rejects`, entry id -> the other words (the fill's "notListed"), lets such an answer stand."""
    problems, froms = [], dict(froms)
    misprinted = re.search(STEP_WORDS["substitution"], puzzle.get("preamble") or "")
    for entry in puzzle["entries"]:
        eid, size = entry_id(entry), entry["length"]
        entered = held_letters(puzzle, fill.get(eid) or "", normalise)
        answer = held_letters(puzzle, froms.get(eid) or "", normalise) or entered
        if (eid in skip or size < 5 or entry.get("group") or not entered and eid not in unsolved
                or str(entry["clue"].get("enumeration") or "").strip() != str(size)
                or entered and (len(answer) != size or answer != entered and not misprinted)):
            continue
        words = re.findall(r"[a-z]+", _fold(LINKED_PREFIX.sub("", entry["clue"].get("text", ""))))
        rivals = _jumbled_out(words, size, CHARADE_CLUES)
        if not rivals or answer in rivals or answer and answer in _jumbled_out(words, size, 1):
            continue
        slips = 0 if not misprinted else 2 if eid in unsolved or eid in guesses else 1
        crossing = [{c for light, c in cells.get(at, {}).items() if light != eid} for at in groups.cells(entry)]
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        rivals = {w: how for w, how in sorted(rivals.items())
                  if sum(bool(held) and c not in held for c, held in zip(w, crossing)) <= slips}
        if rivals.keys() - kept:
            named = "; ".join(f"{w}, {fodder!r} jumbled, leaving {d!r} as the definition" for w, (d, fodder) in rivals.items())
            problems.append(
                f"{eid}: the clue's words spell {named}. Reparse the clue with the definition at that end, even one word of a "
                f"phrase or name: does it mean that word? If so that is the answer, and doubt any crossing it breaks. "
                + (f"If {answer} is still the better answer, keep it and add" if answer else "If not, leave it unsolved and add")
                + f' "notListed": "{",".join(rivals)}" to the entry')
    return problems


def check_propped(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Two crossing answers that may both be wrong, as problems: the preamble defines both (neither is given a definition),
    no word list here nor _known_words has either, and another letter where they cross makes one of them a listed word that
    fits its other crossings (BINYON across NSEEN, for last lines of verse, which are BRETON and ESEEL).
    In 3,000 sampled Listener, Genius and Azed puzzles, 307 of which have such answers, it fires on 11 pairs of the 2,914
    correct unaltered ones, in 9 puzzles. Asked of defined answers too it would fire in about one puzzle in 22, so it is not.
    `rejects`, entry id -> the other answer of the pair (the fill's "notListed", on either entry), lets both stand."""
    lexicon, odd = wordplay._lexicon_words(), {}     # cached
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer = held_letters(puzzle, fill.get(eid) or "", normalise)
        if (eid in skip or defs.get(eid) or len(answer) < 4 or len(answer) != entry["length"] or not answer.isalpha()
                or entry.get("group") or str(entry["clue"].get("enumeration") or "").strip() != str(len(answer))
                or answer in lexicon or answer in _known_words()):
            continue
        odd[eid] = answer, groups.cells(entry)
    kept = {eid: {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))} for eid in odd}
    problems = []
    for (one, (a, spots)), (two, (b, others)) in itertools.combinations(odd.items(), 2):
        shared = set(spots) & set(others)
        if not shared or b in kept[one] or a in kept[two]:
            continue
        found = []
        for eid, answer, at in ((one, a, spots), (two, b, others)):
            fits = re.compile("".join(f"[^{c}]" if cell in shared else c if len(cells.get(cell, ())) > 1 else "."
                                      for c, cell in zip(answer, at)))
            if rivals := sorted(w for w in lexicon if len(w) == len(answer) and fits.fullmatch(w)):
                found.append(f"{eid} could be {', '.join(rivals[:20])}{' or others' if len(rivals) > 20 else ''}")
        if found:
            problems.append(
                f"{one} and {two}: no word list here has {a} or {b}, and they cross, so each may be all that holds the other up. "
                f"With another letter there, {' and '.join(found)}. Reparse both clues without that letter: what does each, read "
                f"as the preamble says, really give, forwards or backwards? If {a} and {b} are both right, keep them and add "
                f'"notListed": "{b}" to {one}')
    return problems


def check_backwards(puzzle, fill, defs, cells, rejects=None, skip=()):
    """Answers that are a word entered from its far end, given with no `from`, as problems: the word lists have not the
    answer but have it backwards, the definition is the whole clue, and no word there says it is turned (EISSEN for
    "Topical pet-name for northern lacustrine monster", which is NESSIE). Filed as it stands, the light is held to be
    unaltered, and the second look (second_look.definition_lights) doubts a right answer. An answer the clue's own letters
    spell in order is let go. Over a sample of 1,331 puzzles it fires on 5 of 39,093 answers with no alteration on file; over
    1,559 Listeners on 59 of 35,847, some of them lights that do go in backwards (AMOHALKO), and on 118 of the 1,030 filed so.
    An answer given no definition, as the preamble supplies it, is asked too, and no word of its clue excuses it: the clue
    may be a quotation, whose "up" turns nothing. There the words one unchecked letter away backwards are named as well
    (ESOP, POSE backwards, for a last line of Herrick's, which is ESOR: ROSE).
    In a random 92 puzzles with such answers it fires on 9 of 921 correct unaltered ones, 5 of which check_listed refuses anyway.
    `rejects`, entry id -> the words backwards (the fill's "notListed"), lets such an answer stand. The entries of an `openGrid` are
    not asked: a row of squares is no answer, and a barred page's pieces of rows are often read from their far end (Listener 2960)."""
    problems = []
    if "openGrid" in puzzle:
        return problems
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, d = held_letters(puzzle, fill.get(eid) or "", normalise), _fold(defs.get(eid) or "")
        text = _fold(LINKED_PREFIX.sub("", entry["clue"].get("text", "")))
        back, at = answer[::-1], text.find(d) if d else -1
        if (eid in skip or len(answer) < 4 or len(answer) != entry["length"] or not answer.isalpha() or entry.get("group")
                or d and (at < 0 or not (_only_links(text[:at]) and _only_links(text[at + len(d):])))):
            continue
        lexicon = wordplay._lexicon_words()     # cached
        if answer in lexicon or answer in _known_words():
            continue
        backs = {back} if back in lexicon or back in _known_words() else set()
        if not d:
            spots = groups.cells(entry)
            backs |= {w for i in range(len(answer)) if len(cells.get(spots[i], ())) < 2 for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                      if (w := (answer[:i] + c + answer[i + 1:])[::-1]) in lexicon}
        if not backs:
            continue
        words = re.findall(r"[A-Z]+", text.replace("'", "").upper())
        if answer in "".join(words) or d and any(" ".join(words[i:j]) in _held_indicators("reversal")
               for i in range(len(words)) for j in range(i + 1, min(i + 4, len(words)) + 1)):
            continue
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        if not d and backs - kept:
            rivals = ",".join(sorted(backs))
            problems.append(
                f"{eid}: no word list here has {answer}, and read backwards the light can be {rivals.replace(',', ', ')}, each "
                f"fitting every crossing. Reparse it: which word does the clue, read as the preamble says, really give? If one of "
                f'these, entered backwards, give the letters entered as the answer and that word as "from"; if {answer} itself, '
                f'keep it and add "notListed": "{rivals}"')
        elif d and back not in kept:
            problems.append(
                f"{eid}: no word list here has {answer}, but {back} is one, and no word of the clue turns it round. Reparse it: "
                f'if the clue gives {back} and the light takes it backwards, keep {answer} and add "from": "{back}" to the entry; '
                f'if the clue gives {answer} itself, add "notListed": "{back}"')
    return problems


def check_cut(puzzle, fill, froms, cells, rejects=None):
    """Altered entries cut in the wrong place, as problems: the answer is its `from` less letters that do not stand
    together there, where taking out as many adjacent letters leaves another lexicon word that differs only in
    unchecked cells (GRAY for GREASY less a chemical symbol, which is GREY: As is one, E and S stand apart).
    Over the 111 Genius puzzles with altered entries it fires on 0 of 1,556 correct ones (79 lose letters from
    more than one place). `froms`, entry id -> the answer as clued. `rejects`, entry id -> the other words (the fill's "notCut"), lets
    such an answer stand."""
    problems = []
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, whole = held_letters(puzzle, fill.get(eid) or "", normalise), held_letters(puzzle, dict(froms).get(eid) or "", normalise)
        size, gone = len(answer), len(whole) - len(answer)
        if gone < 2 or not size or size != entry["length"]:
            continue
        left = iter(whole)
        cuts = {whole[:i] + whole[i + gone:] for i in range(size + 1)}
        if answer in cuts or not all(c in left for c in answer):    # one cut already, or no plain deletion
            continue
        checked = [len(cells.get(at, ())) > 1 for at in groups.cells(entry)]
        kept = {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        rivals = sorted(w for w in cuts - kept if w in wordplay._lexicon_words()
                        and not any(c and a != b for a, b, c in zip(w, answer, checked)))
        if rivals:
            problems.append(
                f"{eid}: {answer} takes letters out of {whole} that do not stand together, and {', '.join(rivals)}, "
                f"which takes out {gone} adjacent letters, fits every crossing too. Reparse the alteration: is what the "
                f"preamble removes one unbroken string, as in the other altered entries? If {answer} is right, keep it "
                f'and add "notCut": "{",".join(rivals)}" to the entry')
    return problems


#: check_doubled asks when at least this many of a direction's answers lose two letters, and this share of them a doubled one.
#: Low enough that several wrong answers, each propping up the next where they cross, do not hide the rule: Listener 3402's fill
#: kept it in 20 of 24. At 0.7 it fires on 0 of 32,789 correct altered answers (1,346 Listener and Genius puzzles), at 0.6 on 4.
MANY_CUT, MOSTLY_DOUBLED = 10, 0.7


def check_doubled(puzzle, fill, froms, cells, rejects=None, skip=()):
    """Answers that break the rule their fellows keep, as problems: most answers of a direction that lose two letters
    lose a doubled one (CHOPPER entered CHOER, DEKKO entered DEO), and each that loses two others is asked (PETTIFOGGERY entered
    PETFOGGERY, which is PEIFOGGERY). The preamble may say no more than "two letters subtracted". The entries that lose a
    double and fit every crossing are named.
    `froms`, entry id -> the answer as clued. `rejects`, entry id -> the answer itself (the fill's "notCut"), lets it stand."""
    problems = []
    for way in ("across", "down"):
        cut = {}
        for entry in puzzle["entries"]:
            eid = entry_id(entry)
            answer, whole = (held_letters(puzzle, dict(given).get(eid) or "", normalise) for given in (fill, froms))
            left = iter(whole)
            if entry["direction"] == way and answer and len(whole) == len(answer) + 2 and all(c in left for c in answer):
                cut[eid] = entry, answer, whole, {whole[:i] + whole[i + 2:] for i in range(len(answer) + 1) if whole[i] == whole[i + 1]}
        odd = {eid: held for eid, held in cut.items() if held[1] not in held[3]}
        kept = len(cut) - len(odd)
        if len(cut) < MANY_CUT or kept < MOSTLY_DOUBLED * len(cut):
            continue
        for eid, (entry, answer, whole, doubles) in odd.items():
            if eid in skip or answer in {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}:
                continue
            checked = [len(cells.get(at, ())) > 1 for at in groups.cells(entry)]
            rivals = sorted(w for w in doubles if not any(c and a != b for a, b, c in zip(w, answer, checked)))
            # HUSHHUSH entered HUSHSH: the word is right, and the light that crosses its one wrong letter is not.
            against = {w: list(dict.fromkeys(o for at, a, b in zip(groups.cells(entry), w, answer) if a != b
                                             for o in cells.get(at, ()) if o != eid)) for w in sorted(doubles)}
            near = min(against, key=lambda w: len(against[w]), default=None)
            # RAGGEDY entered RAGEY: a crossing light that is a jumble (DENTATE entered NDEEATT) has the right word in the wrong order.
            redo = {}
            for at, a, b in zip(groups.cells(entry), near or "", answer):
                for o in (o for o in cells.get(at, ()) if a != b and o != eid):
                    source, held = (held_letters(puzzle, dict(given).get(o) or "", normalise) for given in (froms, fill))
                    jumble = a in source and source != held and sorted(source) == sorted(held)
                    redo[o] = (f"jumble {source} another way at {o}, with {a} where they cross" if jumble
                               else f"reparse {o} for another answer")
            problems.append(
                f"{eid}: {answer} does not lose a doubled letter of {whole}, as {kept} of the {len(cut)} {way} answers that lose two "
                f"letters do. " + (f"{', '.join(rivals)} does, and fits every crossing: reparse the alteration so. " if rivals else
                                   f"{near} does, but {' and '.join(against[near])} will not cross it. If the wordplay gives all of "
                                   f"{whole}, {' and '.join(redo.values())}; if not, reparse the clue. " if near else
                                   f"{whole} has no doubled letter, so reparse the clue for another word, and doubt the answers that cross it. ")
                + f'If {answer} is right, keep it and add "notCut": "{answer}" to the entry')
    return problems


#: A preamble that takes one letter out of an answer wherever it occurs ("Letters Latent").
LETTER_LATENT = re.compile(
    r"(?i)\bletters?[- ]latent\b|\b(?:one|a|single|same) letter\b[^.;]{0,90}\b(?:every time|each time|wherever|whenever|"
    r"(?:all|each|every)(?: of)?(?: its| the)? (?:occurrences?|appearances?))"
    r"|\b(?:all|each|every)(?: of)?(?: its| the)? (?:occurrences?|appearances?) of (?:one|a|a single|the same) letter\b")
#: check_latent asks when at least this many answers lose letters, and this share of them one letter throughout.
MANY_LATENT, MOSTLY_LATENT = 8, 0.9


def check_latent(puzzle, fill, froms, rejects=None, skip=()):
    """Answers that lose two different letters, or keep one of the letter they lose, as problems, where the preamble takes out
    one letter wherever it occurs (LETTER_LATENT) and nearly every other answer that loses letters obeys it (TITANS entered
    TTNS, a guess that loses I and A, for a light that is STNS). Over the 1,793 filed puzzles with altered answers, 61 of them
    with such a preamble (1,877 altered answers), it fires on 1, in Listener 4257, whose preamble makes an exception of it. Pages
    with a second rule of cutting (Listener 2975) fall short of the share and are not asked.
    `froms`, entry id -> the answer as clued. `rejects`, entry id -> the answer itself (the fill's "notCut"), lets it stand."""
    if not LETTER_LATENT.search(preamble_grants.stated(puzzle) or ""):
        return []
    cut, froms = {}, dict(froms)
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, whole = (held_letters(puzzle, given.get(eid) or "", normalise) for given in (fill, froms))
        left = iter(whole)
        if answer and len(answer) < len(whole) and all(c in left for c in answer):
            cut[eid] = answer, whole
    odd = {eid: held for eid, held in cut.items() if not any(held[1].replace(c, "") == held[0] for c in set(held[1]))}
    kept = len(cut) - len(odd)
    if len(cut) < MANY_LATENT or kept < MOSTLY_LATENT * len(cut):
        return []
    return [
        f"{eid}: the preamble takes one letter out of an answer wherever it occurs, as {kept} of the {len(cut)} answers that lose "
        f"letters do, but {whole} entered as {answer} loses {' and '.join(sorted(Counter(whole) - Counter(answer)))}"
        + (", and not every one" if len(Counter(whole) - Counter(answer)) == 1 else "") + f". So {whole} is the wrong word, or this "
        f"light is not one of those: reparse the clue for a word that loses one letter, then as one the preamble treats in its other "
        f"way, if it has one, and doubt each letter of {answer} that nothing crosses. If the preamble makes an exception of it, add "
        f'"notCut": "{answer}" to the entry'
        for eid, (answer, whole) in odd.items()
        if eid not in skip and answer not in {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}]


#: A light's printed label that has its answer's letters jumbled: "30 (anag.)", "16 (mixed)".
JUMBLED_LABEL = re.compile(r"(?i)\banag|\bjumbl|\bmixed\b")


def check_jumbled(puzzle, fill, froms, cells, rejects=None):
    """Jumbled lights whose answer may be the wrong word, as problems: the page's label mixes the letters (JUMBLED_LABEL),
    they go in as no word, and changing one unchecked letter makes a listed word that is another listed word's anagram (LAERS,
    from EARLS, for "These never without listeners are", which is LAIRS, from LIARS). Of the 32 lights labelled so in the 460
    Listeners of 1930-50, 17 go in as words, and it fires on 2.
    `froms`, entry id -> the answer as clued. `rejects`, entry id -> the other jumbles (the fill's "notListed"), lets such an
    answer stand."""
    problems, lexicon = [], wordplay._lexicon_words()     # cached
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, whole = held_letters(puzzle, fill.get(eid) or "", normalise), held_letters(puzzle, dict(froms).get(eid) or "", normalise)
        if (not JUMBLED_LABEL.search(str(entry.get("label") or "")) or len(answer) < 4 or len(answer) != entry["length"]
                or not answer.isalpha() or sorted(answer) != sorted(whole) or answer in lexicon or answer in _known_words()):
            continue
        spots = groups.cells(entry)
        near = {w for i, held in enumerate(answer) if len(cells.get(spots[i], ())) < 2
                for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c != held and (w := answer[:i] + c + answer[i + 1:]) in lexicon}
        near -= {held_letters(puzzle, w, normalise) for w in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))}
        sources = {w: sorted(o for o in lexicon if len(o) == len(w) and o != w and sorted(o) == sorted(w)) for w in sorted(near)}
        rivals = {w: words for w, words in sources.items() if words}
        if rivals:
            named = "; ".join(f"{w} (a jumble of {', '.join(words)})" for w, words in rivals.items())
            problems.append(
                f"{eid}: the jumble {answer} is no word, and one unchecked letter away is {named}. Reparse the clue for each "
                f"word in brackets: which does it define, by its meaning and not its spelling? If that is {whole}, keep it and "
                f'add "notListed": "{",".join(rivals)}" to the entry')
    return problems


#: check_unaltered asks when at least this share of a page's answers, or a heading's, give a `from`, and at most this many do not (past that, at most this many that are in no word list).
MOSTLY_ALTERED, FEW_UNALTERED = 0.85, 4


def check_unaltered(puzzle, fill, froms, stand=(), skip=()):
    """The few answers given no `from` on a page that alters nearly all the others, as a problem naming them: each is the
    word entered with no word the clue gives behind it, so it proves no crossing (ANTILES and DEAREST, which are ENSILES from
    ESILES and POOREST from FOREST, held up ADOPT from COPT, which is EPOPT). A light whose number the preamble prints is not
    asked, as it may be the exception, nor is one with no clue of its own.
    Of the 343 puzzles with altered answers and a published or blogged key it fires on 5 (8 of 13,017 answers); of the 1,259
    a model filled, on 38 (77 of 55,204), some of them wrong.
    Where the page as a whole passes, each of its headings (`clueGroups`) is asked alone, as each may have a rule of its own
    (Listener 3265: SOLES, which is SOLER from SOLERA, among 27 lights "topped and tailed" beside 19 of "normal clues"). Of
    the 21 puzzles with headings and altered answers in 45 Listener years (956 answers) that fires on one, for DOR there,
    which has no parse.
    Where more than FEW_UNALTERED have no `from`, only those in no word list are asked: the others may be words the alteration
    leaves alone (Listener 962, each answer's letters in alphabetical order: BELL, AIL and three more hid AGGGO, a crossing fit
    for MAGOG). In the Listener and Genius files that adds 2 of the 249 puzzles with a key (2 of 10,616 answers), and 3 of the 1,271 a model filled.
    `stand`: the entry ids the fill says go in as clued (its "notAltered")."""
    held = {entry_id(e): e for e in puzzle["entries"] if fill.get(entry_id(e)) and entry_id(e) not in skip}
    return _few_unaltered(puzzle, fill, froms, stand, held, "here") or [
        said for group in puzzle.get("clueGroups") or ()
        for said in _few_unaltered(puzzle, fill, froms, stand, {eid: held[eid] for eid in group.get("lights") or () if eid in held},
                                   f"under {group['heading']!r}" if group.get("heading") else "in its list of clues")]


def _few_unaltered(puzzle, fill, froms, stand, held, where):
    """check_unaltered of the lights `held`, {entry id: entry}, which the page has `where`."""
    bare = [eid for eid in held if not dict(froms).get(eid)]
    changed = len(held) - len(bare)
    if changed < MOSTLY_ALTERED * len(held):
        return []
    if len(bare) > FEW_UNALTERED:
        bare = [eid for eid in bare if (word := held_letters(puzzle, fill[eid], normalise)) not in wordplay._lexicon_words()
                and word not in _known_words()]
        if len(bare) > FEW_UNALTERED:
            return []
    named = set(re.findall(r"\d+", puzzle.get("preamble") or ""))
    asked = [eid for eid in bare if eid not in stand and str(held[eid]["number"]) not in named and not held[eid].get("group")
             and re.search(r"[^\W\d_]", held[eid]["clue"].get("text") or "") and "preamble" not in held[eid]["clue"]["text"].lower()]
    if not asked:
        return []
    return [f"{', '.join(f'{eid} {fill[eid]}' for eid in asked)}: no \"from\", though {changed} of the {len(held)} answers "
            f"{where} are altered before entry, so nothing shows that the clue gives what is entered, and a crossing with it proves "
            f"nothing. Reparse each: what word do its definition and wordplay give, and does the alteration the others take turn that "
            f"into these letters? If so add that word as \"from\"; if not, the answer is wrong, and so may be those that cross it: try "
            f"their other alterations too. If the preamble does leave one as clued, or its alteration changes nothing, add "
            f"\"notAltered\": true to it"]


#: check_same_letters asks when at least this many answers are altered and MOSTLY_ALTERED of them keep their own letters.
MANY_ALTERED = 10


def check_same_letters(puzzle, fill, froms, stand=(), skip=()):
    """Answers that swap a letter of their `from` for another, on a page whose altered answers nearly all go in as their own
    letters in another order, as problems: AGGGO from MAGOG, which the crossings take as AMGGO, where fill_alterations reads a
    substitution (Listener 962). One that is longer or shorter is not asked.
    In the Listener and Genius files it fires on none of the 53 such pages with a key (1,138 altered answers), and on 3 of the 266 a model filled.
    `stand`: the entry ids the fill says go in as clued (its "notAltered"). `skip`: those not asked."""
    pairs = {eid: (held_letters(puzzle, whole, normalise), held_letters(puzzle, fill[eid], normalise))
             for eid, whole in dict(froms).items() if whole and fill.get(eid) and eid not in skip}
    pairs = {eid: (whole, entered) for eid, (whole, entered) in pairs.items() if whole != entered}
    kept = sum(sorted(whole) == sorted(entered) for whole, entered in pairs.values())
    if len(pairs) < MANY_ALTERED or kept < MOSTLY_ALTERED * len(pairs):
        return []
    return [f"{eid}: {entered} is no rearrangement of {whole}, which lacks its {'/'.join(sorted((Counter(entered) - Counter(whole)).elements()))}, "
            f"though {kept} of the {len(pairs)} altered answers here keep their own letters. If {whole} is what the clue gives, enter its own "
            f"letters, even out of the order the preamble asks if the crossings force that, as the setter may have slipped; if they "
            f"cannot be made to fit, reparse this clue and those that cross it. If the preamble does change a letter here, add "
            f"\"notAltered\": true to the entry"
            for eid, (whole, entered) in pairs.items()
            if eid not in stand and len(whole) == len(entered) and sorted(whole) != sorted(entered)]


#: A preamble that says some answers go in as anagrams: "In one space an anagram is required", "Ten answers must be jumbled".
#: A clue that holds a jumble of its answer is another device, so the words must be of what is entered.
_SOME = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+|all|some|several)"
JUMBLES_PROMISED = re.compile(
    rf"(?i)\bin {_SOME} (?:spaces?|lights?|entr(?:y|ies)|cases?),? (?:an )?anagrams? (?:is|are|must be) (?:required|needed|entered)\b"
    rf"|\b{_SOME}(?: of the)?(?: (?:other|across|down|grid|remaining))* (?:answers?|lights?|entr(?:y|ies)|solutions?) "
    r"(?:must be|should be|are to be|is to be|have to be|has to be) (?:entered )?(?:in |as )?(?:an? )?(?:anagram|jumble)")


def check_promised(puzzle, froms, stand=()):
    """A fill that alters no answer though the preamble says some go in as anagrams (JUMBLES_PROMISED), as a problem: the light
    meant was forced from its crossings (ROTULE for "Lozenge containing 18 ingredients", which is TROCHE entered as ROTCHE).
    `stand`: the entry ids the fill says go in as clued (its "notAltered"); any one lets the fill stand."""
    text = preamble_grants.stated(puzzle) or ""
    said = JUMBLES_PROMISED.search(text) or stirred_lights.STATED.search(text)
    if not said or stand or any(dict(froms).values()):
        return []
    return [f"the preamble says {said[0]!r}, but no answer gives a \"from\", so none goes in as an anagram. Find the light meant: "
            f"begin with the answers whose clue you could not parse in full. Which word means the definition but does not fit the "
            f"crossings, and do its letters in another order fit them? Enter those letters as \"answer\" and that word as \"from\". If "
            f"the preamble means something else, add \"notAltered\": true to one entry"]


#: A clue whose bracket says its own light goes in as a jumble: "A peony (letters mixed).", "(mixed) Interesting." A bare
#: "(mixed)" after the words may be an anagram indicator, and "(11 with mixed 40)" is of other lights, so neither counts.
LETTERS_MIXED = re.compile(r"(?i)\(\s*(?:the )?letters (?:mixed|jumbled|scrambled)\b[^()]*\)|^\s*\((?:mixed|jumbled)\b[^()]*\)")


def check_said_mixed(puzzle, fill, froms, stand=(), skip=()):
    """Answers given no `from` where the clue says the letters are mixed (LETTERS_MIXED) and they go in as no listed word, as
    problems: nothing shows they are a jumble of anything (ONSILEIU for "A peony (letters mixed)", which is ONSELEIN, from
    SELENION; its wrong I and the one in ABICICRA held each other up). In the Listeners of 1930-39 it fires on none of the 8 such
    answers the paper's key gives, each of which has its `from`, and on 3 of the 4 a model filled, which have none.
    Nor may one hold a letter its `from` lacks (ONSILEIU from SELENION, which fill_alterations reads as a substitution), unless
    the bracket adds one: this fires on none of the 9 in the Listeners that have a `from`.
    `stand`: the entry ids the fill says go in as clued (its "notAltered"). `skip`: those not asked."""
    problems = []
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer = held_letters(puzzle, fill.get(eid) or "", normalise)
        said = LETTERS_MIXED.search(entry["clue"].get("text") or "")
        if not said or not answer or eid in stand or eid in skip:
            continue
        if whole := held_letters(puzzle, dict(froms).get(eid) or "", normalise):
            over = "".join(sorted((Counter(answer) - Counter(whole)).elements()))
            if over and not re.search(r"(?i)\b(?:add|extra)", said[0]):
                problems.append(
                    f"{eid}: the clue says {said[0]!r}, but {answer} is no jumble of {whole}, which lacks its {'/'.join(over)}. If {whole} "
                    f"is what the rest of the clue defines, jumble its own letters and reparse the crossing answers that refuse them; "
                    f"if not, find the word that has these letters. If the clue means something else, add \"notAltered\": true to the entry")
        elif answer not in wordplay._lexicon_words():
            problems.append(
                f"{eid}: the clue says {said[0]!r}, but {answer} gives no \"from\", so nothing shows it is a jumble of a word. Which word "
                f"does the rest of the clue define, and has it just these letters, less any the clue says are missing? If so add it as "
                f"\"from\". If no word has them, a crossing letter is wrong: find the word first, then reparse the crossing answers whose "
                f"letters it lacks. If the clue means something else, add \"notAltered\": true to the entry")
    return problems


#: check_extra_letter asks when at least this many of a direction's altered answers are in no word list, and this share of
#: them are a listed word and one letter more.
MANY_UNLISTED, MOSTLY_EXTRA = 10, 0.85


def check_extra_letter(puzzle, fill, froms, rejects=None, skip=()):
    """Answers that break the rule their fellows keep, as problems: on a page whose clues give the word defined and one letter
    more, nearly every unlisted answer `froms` of a direction is a listed word once a letter is taken out, and each that is not
    is asked (NOTHERE for "...not in this place either", which is OUTHERE: OUTHER, either, and an E).
    Of 2,421 Listener and Genius puzzles three have such a page, and it fires on 3 of 30,166 correct altered answers, one on each.
    `rejects`, entry id -> the answer itself (the fill's "notListed"), lets it stand."""
    lexicon, problems = wordplay._lexicon_words(), []
    for way in ("across", "down"):
        odd = {}
        for eid, given in dict(froms).items():
            word = held_letters(puzzle, given or "", normalise)
            if word and eid.endswith("-" + way) and word not in lexicon and word != held_letters(puzzle, fill.get(eid) or "", normalise):
                odd[eid] = word
        bare = {eid: word for eid, word in odd.items() if not any(word[:i] + word[i + 1:] in lexicon for i in range(len(word)))}
        kept = len(odd) - len(bare)
        if len(odd) < MANY_UNLISTED or kept < MOSTLY_EXTRA * len(odd):
            continue
        problems += [
            f"{eid}: {word} is no listed word, nor is it one with any single letter taken out, as {kept} of the {len(odd)} unlisted "
            f"{way} answers are. Reparse the clue: its wordplay should give the word defined, perhaps an old or dialect one, and one "
            f"letter more, so which word is left, and does the definition mean it? Doubt the answers that cross it too. If {word} "
            f'is right, keep it and add "notListed": "{word}" to the entry'
            for eid, word in bare.items()
            if eid not in skip and word not in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))]
    return problems


#: check_rows_read asks when at least this share of a page's answers go in as jumbles, and at least this many words of at
#: least this many letters run on from light to light.
MOSTLY_JUMBLED, TEXT_WORDS, TEXT_LETTERS = 0.5, 3, 7


def check_rows_read(puzzle, fill, froms, cells, read=()):
    """A page of jumbles whose filled rows, or columns, read on as a text, as a problem that prints it: a jumble may put its
    unchecked letters in any order, and take O for 0, and only the text settles them (STATITS for STATIST before ICSPL, and
    EISTRB6 for E1STRB6 in "AT LEAST 220 X 110 MM", Listener 3507).
    A jumble also reorders to agree with a wrong answer that crosses it, so the break may be that answer's (NRLAE and FARLO for
    NALRE and FORLA, in "PERSONAL RECORD FOR LAST YEAR", to suit CROWS, a guess, for CAAWS).
    `froms`, entry id -> the answer as clued. `read`: the entry ids that say the text was read ("rowsRead"); any one lets
    the fill stand."""
    froms, said = dict(froms), []
    words = {eid: (held_letters(puzzle, froms.get(eid) or "", normalise), as_held(puzzle, fill.get(eid) or ""))
             for eid in map(entry_id, puzzle["entries"])}
    jumbled = {eid for eid, (whole, held) in words.items() if whole and whole != held
               and (sorted(whole) == sorted(held) or re.search("[0-9]", held))}
    if (read or len(jumbled) < MOSTLY_JUMBLED * len(words)
            or not any(len(held) == 1 and set(held) <= jumbled for held in cells.values())):
        return []
    lexicon = wordplay._lexicon_words()     # cached
    for way, name in (("across", "rows"), ("down", "columns")):
        # Each letter in reading order, with the light of this direction that holds it, or its square when none does.
        order = [(ch, next((eid for eid in cells[at] if eid.endswith("-" + way)), at))
                 for at in sorted(cells, key=lambda c: (c[1], c[0]) if way == "across" else c)
                 for ch in next(iter(cells[at].values()))]
        text = "".join(ch for ch, _ in order)
        found = {text[i:j] for i in range(len(text)) for j in range(i + TEXT_LETTERS, min(i + 15, len(text)) + 1)
                 if text[i:j] in lexicon and len({light for _, light in order[i:j]}) > 1}
        found = sorted(w for w in found if not any(w != o and w in o for o in found))
        if len(found) >= TEXT_WORDS:
            said.append(
                f"the {name} read on from light to light as a text, with {', '.join(found)} in it: {text}. Read it all through. Where it "
                f"breaks off, put the letters of the jumble there in the order the text wants. If that moves a letter another answer "
                f"crosses, rejumble that answer to take it, or, if it has no such letter, it is the wrong word: reparse its clue for "
                f"one with the letters the text gives it. If no order reads, reparse the clue of the jumble itself. Where the text "
                f"has a number, enter 1 and 0, not I and O. Once it all reads, or if it is no text, add "
                f'"rowsRead": true to one entry')
    return said


#: A sentence of a preamble on the one letter it adds or changes in an answer, and its saying that this letter is checked.
ONE_LETTER = re.compile(r"(?i)\bmisprint|\b(?:extra|added|superfluous) letter|\bletter\b[^.;]{0,30}\b(?:added|encoded|changed|altered)\b")
NEVER_UNCHECKED = re.compile(r"(?i)\b(?:never|not)\b[^.;]{0,25}\bunchecked\b|\b(?:always|all|each|every)\b[^.;]{0,40}\bchecked\b")


def check_letter_checked(puzzle, fill, froms, cells, rejects=None, skip=()):
    """Altered answers whose added or changed letter no other answer crosses, as problems, where the preamble says it is never
    unchecked (DRZO, a jumble of RZOD, which is ROD and an extra Z, for "Shoot right cow dead": it is DROZ, and the O that
    crossed it was a wrong answer's). The letter is the one misprinted, the one put in, or in a jumble the one whose loss
    leaves a listed word; where it may be any of several, all have to be unchecked.
    `froms`, entry id -> the answer as clued. `rejects`, entry id -> the answer itself (the fill's "notListed"), lets it stand."""
    said = re.split(r"[.;](?:\s|$)", puzzle.get("preamble") or "")
    if not any(ONE_LETTER.search(s) and NEVER_UNCHECKED.search(s) for s in said):
        return []
    problems, lexicon, froms = [], wordplay._lexicon_words(), dict(froms)
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        answer, whole = (held_letters(puzzle, given.get(eid) or "", normalise) for given in (fill, froms))
        if eid in skip or not whole or whole == answer or len(answer) != entry["length"]:
            continue
        less = lambda word, i: word[:i] + word[i + 1:]
        if len(answer) == len(whole) + 1:
            at = [i for i in range(len(answer)) if less(answer, i) == whole]
        elif len(answer) == len(whole) and sum(a != b for a, b in zip(answer, whole)) == 1:
            at = [i for i, (a, b) in enumerate(zip(answer, whole)) if a != b]
        elif sorted(answer) == sorted(whole) and whole not in lexicon:
            extra = {c for i, c in enumerate(whole) if less(whole, i) in lexicon}
            at = [i for i, c in enumerate(answer) if c in extra]
        else:
            continue
        spots = groups.cells(entry)
        if (not at or any(len(cells.get(spots[i], ())) > 1 for i in at)
                or answer in re.split(r"[,/]", str((rejects or {}).get(eid) or ""))):
            continue
        named = "/".join(sorted({answer[i] for i in at}))
        problems.append(
            f"{eid}: the preamble says the letter added or changed is never unchecked, but in {answer}, from {whole}, it is {named}, "
            f"in a square nothing crosses. If the wordplay gives all of {whole}, enter it with {named} where another answer "
            f"crosses, and reparse the answer that will not take it there, as that one is wrong; if not, reparse this clue. If "
            f'{answer} is right, keep it and add "notListed": "{answer}" to the entry')
    return problems


def check_method(froms, rejects=None):
    """Answers that may be no word, on a page that enters two letters alike (entry_method), as problems: the word lists have not
    the answer `froms` gives, and have one that goes in just as it does, so no crossing tells them apart. `rejects`: check_listed's."""
    listed, known = wordplay._lexicon_words(), _known_words()
    return [f"{eid}: no word list here has {word}, and {', '.join(rivals)} is entered just as it is. Reparse the clue: if {word} is a real "
            f'word or name that it gives, keep it and add "notListed": "{",".join(rivals)}" to the entry'
            for eid, word in dict(froms).items() if word not in listed and word not in known
            and (rivals := entry_method.rivals(word, listed)) and set(rivals) - set(re.split(r"[,/]", str((rejects or {}).get(eid) or "")))]


def fill_problems(puzzle, fill, defs, asked=None, froms=(), deferred=None, kept=None, claims=None, aside=None, unsolved=()):
    """The checks an answer passes before it is filed, whoever gives it (a solve's fill, or a hint that answers a
    light sent back: file_reopened): (cells, crossings, the problems of the grid and the answers, the refusals of
    check_definitions, the entry ids refused for a mid-clue definition, the answerTypos accepted). check_sources is the caller's, asked
    once none of these is left, as it reads the blogs.

    `asked`: the entry ids this run answers, None for all. The grid is judged whole either way; the checks that
    read one clue against its own answer pass over the others, whose answers passed them when they were filed.
    `kept`: the fill's own words for an answer these checks doubt, {"notHidden" | "notSwap" | "notCompound" |
    "notCharade" | "notSound" | "notListed" | "notCut" | "notPhrase" | "notJoined": {entry id: words}}, its "answerIsThis" (this_clue.KEY), its "removedWord" and its "guess".
    `claims`: the run's entries as it gave them, for the answerTypo among them (answer_typos). `aside`: the lights
    to leave blank, their held answer not asked of the fill; a claim may add to it. `unsolved`: the lights the fill leaves
    blank itself (unsolved_lights).
    """
    if unsolved:
        asked = (set(asked) if asked is not None else {entry_id(e) for e in puzzle["entries"]}) - set(unsolved)
    aside = {} if aside is None else aside
    typos, typo_problems = answer_typos(puzzle, claims, fill, aside=aside) if claims else ({}, [])
    cells, crossings, problems = check_fill(puzzle, fill, unsolved)
    # The grid before the fill: a fill that agrees with an incoherent grid has
    # agreed with nothing, so nothing may be written into one.
    rest = (check_writeup(puzzle) + check_geometry(puzzle) + problems + check_off_grid(puzzle, fill, froms)
            + check_unclued(puzzle, fill, cells))
    middle = []
    # An altered light is judged by the answer its clue gives, not by the letters entered.
    refused = check_definitions(puzzle, defs, middle, deferred, {**fill, **dict(froms)}, asked, froms,
                                (kept or {}).get(this_clue.KEY), (kept or {}).get("removedWord"))
    rest += check_printed(puzzle, fill, [*typos, *aside]) + check_filed(puzzle, fill)
    if full_squares.KEY in puzzle and not problems:
        rest += full_squares.problems({**puzzle, "entries": [with_split(puzzle, e, fill[entry_id(e)])
                                                             for e in puzzle["entries"]]})
    if entry_method.stated(puzzle):
        rest += check_method(froms, (kept or {}).get("notListed"))
    if froms:
        rest += check_cut(puzzle, fill, froms, cells, (kept or {}).get("notCut"))
        rest += check_doubled(puzzle, fill, froms, cells, (kept or {}).get("notCut"),
                              () if asked is None else {entry_id(e) for e in puzzle["entries"]} - set(asked))
        rest += check_latent(puzzle, fill, froms, (kept or {}).get("notCut"),
                             () if asked is None else {entry_id(e) for e in puzzle["entries"]} - set(asked))
        rest += check_jumbled(puzzle, fill, froms, cells, (kept or {}).get("notListed"))
        rest += check_extra_letter(puzzle, fill, froms, (kept or {}).get("notListed"),
                                   () if asked is None else {entry_id(e) for e in puzzle["entries"]} - set(asked))
        rest += check_letter_checked(puzzle, fill, froms, cells, (kept or {}).get("notListed"),
                                     () if asked is None else {entry_id(e) for e in puzzle["entries"]} - set(asked))
    # A wrongly numbered clue's answer is not tested against the words printed at its own number, nor is one whose clue
    # belongs as a whole to another entry.
    settled = {*provenance.printed_answers(puzzle), *preamble_grants.misnumbered(puzzle),
               *(entry_id(e) for e in puzzle["entries"] if misplaced_definitions(puzzle, entry_id(e)))}
    if asked is not None:
        settled |= {entry_id(e) for e in puzzle["entries"]} - set(asked)
    known = settled | set(dict(froms))   # nor is an altered light's, but by check_spelt, which reads its clue's own answer
    kept = kept or {}
    full = full_squares.unchecked(puzzle)   # no crossing agrees there, so none checks a letter
    agreed = {cell: at for cell, at in cells.items() if cell not in full}
    rest += check_hidden(puzzle, fill, defs, agreed, kept.get("notHidden"), known, cells)
    rest += check_unchecked(puzzle, fill, cells, kept.get("notPhrase"), {
        *provenance.printed_answers(puzzle), *({entry_id(e) for e in puzzle["entries"]} - set(asked) if asked is not None else ())})
    rest += check_replaced(puzzle, fill, defs, agreed, kept.get("notSwap"), known)
    rest += check_gap_ending(puzzle, fill, kept.get("notJoined"), known)
    rest += check_anagram(puzzle, fill, defs, agreed, kept.get("notCompound"), known)
    rest += check_charade(puzzle, fill, defs, agreed, kept.get("notCharade"), known)
    rest += check_sound(puzzle, fill, defs, agreed, kept.get("notSound"), known)
    rest += check_tense(puzzle, fill, defs, agreed, kept.get("notSwap"), known)
    rest += check_listed(puzzle, fill, agreed, kept.get("notListed"), known, undefined_cells(puzzle, defs, agreed, settled))
    rest += check_one_word(puzzle, fill, kept.get("notListed"), known)
    rest += check_joined(puzzle, fill, agreed, kept.get("notListed"), known)
    rest += check_spelt(puzzle, fill, defs, froms, agreed, kept.get("notListed"), settled)
    rest += check_turned(puzzle, fill, defs, froms, kept.get("notListed"), settled)
    rest += check_backwards(puzzle, fill, defs, agreed, kept.get("notListed"), known)
    rest += check_propped(puzzle, fill, defs, agreed, kept.get("notListed"), known)
    rest += check_mixed(puzzle, fill, froms, agreed, kept.get("notListed"), settled - set(unsolved), unsolved,
                        kept.get("guess") or ())
    return cells, crossings, rest + typo_problems, refused, middle, typos


#: Why a light sent back is left to a solve of its own: a bag's hints did not answer it (reopen_answers.py --alone).
ALONE_WHY = "a bag of clues did not answer this light, so it is solved by itself"


def reopened_lights(puzzle):
    """The blank lights of a model's grid that a hint may answer (file_reopened), so that a bag may take the puzzle
    (clue_bag.due_clues): every one was sent back to be solved again (solutions.reopened) and stands alone. [] when
    any blank light is another kind, is linked, altered or shared by two answers, or is marked for a solve of its own (ALONE_WHY)."""
    if (provenance.solution_origin_from_file(puzzle) != "model" or provenance.model_partial(puzzle)
            or puzzle.get("awaitsPreamble")):
        return []
    sent = provenance.solution_detail(puzzle).get("reopened") or {}
    blank = [e for e in puzzle["entries"] if not e.get("solution")]
    if any(entry_id(e) not in sent or e.get("alteration") or groups.shares_light(e) or len(e.get("group") or []) > 1 or withheld_recorded(e)
           or SEE_CLUE.match(e["clue"].get("text", "")) for e in blank):
        return []
    return [entry_id(e) for e in blank]


def file_reopened(puzzle, hints, again=()):
    """Answer, in place, the blank lights of reopened_lights(puzzle) from the hints of a run (`hints`, entry id ->
    the model's shape, its `answer` the light's): (the entry ids answered, why none was). An answer is filed only
    if a solve giving it would be (fill_problems, check_sources), all the blank lights together or none.
    `again`: lights an earlier check of the same run answered. They are blanked and judged as if it had not."""
    for entry in puzzle["entries"]:
        if entry_id(entry) in again:
            entry.pop("solution", None)
            entry.pop("annotation", None)
    lights = reopened_lights(puzzle)
    given = {eid: hints[eid] for eid in lights if isinstance(hints.get(eid), dict)}
    if not given:
        return [], []
    said = {}
    for eid, hint in given.items():
        raw = hint.get("def")
        said[eid] = [re.sub(r"#\d+$", "", str(d.get("text") if isinstance(d, dict) else d))
                     for d in (raw if isinstance(raw, list) else [raw]) if d]
        if any(hint.get(k) for k in ("alteration", "wordplaySource", "definitionSource")):
            return [], [f"{eid}: a light sent back is answered here only from its own clue, unaltered"]
    fill = {entry_id(e): full_squares.as_filled(puzzle, e) for e in puzzle["entries"]}
    fill.update({cid: item.get("solution") for cid, item in groups.off_grid(puzzle)})
    fill.update({eid: as_held(puzzle, hint.get("answer") or "") for eid, hint in given.items()})
    _, _, rest, refused, _, _ = fill_problems(puzzle, fill, {eid: d[0] for eid, d in said.items() if d}, asked=lights)
    problems = rest + refused
    for eid, defs in said.items():      # a double definition's others
        for d in defs[1:]:
            problems += check_definitions(puzzle, {eid: d}, answers=fill, asked=[eid])
    problems = problems or check_sources(puzzle, fill)
    if problems:
        return [], problems
    for entry in puzzle["entries"]:
        if entry_id(entry) in given:
            entry["solution"] = fill[entry_id(entry)]
    return lights, []


#: The line the applier prints when it filed a clues-only fill with definitions left blank for an unread
#: preamble (check_definitions `deferred`): tools/puzzle_worker.sh worker_apply reads the preamble then.
UNREAD_NOTE = "left to the preamble's reading:"


#: A solve is filed with a light left blank (solutions.partial) only when its sole refusals are
#: definitions in the middle of a clue, and at most this many lights: one or two is a single parse
#: slip, where a fill that is wrong throughout breaks many definitions, crossings or lengths.
MAX_PARTIAL = 2
PARTIAL_WHY = "the solve's definition for this light sits mid-clue, so its answer is not filed"
#: A fill sets aside at most this many held answers (answer_typos): more is a grid read wrong, not a word.
MAX_SET_ASIDE = 2
SET_ASIDE_WHY = ("the answer read off the scan for this light is wrong, and a solve cannot prove what was "
                 "printed, so none is filed")


#: What a run is told of a light left blank for a mid-clue definition: a setter may print one, and wordplay that takes
#: every clue word proves the answer where the definition's place cannot (hint_proves, file_proven). Untold, runs
#: withheld the hint for the solve's own refusal, and answers they had worked out in full stayed blank.
PROVE_IT = ('Annotate it with the others, giving "answer" and that definition: the answer is filed when the hint\'s '
            "wordplay spells it out of the clue's other words. Withhold it only if no wordplay does.")


def prove_altered(puzzle, raw, fill, froms, mid):
    """What PROVE_IT adds for the lights of `mid` that the preamble alters: the hint's `answer` is the letters entered, and
    it carries the alteration, which the file does not hold for a blank light (Listener 2000: ROSE-RED, entered OSEED)."""
    changed = [eid for eid in mid if froms.get(eid)]
    if not changed:
        return ""
    made, _ = fill_alterations(puzzle, raw, fill, froms, set(fill) - set(changed))
    return "".join(f' {eid} is altered before entry: its hint gives "answer": "{as_held(puzzle, fill[eid])}" and '
                   f'"alteration": {json.dumps(made[eid], ensure_ascii=False)}, and its wordplay builds '
                   f'{as_held(puzzle, fill[eid]) if made[eid].get("builds") else made[eid]["from"]}.'
                   + (f' The preamble says so of some clues only: if this one builds {made[eid]["from"]}, leave "builds" out.'
                      if made[eid].get("builds") and builds_either(puzzle, eid) else "")
                   for eid in changed if made.get(eid))


#: unproved_crossings names at most this many other words for one answer.
MAX_NAMED = 6


def unproved_crossings(puzzle, fill, froms, cells, mid):
    """What a run is told of the answers that cross a light of `mid`, left blank for a mid-clue definition: its answer is not
    filed, so its letter there proves nothing, yet check_fill counted the square as agreed (TRIE, from TRIER, held up by the
    answer refused at 49-across, which is TRIO, from TRIOR: "Juror and what he does, we hear, with state participation").
    Each is named whose letter in such a square, changed, makes another listed word, entered by the same alteration; "" when
    none is. It is said where the run is told to mend the light anyway, and refuses nothing. An answer the paper printed is not doubted."""
    lexicon, froms, said = wordplay._lexicon_words(), dict(froms), []
    sure = {*mid, *provenance.printed_answers(puzzle)}
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        entered = held_letters(puzzle, fill.get(eid) or "", normalise)
        if eid in sure or entry.get("group") or not entered.isalpha() or len(entered) != entry["length"]:
            continue
        whole, rivals = held_letters(puzzle, froms.get(eid) or "", normalise) or entered, []
        # A square another light crosses too is still checked.
        loose = [i for i, at in enumerate(groups.cells(entry)) if (others := cells.get(at, {}).keys() - {eid}) and others <= set(mid)]
        steps = (altered(puzzle, eid, whole, entered)[0] or {}).get("steps") if whole != entered and loose else None
        for i, c in itertools.product(loose, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            laid = entered[:i] + c + entered[i + 1:]
            if c == entered[i]:
                continue
            if whole == entered:
                rivals += [laid] if laid in lexicon else []
                continue
            words = [whole[:at] + c + whole[at + 1:] for at, held in enumerate(whole) if held == entered[i]]
            rivals += [f"{laid} from {w}" for w in dict.fromkeys(words)
                       if w in lexicon and steps and (altered(puzzle, eid, w, laid)[0] or {}).get("steps") == steps]
        if rivals:
            said.append(f"{eid} {entered}{f' from {whole}' if whole != entered else ''} (or {', '.join(rivals[:MAX_NAMED])}"
                        f"{' or others' if len(rivals) > MAX_NAMED else ''})")
    return (f" The refused answer's letters prove nothing where it crosses {'; '.join(said)}. Reparse each of these without that "
            f"letter: the right word is the one whose wordplay uses every word of its clue.") if said else ""


def partial_plan(puzzle, rest, refused, middle):
    """The entry ids of the lights to leave blank: `middle` when every other check passed (`rest`
    is empty) and every refusal of check_definitions is a mid-clue definition, of 1 to MAX_PARTIAL
    lights that are entries of the grid and leave most of the puzzle answered; else []. A retry (a file that
    has such lights already) leaves only some of the same ones blank, never as many and never another."""
    ids = {entry_id(e) for e in puzzle["entries"]}
    left = sorted(set(middle))
    if (rest or len(refused) != len(middle) or not 1 <= len(left) <= MAX_PARTIAL
            or not set(left) <= ids or len(left) * 4 > len(puzzle["entries"])):
        return []
    blank = provenance.model_partial(puzzle)
    return left if not blank or set(left) < set(blank) else []


def unsolved_lights(puzzle, raw, squares=()):
    """({entry id: why} of the lights the fill `raw` says nobody could solve, problems). A person files them, giving
    {"unsolved": "why"} in place of the answer (Listener 3367's 29-down): the rest passes every check and is filed, and the
    light stays blank and withheld for that reason, as one of a partial_plan does and under its limits. A run may not: it
    gives its best answer, which the checks judge, or withdraws."""
    given = {eid: v["unsolved"] for eid, v in raw.items() if isinstance(v, dict) and "unsolved" in v}
    if not given:
        return {}, []
    by_id, blank = {entry_id(e): e for e in puzzle["entries"]}, provenance.model_partial(puzzle)
    said = ", ".join(sorted(given))
    problems = [f"{eid}: `unsolved` is one sentence saying why, with no answer beside it, on a light with a clue of its own"
                for eid, why in sorted(given.items())
                if not (isinstance(why, str) and why.strip()) or raw[eid].get("answer") or eid not in by_id
                or not by_id[eid]["clue"].get("text") or by_id[eid].get("group")]
    if os.environ.get("CT_TASK_PUZZLE"):
        problems.append(f"{said}: only a person files a light as `unsolved`: give the answer that fits best")
    if len(given) > MAX_PARTIAL or len(given) * 4 > len(by_id):
        problems.append(f"{said}: at most {MAX_PARTIAL} lights, and a quarter of the puzzle, may be left `unsolved`")
    if blank and not set(given) < set(blank):
        problems.append(f"{said}: a retry leaves only some of the lights an earlier solve left blank ({', '.join(blank)})")
    if squares or any(by_id[i].get("solution") for i in given if i in by_id):
        problems.append(f"{said}: `unsolved` goes with no squares of several letters found by the fill, and on no light answered already")
    return given, problems


#: What a preamble says of the answers for each op a stated step may be (altered): its own words, printed or reported.
#: An `insertion` in a square that takes several letters goes by the `fullSquares` grant instead.
STEP_WORDS = {op: re.compile(rf"(?i)\b(?:{words})") for op, words in {
    "anagram": r"anagram|jumbl|(?:letters|words|answers) (?:are )?mixed\b|mixed (?:and \w+ )?(?:letters|words|answers)\b|re-?arrang|scrambl|shuffl|permut|residue\b[\w ]{0,20}\bform(?:s|ed|ing)? (?:a )?new word"
               r"|(?:(?:form|mak|spell)\w*\W+(?:the |an? |each |every |another )?(?:light|word|entry|answer)s?\b[\w ]{0,20}"
               r"|(?:light|word|entry|answer)s? (?:is |are |being |to be |must be )?(?:formed|made|spelt)(?: up)? )"
               r"\b(?:from|of|with|using|out of) (?:the |its |their )?(?:remaining|other|residual) letters\b(?![^.;]{0,20}\border\b)",
    "substitution": r"misprint|substitut|(?:letters?|one) (?:is |are |to be |must be )?(?:changed|altered|replaced)|(?:chang|alter|replac)\w* (?:of )?(?:a|one|each|any|the)\b[\w ]{0,20}\bletter",
    "reversal": r"revers|backward",
    "move": r"mov(?:e|es|ed|ing)\b|cycl|transpos",
    "deletion": r"letters? (?:is |are )?missing\b|omit|omission|remov|delet|drop|discard|swallow|los(?:e|es|ing|t)\b|do(?:es)? not occupy (?:cells|squares)\b",
    "insertion": r"insert|extra letter|\badd(?:s|ed|ing)? (?:a|an|one|the)\b[\w ]{0,20}\bletter|letters? (?:is |are |to be |must be )?added"
                 r"|followed by (?:(?:a|one|two|three) )?dummy letters?\b",
}.items()}


def step_stated(puzzle, op, before, after, split, eid=None):
    """Whether the preamble, or the label the page prints on the light `eid` ("36 rev. and 2 letters transposed", Listener 49), has an answer altered by `op` as a step of several: in its words (STEP_WORDS), a misprint being
    one letter changed, or, for an `insertion`, by its grant that a square takes several letters, where the answer's
    cut `split` ends the step with the new letters beside another in one square."""
    if op == "insertion" and full_squares.granted(puzzle) and split:
        parts = split.split("/")
        if after == "".join(parts) and any(len(p) > 1 and before == "".join([*parts[:i], p[:a] + p[b:], *parts[i + 1:]])
                                           for i, p in enumerate(parts) for a in range(len(p)) for b in range(a + 1, len(p) + 1)
                                           if b - a < len(p)):
            return True
    if op == "substitution" and sum(a != b for a, b in zip(before, after)) != 1:
        return False
    label = next((str(e.get("label") or "") for e in puzzle.get("entries") or [] if entry_id(e) == eid), "")
    return op in STEP_WORDS and any(STEP_WORDS[op].search(said) for said in (preamble_grants.stated(puzzle), label))


def removed_and_jumbled(puzzle, frm, entered, allowed):
    """The two steps that take one letter out of the answer `frm` and rearrange the rest into `entered`, where the preamble
    states both (Listener 3830: HARPIST, less its R, is ASHPIT), or None. Which letter goes is no choice: it is the one
    `entered` lacks."""
    gone = "".join((Counter(frm) - Counter(entered)).elements())
    if len(gone) != 1 or len(frm) != len(entered) + 1 or not {"deletion", "anagram"} <= set(allowed):
        return None
    left = frm.replace(gone, "", 1)
    if not (step_stated(puzzle, "deletion", frm, left, None) and step_stated(puzzle, "anagram", left, entered, None)):
        return None
    return [{"op": "deletion", "gives": left}, {"op": "anagram"}]


#: A preamble whose answers run on past the space they are entered in, aslant through the grid (Listener 3860: "overrun — the
#: remainder bending at 45 degrees").
OVERRUNS = re.compile(r"(?i)\boverr[ua]n(?:s|ning)?\b[^.]*\b(?:45\s*(?:degrees|°)|diagonal)")


def runs_on(squares, letters, rest):
    """How many of the letters `rest` stand, one after another, in the squares aslant of the end of `squares`, going on the
    way they go: the better of the two slants. `letters`: {square: its letter in the whole fill}."""
    (ax, ay), (x, y) = squares[-2:]
    best = 0
    for sx, sy in ((x - ax or side, y - ay or side) for side in (1, -1)):
        n = 0
        while n < len(rest) and letters.get((x + (n + 1) * sx, y + (n + 1) * sy)) == rest[n]:
            n += 1
        best = max(best, n)
    return best


def overrun(puzzle, eid, frm, entered, letters):
    """The two steps that enter the first letters of the answer `frm` from the far end of its light, which then reads
    `entered`, or None. No preamble says "reversed": it says the answer overruns its light and goes on aslant (OVERRUNS), so
    which end it was entered from is seen from where it goes on. Its next letter has to stand aslant of the light's first square
    (Listener 3860: TITANIA, its N below and left of ATIT). The rest of it is swallowed or bent on, which is the deletion."""
    kept = entered[::-1]
    if len(entered) < 2 or len(frm) <= len(kept) or not frm.startswith(kept) or not OVERRUNS.search(preamble_grants.stated(puzzle)):
        return None
    light = next((e for e in puzzle["entries"] if entry_id(e) == eid), None)
    if light is None or not runs_on(groups.cells(light)[::-1], letters, frm[len(kept):]):
        return None
    return [{"op": "deletion", "gives": kept}, {"op": "reversal"}]


def cut_and_turned(puzzle, eid, frm, entered, steps_for):
    """The steps that alter the answer `frm` once and then enter it from the far end of its light, which reads `entered`, or None. The
    page's label has to say the light runs so ("9 UP", entry_marks.labelled_back) and the preamble the one step before it
    (Listener 2017: DROSSY, less its DRO, goes up as SSY)."""
    left = entered[::-1]
    if left == frm or not entry_marks.labelled_back(puzzle, eid):
        return None
    first = steps_for(left)
    if not first or len(first) != 1 or not step_stated(puzzle, first[0]["op"], frm, left, None):
        return None
    return [{**first[0], "gives": left}, {"op": "reversal"}]


def altered(puzzle, eid, frm, entered, via=None, split=None, moved=None, letters=None, builds=None):
    """(the `alteration` that turns the answer `frm` into `entered`, None), or (None, why none does). One step where the
    fill says no more. `via`, the words it passes on the way (RIMU, "via": ["MUIR"], MUDIR), makes a step to each in
    turn, and each has to be one the preamble states (step_stated): a chain of any ops joins any two words. `letters`, the
    fill's {square: letter}, show an answer that overruns its light from its first square (overrun). `builds`: whether the
    wordplay builds `entered`, by the preamble when None."""
    import genius_puzzles   # both import this module
    import puzzle_integrity
    builds = definitions.wordplay_builds_entry(puzzle, eid) if builds is None else builds
    ops, allowed = puzzle_integrity.alteration_ops(puzzle), puzzle_integrity.fill_ops(puzzle, eid)
    marked, off = entry_marks.steps(puzzle, eid, frm, entered)
    if off:
        return None, off
    def one_step(word):
        return genius_puzzles.steps_for(frm, word, allowed, replace=builds or preamble_grants.allows(puzzle, preamble_grants.REPLACED_PART, eid),
                                        whole=puzzle_integrity.replaces_word(puzzle, eid), ops=ops)
    back = marked or overrun(puzzle, eid, frm, entered, letters or {}) or cut_and_turned(puzzle, eid, frm, entered, one_step)
    if back and via in (None, [back[0]["gives"]]):
        steps = back
    elif not via and entry_method.traded(puzzle):
        steps = entry_method.trade_steps(puzzle, frm, entered)
    elif "halving" in allowed and ops["halving"](frm, entered):     # the page's one rule, whatever words a fill puts between
        steps = [{"op": "halving"}]
    elif via:
        steps, before = [], frm
        words = [frm, *via, entered]
        granted = preamble_grants.chain_of(puzzle, eid, [[op for op in allowed if x and y and ops[op](x, y)] for x, y in zip(words, words[1:])])
        for after in (*via, entered) if not granted else ():
            fits = [op for op in ("halving", "reversal", "move", "anagram", "deletion", "insertion", "substitution")
                    if after and op in allowed and ops[op](before, after)]
            if not fits:
                return None, f"{eid}: no one alteration turns {before} into {after or 'nothing'}, a step of its \"via\""
            op = next((op for op in fits if op == "halving" or step_stated(puzzle, op, before, after, split, eid)), None)
            if not op:
                return None, (f"{eid}: {before} to {after} is a step of its \"via\" ({' or '.join(fits)}) that the preamble does "
                              f"not state for an answer")
            steps.append({"op": op, "gives": after})
            before = after
        steps = steps or [{"op": op, "gives": after} for op, after in zip(granted, words[1:])]
        steps[-1].pop("gives")
    else:
        steps = moved or one_step(entered) or removed_and_jumbled(puzzle, frm, entered, allowed)
    if not steps:
        return None, (f"{eid}: no alteration turns {frm} into {entered}. If the preamble alters it twice, give the words "
                      f'between in order, "via": ["..."]')
    return {"from": frm, "steps": steps, **({"builds": "entered"} if builds else {})}, None


def fill_alterations(puzzle, raw, fill, froms, left_out=()):
    """({entry id: its `alteration`}, problems) of a whole fill: every light whose answer `froms` differs from what `fill`
    enters there, but those it leaves blank."""
    import puzzle_integrity
    vias = {eid: [as_held(puzzle, w) for w in ([v["via"]] if isinstance(v["via"], str) else v["via"])]
            for eid, v in raw.items() if isinstance(v, dict) and v.get("via")}
    problems = [f"{eid}: \"via\" is the words between \"from\" and the answer entered, and it gives no \"from\""
                for eid in vias if eid not in froms]
    words = {eid: as_held(puzzle, word) for eid, word in fill.items() if word}
    moved, out = puzzle_integrity.moved_steps(puzzle, words, froms) if froms else {}, {}
    letters = {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), words.get(entry_id(e)) or "")} if froms else {}
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        if eid in left_out or not froms.get(eid) or not words.get(eid) or froms[eid] == words[eid]:
            continue
        split = with_split(puzzle, entry, fill[eid]).get("split") if full_squares.KEY in puzzle else None
        out[eid], why = altered(puzzle, eid, froms[eid], words[eid], vias.get(eid), split, moved.get(eid), letters)
        if why:
            problems.append(why)
    problems += entry_marks.unstated(puzzle, froms, {eid: word for eid, word in words.items() if eid not in left_out})
    # A line of an `openGrid`, which no light holds, keeps its own (Listener 3341: WHIRLIGIG goes in as WIRLIGIG).
    for cid, _ in groups.off_grid(puzzle) if "openGrid" in puzzle else ():
        if froms.get(cid) and words.get(cid) and froms[cid] != words[cid]:
            out[cid], why = altered(puzzle, cid, froms[cid], words[cid], vias.get(cid))
            if why:
                problems.append(why)
    return out, problems


def split_fill(fill):
    """(entry id -> answer, entry id -> definition) from a fill whose values are
    {"answer": ..., "definition": ...}. A bare answer string has no definition,
    which check_definitions refuses."""
    answers, defs = {}, {}
    for eid, value in fill.items():
        if isinstance(value, dict):
            answers[eid], defs[eid] = value.get("answer"), value.get("definition")
        else:
            answers[eid] = value
    return answers, defs


def entered_letters(record, value):
    """What `value`, one answer of a held `record`'s fill, puts in its squares. Where the preamble says a symbol stands for
    letters (source_rows.symbols_stated: book-9005), an answer given with its word as "from" keeps its symbols."""
    given = value if isinstance(value, dict) else {"answer": value}
    signs = bool(given.get("from")) and symbols_stated(record)
    return held_letters(record, given.get("answer"), (lambda text: normalise(text, symbols=True)) if signs else normalise)


def promote_clues_only(record, fill):
    """(puzzle, fill by entry id, problems) for a clues-only puzzle's fill,
    {"across": [...], "down": [...]} with one answer per light in clue order,
    each an answer or {"answer", "definition"} as elsewhere."""
    if record.get("cluesUnplaced"):
        return promote_jigsaw(record, fill)
    bare = fill.get(clues_only.UNNUMBERED) if record.get(clues_only.UNNUMBERED) or record.get("unnumberedRuns") else None
    fill = {d: v for d, v in fill.items() if bare is None or d != clues_only.UNNUMBERED}
    lists = clues_only.lists_of(record)
    if set(fill) != set(lists) or not all(isinstance(v, list) for v in fill.values()):
        return None, None, [(f"{record['id']} is held clues-only: the fill is "
                             '{"across": [...], "down": [...]}, one answer per clue '
                             "in the order the file lists them")]
    if digits_stated(record) and any(re.search("[0-9]", str(v.get("answer") if isinstance(v, dict) else v)) for d in lists for v in fill[d]):
        record = {**record, "digits": True}    # as main() flags a grid puzzle whose preamble says its squares hold figures
    answers = {d: [entered_letters(record, v) for v in fill[d]] for d in lists}
    if bare is not None:
        answers[clues_only.UNNUMBERED] = ([held_letters(record, word, normalise) for word in bare] if isinstance(bare, list)
                                          else held_letters(record, bare, normalise))
    puzzle, parts, problems = clues_only.promote_with_parts(record, answers)
    if problems:
        return None, None, problems
    # Its row's grants say which alterations below it states; the write lays the same row on.
    puzzle, _ = preamble_rows.apply(puzzle, preamble_rows.held().get(puzzle["id"], {}))
    by_id = {}
    for direction in lists:
        # A light of a third list is stored under across or down, with its squares.
        lights = sorted((e for e in puzzle["entries"]
                         if (direction not in clues_only.DIRECTIONS if e.get("cells") else e["direction"] == direction)),
                        key=clues_only.in_list_order(puzzle))
        by_id.update({entry_id(e): v for e, v in zip(lights, fill[direction])})
        # An entry the preamble alters (Letters Latent) gives its answer as
        # "from": the entry carries it as alteration.from, as an altered
        # Genius filed from its post does (genius_puzzles.assemble_altered).
        for e, v in zip(lights, fill[direction]):
            frm = held_letters(record, v["from"], normalise) if isinstance(v, dict) and v.get("from") else None
            entered = entered_letters(record, v)
            if frm and frm != entered:
                e["alteration"], why = altered(puzzle, entry_id(e), frm, entered,
                                               [held_letters(record, w, normalise) for w in v.get("via") or []])
                if why:
                    return None, None, [why]
    # A linked light answers with its own share, however the fill gave it.
    leading = {entry_id(e) for e in puzzle["entries"] if e.get("group")}
    for eid, letters in parts.items():
        said = by_id[eid]
        by_id[eid] = {**said, "answer": letters} if isinstance(said, dict) and eid in leading else {"answer": letters}
    return puzzle, by_id, []


def squares_marked(words):
    """(words, {mark: letters}): answers cut at their squares ("DASH/B/O/A/R/D"), each square of several letters one
    mark, a Greek capital, so that a jigsaw is fitted a mark a square. An answer given whole stays as it is."""
    marks, out = {}, []
    for word in words:
        cut = [normalise(part) for part in word.split("/")]
        out.append("".join(part if len(part) == 1 else marks.setdefault(part, chr(0x391 + len(marks))) for part in cut)
                   if len(cut) > 1 else None)
    return out, {mark: letters for letters, mark in marks.items()}


def promote_jigsaw(record, fill):
    """promote_clues_only for a jigsaw (`cluesUnplaced`): the fill is
    {"unplaced": [...]}, one answer per clue in the printed order; the answers
    are fitted into the grid (clues_only.fit_jigsaw), and each light gets its
    clue's answer, a linked answer's continuation its share of the letters and
    no definition (its leader carries it)."""
    if set(fill) - {"perimeter"} != {"unplaced"} or not isinstance(fill["unplaced"], list):
        return None, None, [(f"{record['id']} is a jigsaw held clues-only: the fill is "
                             '{"unplaced": [...]}, one answer per clue in the order '
                             "the file lists them, and \"perimeter\" beside it, the words a perimetrical "
                             "jigsaw's edge reads")]
    given = fill["unplaced"]
    marked, squares = squares_marked([str(v.get("answer") if isinstance(v, dict) else v) for v in given])
    answers = {"unplaced": [mark or entered_letters(record, v) for mark, v in zip(marked, given)], "squares": squares}
    if fill.get("perimeter"):
        answers["perimeter"] = fill["perimeter"]
    puzzle, parts, problems = clues_only.promote_with_parts(record, answers)
    if problems:
        return None, None, problems
    import puzzle_integrity     # it imports this module
    by_id = {}
    split = Counter(n for n, _ in parts.values())
    see = {entry_id(e) for e in puzzle["entries"] if (e["clue"].get("text") or "").startswith("See ")}
    for eid, (n, letters) in parts.items():
        value = given[n]
        whole = answers["unplaced"][n]
        if letters == whole:
            by_id[eid] = value
        elif split[n] > 1 and eid in see:
            by_id[eid] = {"answer": letters}
        elif whole.startswith(letters):
            by_id[eid] = ({**value, "answer": letters} if isinstance(value, dict)
                          else letters)
        elif len(letters) < len(whole) and puzzle_integrity.ALTERATION_OPS["deletion"](whole, letters):
            # Letters sharing a cell (jigsaw_fit.fit_grid squeeze): the light
            # holds the answer with one letter of each pair dropped, the
            # answer its alteration's `from`.
            by_id[eid] = {**(value if isinstance(value, dict) else {}), "answer": letters, "from": whole}
        else:
            by_id[eid] = {"answer": letters}
    for e in puzzle["entries"]:
        v = by_id.get(entry_id(e))
        frm = held_letters(record, v["from"], normalise) if isinstance(v, dict) and v.get("from") else None
        if frm:
            entered = entered_letters(record, v)
            e["alteration"], why = altered(puzzle, entry_id(e), frm, entered,
                                           [held_letters(record, w, normalise) for w in v.get("via") or []])
            if why:
                return None, None, [why]
    return puzzle, by_id, []


def take_bars(puzzle, fill):
    """Move the bars a fill draws ("solvedBars", a string for each row) from it to `puzzle`'s `openGrid`, where the page
    leaves every bar to the solver (barred_lights.SOLVER_BARS); the page's check judges the lights between them
    (open_grid.faults). On any other page the key stays, and is refused as no entry's."""
    if open_grid.way_of(puzzle) in barred_lights.SOLVER_BARS and "solvedBars" in fill:
        puzzle["openGrid"] = {**puzzle["openGrid"], "solvedBars": fill.pop("solvedBars")}


def loose_fill(puzzle, fill):
    """(the puzzle to judge the fill on, problems) of a `looseClues` puzzle. A light's fill names the clue line (or the
    list of them) it answers in "line", which goes into its `clue.lines`; `puzzle` and `fill` are changed in place. A line
    whose lights are filled takes their letters for its answer (`from`, where a light is altered), so the fill gives a line
    of its own ("3-offgrid") only where its lights are not in entry order. In the puzzle returned a light that is one line's
    alone carries that line's clue, so the checks of an answer against its clue read it as any light's."""
    import puzzle_integrity
    filled = copy.deepcopy(puzzle)
    for entry, held in zip(puzzle["entries"], filled["entries"], strict=True):
        given = fill.get(entry_id(entry))
        given = given if isinstance(given, dict) else {"answer": given}
        if (named := given.get("line")) is not None:
            if "lines" not in entry["clue"]:
                return puzzle, [f"{entry_id(entry)}: has a clue of its own, so it names no line"]
            entry["clue"] = {"lines": list(named) if isinstance(named, list) else [named],
                             **{k: v for k, v in entry["clue"].items() if k == clue_reads.KEY}}
            held["clue"] = dict(entry["clue"])
        held["solution"] = as_held(puzzle, given.get("answer") or "") or None
        if held["solution"] and "openGrid" in puzzle and full_squares.fill_finds(puzzle):      # a row with squares left empty
            held.update(with_split({**puzzle, full_squares.KEY: puzzle.get(full_squares.KEY) or []}, held, given["answer"]))
        if given.get("from"):
            held["alteration"] = {"from": given["from"]}
    if odd := [entry_id(e) for e in puzzle["entries"] if any(type(k) is not int for k in e["clue"].get("lines") or [])]:
        return puzzle, [f"{', '.join(odd)}: \"line\" is a clue line's place in the list, a number, or a list of them"]
    lights = groups.line_lights(filled)
    joined = groups.joined_lines(filled, lambda e: as_held(puzzle, (e.get("alteration") or {}).get("from")
                                                          or e.get("solution") or ""))
    for cid, item in groups.off_grid(filled):
        if cid not in fill and int(cid.split("-")[0]) in joined:
            continue  # its part of a light, already filed
        # a chain does not say where one of its words ends, so its lines' answers come from the fill
        mine = [e for e in lights.get(int(cid.split("-")[0])) or [] if "chain" not in e]
        words = [as_held(puzzle, (e.get("alteration") or {}).get("from") or e.get("solution") or "") for e in mine]
        if words and all(words) and cid not in fill and not item.get("dealt"):   # dealt letters do not say their order
            said = fill.get(entry_id(mine[0]))
            fill[cid] = {"answer": words[0] if item.get("bothWays") else "".join(words),
                         **({"definition": said["definition"]} if isinstance(said, dict) and said.get("definition") else {})}
        given = fill.get(cid)
        item["solution"] = as_held(puzzle, (given.get("answer") if isinstance(given, dict) else given) or "") or None
        # the whole answer says how it is laid, a brick's says by its lost letter which shape it takes, and a chess piece's gives the
        # letters whose order its clue tells (chess_lights.misordered); a cube's lettered line is the heart, or the rest, of it
        if isinstance(given, dict) and given.get("from") and (entry_instructions.stated(puzzle) or open_grid.way_of(puzzle) in ("bricks", "cube", cuboid.WAY, chess_lights.WAY)
                                                                   or index_marks.filed(puzzle) or stowaways.stated(puzzle)):
            item["alteration"] = {"from": as_held(puzzle, given["from"])}
    # A page that counts unclued entries keeps its paths, as nothing else says where those are.
    if "openGrid" in puzzle and not open_grid.way_of(puzzle) and not open_grid.unclued_said(puzzle) and (way := open_grid.proved_way(filled)):
        puzzle["openGrid"], filled["openGrid"] = {"way": way}, {"way": way}
    # What the answers build is a strip with a half turn: its shape, and where each lies on it (built_grid.strip). Only the
    # puzzle has them: in the copy judged here, the sheet's empty squares are not listed yet, so its grid is not whole.
    if made := built_strip(puzzle, fill):
        puzzle["openGrid"]["strip"] = made[0]
        for (_, item), run in zip(groups.off_grid(puzzle), made[2]):
            item["path"] = built_grid.path(run)
    # On a page whose lines read from their numbers, those that have none state their squares (open_grid.free_lines).
    stated = "openGrid" in puzzle and (open_grid.way_of(puzzle) in open_grid.STATED or bool(open_grid.free_lines(puzzle)))
    if stated:
        for cid, item in (*groups.off_grid(puzzle), *groups.off_grid(filled)):
            if isinstance(given := fill.get(cid), dict) and given.get("path"):
                item["path"] = given["path"]
                item.pop("out", None)
                if past := open_grid.left_out(puzzle, {**item, "solution": as_held(puzzle, given.get("answer") or "")}):
                    item["out"] = past
    for held in (puzzle, filled):       # the clues that the solver finds to be redundant
        stowaways.mark(held, fill)
    # What stands for each digit of totals printed in letters is worked out from the answers and the page's own multiplication.
    if (lines := letter_sums.coded(filled)) and all(answer for _, answer in lines):
        key, why = letter_sums.found_key(filled)
        if why:
            return puzzle, [f"{letter_sums.KEY}: {why}"]
        puzzle[letter_sums.KEY] = filled[letter_sums.KEY] = {**puzzle[letter_sums.KEY], "key": key}
    # The word that a pair of answers makes, and the squares of a down answer that is moved (open_grid.paired, moved_lines).
    for key, name in (("entered", "pairs"), ("path", "moved")):
        for cid, item in (*groups.off_grid(puzzle), *groups.off_grid(filled)) if open_grid.option(puzzle, name) else ():
            if isinstance(given := fill.get(cid), dict) and given.get(key):
                item[key] = as_held(puzzle, given[key]) if key == "entered" else given[key]
    # A `cited` page prints each line's squares; a fill's own path stands only over a reference that names none.
    if "openGrid" in puzzle and open_grid.way_of(puzzle) == "cited":
        for cid, item in (*groups.off_grid(puzzle), *groups.off_grid(filled)):
            given = fill.get(cid)
            if path := open_grid.cited_path(puzzle, item) or isinstance(given, dict) and given.get("path"):
                item["path"] = path
    # The unclued entries of such a page (open_grid.unclued_said) are no light and no line of the list.
    if open_grid.unclued_said(puzzle) and (bare := sorted((k for k in fill if re.fullmatch(r"\d+-unclued", k)), key=lambda k: int(k.split("-")[0]))):
        given = [fill.pop(k) for k in bare]
        if odd := [k for k, v in zip(bare, given) if not (isinstance(v, dict) and v.get("answer") and v.get("path"))]:
            return puzzle, [f"{', '.join(odd)}: an unclued entry gives its \"answer\" and its \"path\""]
        puzzle["uncluedPaths"] = [{"solution": as_held(puzzle, v["answer"]), "path": v["path"]} for v in given]
        filled["uncluedPaths"] = copy.deepcopy(puzzle["uncluedPaths"])
    # The square a numerical fills beside its grid is no light and no line either.
    if magic_square.KEY in puzzle and magic_square.KEY in fill:
        puzzle[magic_square.KEY] = filled[magic_square.KEY] = magic_square.filled(puzzle, fill.pop(magic_square.KEY))
    if square := magic_square.faults(filled):
        return puzzle, square
    # The words for the squares a running text names ("2S-C-word"), or a preamble ("SL-word"), are no light and no line either.
    if worded := [k for k in fill if k.endswith(open_grid.WORD_KEY)]:
        if not (names := open_grid.word_names(puzzle)):
            return puzzle, [f"{', '.join(worded)}: only the squares that a running text names have a word, or those a preamble names by co-ordinates"]
        given = {k: fill.pop(k) for k in worded}
        said = {k.removesuffix(open_grid.WORD_KEY): normalise((v.get("answer") if isinstance(v, dict) else v) or "") for k, v in given.items()}
        puzzle["openGrid"] = {**puzzle["openGrid"], "words": {name: said.pop(name) for name in names if name in said} | said}
        filled["openGrid"] = copy.deepcopy(puzzle["openGrid"])
    if stated and not any("path" in item for _, item in groups.off_grid(filled)):
        # Nothing holds these lines to the grid's letters, so the letters are the paper's own.
        printed = provenance.printed_answers(puzzle)
        if any(entry_id(e) not in printed for e in puzzle["entries"]):
            return puzzle, ['no line has its "path" (the squares it runs through), so no answer can be checked against the '
                            "grid: give each line's, or file the printed solution"]
    judged = copy.deepcopy(puzzle)
    for e in judged["entries"]:
        lines = e["clue"].get("lines") or []
        if len(lines) == 1 and len(lights[lines[0]]) == 1 and 1 <= lines[0] <= len(puzzle["offGrid"]) \
                and not puzzle["offGrid"][lines[0] - 1].get("noAnswer"):
            # (two answers that overlap on it are shorter than their line's count, which reads that off the light that names it)
            e["clue"] = {**puzzle["offGrid"][lines[0] - 1]["clue"], **({"lines": lines} if "overlap" in e else {})}
    return judged, puzzle_integrity.loose_faults(filled)


def built_strip(puzzle, fill):
    """The strip that the answers of a grid the solver builds make (built_grid.strip), or None."""
    if "openGrid" not in puzzle or not open_grid.option(puzzle, "built"):
        return None
    given = [v.get("answer") if isinstance(v := fill.get(cid), dict) else v for cid, _ in groups.off_grid(puzzle)]
    return built_grid.strip([(as_held(puzzle, word or ""), way) for word, (_, way) in zip(given, open_grid.headings(puzzle))])


def trace_rows(puzzle, fill):
    """(`fill` with the rows of an `openGrid` page that it gives by its lines' traced paths alone, or by the answers that build a strip,
    [why it cannot be]). A fill that gives any row's letters is left as it is."""
    given = {cid: v for cid, _ in groups.off_grid(puzzle) if isinstance(v := fill.get(cid), dict)} if "openGrid" in puzzle else {}
    paths = {cid: v["path"] for cid, v in given.items() if v.get("path")}
    named = {entry_id(e): e["number"] for e in puzzle["entries"]}
    made = built_strip(puzzle, fill)
    if not (paths or made) or any((v.get("answer") if isinstance(v, dict) else v) for eid in named if (v := fill.get(eid)) is not None):
        return fill, []
    if made:
        return {**fill, **{entry_id(e): "/".join(made[1].get(sq, "") for sq in groups.cells(e)) for e in puzzle["entries"]}}, []
    rows, why = open_grid.rows_traced(puzzle, {cid: as_held(puzzle, v.get("answer") or "") for cid, v in given.items()}, paths)
    return ({**fill, **{eid: rows[n] for eid, n in named.items()}}, []) if rows else (fill, why)


def render_grid(puzzle, cells):
    w, h = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    rows = []
    for y in range(h):
        rows.append("".join(
            next(iter(cells[(x, y)].values())) if (x, y) in cells else "."
            for x in range(w)))
    return "\n".join(rows)


def merge_patch(fill, patch):
    """`fill` with `patch` merged in: per entry, a dict patch replaces the fields it names
    (null removes one), a string patch is the entry's whole answer, null drops the entry."""
    for eid, fix in patch.items():
        if fix is None:
            fill.pop(eid, None)
        elif isinstance(fix, dict):
            cur = fill.get(eid)
            cur = dict(cur) if isinstance(cur, dict) else ({"answer": cur} if cur else {})
            for k, v in fix.items():
                if v is None:
                    cur.pop(k, None)
                else:
                    cur[k] = v
            fill[eid] = cur
        else:
            fill[eid] = fix
    return fill


PATCH_HOW = ("To mend entries: Edit the fill file, or Write <fill>.patch beside it "
             '({"8-across": {"definition": "..."}}) and re-run; it is merged in (no script).')


#: Said beside a refused clash on a puzzle with instructions.
FULL_SQUARES_HOW = (
    "A clash is an answer that is wrong, unless the preamble says some squares take several letters. Then its reading must "
    "grant `fullSquares` (preambleGrants; if it does not, withdraw and quote the words), and a complete fill, each answer "
    "with its definition, files the squares itself. It must make as many as the preamble counts; with no count, six or "
    "more clashes must all stand the same steps apart in the alphabet, or the preamble must let any square hold two letters "
    "(then every answer has just the letters its clue counts), or the page's counts must be over the squares of the lights the "
    "grant names (then those answers have the letters counted, and no other cut agrees with as few full squares). If yours does none of these, look for the wrong answer; "
    "if every clue is sure, withdraw and list the squares: a person files them.")


def print_view(pid):
    """Make the copy of puzzle `pid` the run annotates (annotate_check.py --view) and print it.
    A process of its own: importing the checker here would make every checker edit a change
    to the code that refuses solves (failed_inputs.code_version)."""
    here = Path(__file__).resolve().parent
    run = subprocess.run([sys.executable, str(here / "annotate_check.py"), "--view", pid],
                         capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"the fill is filed, but annotate_check.py --view {pid} failed:\n{run.stderr}")
    made = run.stdout.strip()   # its stderr says how to Read the file, which is printed here instead
    print(f"\n{made}, the copy to annotate (all of it, so do not Read it):")
    print((here.parent / made).read_text(encoding="utf-8"), end="", flush=True)


def read_fill(text):
    """A fill file's entries: a JSON object, or one `1-across|ANSWER|definition` line each. The
    lines are what runs kept building with an inline `python3 -c` dict comprehension, which the
    shell guard refuses as brace expansion (82 sessions, 12-07 window)."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    fill = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split("|", 2)
        if len(parts) != 3 or not parts[0].strip():
            raise SystemExit(f"--fill line {n} is neither JSON nor `1-across|ANSWER|definition`: {line[:60]!r}")
        fill[parts[0].strip()] = {"answer": parts[1].strip(), "definition": parts[2].strip()}
    return fill


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    # A puzzle id ("everyman-4166") or the bare number ("4166"), the same pair
    # resolve_puzzle takes and every other tool here accepts: a string, since
    # the nightly passes namespaced ids.
    ap.add_argument("number", metavar="puzzle",
                    help="puzzle id (everyman-4166) or bare number (4166)")
    ap.add_argument("--fill", required=True,
                    help='JSON file mapping entry id -> answer and definition, e.g. '
                         '{"1-across": {"answer": "POPULAR FRONT", "definition": "Left-wing alliance"}}')
    ap.add_argument("--patch", help="JSON file of entry id -> fields to merge into the fill first (deleted once merged)")
    ap.add_argument("--model", default="unknown", help="which model produced the fill")
    ap.add_argument("--effort", default="", help="the effort it ran at (A/B arm, tools/ab_report.py)")
    ap.add_argument("--check-only", action="store_true",
                    help="run every check a write runs, the write gate's too, and leave the puzzle file as it is")
    ap.add_argument("--no-reindex", action="store_true",
                    help="leave puzzles/index.json for the caller to rebuild")
    ap.add_argument("--view", action="store_true",
                    help="for a run that annotates next: --no-reindex, then print the copy it annotates")
    args = ap.parse_args()

    raw_fill = Path(args.fill).read_text(encoding="utf-8")
    fill = read_fill(raw_fill)
    if isinstance(fill, dict) and not raw_fill.lstrip().startswith("{"):
        Path(args.fill).write_text(json.dumps(fill, indent=0, ensure_ascii=False), encoding="utf-8")  # one format on disk
    if not isinstance(fill, dict):
        raise SystemExit('--fill must be a JSON object of entry id -> '
                         '{"answer": ..., "definition": ...}')
    patches = [Path(x) for x in (args.patch, str(args.fill) + ".patch") if x and Path(x).is_file()]
    for pf in patches:
        patch = json.loads(pf.read_text(encoding="utf-8"))
        if not isinstance(patch, dict):
            raise SystemExit("a patch must be a JSON object of entry id -> {field: value}")
        fill = merge_patch(fill, patch)
    if patches:
        Path(args.fill).write_text(json.dumps(fill, indent=0, ensure_ascii=False), encoding="utf-8")
        for pf in patches:
            pf.unlink()
        print(f"merged {', '.join(pf.name for pf in patches)} into {Path(args.fill).name}")
    # A filed puzzle wins over a clues-only copy of the same id (a stale reading).
    waiting = (clues_only.read(args.number)
               if "-" in args.number and not puzzle_paths.find(args.number) else None)
    generator = None
    if waiting is not None:
        # Held as its clues alone: the answers, in clue order, give the grid,
        # and from here on it is checked and written like any other puzzle.
        puzzle, fill, problems = promote_clues_only(waiting, fill)
        if problems:
            print(f"{args.number}: REJECTED, held clues-only, nothing written:")
            for p in problems:
                print(f"  {p}")
            print(PATCH_HOW)
            raise SystemExit(1)
        path = puzzle_paths.file_for(puzzle)
        generator = waiting["source"]["acquiredBy"]
    else:
        path = resolve_puzzle(args.number)
        puzzle = read_puzzle_file(path)
        traced, problems = trace_rows(puzzle, fill)
        if problems:
            print(f"{args.number}: REJECTED, its rows cannot be worked out from the paths, nothing written:")
            for p in problems[:40]:
                print(f"  {p}")
            print(PATCH_HOW)
            raise SystemExit(1)
        if traced is not fill:      # on disk too: whoever judges this fill next reads whole rows
            fill = traced
            Path(args.fill).write_text(json.dumps(fill, indent=0, ensure_ascii=False), encoding="utf-8")
            print(f"{args.number}: the {len(puzzle['entries'])} rows are worked out from the paths")
    take_bars(puzzle, fill)
    # An entry the preamble alters (Letters Latent) gives its full answer as
    # "from", as promote_clues_only reads it.
    # A held set that is another puzzle's grid comes off before anything is judged against it: it is
    # no misprint to file, and the fill is then a model's solve of an unsolved puzzle.
    foreign = {} if waiting is not None else foreign_grid(puzzle, fill)
    if foreign:
        import blank_wrong_grid
        reason = foreign_reason(puzzle, foreign)
        blank_wrong_grid.blank_puzzle(puzzle)
        print(f"{args.number}: {reason}")
    # A page with one method of entry for every square, which the solve's plain answers prove (Listener 3623).
    fill, unmethodical = entry_method.enciphered(puzzle, fill, normalise)
    claims = None if waiting is not None or foreign else fill
    stored = {} if claims is None else set_aside_lights(puzzle)
    aside = dict(stored)
    rejects = {eid: v["notHidden"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notHidden")}
    unswapped = {eid: v["notSwap"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notSwap")}
    uncompounded = {eid: v["notCompound"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notCompound")}
    uncharaded = {eid: v["notCharade"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notCharade")}
    unsounded = {eid: v["notSound"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notSound")}
    unlisted = {eid: v["notListed"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notListed")}
    uncut = {eid: v["notCut"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notCut")}
    unphrased = {eid: v["notPhrase"] for eid, v in fill.items() if isinstance(v, dict) and v.get("notPhrase")}
    given_froms = {eid: v["from"] for eid, v in fill.items() if isinstance(v, dict) and v.get("from")}
    unread = clue_reads.filed(puzzle, fill)
    # A preamble that says squares hold figures lets the fill's digits stand: the puzzle files `digits: true`
    # (the flag a run may not hand-edit), so the checks below read the grid with digits. So do crossings that
    # give every such character twice (crossed_characters), whatever the preamble's words.
    entered, _ = split_fill({eid: v for eid, v in fill.items() if not (isinstance(v, dict) and "unsolved" in v and not v.get("answer"))})
    if figures_throughout(puzzle, entered, given_froms):
        puzzle["numeric"] = True
    crossed = crossed_characters(puzzle, entered, given_froms)
    if (crossed & set("0123456789")
            or (digits_stated(puzzle) or heading_code.code(puzzle)) and any(re.search(r"[0-9]", str(v)) for v in entered.values())):
        puzzle["digits"] = True
    # The same for printed symbols (`symbols: true`, source_rows.SYMBOLS_STATED).
    if not respelt(puzzle) and (    # whose hyphens and stress marks `respelt` itself allows
            crossed & set(SYMBOL_NAMES)
            or symbols_stated(puzzle) and any(c in SYMBOL_NAMES for v in entered.values() for c in str(v))):
        puzzle["symbols"] = True
    # A page whose clashing letters give way to numbers, and a shape or two (tools/clash_numbers.py).
    for key, held in zip(("digits", "symbols"), clash_numbers.claimed(puzzle, entered), strict=True):
        if held:
            puzzle[key] = True
    # A sign whose name is split between the two answers that cross there (tools/shared_signs.py), which the solve proves.
    unshared = []
    if signed := shared_signs.tried(puzzle, {eid: normalise(v, digits=True, symbols=True) for eid, v in entered.items() if v},
                                    {eid: normalise(v) for eid, v in given_froms.items()}):
        unshared = shared_signs.faults(signed)
        puzzle["symbols"] = puzzle["sharedSigns"] = True    # a refused fill writes neither
    judged, unlaid = loose_fill(puzzle, fill) if puzzle.get("looseClues") else (puzzle, [])
    unlaid = unshared + unmethodical + unlaid
    raw = fill
    fill, defs = split_fill({eid: v for eid, v in raw.items() if not (isinstance(v, dict) and "unsolved" in v and not v.get("answer"))})
    froms = {eid: held_letters(puzzle, frm, normalise) for eid, frm in given_froms.items()}

    unlaid = unlaid + heading_code.faults(puzzle, {eid: as_held(puzzle, word) for eid, word in fill.items() if word}, froms)
    if puzzle.get("startHidden"):
        unlaid = unlaid + ring_lights.turn(puzzle, {eid: as_held(puzzle, word) for eid, word in fill.items()},
                                            {eid: v.get("line") for eid, v in raw.items() if isinstance(v, dict)})
        if judged is not puzzle:    # the copy judged has the lights as they were before turning
            for e, held in zip(puzzle["entries"], judged["entries"], strict=True):
                held.update({key: copy.deepcopy(e[key]) for key in ("cells", "position", "length") if key in e})
    if any(two_routes.KEY in e for e in puzzle["entries"]):
        unlaid = unlaid + two_routes.turn(puzzle, {eid: as_held(puzzle, word) for eid, word in fill.items() if word})
        for e, held in zip(puzzle["entries"], judged["entries"], strict=True):
            held.update({key: copy.deepcopy(e[key]) for key in ("cells", "position", two_routes.KEY) if key in e})
    squares, unproved = find_squares(puzzle, fill, defs, froms)
    if squares:
        puzzle[full_squares.KEY] = judged[full_squares.KEY] = squares
    # A clue printed in code or in two places is judged by what it reads as, once the print proves the reading.
    unlaid = unread + [f"{eid}: {why}" for eid, why in clue_reads.problems(puzzle)] + unlaid
    if judged is puzzle:
        judged = annotation.puzzle_as_read(puzzle)
    deferred = [] if waiting is not None else None
    unsolved, ill = unsolved_lights(puzzle, raw, squares)
    cells, crossings, rest, refused, middle, typos = fill_problems(
        judged, fill, defs, froms=froms, deferred=deferred,
        kept={"notHidden": rejects, "notSwap": unswapped, "notCompound": uncompounded, "notCharade": uncharaded,
              "notSound": unsounded, "notListed": unlisted, "notCut": uncut, "notPhrase": unphrased,
              **{key: {eid: v[key] for eid, v in raw.items() if isinstance(v, dict) and v.get(key)}
                 for key in (this_clue.KEY, "removedWord", "notJoined", "guess")}},
        claims=claims, aside=aside, unsolved=unsolved)
    alterations, unmade = fill_alterations(puzzle, raw, fill, froms, {*aside, *unsolved, *middle})
    rest = unlaid + unproved + ill + rest + unmade
    as_clued = {eid for eid, v in raw.items() if isinstance(v, dict) and v.get("notAltered")}
    rest += check_unaltered(judged, fill, froms, as_clued, {*aside, *unsolved})
    rest += check_same_letters(judged, fill, froms, as_clued, {*aside, *unsolved})
    rest += check_promised(judged, froms, as_clued) if not unsolved else []
    rest += check_said_mixed(judged, fill, froms, as_clued, {*aside, *unsolved, *provenance.printed_answers(puzzle)})
    rest += check_rows_read(judged, fill, froms, cells, [eid for eid, v in raw.items() if isinstance(v, dict) and v.get("rowsRead")])
    # asked of the puzzle itself: the copy judged has each line's words on its light, as if the page tied them
    rest += check_traded(puzzle, fill, froms, {eid: v["notTraded"] for eid, v in raw.items() if isinstance(v, dict) and v.get("notTraded")})
    rest += check_ladder(puzzle, fill, unlisted)     # of the puzzle itself too: its lights name their rungs
    if squares and aside:
        rest.append(f"{full_squares.KEY}: squares of several letters are filed with a complete fill only, not one that "
                    f"leaves {', '.join(sorted(aside))} blank")
    was_blank = provenance.model_partial(puzzle)
    retry = bool(was_blank)
    # Another puzzle's answers are given up only for a whole fill: never a partial one.
    mid = [] if foreign or squares or unsolved or puzzle.get("looseClues") else partial_plan(puzzle, rest, refused, middle)
    left_out = sorted({*mid, *aside, *unsolved})
    problems = rest + refused
    if mid:
        problems = []
        print(f"{args.number}: the definition of {', '.join(mid)} sits mid-clue and is refused; "
              f"every other check passed, so the rest is filed and that light left blank (solutions.partial). "
              f"{PROVE_IT}{prove_altered(puzzle, raw, fill, froms, mid)}{unproved_crossings(judged, fill, froms, cells, mid)}")
    if not problems:
        problems = check_sources(puzzle, fill, typos=typos)
    print(f"{args.number}: {len(puzzle['entries'])} entries, {len(fill)} answers given, "
          f"{crossings} crossing cells")
    if problems:
        print(f"REJECTED — {len(problems)} problem(s), nothing written:")
        for p in problems[:40]:
            print(f"  {p}")
        if len(problems) > 40:
            print(f"  ... and {len(problems) - 40} more")
        for told in listed_routes.advice(puzzle, {at: held for at, held in cells.items() if len(set(held.values())) > 1}):
            print(told)
        if preamble_grants.stated(puzzle) and any("crossing letters disagree" in p for p in problems):
            print(FULL_SQUARES_HOW)
        print(PATCH_HOW)
        raise SystemExit(1)

    print(("all entries answered" if not unsolved else f"all entries answered but {', '.join(sorted(unsolved))}, left blank as not solved")
          + ", all lengths right, every crossing agrees"
          + (f" but the {len(squares)} squares that take several letters or none, filed with it: "
             + ", ".join(f"({s['x']}, {s['y']}) {s.get('holds') or 'empty'}" for s in squares) if squares else ""))
    if new := sorted(set(aside) - set(stored)):
        print(f"{', '.join(new)}: a crossing contradicts the answer read off the scan, but your answerTypo changes "
              f"more letters than it can prove, so neither word is filed: the rest is, that light is left blank "
              f"(solutions.partial) and the scan is queued to be read again. This is no failure: do not withdraw. "
              f"Annotate it with the others, giving \"answer\": the answer is filed when the hint's wordplay "
              f"spells it.")
    if deferred:
        print(f"{UNREAD_NOTE} {', '.join(deferred)} (no definition given; the preamble no one has read may supply it)")
    print(render_grid(puzzle, cells))
    if args.view and mid and not args.check_only:
        # Filing a blank light settles it for the rest of the run, so the run says so itself.
        print(f"nothing written yet: mend the definition of {', '.join(mid)} and rerun, or rerun with "
              f"--no-reindex in place of --view to leave it blank, then run "
              f"python3 tools/annotate_check.py --view {puzzle['id']}")
        return

    kept = provenance.printed_answers(puzzle)
    printed = len(kept)
    if printed == len(puzzle["entries"]):
        # Nothing to solve: the paper printed every answer.
        if args.check_only:
            return
        raise SystemExit(f"{args.number} already has published solutions — refusing to overwrite")

    for eid in aside:
        kept.pop(eid, None)
    # Read before the fill goes into the grid: a write-up's file that marks no light took all it holds from the blog.
    credit = {eid: blog for eid, blog in provenance.writeup_answers(puzzle).items() if eid not in aside}
    # The lights the blog this puzzle was read off gave no answer for, all this fill may answer (check_printed).
    blog_left = (provenance.partial_lights(puzzle) if (puzzle.get("source") or {}).get("retrievedFrom") == "blog"
                 and "model" not in provenance.solution_detail(puzzle) else [])
    posted = provenance.solution_detail(puzzle).get("date") if "blog" in provenance.solution_detail(puzzle) else None
    held_words = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
    for entry in puzzle["entries"]:
        if entry_id(entry) in aside:
            if entry_id(entry) not in stored:   # else an earlier fill's hint or note stands
                entry.pop("annotation", None)
                entry.pop("solution", None)
                entry[WITHHELD] = withheld_note(SET_ASIDE_WHY, entry)
            continue
        if entry_id(entry) in left_out:
            if "startHidden" in puzzle:
                ring_lights.set_cells(entry, ring_lights.unlaid(puzzle, entry))
            two_routes.lay(entry, two_routes.routes(entry)[0])
            if retry:
                continue    # blank as it was: the note on it stands
            # Its answer and hint stay out: the clue is withheld (so the hint queue passes it) and
            # listed in solutions.partial (so the solve queues do not ask for it again).
            entry.pop("annotation", None)
            entry[WITHHELD] = withheld_note(unsolved.get(entry_id(entry), PARTIAL_WHY), entry)
            continue
        if (entry.get(WITHHELD) or {}).get("why") in (PARTIAL_WHY, ALONE_WHY) or retry and entry_id(entry) in was_blank:
            entry.pop(WITHHELD, None)     # the retry filled the blank light (some have no note): it is hinted like any other
        # Read as check_fill read it: a numerical's digits passed there and were stripped here (listener-1996).
        new = as_held(puzzle, fill[entry_id(entry)])
        # A hint explains the answer it was written for (a reopened puzzle
        # keeps its other clues'), so one whose answer this fill changes goes,
        # and the annotation run writes it again.
        # So does one written round a light a model's solve left blank: it was held to no answer, and it
        # is then the one hint owed (annotate_check.to_write; with none missing the run takes the whole puzzle).
        if entry.get("solution") != new and (entry.get("solution") or retry):
            entry.pop("annotation", None)
        if full_squares.KEY in puzzle or square_values.KEY in puzzle:
            split = with_split(puzzle, entry, fill[entry_id(entry)]).get("split")
            entry.pop("split", None)
            if split:
                entry["split"] = split
        entry["solution"] = new
        if entry_id(entry) in alterations:
            entry["alteration"] = alterations[entry_id(entry)]
    for cid, item in groups.off_grid(puzzle):
        item["solution"] = as_held(puzzle, fill[cid])
        item.pop("alteration", None)
        if alterations.get(cid):
            item["alteration"] = alterations[cid]
    for uid, light in groups.unclued(puzzle):
        if str(fill.get(uid) or "").strip():
            light.update(with_split(puzzle, light, fill[uid]))
    answer_rows = file_typos(puzzle, typos) if typos else None
    kept, credit, typo_url = credit_typos(puzzle, kept, credit, typos)
    # A "See N" light whose answer joins its leader's into a phrase the corpus holds is linked to it
    # (tools/link_see_pointers.py): a filing that lost the link is mended as soon as the answers say so.
    import link_see_pointers
    for plan in link_see_pointers.proposals(puzzle):
        link_see_pointers.apply(puzzle, [plan])
        print(f"linked {' + '.join(plan['group'])} ({plan['enumeration']}) on the answers: {plan['kind']}")
    answer_typo.drop_stale_linked(
        puzzle, {entry_id(e) for e in puzzle["entries"] if held_words[entry_id(e)] not in (None, "", e.get("solution"))})
    # `printed` is the paper's own; an answer a write-up gave stays credited to it, in `graded`.
    kept = {eid: answer for eid, answer in kept.items() if eid not in credit}
    detail = {
        "model": args.model,
        **({"effort": args.effort} if args.effort else {}),
        "date": datetime.date.today().isoformat(),
        "check": f"{len(puzzle['entries'])} entries, {crossings} crossings, 0 conflicts"
                 + (f", agrees with the {len(kept)} answers the paper printed" if kept else "")
                 + (f", agrees with the {len(credit.keys() - typos.keys())} answers of the "
                    f"{' and '.join(sorted(set(credit.values())))} write-up{f' of {posted}' if posted else ''}"
                    if credit.keys() - typos.keys() else "")
                 + (f", corrects a write-up's misprint at {', '.join(sorted(credit.keys() & typos.keys()))}"
                    if credit.keys() & typos.keys() else ""),
    }
    if kept:
        detail["printed"] = kept
    if left_out:
        detail["partial"] = left_out
        detail["check"] += blank_note(left_out, aside, unsolved)
    # The misread stays on file for as long as the model's detail does: no fill or reread puts it back.
    if wrong := {**provenance.set_aside(puzzle), **aside}:
        detail["setAside"] = wrong
    # What earlier runs did to this grid's answers outlives a re-solve: a
    # reopened entry is solved again once, never twice.
    # `url` is where a source's answers were read: a write-up's post, the page of a printed solution.
    for key in ("url", "corrected", "reopened", "graded", "refuted", "looked", "leftOut"):
        if key in provenance.solution_detail(puzzle):
            detail[key] = puzzle["solutions"][key]
    if typo_url:
        detail.setdefault("url", typo_url)
    if credit:
        detail["graded"] = {**detail.get("graded", {}), **credit}
    if blog_left:
        detail["leftOut"] = blog_left
    # Whether a key is ever coming is a fact about the series, not about this
    # solve, so it is read from tools/series.py rather than carried in the fill.
    # It has to be stamped HERE as well as in tools/file_penguin_puzzle.py: a
    # Penguin reprint filed without answers is solved by the nightly job through
    # this function, and a reprint that reached the site without it would have
    # tools/build_seo_pages.py promise the official answers will replace these
    # for a book that prints its solutions as pictures.
    never = official_key(series_of(puzzle))
    if never:
        detail["officialKey"] = never
    # No generator: this fills answers into a file a fetcher laid out, and
    # stamping its own name would erase which fetcher that was. What this tool
    # did is recorded in the solutions detail, above.
    puzzle = provenance.with_solution_detail(puzzle, detail)
    if args.check_only:
        # Every refusal of the write itself, and nothing written. A grid being taken off as another puzzle's is not asked:
        # the gate lets that by only once its pin is down.
        if not foreign:
            try:
                write_puzzle_file(path, puzzle, generator=generator, dry_run=True)
            except ValueError as e:     # puzzle_integrity.RefusedWrite
                if "retrieved from a blog" not in str(e):
                    raise SystemExit(f"REJECTED by the write's own checks, nothing written:\n  {e}") from None
        return
    # The pin goes down first: it is what tells the write gate (check_rewrite) the held answers are
    # not this puzzle's, and it keeps every filer from restoring them. A refused write takes it back.
    was_pinned = None
    if foreign:
        was_pinned = blank_wrong_grid.pin(puzzle["id"], reason, foreign)
    try:
        path = write_puzzle_file(path, puzzle, generator=generator)
    except ValueError as e:     # puzzle_integrity.RefusedWrite (it imports this module)
        if foreign:
            blank_wrong_grid.unpin(puzzle["id"], was_pinned)
        if type(e).__name__ != "RefusedWrite" or "retrieved from a blog" not in str(e):
            raise
        # Not a failure and not a crash: a blog's write-up is the answer key, so
        # the lights it left out stay blank in the file by design. The fill passed
        # every check; the annotation run states those answers in its own file.
        print("not written: the puzzle was retrieved from a blog, whose write-up is the answer key,")
        print("so a model fill never goes into the puzzle file. The fill checked clean:")
        print("the lights the blog left out stay blank there; give their answers in the _ann file.")
        if args.view:
            print_view(puzzle["id"])
        return
    if answer_rows is not None:
        sharded_table.update("source_answer_wrong", answer_rows)
        print(f"filed {', '.join(typos)} as the paper's misprint (source_answer_wrong)")
    print(f"wrote {len(puzzle['entries'])} solutions into {path} (marked unofficial)")
    if args.view:
        print_view(puzzle["id"])
    elif os.environ.get("CT_TASK_PUZZLE"):
        # A puzzle's own session (puzzle_worker.sh worker_annotate): its caller applies the fill again and rebuilds the
        # index when its run ends. Rebuilt here it digested the view of every puzzle for one: 15 minutes (12-24).
        print("the index is left to the run's caller; --view prints the copy to annotate")
    elif not args.no_reindex:
        reindex()


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    main()
