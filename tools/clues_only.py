#!/usr/bin/env python3
"""Puzzles held as their clues alone, until their answers give the grid.

    python3 tools/clues_only.py list           # every held id, one per line
    python3 tools/clues_only.py path ID         # the file holding ID
    python3 tools/clues_only.py check           # every file against the schema
    python3 tools/clues_only.py implausible ID  # 1, saying why, when no grid can hold ID
    python3 tools/clues_only.py unread ID       # 0 when ID prints a preamble no one can read yet
    python3 tools/clues_only.py fold-copies [--dry-run]   # point each reprint at the puzzle held with its grid

Only the clues are mandatory; the grid is derived. A filer that has a clue list
but cannot place it (the search found no grid, several, or ran out of budget;
the scan lost the clue numbers) files it here, in clues_only/<series>/<id>.json,
shaped by $defs/cluesOnly in tools/data/puzzle.schema.json: each direction's
lights in printed order, each with its clue and, when the enumeration says, its
length. No positions and no answers, so there is no half-placed grid to write,
and no numbers but on a barred book's list (_barred_book_build).

THE BACKFILL FINISHES IT, for a record BUILDERS can promote: its filer and its
grid kind (its book's `grid` in tools/data/books.json). The rest cannot be
written, and those already held are never queued (solvable): a barred
book's list waits until it keeps its printed clue numbers, which its grid is
worked out from (_barred_book_build; acquire_book.settle_barred files one
straight to puzzles/ where the book's key settles its grid). tools/daily_update.sh and
tools/prereset_plan.py queue the promotable ones with the unsolved puzzles. The solver answers each clue in order; tools/apply_solution.py then
derives the one grid those answers cross in (tools/reconstruct_grid.py with
`words`, no clue numbers), numbers it, files the puzzle in puzzles/ through the
filer's own builder with every check a solved grid gets, and this file goes:
write_puzzle_file removes the clues-only copy of any id it files. A puzzle is
in exactly one of the two states.

The site never sees this folder: it reads puzzles/ alone.
"""
from __future__ import annotations

import clue_text
import datetime
import itertools
import json
import math
import re
import sys
from pathlib import Path
import barred_walk
import provenance
import known_grids
import puzzle_paths
import third_way
from groups import pointer_target, splits

TOOLS = Path(__file__).resolve().parent


ROOT = TOOLS.parent
DIR = ROOT / "clues_only"
DIRECTIONS = ("across", "down")
# The derivation's search budget. The answers of 68 refused book solves, searched to 60M nodes (12-24): 35 crossed in
# one grid, 34 of those needing over 8M (acquire_book.py's budget for a list with no answers) and none over 26M.
NODE_BUDGET = 40_000_000
NO_GRID = "the search found no grid"      # a search's word that it ended with nothing


def path_for(pid, root=None):
    """Where clues-only puzzle `pid` is held, whether or not it is. `root` is
    a scratch tree's clues_only/ (acquire_book.py without --puzzle-dir)."""
    return (root or DIR) / puzzle_paths.series_folder(pid) / f"{pid}.json"


def find(pid, root=None):
    """The clues-only file for `pid`, or None."""
    path = path_for(pid, root)
    return path if path.is_file() else None


def read_path(path):
    """The record in `path`, or None when it is gone: a held file is filed or removed
    while queues are reading the folder."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def read(pid, root=None):
    """The held record of `pid`, or None: not held, or gone since it was listed (read_path)."""
    return read_path(path_for(pid, root))


def files(root=None):
    """Every held clues-only file under `root` (default DIR)."""
    return sorted((root or DIR).glob("*/*.json"))


def is_scrap(text, length, count):
    """Whether a light is an OCR scrap and not a clue: no length, no
    enumeration, and no word of four letters the lexicon knows ("mortahwn-=",
    "won =", "m ONAN", the numbers of a column read as letters). A cross
    reference ("See 22") is a clue. The scrap at the foot of a clue list is
    the page's rule or the next column's edge; kept, the list has a light more
    than any grid holds ("no single grid holds these answers: 14 down answers
    for 15 down clues": book-11015, 11028, 12040)."""
    import ocr_clues
    if length or count or re.match(r"\s*see\b", text or "", re.I):
        return False
    return not any(len(w) >= 4 and ocr_clues.is_word(w)
                   for w in re.findall(r"[A-Za-z']+", text or ""))


def is_trailing_scrap(light):
    """is_scrap for a light_spec light ([number, length, source, printed]);
    a light with no text at all is not one, it is a problem (lights_from_spec)."""
    printed = (light[3] if len(light) > 3 else None) or {}
    text = printed.get("clue")
    return bool(text) and is_scrap(text, light[1], printed.get("enumeration"))


def is_uncounted_tail(light):
    """Whether a light_spec light at the END of a list is text after the last
    counted clue (a printed note, a caption, the next column's words): a list
    ends on a clue with its count or a cross reference ("See 22"), so what
    follows is not a light. A clue whose count was lost in the MIDDLE of a
    list is kept: only the tail is judged."""
    printed = (light[3] if len(light) > 3 else None) or {}
    text = printed.get("clue") or ""
    return bool(text) and not (light[1] or printed.get("enumeration")
                               or re.match(r"\s*see\b", text, re.I))


def lights_from_spec(across, down):
    """({"across": [...], "down": [...]}, problems) from light_spec lights
    ([number, length, source, printed]). A light with no clue text is a problem:
    nothing could answer it, so the puzzle would never leave this state."""
    import enumeration
    from puzzle_io import has_words
    clues, problems = {}, []
    for direction, spec in (("across", across), ("down", down)):
        if not spec:
            problems.append(f"no {direction} clues were read: the split lost "
                            f"that list or its heading, so these are not the "
                            f"puzzle's clues")
        out = []
        spec = list(spec or ())
        while spec and (is_trailing_scrap(spec[-1]) or is_uncounted_tail(spec[-1])):
            spec.pop()
        for i, light in enumerate(spec, 1):
            printed = light[3] if len(light) > 3 else None
            text = (printed or {}).get("clue")
            if not text:
                problems.append(f"{direction} light {i} has no clue text")
                continue
            count = (printed or {}).get("enumeration")
            # A count that withholds its breaks, "(7, two words)", is already
            # in the words (tools/parse_penguin_book.py), its total the count.
            line = f"{text} ({count})" if count and not enumeration.worded(text) else text
            item = {"clue": enumeration.clue(
                line, missing=not has_words(enumeration.split(line)[0]))}
            if light[1]:
                item["length"] = light[1]
            out.append(item)
        clues[direction] = out
    return clues, problems


def corrects(record, across, down, neighbours=()):
    """Whether a re-read's lights (light_spec [number, length, source, printed])
    correct the held clues-only `record`: its clue list is one no grid can hold
    (implausible) or has a clue that is not a clue's own text (junk_in_clue: a
    clue number or another clue run in), and the re-read's has neither fault.
    The held list is then replaced whole; one the re-read does not better is
    left as it is, and a count or clue the text does not give is never
    supplied. A held list that is a grid's already is corrected too when the
    re-read has more lights and loses none of its words: a list can lose its
    last clues and still pair off (book-16008, 16031). A held record has no answers or annotations (cluesOnly carries
    none): a puzzle that does is in puzzles/ and a re-read never reaches it
    (acquire_book.select_unfiled)."""
    if not record:
        return False
    clues, problems = lights_from_spec(across, down)
    faulty = implausible(record) or junk_in_clue(record)
    if not faulty and not problems:
        # Plausible but short: the re-read holds more lights, in every direction
        # it holds at least as many as the held list.
        held = record.get("clues") or {}
        faulty = (all(len(clues.get(d) or []) >= len(held.get(d) or []) for d in DIRECTIONS)
                  and sum(len(v) for v in clues.values()) > sum(len(v) for v in held.values()))
    if not faulty:
        return False
    new = {"id": record["id"], "clues": clues}
    return (not problems and same_puzzle(record, clues)
            and implausible(new) is None and junk_in_clue(new) is None
            and not words_lost(record, clues, neighbours))


def _words(clues):
    """Counter of the words of four letters or more over a clues dict's clue
    texts, lower-cased, a word broken across a line ("Parlia- ment") put whole."""
    from collections import Counter
    return Counter(w for lights in (clues or {}).values() for l in lights
                   for w in re.findall(r"[a-z]{4,}", re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "",
                                             ((l.get("clue") or {}).get("text") or "").lower())))


def words_lost(record, clues, neighbours=()):
    """How many words the held `record` has that `clues` (a re-read) does not:
    a correction is made only where the list gets plainly better, and a clue
    word dropped is not (a clue number or a run-in clue only adds words)."""
    import ocr_clues
    new = _words(clues)
    # A held list can have run on into the page of the puzzle next to it (a
    # clue page the split did not see, book-23035): what it holds of that
    # puzzle's clues (`neighbours`, each {"across": [...], "down": [...]}) is
    # not lost, it was never this puzzle's.
    for other in neighbours:
        new = new + _words(other)
    # A held word the lexicon lacks is the OCR's noise ("omaaidamnwnangry"):
    # a re-read that drops it loses nothing.
    return sum(max(0, n - new[w]) for w, n in _words(record.get("clues")).items()
               if ocr_clues.is_word(w))


def stray_light(record):
    """(direction, index) of the one light that is no clue, or None: a page's footer or a caption read into
    the list ("oi dee", "hotels"). It prints no count, no known grid has the list's lengths, and exactly one
    has them without it. is_scrap judges the words alone and only a list's end, so it leaves these in, and
    the solve then answers one clue fewer than the list holds (book-26049). A light with three words of four
    letters may be a clue that lost its count, and is kept: with their own grid off file, 6 of 9,362 clues of
    filed books would otherwise have gone."""
    import ocr_clues
    clues = record.get("clues") or {}
    if "across" not in clues or "down" not in clues:
        return None
    dims = record["dimensions"]
    lengths = {d: [light.get("length") for light in clues[d]] for d in DIRECTIONS}
    if known_grids.matches(lengths["across"], lengths["down"], dims["cols"], dims["rows"]):
        return None
    found = []
    for d in DIRECTIONS:
        for i, light in enumerate(clues[d]):
            clue = light.get("clue") or {}
            if light.get("length") or clue.get("enumeration") or re.match(r"\s*see\b", clue.get("text") or "", re.I):
                continue
            if sum(len(w) >= 4 and ocr_clues.is_word(w) for w in re.findall(r"[A-Za-z']+", clue.get("text") or "")) > 2:
                continue
            rest = {**lengths, d: lengths[d][:i] + lengths[d][i + 1:]}
            if len(known_grids.matches(rest["across"], rest["down"], dims["cols"], dims["rows"])) == 1:
                found.append((d, i))
    return found[0] if len(found) == 1 else None


def _squash(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def same_puzzle(record, clues):
    """Whether `clues` ({"across": [...], "down": [...]}) read the puzzle
    `record` holds and not another: most of the new clues open with words the
    held clues hold. A book's split can move, so the re-read at a position may
    be the puzzle printed next to it; its clues share almost nothing."""
    held = "|".join(_squash((l.get("clue") or {}).get("text"))
                    for lights in (record.get("clues") or {}).values() for l in lights)
    keys = [k[:20] for lights in clues.values() for l in lights
            if (k := _squash((l.get("clue") or {}).get("text")))]
    return bool(keys) and 2 * sum(k in held for k in keys) > len(keys)


def keep_held(held, clues):
    """`clues` ({"across": [...], "down": [...]}) with each clue the held
    record already has put back as it is held: the same words and length (or
    the held words are the front of the new, a tail of junk since trimmed). A
    correction replaces the clues the text reads better and no others, so a
    clue read the same keeps its held spelling, quotes and trimming."""
    def key(item):
        return re.sub(r"[^a-z0-9]", "", ((item.get("clue") or {}).get("text") or "").lower())
    out = {}
    for direction, items in clues.items():
        pool = list((held.get("clues") or {}).get(direction) or [])
        merged = []
        for item in items:
            k = key(item)
            hit = next((h for h in pool if key(h) and item.get("length") == h.get("length")
                        and re.fullmatch(r"\d+(?:[,\-.;:/' ]\d+)*", (h.get("clue") or {}).get("enumeration") or "0")
                        and k.startswith(key(h))), None)
            if hit is not None:
                pool.remove(hit)
                merged.append(hit)
            else:
                merged.append(item)
        out[direction] = merged
    return out


def keep_grid(held, record):
    """`record` with the grid proved for the held copy of it (`grid`, `bars`), which a re-read of the page does not
    state. The light lengths are that grid's, so they stay as held too, and where the re-read has another number of
    clues its clues are not taken (12-31: a re-read of book-9045 dropped its grid and three lengths the grid had put
    right). The words are the re-read's."""
    if not held.get("grid") or record.get("grid") or held.get("dimensions") != record.get("dimensions"):
        return record
    was, new = held["clues"], record["clues"]
    out = {**record, **{k: held[k] for k in ("grid", "bars") if k in held}}
    if {d: len(v) for d, v in was.items()} != {d: len(v) for d, v in new.items()}:
        return {**out, "clues": was}
    return {**out, "clues": {d: [{**n, "length": w["length"]} for w, n in zip(was[d], new[d])] for d in new}}


def write(record, root=None):
    """Write `record` ($defs/cluesOnly) and return its path. Refused, with
    puzzle_integrity.RefusedWrite, when it breaks the schema or the id is
    already filed with a grid; the first day held is kept across re-reads."""
    import puzzle_integrity
    import puzzle_schema
    import dashes
    import json_merge
    import leading_quote
    import quotes
    record = quotes.straighten_clues_only(record)   # stored straight, like puzzles/
    record = dashes.normalise_clues_only(record)    # house dash and ellipsis, likewise
    record = leading_quote.normalise_clues_only(record)  # no stray leading quote or leaked number
    old = read(record["id"], root)
    if old:
        first = min(old["source"]["acquiredOn"], record["source"]["acquiredOn"])
        record = {**record, "source": {**record["source"], "acquiredOn": first}}
        if old.get("asymmetric") and old.get("dimensions") == record.get("dimensions"):
            record["asymmetric"] = True   # confirmed from the page; a re-read does not state it
        record = keep_grid(old, record)
    record = puzzle_schema.order(puzzle_schema.prune(record), puzzle_schema.CLUES_ONLY)
    puzzle_integrity.refuse_bad_clues_only(record)
    path = path_for(record["id"], root)
    path.parent.mkdir(parents=True, exist_ok=True)
    json_merge.save_puzzle(path, record)
    return path


def book_size(identifier, position):
    """The side of the grid book `identifier` prints at `position`: 15, or its section's `size`
    (tools/data/books.json `sections`: the Herald books' Wee Stinkers are 13x13)."""
    import series
    row = series.BOOK_BY_IDENTIFIER.get(identifier) or {}
    return next((s["size"] for s in row.get("sections", ()) if s["first"] <= position <= s["last"]), 15)


def book_barred(identifier):
    """Whether book `identifier` prints barred grids (tools/data/books.json `grid`)."""
    import series
    return (series.BOOK_BY_IDENTIFIER.get(identifier) or {}).get("grid") == "barred"


def from_book(meta, across, down, generator, preamble=None, size=15):
    """(record, problems) for a book puzzle whose grid was not found. `meta` is
    file_penguin_puzzle.build's puzzle for it (id, number, name, setter, year,
    source.url), so the id and title are the ones the grid puzzle will carry.
    `preamble` is the setter's instructions the book prints above the clues."""
    clues, problems = lights_from_spec(across, down)
    if stray := stray_light({"dimensions": {"cols": size, "rows": size}, "clues": clues}):
        del clues[stray[0]][stray[1]]
    record = {key: meta[key] for key in ("id", "number", "series", "name", "setter",
                                         "date", "year") if meta.get(key)}
    record.update({**({"preamble": preamble} if preamble else {}),
                   "dimensions": {"cols": size, "rows": size},
                   "source": {"url": meta["source"]["url"], "acquiredBy": generator,
                              "acquiredOn": datetime.date.today().isoformat()},
                   "clues": clues})
    return record, problems


def from_jigsaw(meta, clues, preamble, generator, grid=None, bars=None):
    """(record, problems) for a book jigsaw: one list of clues printed with no
    numbers and no across or down, under the instruction `preamble` ("Method:
    solve the clues and enter the answers jigsaw-wise, wherever they will go").
    `clues` are [(text, enumeration)] in printed order. The record holds them
    as `unplaced` with `cluesUnplaced`; the solve answers them in that order
    and the filer's JIGSAW_BUILDERS entry fits the answers into the grid.
    `grid` is the blank diagram the paper printed, rows of "." (a light's
    cell) and "#" (a block), kept on the record; `bars` is a barred one's, as
    a puzzle's `bars`. Without either the record is of a 15x15 whose grid the
    answers must give."""
    import enumeration
    import puzzle_schema
    from puzzle_io import has_words
    out, problems = [], []
    for i, (text, count) in enumerate(clues, 1):
        if not text:
            problems.append(f"clue {i} has no clue text")
            continue
        line = f"{text} ({count})" if count else text
        item = {"clue": enumeration.clue(line, missing=not has_words(enumeration.split(line)[0]))}
        if cells := clue_text.count_total(count or "") or (enumeration.worded(line) or (0,))[0]:
            item["length"] = cells
        out.append(item)
    if not out:
        problems.append("no clues were read")
    record = {key: meta[key] for key in ("id", "number", "series", "name", "setter",
                                         "date", "year") if meta.get(key)}
    drawn = grid or bars
    record.update({**({"preamble": preamble} if preamble else {}), "cluesUnplaced": True,
                   "dimensions": {"cols": len(drawn[0]), "rows": len(drawn)} if drawn else {"cols": 15, "rows": 15},
                   **({"grid": list(grid)} if grid else {}), **({"bars": list(bars)} if bars else {}),
                   "source": {"url": meta["source"]["url"], "acquiredBy": generator,
                              "acquiredOn": datetime.date.today().isoformat()},
                   "clues": {"unplaced": out}})
    if drawn and len({len(row) for row in drawn}) != 1:
        problems.append("the printed grid's rows are not all one length")
    return puzzle_schema.order(record, puzzle_schema.CLUES_ONLY), problems


# ----------------------------------------------------------- the derivation

def derive_grid(record, answers, max_nodes=NODE_BUDGET, max_black_run=None):
    """(grid rows, None) when exactly one grid holds these answers crossing,
    else (None, why). `answers` is {"across": [...], "down": [...]} in clue
    order. No clue number goes in: the grid numbers the lights. The grids on file
    that print these lengths are tried first (tools/known_grids.py): the one the
    answers all cross in is the grid, with no search. `max_nodes`
    is the search's bound (tools/book_keys.py, whose answers are a book's own
    key, spends more than a model's guess is worth)."""
    spec, words = [], []
    for direction in DIRECTIONS:
        lights, given = record["clues"][direction], answers.get(direction) or []
        if len(given) != len(lights):
            return None, (f"{len(given)} {direction} answers for "
                          f"{len(lights)} {direction} clues")
        for n, (light, word) in enumerate(zip(lights, given), 1):
            if word and light.get("length") and len(word) != light["length"]:
                return None, (f"{direction} answer {n}, {word}, is {len(word)} letters; "
                              f"its light is {light['length']}")
            spec.append((None, direction, light.get("length") or len(word)))
            words.append(word)
    dims = record["dimensions"]
    known = known_grids.matches([n for _, d, n in spec if d == "across"], [n for _, d, n in spec if d == "down"],
                                dims["cols"], dims["rows"])
    fit = [grid for grid in known if known_grids.clashes(grid, answers) == []]
    if len(fit) == 1:
        return list(fit[0]), None
    # A filer whose grids cap their block runs (`max_black_run`) is searched
    # under the cap first, and without it only when no capped grid fits.
    if max_black_run:
        got = _search(spec, dims, words, max_nodes, max_black_run)
        if got[0] is not None or got[1] != NO_GRID:
            return got
    return _search(spec, dims, words, max_nodes)


def _search(spec, dims, words, max_nodes, max_black_run=None):
    """One derive_grid search, kept in GRID_CACHE."""
    from reconstruct_grid import unique_grid
    key = grid_key(spec, dims, words, max_nodes, max_black_run)
    hit = _read_grid_cache(key)
    if hit is not None:
        return hit
    import ocr_remote  # the search runs on the desktop when one answers, here when not
    got = unique_grid(spec, cols=dims["cols"], rows=dims["rows"], words=words,
                      max_nodes=max_nodes, search=ocr_remote.twin_reconstruct,
                      max_black_run=max_black_run)
    _write_grid_cache(key, got)
    return got


#: Where derive_grid keeps each search's answer: apply_solution checks a fill
#: (--check-only), then writes it, then the annotation run checks again, and
#: one search costs minutes of CPU. Keyed by the search's inputs and its
#: own source (SEARCH_CODE), so new search code searches again.
GRID_CACHE = Path.home() / ".cache" / "clues_only_grids"
SEARCH_CODE = ("reconstruct_grid.py", "twin_search.py")


def grid_key(spec, dims, words, max_nodes=NODE_BUDGET, max_black_run=None):
    import hashlib
    code = b"\0".join((TOOLS / name).read_bytes() for name in SEARCH_CODE)
    blob = json.dumps([spec, dims["cols"], dims["rows"], words, max_nodes, max_black_run], default=str)
    return hashlib.sha256(code + b"\0" + blob.encode()).hexdigest()[:32]


def _read_grid_cache(key):
    try:
        got = json.loads((GRID_CACHE / f"{key}.json").read_text())
        return got["grid"], got["why"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _write_grid_cache(key, got):
    import os
    grid, why = got
    if why and ("budget" in why or "unusable" in why):  # a host-dependent or odd outcome: search again next time
        return
    try:
        GRID_CACHE.mkdir(parents=True, exist_ok=True)
        tmp = GRID_CACHE / f"{key}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps({"grid": grid, "why": why}))
        os.replace(tmp, GRID_CACHE / f"{key}.json")
    except OSError:
        pass


def entries_from_grid(grid, across, down):
    """The puzzle's entry list: grid geometry married to the printed clues.

    THE NUMBERS COME FROM THE GRID, never from the OCR. tools/puzzle_integrity
    .py checks that a puzzle's clue numbers are a function of its grid, so the
    derived numbering is the only one that can be right -- and the OCR'd digit,
    which is among the worst-read tokens on the page, is corroboration only.
    Both lists are in printed (row-major) order, which is the order
    tools/light_spec.py emits and the order this walk produces, so they zip.
    """
    return entries_from_slots(slots_of(grid, lambda c: c == "."), across, down)


def entries_from_slots(found, across, down):
    """entries_from_grid for the lights `found` ([(number, x, y, length, direction)], slots_of's shape) of a grid
    of any kind."""
    slots = {"across": [], "down": []}
    for number, x, y, run, direction in found:
        slots[direction].append((number, x, y, run))

    entries, problems = [], []
    for direction, spec in (("across", across), ("down", down)):
        got = slots[direction]
        if len(got) != len(spec):
            problems.append(
                f"the grid prints {len(got)} {direction} lights but the clue "
                f"list holds {len(spec)}; they cannot be matched up")
            continue
        for (num, x, y, run), light in zip(got, spec):
            printed = light[3] if len(light) > 3 else None
            clue = (printed or {}).get("clue")
            if not clue:
                problems.append(
                    f"{num}-{direction} has no clue text: it is a linked light "
                    f"whose partner printed no 'See' entry, so the book's own "
                    f"words for it were never on the page this was read from")
                continue
            if run != light[1] and light[1] is not None:
                problems.append(
                    f"{num}-{direction} is {run} cells in the grid but its "
                    f"enumeration reads {light[1]}")
            entries.append({"number": num,
                            "direction": direction, "position": {"x": x, "y": y},
                            "length": run, "clue": clue,
                            "enumeration": (printed or {}).get("enumeration")})
    entries.sort(key=lambda e: (e["number"], e["direction"] != "across"))
    return entries, problems


# ------------------------------------------------------------ linked clues
#
# A book prints a linked answer's whole count over its leader and "See N" at each other light. A clue list
# has no numbers, so which light is No N is known only from the grid: every light whose count fits is tried
# as the leader, and the grid's numbering says which it was.

# The most ways of naming leaders and sharing their answers out that are tried.
MAX_SHARINGS = 32
MAX_LEADERS = 5000


def _pointed(record):
    """{N: [(direction, index)]} of the lights whose clue is nothing but "See N"."""
    out = {}
    for d in DIRECTIONS:
        for i, light in enumerate(record["clues"][d]):
            n = pointer_target((light.get("clue") or {}).get("text"), counted=True)
            if n is not None:
                out.setdefault(n, []).append((d, i))
    return out


def _leaders(record, pointed):
    """[((direction, index), letters its count totals)] of the lights that may lead a linked answer."""
    import enumeration
    partners = {key for keys in pointed.values() for key in keys}
    return [((d, i), total) for d in DIRECTIONS for i, light in enumerate(record["clues"][d])
            if (d, i) not in partners
            and (total := sum(enumeration.counts((light.get("clue") or {}).get("enumeration"))))]


def _linked_lengths(record):
    """Each way the lengths of a list with "See N" lights may read when a leader is given its linked total as
    its length: the leader's light is that total less its partners' printed lengths, or unknown where a
    partner prints none. [] when no light is given as a linked total; None when there are too many to try."""
    pointed = _pointed(record)
    clues = record["clues"]
    lengths = {d: [light.get("length") for light in clues[d]] for d in DIRECTIONS}
    options = []
    for partners in pointed.values():
        printed = [lengths[d][i] for d, i in partners]
        ways = []
        for (d, i), total in _leaders(record, pointed):
            if lengths[d][i] not in (None, total):
                continue
            own = None if None in printed else total - sum(printed)
            if own is None or own > 0:
                ways.append(((d, i), own))
        if ways:
            options.append(ways)
    if math.prod(map(len, options)) > MAX_LEADERS:
        return None
    out = []
    for choice in itertools.product(*options) if options else ():
        if len({key for key, _ in choice}) == len(choice):
            got = {d: list(lengths[d]) for d in DIRECTIONS}
            for (d, i), own in choice:
                got[d][i] = own
            out.append(got)
    return out


def _cuts(light, total, lengths, words, mid_word=False):
    """Each way to share a linked answer out among its lights, the leader's first: [[letters, ...]].
    `words` are the answers given for them: either each its own light's share, or the leader's the whole.
    The printed `lengths` cut it where they fit one light each; else the shares as given; else the word
    breaks (groups.splits). One count for them all, with more words than lights ("(4,2,3,4)" for three), does
    not print which words are whose: the lengths are then the reader's own break, and shares given at another
    word break are a way too. `mid_word`: the shares given that end inside a word, and those alone, which no length read off
    the count allows (Araucaria's "(4,5)" for NINES + IDES, "nine sides")."""
    head, *tail = words
    shared = len(head) + sum(map(len, tail)) == total
    if mid_word:
        ends = set(itertools.accumulate(int(n) for n in re.findall(r"\d+", light["clue"].get("enumeration") or "")))
        return [words] if shared and total in ends and not {*itertools.accumulate(map(len, words))} <= ends else []
    if shared:
        whole = "".join(words)
    elif len(head) == total and (all(w == head for w in tail) or head.endswith("".join(tail))):
        whole = head
    else:
        return []
    first, *rest = lengths
    group = {"answer": whole, "enumeration": light["clue"].get("enumeration"),
             "lights": [(k, "across") for k in range(len(words))]}
    if None not in rest:
        for own in (first, total - sum(rest) if first == total else None):
            if own and own + sum(rest) == total:
                at = [0, *itertools.accumulate([own, *rest])]
                cut = [whole[a:b] for a, b in itertools.pairwise(at)]
                doubted = shared and words != cut and words in [[w for _, w in split] for split in splits(group)]
                return [cut, words] if doubted else [cut]
    if shared:
        return [words]
    return [[letters for _, letters in split] for split in splits(group)
            if all(n in (None, len(letters)) for n, (_, letters) in zip(rest, split[1:]))]


def linked_sharings(record, answers, mid_word=False):
    """[(record, answers, {leader: [partners]})] for each way the "See N" lights of `record` share their
    leaders' `answers`, every light (a (direction, index)) given its own letters and length. [] when the
    list has no pointer, or one that no light's count and answers account for. `mid_word`: a linked answer may also be shared
    out as the answers give it, inside a word (_cuts)."""
    clues = record["clues"]
    if any(len(answers.get(d) or []) != len(clues[d]) for d in DIRECTIONS):
        return []
    pointed = _pointed(record)
    options = []
    for partners in pointed.values():
        ways = []
        for (d, i), total in _leaders(record, pointed):
            for order in itertools.permutations(partners):
                run = [(d, i), *order]
                given = clues[d][i], total, [clues[a][b].get("length") for a, b in run], [answers[a][b] for a, b in run]
                cuts = _cuts(*given)
                for cut in cuts + [own for own in (_cuts(*given, mid_word=True) if mid_word else ()) if own not in cuts]:
                    ways.append(((d, i), tuple(zip(run, cut))))
        if not ways:
            return []
        options.append(ways)
    out = []
    for choice in itertools.product(*options) if options else ():
        if len({leader for leader, _ in choice}) != len(choice):
            continue
        new = {**record, "clues": {**clues, **{d: [dict(light) for light in clues[d]] for d in DIRECTIONS}}}
        given = {**answers, **{d: list(answers[d]) for d in DIRECTIONS}}
        groups = {}
        for leader, shares in choice:
            groups[leader] = [key for key, _ in shares[1:]]
            for (d, i), letters in shares:
                new["clues"][d][i]["length"] = len(letters)
                given[d][i] = letters
        out.append((new, given, groups))
        if len(out) == MAX_SHARINGS:
            break
    return out


def _book_build(record, answers, max_nodes=NODE_BUDGET):
    """(puzzle, problems): the blocked or barred grid `answers` cross in, as the grid
    puzzle, unsolved. A list with "See N" lights is built under each sharing of
    its linked answers (linked_sharings), and exactly one must be held by a grid
    that numbers each leader N; puzzle["_parts"] then gives each linked light
    its letters. As read when there is no such sharing."""
    if record.get("numberedLists"):
        return _lists_build(record, answers)
    if third_way.called(record):
        return _three_ways_build(record, answers)
    built, why = {}, None
    for mid_word in (False, True):
        for new, given, groups in linked_sharings(record, answers, mid_word):
            puzzle, parts, problems = _book_grid(new, given, max_nodes, groups)
            if puzzle is None:
                why = problems
                continue
            puzzle["_parts"] = parts
            built[json.dumps(puzzle, sort_keys=True)] = puzzle
        if built:   # shares that end inside a word are tried only where no other way has a grid
            break
    if len(built) == 1:
        return next(iter(built.values())), []
    if built:
        return None, [f"the linked answers share out {len(built)} ways, each in a grid"]
    puzzle, _, problems = _book_grid(record, answers, max_nodes, {})
    return puzzle, problems if puzzle is not None else why or problems


def _book_grid(record, answers, max_nodes, groups):
    """(puzzle, {entry id: letters} of the linked lights, problems): `record`'s grid puzzle, through
    file_penguin_puzzle.build: the same builder a book puzzle whose grid was found at read time goes
    through, which links each "See N" light to No N. Each of `groups` ({leader: [partners]}, lights as
    (direction, index)) must come out linked."""
    import source_rows
    from groups import entry_id
    bars = None
    if record.get("grid"):
        # A grid proved outside this search (which can run out of budget): the answers must all cross in it.
        grid, why = record["grid"], "the record's own grid does not hold them"
        if known_grids.clashes(grid, answers) != []:
            grid = None
    else:
        grid, why = derive_grid(record, answers, max_nodes)
    if grid is None:
        if why == NO_GRID:
            # A book of blocked grids prints its specials barred (Araucaria's, 12x10).
            walked, why = barred_walk.numbered(answers["across"], answers["down"])
            bars = walked and walked["bars"]
            why = why and f"{NO_GRID}, and {why}"
        if not bars:
            return None, {}, [f"no single grid holds these answers: {why}"]
    drawn, lights = bars or grid, _printed_lights(record)
    if record.get("grid") and source_rows.counts_altered(record.get("id"), record.get("preamble")):
        # Its counts are the answers' before the change: _altered_counts holds them to the row's rule below.
        lights = tuple([(light[0], None, *light[2:]) for light in spec] for spec in lights)
    entries, problems = (entries_from_slots(numbered_slots(bars), *lights) if bars else entries_from_grid(grid, *lights))
    linked, more = _own_tails(record, entries)
    if problems or more:
        return None, {}, problems or more
    altered, why = _altered_counts(record, entries) if record.get("grid") else ((), None)
    if why:
        return None, {}, [why]
    puzzle, problems = _book_puzzle(record, entries, len(drawn[0]), len(drawn), altered, linked)
    if problems:
        return None, {}, problems
    if bars:
        puzzle["bars"] = list(bars)
    if DIAGONAL in record["clues"]:
        problems = ["a barred grid with a diagonal light"] if bars else _with_diagonals(record, puzzle, answers)
        if problems:
            return None, {}, problems
    # The kth light of a direction, in clue order, is its kth by number.
    ids = {(d, i): entry_id(e) for d in DIRECTIONS
           for i, e in enumerate(sorted((e for e in puzzle["entries"] if e["direction"] == d and not e.get("cells")),
                                        key=lambda e: e["number"]))}
    linked = {e["group"][0]: e["group"] for e in puzzle["entries"] if e.get("group")}
    parts = {}
    for leader, partners in groups.items():
        if set(linked.get(ids[leader], ())) != {ids[key] for key in (leader, *partners)}:
            return None, {}, [f"{ids[leader]} is not the light its \"See N\" clues point at"]
        parts.update({ids[d, i]: answers[d][i] for d, i in (leader, *partners)})
    return puzzle, parts, []


def _lists_build(record, answers):
    """(puzzle, problems) of a page that numbers its across list and its down list each from 1, the down lights in no order of
    their own (`numberedLists`, tools/numbered_lists.py): the one barred grid with no black square that `answers`, as entered,
    fill both ways."""
    import numbered_lists
    from reconstruct_grid import light_cells
    lists, size = record["numberedLists"], record["dimensions"]
    if [part["way"] for part in lists] != [*DIRECTIONS] or [part["lines"] for part in lists] != [[1, size["rows"]], [1, size["cols"]]]:
        return None, ["numberedLists of a clue list are its across list and its down one, each of every line"]
    if any(len(answers[d]) != len(record["clues"][d]) or not all(answers[d]) for d in DIRECTIONS):
        return None, ["the answers are not one a clue"]
    fit, why = numbered_lists.fitted(answers["across"], answers["down"], size["cols"])
    if why:
        return None, [why]
    bars, numbers = fit
    lists = [lists[0], {**lists[1], "numbers": numbers}]
    found, why = numbered_lists.lights(lists, bars)
    if why or len(bars) != size["rows"]:
        return None, [why or "the answers fill another number of rows"]
    called = {key: (name, number) for name, number, key, _ in found}
    # Each list's clues in the order of its lights in the grid, which is not the page's.
    printed = dict(zip(DIRECTIONS, _printed_lights(record)))
    ordered = [[printed[d][called[key][1] - 1] for key in light_cells(bars) if key[1] == d] for d in DIRECTIONS]
    entries, problems = entries_from_slots([(n, at[0][1], at[0][0], len(at), d) for (n, d), at in light_cells(bars).items()], *ordered)
    if problems:
        return None, problems
    puzzle, problems = _book_puzzle(record, entries, size["cols"], size["rows"])
    if problems:
        return None, problems
    at = {}
    for _, number, _, squares in found:
        at.setdefault(squares[0], set()).add(number)
    labels = numbered_lists.printed(found, {square: sorted(held) for square, held in at.items()})
    for e in puzzle["entries"]:
        name, number = called[e["number"], e["direction"]]
        e["label"] = f"{number} {name}"
    return {**puzzle, "bars": bars, "lightPaths": "line", "numberedLists": lists,
            "squareLabels": [[labels.get((y, x), "") for x in range(size["cols"])] for y in range(size["rows"])],
            "clueGroups": [{"heading": name.upper(), "lights": [f"{n}-{d}" for called_by, _, (n, d), _ in found if called_by == name]}
                           for name in (part["name"] for part in lists)]}, []


def in_list_order(puzzle):
    """The sort key of `puzzle`'s entries in the order their list prints their clues: by the number the page gives them."""
    return (lambda e: int(e["label"].split()[0])) if "numberedLists" in puzzle else (lambda e: e["number"])


def _printed_lights(record):
    """[across, down]: `record`'s clues in entries_from_slots' shape, a blank for one the page left without words."""
    return [[[None, light.get("length"), "clues-only", {"clue": " " if light["clue"].get("missing") else light["clue"].get("text"),
                                                        "enumeration": light["clue"].get("enumeration")}]
             for light in record["clues"][d]] for d in DIRECTIONS]


# The heading some blocked grids print a third list of clues under, and that list's key on the record and in the fill.
DIAGONAL = "diagonal"


def lists_of(record):
    """The keys of `record`'s clue lists, and of its fill: across, down, and the third where the page heads one."""
    third = (third_way.called(record) or "").lower() or DIAGONAL
    return [*DIRECTIONS, *([third] if third in record["clues"] else [])]


def _listed_entry(number, direction, squares, light):
    """The unsolved entry of a clue-only `light` that runs through `squares`, no plain run."""
    from file_penguin_puzzle import separators
    import enumeration
    entry = {"number": number, "direction": direction, "position": {"x": squares[0][0], "y": squares[0][1]}, "length": len(squares),
             "cells": [{"x": x, "y": y} for x, y in squares], "solution": None}
    count, eid = light["clue"].get("enumeration"), f"{number}-{direction}"
    # A count that is the answer's before the preamble's change cuts no light.
    breaks = separators([eid], {eid: entry}, count, {}) if count and light.get("length") in (None, len(squares)) else {}
    printed = f"{light['clue']['text']} ({count})" if count else light["clue"]["text"]
    return {**entry, "clue": enumeration.clue(printed, separators=breaks.get(eid))}


def _three_ways_build(record, answers):
    """(puzzle, problems) of a page of hexagons with a third list (`board.third`, tools/third_way.py): the record has the page's
    `board`, its `grid` ("." open, "#" black, "o" not on the paper) and the printed number of every clue."""
    from groups import entry_id
    name, grid, size = third_way.called(record), record.get("grid"), record["dimensions"]
    lists = {"across": "across", "down": "down", "third": name.lower()}
    if not grid or len(grid) != size["rows"] or any(len(row) != size["cols"] or set(row) - set(".#o") for row in grid):
        return None, [f"a board of three ways goes with its grid, {size['rows']} rows of {size['cols']}"]
    lights = third_way.runs({(x, y) for y, row in enumerate(grid) for x, ch in enumerate(row) if ch == "."}, record["board"].get("bars") or ())
    printed, held, entries, third = third_way.numbers(lights), {}, [], []
    for way, key in lists.items():
        runs = sorted((printed[at], run) for (w, at), run in lights.items() if w == way)
        clues, words = record["clues"].get(key) or [], answers.get(key) or []
        if [light.get("number") for light in clues] != [n for n, _ in runs]:
            return None, [f"the {key} clues are not numbered as the grid's lights are: {', '.join(str(n) for n, _ in runs)}"]
        for (n, run), light, word in zip(runs, clues, words + [""] * len(runs)):
            if len(word or "") != len(run) or any(held.setdefault(at, ch) != ch for at, ch in zip(run, word)):
                return None, [f"{n} {key}: the record's own grid does not hold {word or 'an answer not given'}"]
            if way == "third":
                third.append({**_listed_entry(len(printed) + len(third) + 1, "down", run, light), "label": f"{n} {name}"})
            else:
                entries.append({"number": n, "direction": way, "position": {"x": run[0][0], "y": run[0][1]}, "length": len(run),
                                "clue": light["clue"]["text"], "enumeration": light["clue"].get("enumeration")})
    altered, why = _altered_counts(record, [*entries, *({**e, "enumeration": e["clue"].get("enumeration")} for e in third)])
    if why:
        return None, [why]
    puzzle, problems = _book_puzzle(record, entries, size["cols"], size["rows"], altered)
    if problems:
        return None, problems
    puzzle["entries"] += third
    ids = {"across": [], "down": [], name.lower(): [entry_id(e) for e in third]}
    for e in puzzle["entries"][:len(entries)]:
        ids[e["direction"]].append(entry_id(e))
    puzzle.update(board=dict(record["board"]), lightPaths="line",
                  squareLabels=[[str(printed.get((x, y), "")) for x in range(size["cols"])] for y in range(size["rows"])],
                  clueGroups=[{"heading": key.upper(), "lights": ids[key]} for key in record["clues"]])
    if any("o" in row for row in grid):
        puzzle["blank"] = ["".join("o" if ch == "o" else "." for ch in row) for row in grid]
    return puzzle, []


def _with_diagonals(record, puzzle, answers):
    """Why the clues the page prints under DIAGONAL are not on the blocked `puzzle` ([] when they are now): each starts at
    the square its `number` is printed in and runs corner to corner over white squares, the one way in which every crossing
    letter is its answer's (`answers`, each list in clue order). It is stored under the direction its number has no light
    in, down first, with its `cells` (docs/PUZZLE_FORMAT.md, lightPaths)."""
    from groups import cells, entry_id
    lights, words, entries, held = record["clues"][DIAGONAL], answers.get(DIAGONAL) or (), puzzle["entries"], {}
    if len(words) != len(lights) or not all(words):
        return [f"{len(lights)} diagonal clues and {sum(map(bool, words))} answers to them"]
    for d in DIRECTIONS:
        for e, word in zip((e for e in entries if e["direction"] == d), answers[d]):
            held.update(zip(cells(e), word or ()))
    starts = {e["number"]: (e["position"]["x"], e["position"]["y"]) for e in entries}
    taken, added = {entry_id(e) for e in entries}, []
    for light, word in zip(lights, words):
        n = light.get("number")
        free = [f"{n}-{d}" for d in ("down", "across") if f"{n}-{d}" not in taken]
        if n not in starts or not free or light.get("length") not in (None, len(word)):
            return [f"{n}-diagonal: no numbered square of the grid can start it, or its count is not its answer's"]
        (x, y), ways = starts[n], []
        for dx, dy in itertools.product((1, -1), repeat=2):
            line = [(x + dx * k, y + dy * k) for k in range(len(word))]
            if all(held.get(at) == letter for at, letter in zip(line, word)):
                ways.append(line)
        if len(ways) != 1:
            return [f"{n}-diagonal: {word} runs {len(ways)} ways from its number over the letters of the other lights"]
        taken.add(free[0])
        added.append(_listed_entry(n, free[0].split("-")[1], ways[0], light))
    puzzle["clueGroups"] = [{"heading": DIAGONAL.upper(), "lights": [entry_id(e) for e in added]},
                            *({"heading": d.upper(), "lights": [entry_id(e) for e in entries if e["direction"] == d]}
                              for d in DIRECTIONS)]
    names, size = {at: str(n) for n, at in starts.items()}, puzzle["dimensions"]
    puzzle["lightPaths"] = "line"
    puzzle["squareLabels"] = [[names.get((x, y), "") for x in range(size["cols"])] for y in range(size["rows"])]
    puzzle["entries"] = sorted([*entries, *added], key=lambda e: (e["direction"], e["number"]))
    return []


def _own_tails(record, entries):
    """({leader's id: its answer's ids}, problems): the linked answers whose other lights have clues of their own, which
    the page states in the clue's printed number, "2, 31 (3,2,4)" (a clue's `group`). `entries` are the grid's, each
    direction in clue order. The first is the clue's own light and each other one prints no "See N"."""
    from groups import entry_id
    linked, problems, by_id = {}, [], {entry_id(e): e for e in entries}
    for d in DIRECTIONS:
        for light, e in zip(record["clues"][d], (e for e in entries if e["direction"] == d)):
            if not light.get("group"):
                continue
            ids = light["group"]
            if ids[0] != entry_id(e) or any(i not in by_id for i in ids):
                problems.append(f"{entry_id(e)}: the page links {' '.join(ids)}, which this grid does not number so")
            elif any(pointer_target(by_id[i]["clue"], counted=True) is not None for i in ids):
                problems.append(f"{entry_id(e)}: a light of its group only points at another, which links them by itself")
            else:
                linked[ids[0]] = list(ids)
    return linked, problems


def _book_puzzle(record, entries, cols, rows, altered=(), linked=None):
    """(puzzle, problems): `entries` as the grid puzzle of `record`'s book, unsolved, its instructions kept. `altered`:
    the ids of the lights whose count the preamble says is not theirs (_as_entered). `linked`: _own_tails' answers."""
    import series
    from file_penguin_puzzle import build
    index, position = divmod(record["number"], series.POSITIONS_PER_BOOK)
    identifier = next(b["identifier"] for b in series.BOOKS.values() if b["book_index"] == index)
    try:
        puzzle = build({"book_number": position, "setter": record.get("setter"),
                        "puzzle": {"dimensions": {"cols": cols, "rows": rows}, "entries": entries,
                                              "altered": altered, "linked": linked or {}}},
                       identifier, "unsolved", unsolved=True)
    except SystemExit as refusal:
        return None, [str(refusal)]
    if record.get("preamble"):
        puzzle["preamble"] = record["preamble"]
    return puzzle, []


# The barred fitter's budget: a real 12x12 with every entry given proves its one grid in some thousands of nodes.
BARRED_BUDGET = 1_000_000
# The barred lists whose own page proves no clue is lost from them, {id: how}: a grid found for one may have room for
# another light, which on any other list would be a light whose clue the page lost.
WHOLE_BARRED = {
    "book-31029": "six ciphers each encode the same number of clues, and the 36 held are six of each",
}


# On a barred list and its fill: the page draws one light with neither a number nor a clue, whose answer the solve gives.
# A list with the page's own `bars` names each such light in `unnumberedRuns`, and its fill gives a list of their answers.
UNNUMBERED = "unnumbered"


def numbered(record):
    """Whether every clue `record` holds keeps the number its paper prints: what a barred grid is worked out from."""
    clues = record.get("clues") or {}
    return all(clues.get(d) and all(light.get("number") for light in clues[d]) for d in DIRECTIONS)


def _barred_book_build(record, answers, max_nodes=BARRED_BUDGET):
    """(puzzle, problems): the one barred grid of `record`'s size that prints its clue numbers and holds its counts
    and `answers`, as the grid puzzle, unsolved. `answers` are the letters the squares hold, so an entry the
    preamble alters is given as entered; one not known is None or "". More than one grid is no grid
    (barred_grid.settle_sizes)."""
    import barred_grid
    from reconstruct_grid import light_cells
    if record.get("bars"):
        return _proved_bars_build(record, answers)
    if not numbered(record):
        return None, ["the clue list keeps no numbers, which a barred grid is worked out from"]
    dims = record["dimensions"]
    if any(len(answers[d]) != len(record["clues"][d]) for d in DIRECTIONS):
        return None, ["the answers are not one a clue"]
    printed = record
    record, why = _as_entered(printed, answers)
    if why:
        return None, [why]
    lights = [(light["number"], d, light.get("length"), word)
              for d in DIRECTIONS for light, word in zip(record["clues"][d], answers[d])]
    size, whole = (dims["cols"], dims["rows"]), record["id"] in WHOLE_BARRED
    bare = answers.get(UNNUMBERED) if record.get(UNNUMBERED) else None
    if record.get(UNNUMBERED) and not bare:
        return None, ["the light with neither number nor clue has no answer, and nothing else says where it goes"]
    got = (_with_unnumbered(lights, bare, size, max_nodes, whole) if bare else
           barred_grid.settle_sizes(lights, [size], max_nodes, whole=whole))
    if got["status"] != "settled":
        return None, [f"no single barred grid holds these answers: {got['status']}, {got['why']}"]
    cells = light_cells(got["bars"])
    run = cells.pop(got["bare"]) if bare else None
    # The page's numbers leave out the light it does not number.
    shift = {n: n - bool(bare and n > got["bare"][0]) for n, _ in cells}
    found = [(shift[n], at[0][1], at[0][0], len(at), d) for (n, d), at in cells.items()]
    entries, problems = entries_from_slots(found, *_printed_lights(record))
    if problems:
        return None, problems
    altered = [f"{new['number']}-{d}" for d in DIRECTIONS for old, new in zip(printed["clues"][d], record["clues"][d])
               if old.get("length") != new.get("length")]
    puzzle, problems = _book_puzzle(record, entries, *size, altered)
    if problems:
        return None, problems
    puzzle["bars"] = got["bars"]
    if bare:
        puzzle["unclued"] = [{"cells": [{"x": x, "y": y} for y, x in run], "solution": bare}]
        puzzle["unnumberedRuns"] = [{"x": run[0][1], "y": run[0][0], "direction": got["bare"][1], "length": len(run)}]
    return puzzle, []


def _proved_bars_build(record, answers):
    """_barred_book_build where the record holds the `bars` proved for it (its list may print no numbers), and in `grid` the
    squares in no light: `answers`, each list in the order of its lights, all known, have to be as long as those lights and
    agree at every crossing. A light the page neither numbers nor clues is in the record's `unnumberedRuns`, and its answer
    in `answers["unnumbered"]`, in their order."""
    import source_rows
    from reconstruct_grid import run_cells
    bars, size = record["bars"], record["dimensions"]
    if (len(bars[0]), len(bars)) != (size["cols"], size["rows"]):
        return None, ["the record's own bars are not of its size"]
    runs, bare = record.get("unnumberedRuns") or [], answers.get(UNNUMBERED) or []
    if len(runs) != len(bare) or not all(bare):
        return None, [f"the page draws {len(runs)} lights with neither number nor clue and the fill answers {len([w for w in bare if w])}"]
    if odd := set(_bare_runs(record)) - {slot[1:] for slot in numbered_slots(_drawn(record))}:
        return None, [f"unnumberedRuns: {way} from ({x}, {y}) is no light of the record's bars" for x, y, _, way in sorted(odd)]
    spec = _printed_lights(record)
    if source_rows.counts_altered(record["id"], record.get("preamble")):
        spec = [[(light[0], None, *light[2:]) for light in lights] for lights in spec]
    entries, problems = entries_from_slots(_own_slots(record), *spec)
    if problems:
        return None, problems
    held, seen = {}, {d: iter(answers[d]) for d in DIRECTIONS}
    lights = [(f"{n}-{d}", [(y + i, x) if d == "down" else (y, x + i) for i in range(run)], next(seen[d]) or "")
              for n, x, y, run, d in _own_slots(record)]
    lights += [(f"the unnumbered {run['direction']} light from ({run['x']}, {run['y']})", run_cells(run), word)
               for run, word in zip(runs, bare)]
    for name, at, word in lights:
        if len(word) != len(at) or any(held.setdefault(square, ch) != ch for square, ch in zip(at, word)):
            return None, [f"{name}: the record's own bars do not hold {word or 'an answer not given'}"]
    altered, why = _altered_counts(record, entries)
    if why:
        return None, [why]
    puzzle, problems = _book_puzzle(record, entries, size["cols"], size["rows"], altered)
    if problems:
        return None, problems
    puzzle["bars"] = list(bars)
    if runs:
        puzzle["unclued"] = [{"cells": [{"x": x, "y": y} for y, x in run_cells(run)], "solution": word}
                             for run, word in zip(runs, bare)]
        puzzle["unnumberedRuns"] = [dict(run) for run in runs]
    return puzzle, []


def _altered_counts(record, entries):
    """(the ids of `entries` whose printed count is not their light's, why not), on a page whose preamble alters some answers
    (source_rows.counts_altered, whose row they must keep to): the count is then the answer's before the change."""
    import enumeration
    import source_rows
    from groups import entry_id
    row = source_rows.counts_altered(record.get("id"), record.get("preamble"))
    if not row:
        return (), None
    said = {entry_id(e): (sum(enumeration.counts(e["enumeration"])), e["length"]) for e in entries if e.get("enumeration")}
    return tuple(eid for eid, (count, squares) in said.items() if count != squares), source_rows.misaltered(row, said)


def _as_entered(record, answers):
    """(record, why not): `record` with each light as long as its answer is once entered, where the preamble says the
    counts are not the lights' (source_rows.counts_altered, whose row the differences must keep to: "entered in code",
    two squares a letter). Any other record comes back as it is. The printed enumerations stay."""
    import source_rows
    row = source_rows.counts_altered(record["id"], record.get("preamble"))
    if not row:
        return record, None
    said = {f"{light['number']}-{d}": (light["length"], len(word)) for d in DIRECTIONS
            for light, word in zip(record["clues"][d], answers[d]) if light.get("length") and word}
    clues = {d: [{**light, "length": len(word)} if word else light for light, word in zip(record["clues"][d], answers[d])]
             for d in DIRECTIONS}
    return {**record, "clues": clues}, source_rows.misaltered(row, said)


def _with_unnumbered(lights, bare, size, max_nodes, whole):
    """barred_grid.settle_sizes for a list whose page also draws one light, holding `bare`, with neither number nor
    clue: it is tried at every place in the numbering, both ways, and one grid of them all has to be the only one.
    `bare` in the result is (its number were it given one, its direction)."""
    import barred_grid
    last, spent, found = max(n for n, *_ in lights), 0, {}
    for at in range(1, last + 2):
        moved = [(n + (n >= at), *rest) for n, *rest in lights]
        for way in DIRECTIONS:
            got = barred_grid.settle_sizes([*moved, (at, way, len(bare), bare)], [size], max_nodes - spent, whole=whole)
            spent += got["nodes"]
            if got["status"] in ("several", "stopped"):
                return got
            if got["status"] == "settled":
                found[tuple(got["bars"])] = {**got, "bare": (at, way)}
            if len(found) > 1:
                return {**got, "status": "several", "why": "more than one grid fits"}
            if spent >= max_nodes:
                return {**got, "status": "stopped", "why": f"the search stopped at {max_nodes} squares"}
    return next(iter(found.values()), {"status": "none", "why": "no grid of this size fits"})


# The jigsaw fitter's budget: a real 15x15 proves its one grid in a few hundred
# nodes when the answers are right; a wrong answer can cost the whole budget.
JIGSAW_BUDGET = 400_000


def worded_entries(entries, seps, grouped, paper_counts=()):
    """`entries` (each with its printed "enumeration" and plain "clue" text) as puzzle entries: the clue
    a clue record (enumeration.clue) with the `seps` its group's counts give it, the group listed on its
    leader (`grouped`: {entry id: ids}), no solution yet; a count in `paper_counts` ({entry id: count})
    is kept as the paper printed it (None: it printed none, and none is filed)."""
    import enumeration
    from puzzle_io import has_words
    from groups import entry_id
    out = []
    for e in entries:
        printed = e.pop("enumeration", None)
        line = f"{e['clue']} ({printed})" if printed else e["clue"]
        e["clue"] = enumeration.clue(line, separators=seps.get(entry_id(e)),
                                     missing=not has_words(enumeration.split(line)[0]))
        if grouped.get(entry_id(e), [None])[0] == entry_id(e):
            e["group"] = list(grouped[entry_id(e)])
        e["solution"] = None
        if entry_id(e) in paper_counts:
            kept = paper_counts[entry_id(e)]
            clue = {k: v for k, v in e["clue"].items() if k != "enumeration" or kept}
            e["clue"] = {**clue, "enumeration": kept} if kept else clue
        out.append(e)
    return out


def unsolved_rows(record, answers, how):
    """(grid, rec, row, problems) to file a held clues-only `record` unsolved through file_blog_puzzles.build:
    the one grid `answers` cross in (derive_grid), numbered by that grid, each clue's text and count married
    to its light (entries_from_grid). `grid` is None with the problems when no grid holds the answers or the
    clues do not fit it; `how` says in the row where the grid came from."""
    grid, why = derive_grid(record, answers)
    if grid is None:
        return None, None, None, [f"no single grid holds these answers: {why}"]
    lights = {d: [[None, None, "clues-only", {"clue": light["clue"].get("text"),
                                              "enumeration": light["clue"].get("enumeration")}]
                  for light in record["clues"][d]] for d in DIRECTIONS}
    entries, problems = entries_from_grid(grid, lights["across"], lights["down"])
    if problems:
        return None, None, None, problems
    rec = {"post_id": None, "link": record["source"]["url"], "date": None,
           "series": record["series"], "number": record["number"],
           "entries": [{"number": e["number"], "direction": e["direction"], "answer": None,
                        "clue": f"{e['clue']} ({e['enumeration']})" if e["enumeration"] else e["clue"],
                        "enumeration": e["enumeration"]} for e in entries]}
    return grid, rec, {"grid": grid, "number": record["number"], "how": how}, []


def slots_of(grid, is_white=lambda c: c != "#"):
    """[(number, x, y, length, direction)] of a blocked grid's lights, numbered
    in reading order (a number's across before its down), as entries_from_grid
    numbers them. `is_white` says which cells are open: all but "#" by default."""
    rows, cols = len(grid), len(grid[0])
    white = [[is_white(c) for c in row] for row in grid]
    out, number = [], 0
    for y in range(rows):
        for x in range(cols):
            if not white[y][x]:
                continue
            a = (x == 0 or not white[y][x - 1]) and x + 1 < cols and white[y][x + 1]
            d = (y == 0 or not white[y - 1][x]) and y + 1 < rows and white[y + 1][x]
            if not (a or d):
                continue
            number += 1
            for direction, ok, dx, dy in (("across", a, 1, 0), ("down", d, 0, 1)):
                if not ok:
                    continue
                run = 1
                while (x + dx * run < cols and y + dy * run < rows
                       and white[y + dy * run][x + dx * run]):
                    run += 1
                out.append((number, x, y, run, direction))
    return out


def _part_cuts(lights):
    """{clue index: leader lengths} a count of several parts ("5;4-8") can be cut at."""
    import itertools
    from file_penguin_puzzle import enumeration_parts
    return {n: set(itertools.accumulate(count for count, _ in enumeration_parts(light["clue"]["enumeration"])[:-1]))
            for n, light in enumerate(lights) if light["clue"].get("enumeration")}


def _fit_cut(given, lights, cols, rows):
    """jigsaw_fit.fit's (rows, placements, None) with some answers of several parts put in a light a part,
    else (None, None, why): "sound of gain, and gain of seer (7 and 6)" is PROPHET and PROFIT, two lights of
    one clue. The fewest answers cut that make any grid; with that many cut, one grid is all there may be."""
    import itertools
    import jigsaw_fit
    ways = {n: [c for c in sorted(at) if jigsaw_fit.MIN_LIGHT <= c <= len(given[n]) - jigsaw_fit.MIN_LIGHT]
            for n, at in _part_cuts(lights).items()}
    ways = {n: at for n, at in ways.items() if at}
    for size in range(1, len(ways) + 1):
        found = {}
        for chosen in itertools.combinations(ways, size):
            for at in itertools.product(*(ways[n] for n in chosen)):
                cut = dict(zip(chosen, at))
                pieces = [(n, part, w) for n, word in enumerate(given)
                          for part, w in enumerate((word[:cut[n]], word[cut[n]:]) if n in cut else (word,))]
                grid, placed, why = jigsaw_fit.fit([w for *_, w in pieces], cols, rows, max_nodes=JIGSAW_BUDGET)
                if grid is None:
                    if why != jigsaw_fit.NONE_HOLDS:
                        return None, None, f"with {', '.join(given[n] for n in chosen)} cut, {why}"
                    continue
                if any(part for _, part, *_ in placed):
                    return None, None, "a part of a cut answer would take two lights"
                found[tuple(sorted(cut.items()))] = grid, [(*pieces[i][:2], w, x, y, d) for i, _, w, x, y, d in placed]
        if len(found) > 1:
            return None, None, f"{len(found)} different ways of cutting an answer over two lights each make a grid"
        if found:
            return (*next(iter(found.values())), None)
    return None, None, jigsaw_fit.NONE_HOLDS


def misprinted_counts(record):
    """How many of a jigsaw's printed counts the printed diagram proves wrong:
    the lights whose length no count is left to fill. 0 unless every clue has a
    count and takes one light."""
    import collections
    import jigsaw_fit
    rows = record.get("grid") or record.get("bars")
    counts = [c.get("length") for c in record["clues"]["unplaced"]]
    if not rows or not all(counts):
        return 0
    lengths = [n for _, _, n, _ in jigsaw_fit.slots(rows)]
    if len(lengths) != len(counts):
        return 0
    return sum((collections.Counter(lengths) - collections.Counter(counts)).values())


def perimeter(record, answers):
    """(letters, None), what a perimetrical jigsaw's edge reads clockwise from the top left corner, as the
    answers' "perimeter" gives it in words; (None, None) when they give none; (None, why) when the preamble
    says no such thing, or its counts ("(3,4,2,5,3,4) 'Ay, 6, but ...' (3,4)") are not the words' lengths."""
    said = record.get("preamble") or ""
    # Where the preamble uses ampersands, an "&" among the words takes one square and counts as "and".
    signs = "&" if re.search(r"\bampersands\b", said, re.I) else ""
    words = re.sub(rf"[^A-Z{signs} ]", "", (answers.get("perimeter") or "").upper()).split()
    if not words:
        return None, None
    if not all(re.search(sign, said, re.I) for sign in (r"\bperimeter\b", r"\bclockwise\b", r"\btop left\b")):
        return None, "the preamble does not start a line of words round the perimeter clockwise from the top left"
    counts = [int(n) for group in re.findall(r"\((\d+(?:,\s*\d+)*)\)", said) for n in group.split(",")]
    lengths = [len(w.replace("&", "AND")) for w in words]
    if counts != lengths:
        return None, f"the perimeter's words are {','.join(map(str, lengths))}; the preamble counts {counts}"
    return "".join(words), None


def numbered_slots(rows, bare=()):
    """[(number, x, y, length, direction)] of the lights of a grid's rows or a barred one's `bars`, numbered in
    reading order, as slots_of's. `bare`: the (x, y, length, direction) of lights the page does not number, left out."""
    import jigsaw_fit
    numbers = {}
    return [(numbers.setdefault((x, y), len(numbers) + 1), x, y, run, d) for x, y, run, d in jigsaw_fit.slots(rows)
            if (x, y, run, d) not in bare]


def _drawn(record):
    """`record`'s own `bars`, with a "#" at each square its `grid` shuts."""
    bars = record["bars"]
    return ["".join("#" if shut == "#" else bar for shut, bar in zip(*rows)) for rows in zip(record.get("grid") or bars, bars)]


def _bare_runs(record):
    """The `unnumberedRuns` of `record` in numbered_slots' shape."""
    return [(run["x"], run["y"], run.get("length", 2), run["direction"]) for run in record.get("unnumberedRuns") or ()]


def _own_slots(record):
    """numbered_slots of the bars `record` holds, numbered as its page is."""
    return numbered_slots(_drawn(record), _bare_runs(record))


def _in_full(word, answers):
    """A jigsaw answer's letters: "&" counts as "and", a mark as the letters its one square holds."""
    return "".join((answers.get("squares") or {}).get(ch, ch) for ch in word.replace("&", "AND"))


def _counted_over(puzzle, parts, answers):
    """A jigsaw's `preambleGrants` where its counts alone say that squares take several letters
    (preamble_grants.BY_COUNTS): the lights whose count is over their squares."""
    from groups import entry_id
    lights = {entry_id(e): len(_in_full(parts[entry_id(e)][1], answers)) for e in puzzle["entries"]
              if set(parts[entry_id(e)][1]) & set(answers.get("squares") or ())}
    return [{"grants": ["fullSquares"], "why": "counts", "lights": lights}] if lights else None


def fit_jigsaw(record, answers):
    """(entries, part by entry id, problems) for a jigsaw: the grid its answers
    (`answers["unplaced"]`, letters, in the printed order) interlock in
    (tools/jigsaw_fit.py), numbered, each light given its clue. A record with
    the printed `grid` or `bars` places them on it (fit_grid), every answer on a
    light; one without takes the one grid they interlock in (fit), showing the
    `answers["perimeter"]` a perimetrical jigsaw gives (perimeter). A linked
    answer's leader carries the clue and the whole count; its continuation
    reads "See N", the shape every book's linked lights take. The part map is
    {entry id: (clue index, letters in that light)}, how apply_solution hands
    each light its share of the answer. `answers["squares"]` are the letters a
    mark in an answer stands for, one square's (apply_solution.squares_marked)."""
    import enumeration
    import jigsaw_fit
    from groups import entry_id
    lights, given = record["clues"]["unplaced"], answers.get("unplaced") or []
    if len(given) != len(lights):
        return None, None, [f"{len(given)} answers for {len(lights)} jigsaw clues"]
    off = [(n, light, word) for n, (light, word) in enumerate(zip(lights, given), 1)
           if light.get("length") and light["length"] != len(_in_full(word, answers))]
    # A misprinted count is excused only where the grid's lights prove there is one, and no more often.
    if off and len(off) != misprinted_counts(record):
        n, light, word = off[0]
        return None, None, [f"clue {n}'s answer {word} is {len(word)} letters; "
                            f"its enumeration says {light['length']}"]
    dims = record["dimensions"]
    rows = record.get("grid") or record.get("bars")
    if rows:
        placed, why = jigsaw_fit.fit_grid(given, rows, max_nodes=JIGSAW_BUDGET, mirror=True)
        # More lights than answers and no way to fill them whole: some count of several parts
        # takes a light a part ("6 and 6" over two sixes), though one light could hold it all.
        if len(jigsaw_fit.slots(rows)) > len(given) and (why or len({p[0] for p in placed}) < len(given)):
            placed, why = jigsaw_fit.fit_grid(given, rows, max_nodes=JIGSAW_BUDGET, cuts=_part_cuts(lights), mirror=True)
            # One count can still cover two lights (cryptic-20752's WOODWARD, "8", is WOOD and WARD):
            # any answer may then be cut, and the fill must still be the only one.
            if why:
                any_cut = {n: set(range(jigsaw_fit.MIN_LIGHT, len(w) - jigsaw_fit.MIN_LIGHT + 1))
                           for n, w in enumerate(given)}
                placed, why = jigsaw_fit.fit_grid(given, rows, max_nodes=JIGSAW_BUDGET, cuts=any_cut, mirror=True)
            # ftcryptic-5398's JOHN WELLINGTON WELLS, "4,10,5", is three lights.
            if why:
                deep, _ = jigsaw_fit.fit_grid(given, rows, max_nodes=JIGSAW_BUDGET, cuts=_part_cuts(lights),
                                              mirror=True, deep=True)
                placed, why = (deep, None) if deep else (placed, why)
        if why:
            return None, None, [f"the answers do not fit the printed grid one way: {why}"]
        off = [w for n, w in enumerate(given) if n not in {p[0] for p in placed}]
        if off:
            return None, None, [f"answers that take no light of the printed grid: {', '.join(off)}"]
    else:
        ring, why = perimeter(record, answers)
        if why:
            return None, None, [why]
        rows, placed, why = jigsaw_fit.fit(given, dims["cols"], dims["rows"],
                                           max_nodes=JIGSAW_BUDGET, ring=ring)
        if why == jigsaw_fit.NONE_HOLDS and not ring:
            rows, placed, why = _fit_cut(given, lights, dims["cols"], dims["rows"])
        if rows is None:
            return None, None, [f"the answers fit no single grid: {why}"]
    at = {(x, y, d): (n, part, w) for n, part, w, x, y, d in placed}
    slots = numbered_slots(rows)
    leader = {at[(x, y, d)][0]: num for num, x, y, _, d in slots if at[(x, y, d)][1] == 0}
    entries, parts = [], {}
    for num, x, y, run, d in slots:
        n, part, letters = at[(x, y, d)]
        clue = lights[n]["clue"]
        entry = {"number": num, "direction": d, "position": {"x": x, "y": y},
                 "length": run}
        if part == 0:
            # A ";" between counts that fill the clue's lights is a misread ",".
            filled = sum(len(w) for m, _, w, *_ in placed if m == n)
            entry.update({"clue": clue.get("text"),
                          "enumeration": enumeration.comma_misread(clue.get("enumeration"), filled)})
        else:
            entry.update({"clue": f"See {leader[n]}", "enumeration": None})
        entries.append(entry)
        parts[entry_id(entry)] = (n, letters)
    entries.sort(key=lambda e: (e["number"], e["direction"] != "across"))
    order = {(num, d): at[(x, y, d)][1] for num, x, y, _, d in slots}
    parts = {entry_id(e): parts[entry_id(e)] for e in sorted(entries, key=lambda e: order[e["number"], e["direction"]])}
    return entries, parts, []


def _mark_mirror(puzzle, record):
    """`mirrorFill` on a jigsaw whose grid reads the same across and down
    swapped: its answers say nothing of which way round they go."""
    import jigsaw_fit
    if record.get("grid") and jigsaw_fit.transposes(record["grid"]):
        puzzle["mirrorFill"] = True


def _jigsaw_build(record, answers):
    """(puzzle, problems): a book jigsaw filed as the grid puzzle its answers
    fit, unsolved, through file_penguin_puzzle.build like any book puzzle; it
    keeps `cluesUnplaced` and its preamble so the page shows the clues as the
    book printed them. puzzle["_parts"] carries fit_jigsaw's part map to
    tools/apply_solution.py, which pops it before anything is written."""
    import series
    from file_penguin_puzzle import build
    from groups import entry_id
    entries, parts, problems = fit_jigsaw(record, answers)
    if problems:
        return None, problems
    index, position = divmod(record["number"], series.POSITIONS_PER_BOOK)
    identifier = next(b["identifier"] for b in series.BOOKS.values()
                      if b["book_index"] == index)
    dims = record["dimensions"]
    # An "&" square counts as "and", so that light's count is not its squares: build cuts no words from it.
    # So is a light's with a square of several letters.
    signs = {(e["number"], e["direction"]): e["enumeration"] for e in entries
             if {"&", *(answers.get("squares") or ())} & set(parts[entry_id(e)][1])}
    for e in entries:
        if (e["number"], e["direction"]) in signs:
            e["enumeration"] = None
    puzzle = build({"book_number": position, "setter": record.get("setter"),
                    "puzzle": {"dimensions": {"cols": dims["cols"], "rows": dims["rows"]},
                               "entries": entries}},
                   identifier, "unsolved", unsolved=True)
    for e in puzzle["entries"]:
        if count := signs.get((e["number"], e["direction"])):
            e["clue"]["enumeration"] = count
    puzzle["cluesUnplaced"] = True
    if record.get("preamble"):
        puzzle["preamble"] = record["preamble"]
    if record.get("bars"):
        puzzle["bars"] = list(record["bars"])
    puzzle["_parts"] = parts
    _mark_mirror(puzzle, record)
    return puzzle, []


# (filer, grid kind) -> how its answers become the grid puzzle. A record whose
# pair is missing here cannot be written (refuse_bad_clues_only) or queued for
# a solve (solvable): its answers could never become a grid. A book's
# barred list also has to keep its printed numbers (numbered).
def _nation_build(record, answers):
    """The Nation's (tools/fetch_nation.py): its held page rebuilt on the
    grid the answers cross in. Imported late: that filer imports this module."""
    import fetch_nation
    return fetch_nation.promote(record, answers)


def _genius_numbered_build(record, answers):
    """A Genius whose numbered clue list no grid read took, filed on the grid
    its answers cross in (genius_puzzles.promote_numbered). Imported late: it
    imports this."""
    import genius_puzzles
    return genius_puzzles.promote_numbered(record, answers)


# A series with no grid kind (grid_kind() None) keys on None: its filer's
# builder knows its own grids (the Nation's are blocked 15x15 or 13x13).
def _blog_build(record, answers):
    """A blog post whose answers fit no grid, even with the untrusted ones
    left unknown (file_blog_puzzles.hold_clues), filed on the grid the solve's
    answers cross in (file_blog_puzzles.promote). Imported late: it imports
    times_grids, which is heavy."""
    import file_blog_puzzles
    return file_blog_puzzles.promote(record, answers)


# Every blog filer: a blog series keys on None, its grid a blocked square.
BLOG_FILERS = ("tools/file_georgeho_puzzles.py", "tools/file_times_puzzles.py",
               "tools/file_telegraph_puzzles.py")

BUILDERS = {("tools/acquire_book.py", "blocked"): _book_build,
            ("tools/acquire_book.py", "barred"): _barred_book_build,
            ("tools/fetch_nation.py", None): _nation_build,
            ("tools/genius_puzzles.py", None): _genius_numbered_build,
            **{(tool, None): _blog_build for tool in BLOG_FILERS}}


def grid_kind(record):
    """series.GRIDS' word for the grid `record` needs: its book's `grid`. None
    for a series that does not say, which no builder takes."""
    import series
    if not series.is_book(record.get("series")) or not isinstance(record.get("number"), int):
        return None
    try:
        return series.grid(record["series"], record["number"])
    except (KeyError, ValueError):
        return None


# A jigsaw (`cluesUnplaced`) of these filers: its answers are fitted into the
# grid (fit_jigsaw), since they say nothing of where each goes.
def _genius_jigsaw_build(record, answers):
    """A Genius printing every clue unnumbered, placed on the grid its PDF
    prints (genius_puzzles.promote_jigsaw). Imported late: it imports this."""
    import genius_puzzles
    return genius_puzzles.promote_jigsaw(record, answers)


def _printed_jigsaw_build(record, answers):
    """(puzzle, problems): a newspaper's jigsaw, read off the page scan with its
    blank diagram (`grid`, or `bars`), filed unsolved on that diagram: fit_jigsaw places
    the answers, and the file keeps `cluesUnplaced`, its preamble and the
    part map, as _jigsaw_build's does. A linked answer's two lights are one
    group on its leader."""
    from file_penguin_puzzle import separators
    from groups import entry_id
    from source_rows import printed_count_wrong
    import enumeration
    entries, parts, problems = fit_jigsaw(record, answers)
    if problems:
        return None, problems
    by_id = {entry_id(e): e for e in entries}
    heads = {}
    for eid, (n, _) in parts.items():
        heads.setdefault(n, []).append(eid)
    grouped, seps = {}, {}
    for ids in heads.values():
        ids.sort(key=lambda i: by_id[i]["clue"] is None or by_id[i]["clue"].startswith("See "))
        if len(ids) > 1:
            grouped.update({i: ids for i in ids})
        if said := by_id[ids[0]]["enumeration"]:
            meant = printed_count_wrong(record["id"], ids[0], said) or said
            # A misprinted count (misprinted_counts) says nothing of where its answer's words break.
            if len(ids) > 1 or sum(enumeration.counts(meant)) == by_id[ids[0]]["length"]:
                seps.update(separators(ids, by_id, meant))
    puzzle = {key: record[key] for key in ("id", "number", "setter", "date", "year", "preamble") if record.get(key)}
    puzzle.update({"cluesUnplaced": True, "dimensions": record["dimensions"],
                   "source": {"url": record["source"]["url"], "gridOrigin": "published"},
                   "entries": worded_entries(entries, seps, grouped), "_parts": parts})
    for e in puzzle["entries"]:     # an italic word stays on the light that prints its clue
        printed = record["clues"]["unplaced"][parts[entry_id(e)][0]]["clue"]
        if printed.get("italics") and e["clue"].get("text") == printed["text"]:
            e["clue"]["italics"] = printed["italics"]
        if printed.get("bold") and e["clue"].get("text") == printed["text"]:
            e["clue"]["bold"] = True
        if printed.get("damaged") and e["clue"].get("text") == printed["text"]:
            e["clue"]["damaged"] = printed["damaged"]
    if record.get("bars"):
        puzzle["bars"] = record["bars"]
    _mark_mirror(puzzle, record)
    return puzzle, []


JIGSAW_BUILDERS = {("tools/acquire_book.py", "blocked"): _jigsaw_build,
                   ("tools/genius_puzzles.py", None): _genius_jigsaw_build,
                   ("tools/file_archive_org_puzzles.py", None): _printed_jigsaw_build,
                   ("tools/andlit_azed.py", None): _printed_jigsaw_build,
                   ("tools/file_trove_puzzles.py", None): _printed_jigsaw_build}


#: The builders that read the record and this repository and nothing else. The others open what a fetcher keeps at
#: home: the Nation's saved page, a Genius jigsaw's PDF. A new builder is home's until it is named here.
FROM_THE_RECORD = (_book_build, _barred_book_build, _jigsaw_build, _printed_jigsaw_build, _blog_build, _genius_numbered_build)


def from_the_record(record):
    """Whether a machine with this repository alone can turn `record` and its answers into the grid puzzle
    (tools/cloud_burn.py home_only)."""
    return builder(record) in FROM_THE_RECORD


def builder(record):
    """The BUILDERS entry that promotes `record`, or None; a jigsaw's comes
    from JIGSAW_BUILDERS."""
    key = ((record.get("source") or {}).get("acquiredBy"), grid_kind(record))
    if record.get("cluesUnplaced"):
        build = JIGSAW_BUILDERS.get(key)
        # A printed jigsaw with no diagram on the record has nowhere to put its answers.
        return None if build is _printed_jigsaw_build and not (record.get("grid") or record.get("bars")) else build
    build = BUILDERS.get(key)
    return None if build is _barred_book_build and not (numbered(record) or record.get("bars")) else build


def cold_solvable(record):
    """Whether a model may solve `record` cold: a builder promotes it and its
    key is not a blog's write-up (provenance.held_writeup_keyed), since
    apply_solution refuses to write such a fill and the run would be wasted.
    The one test every queue that picks held puzzles asks (solvable, prereset_plan._held_row)."""
    return bool(builder(record)) and not provenance.held_writeup_keyed(record)


def solvable(root=None, index=None):
    """[record] of every puzzle held under `root` (default DIR) a model may
    solve cold (cold_solvable): the only ones a solve queue may take. The rest
    stay held as data.
    A queue passes the clues_only/ beside the index it reads, so a queue run
    against another tree's index never takes this checkout's puzzles. A queue
    also passes the clue `index` (puzzle_write.clue_index()), and a record whose
    clues are a held puzzle's (copy_of) is left out: its solve would be refused
    at filing. The file stays."""
    records = (read_path(path) for path in files(root))
    return [r for r in records if r and cold_solvable(r) and not (index is not None and copy_of(r, index))]


def promote(record, answers, **bounds):
    """(puzzle, problems): promote_with_parts without the part map, a puzzle
    ready to write."""
    puzzle, _, problems = promote_with_parts(record, answers, **bounds)
    return puzzle, problems


def promote_with_parts(record, answers, **bounds):
    """(puzzle, parts, problems): the grid puzzle `record` becomes, unsolved, from
    `answers` ({"across": [...], "down": [...]}, or a jigsaw's {"unplaced":
    [...]}, letters, in clue order).
    tools/apply_solution.py checks the answers against it and writes both.
    `bounds` (max_nodes) is the book builder's search bound, for a caller whose
    answers are a book's printed key (tools/book_keys.py). `parts` is a
    jigsaw's part map (fit_jigsaw), {} for any other: it is no field of a
    puzzle file."""
    build = builder(record)
    if build is None:
        return None, {}, [f"no builder for a {grid_kind(record)} grid filed by "
                          f"{record['source']['acquiredBy']} (clues_only.BUILDERS)"]
    puzzle, problems = build(record, answers, **bounds)
    if problems:
        return None, {}, problems
    parts = puzzle.pop("_parts", {})
    # Said here, not by one builder: every jigsaw filer's answers may be cut at their squares.
    if parts and puzzle.get("cluesUnplaced") and (full := _counted_over(puzzle, parts, answers)):
        puzzle["preambleGrants"] = full
    puzzle["source"] = {**puzzle["source"], "acquiredOn": record["source"]["acquiredOn"]}
    # What a person or a check said of one clue stays on its entry: the words the paper prints odd (asPrinted), and
    # that words it shares with another clue are printed on both (printedRepeat).
    said = {light["clue"].get("text"): light["clue"]
            for lights in (record.get("clues") or {}).values() for light in lights if light.get("clue")}
    for e in puzzle["entries"]:
        clue = said.get(e["clue"].get("text")) or {}
        if clue.get("asPrinted") and "asPrinted" not in e["clue"]:
            e["clue"]["asPrinted"] = list(clue["asPrinted"])
        if clue.get("printedRepeat"):
            e["clue"]["printedRepeat"] = True
    # The clue that states the theme was filed by hand on the record, under
    # the id its printed number gives; the grid puzzle keeps it.
    if record.get("themeClue"):
        from groups import entry_id   # late, as in fit_jigsaw
        if record["themeClue"] not in {entry_id(e) for e in puzzle["entries"]}:
            return None, {}, [f"themeClue {record['themeClue']!r} is not an entry of the "
                              f"grid these answers build"]
        puzzle["themeClue"] = record["themeClue"]
    return puzzle, parts, []


def implausible(record):
    """Why no grid can hold this clue list, or None when one may: checked
    before a cold solve is paid for, since only its answers place the grid.

    The full search from lengths alone takes minutes, so this asks something
    cheaper. A blocked grid with half-turn symmetry prints its across lengths
    as a palindrome, and its down lengths pair off, but for at most one
    odd-length light through the centre. Every one of the 1,559 book and
    canberra grids filed on 10-12 passes. Of the 72 solves the ledger held for
    "no single grid holds these answers" in that run, 23 fail it (an OCR'd clue
    lost or doubled), and 409 untried clues-only puzzles did too. A light of
    unknown length may be anything, so it only loosens the test, and a "See N"
    light's leader may be shorter than its count.
    """
    clues = record["clues"]
    if "across" not in clues or "down" not in clues:
        return None   # a jigsaw (cluesUnplaced): no grid to argue from
    if grid_kind(record) == "barred":
        # A Listener grid need not be symmetric, its list leaves out the lights the setter does not clue, and a count
        # may be the answer's and not the light's: only the page's own bars can be held against the list.
        return _unlike_its_bars(record) if record.get("bars") and numbered(record) else None
    why = implausible_lengths([light.get("length") for light in clues["across"]],
                              [light.get("length") for light in clues["down"]])
    if not why:
        return None
    # A linked total given as its leader's length (_linked_lengths) is no light's.
    ways = _linked_lengths(record)
    if ways is None or any(implausible_lengths(w["across"], w["down"]) is None for w in ways):
        return None
    return why


def _unlike_its_bars(record):
    """Why the printed `bars` of a numbered `record` are not its list's: the lights one of the two has and the other has
    not, or None. A numbered light the setter left unclued is on the list, as "See preamble"."""
    drawn = {f"{n}-{d}" for n, _, _, _, d in _own_slots(record)}
    listed = {f"{light['number']}-{d}" for d in DIRECTIONS for light in record["clues"][d]}
    if drawn == listed:
        return None
    return "; ".join(f"{what} {', '.join(sorted(lights, key=lambda eid: (int(eid.split('-')[0]), eid)))}" for what, lights in (
        ("its bars draw no", listed - drawn), ("its clue list leaves out", drawn - listed)) if lights)


def implausible_lengths(across, down):
    """implausible() for two lists of lengths (None where unknown)."""
    for i in range(len(across) // 2):
        a, b = across[i], across[-1 - i]
        if a is not None and b is not None and a != b:
            return (f"its across lengths are not symmetric (light {i + 1} is {a}, "
                    f"light {len(across) - i} is {b}), so the clue list misses or "
                    f"repeats a light")
    counts = {}
    for length in down:
        if length is not None:
            counts[length] = counts.get(length, 0) + 1
    unpaired = sorted(n for n, c in counts.items() if c % 2)
    # One odd-length light may run through the centre; unknown lengths can
    # partner the rest.
    odd = [n for n in unpaired if n % 2]
    if odd:
        unpaired.remove(odd[0])
    if len(unpaired) > down.count(None):
        return (f"its down lengths do not pair off as a symmetric grid's do "
                f"(unpaired: {', '.join(map(str, unpaired))}), so the clue list "
                f"misses or repeats a light")
    return None


def copy_of(record, index=None, original=None):
    """(held id, shared, of) when the clues of `record` are another held
    puzzle's, else None: the comparison that refuses the puzzle once solved
    (puzzle_write.check_not_copy: clue_index matches, a listed reprint pair
    not counting; garbled_matches adds the misread ones), run on the clue list
    so a copy is not paid for first.
    book-11052's answers were bought, then refused: "the page served the
    clues of times-23059 (28 of 28 clues)". Many books reprint Times and
    Telegraph puzzles, and the Canberra Times ones. `index` is the clue index
    (default puzzle_write.clue_index(), one per process); a queue passes it.
    `record` is a clues-only record (clues) or a grid puzzle (entries): an
    unsolved puzzle of puzzles/ is in the index itself, and `original(id)`
    says which of its matches count, so that of two unsolved copies one stays
    solvable (prereset_plan.backlog); None counts them all."""
    from puzzle_write import clue_index as held_index
    index = index or held_index()
    keys, strict = _asked(record)
    # An OCR misread (a stray clue number, a cut tail) drops the exact clues
    # under the filing's 80%, the solve's repairs lift it over again: so a
    # copy is also a puzzle whose other clues are these misread (garbled_matches).
    hits = [h for h in index.matches(record["id"], keys) if original is None or original(h[0])]
    hits = hits or [h for h in index.garbled_matches(record["id"], keys, **strict)
                    if original is None or original(h[0])]
    return (hits[0][0], hits[0][1], hits[0][2]) if hits else None


def like(record, index):
    """The ids copy_of() asks its `original` about, in the order it does, whatever that answers."""
    keys, strict = _asked(record)
    return list(dict.fromkeys(h[0] for h in [*index.matches(record["id"], keys),
                                             *index.garbled_matches(record["id"], keys, **strict)]))


def _asked(record):
    """(the clue keys of `record`, how alike a misread copy of it must be: garbled_matches' arguments)."""
    import clue_index
    if "entries" in record:
        texts = [e.get("clue") if isinstance(e.get("clue"), str) else (e.get("clue") or {}).get("text")
                 for e in record["entries"]]
    else:
        texts = [(light.get("clue") or {}).get("text")
                 for lights in (record.get("clues") or {}).values() for light in lights]
    keys = clue_index.clue_keys({"entries": [{"clue": t} for t in texts if t]})
    # A grid puzzle's reworded rerun is not a misread copy: see REPRINT_SIMILARITY.
    strict = ({"similarity": clue_index.REPRINT_SIMILARITY, "threshold": clue_index.THRESHOLD}
              if "entries" in record else {})
    return keys, strict


def fold_copies(write=True, index=None):
    """[(id, original id)] of the held records of a series that carries reprints (a book) whose clues are those of a
    puzzle held with its grid (copy_of): each is that puzzle printed again, so renamed_ids.json names the original at its
    id, a newspaper's before another book's. The record itself is never deleted: it is what the book printed. The site
    then lists a newspaper's puzzle at the book's number too, and tools/coverage.py counts the copy as held. The
    original can arrive after the book was read, so the retire-books unit (.github/workflows/daily-units.yml) runs this
    every day. A row whose record is no copy, and that leads out of its own book, came from an older read of the book
    that had another puzzle at the number: it goes."""
    import puzzle_paths
    import renamed_ids
    import series
    from puzzle_write import clue_index
    index = index or clue_index()
    table = puzzle_paths.PUZZLE_DIR.parent / "tools" / "data" / "renamed_ids.json"
    rows = renamed_ids.read(table) if table.exists() else {}
    out, now = [], dict(rows)
    for path in files():
        record = read_path(path)
        if not record or not series.carries_reprints(record["series"]):
            continue
        pid = record["id"]
        copy = (copy_of(record, index, lambda other, own=record["series"]: series.parse_id(other)[0] != own)
                or copy_of(record, index))
        if copy and puzzle_paths.find(copy[0]) is not None:
            out.append((pid, copy[0]))
            now[pid] = copy[0]
        elif pid in now and not renamed_ids.same_book(pid, now[pid]):
            del now[pid]
    if write and now != rows:
        table.parent.mkdir(parents=True, exist_ok=True)
        renamed_ids.write(now, table)
    return out


def junk_in_clue(record):
    """Why a clue of `record` is not a clue's own text, or None: ocr_clues.bled
    (a clue number or another clue run in, the page's words, a heading, an
    unpaired bracket) or an enumeration of (0). The solve is refused over such
    a clue ("holds a clue number and text"), so it is not paid for."""
    import ocr_clues
    for direction, lights in (record.get("clues") or {}).items():
        for i, light in enumerate(lights, 1):
            clue = light.get("clue") or {}
            why = ocr_clues.bled(clue.get("text"), clue.get("asPrinted") or ())
            if not why and str(clue.get("enumeration") or "").strip("() ") == "0":
                why = "has an enumeration of (0)"
            if why:
                return f"clue {i} of {direction} {why}: an OCR misread, the solve would be refused"
    return None


def not_solvable_why(record, index=None):
    """Why a model's cold solve of `record` would be wasted before it starts:
    implausible(), else junk_in_clue(), else copy_of(). None when it may be solved."""
    if why := implausible(record):
        return f"no grid can hold this clue list: {why}"
    if why := junk_in_clue(record):
        return why
    if copy := copy_of(record, index):
        return (f"its clues are {copy[0]}'s ({copy[1]} of {copy[2]} clues), a copy "
                f"filing would refuse; the record stays, unsolved")
    return None


def main(argv):
    if argv[:1] == ["implausible"] and len(argv) == 2:
        record = read(argv[1])
        why = not_solvable_why(record) if record else None
        if why:
            print(f"{argv[1]}: {why}")
            return 1
        return 0
    if argv[:1] == ["unread"] and len(argv) == 2:
        # A held record prints a preamble, and no reading of it can name clues (tools/read_preamble.py):
        # it has no clue numbers until its solve gives the grid (tools/puzzle_worker.sh worker_file_unread).
        record = read(argv[1])
        return 0 if record and record.get("preamble") else 1
    if argv[:1] == ["list"]:
        for path in files():
            print(path.stem)
        return 0
    if argv[:1] == ["path"] and len(argv) == 2:
        path = find(argv[1])
        if path is None:
            print(f"{argv[1]} is not held clues-only", file=sys.stderr)
            return 1
        print(path)
        return 0
    if argv[:1] == ["fold-copies"] and argv[1:] in ([], ["--dry-run"]):
        done = fold_copies(write=argv[1:] == [])
        for pid, original in done:
            print(f"{pid} reprints {original}")
        print(f"fold-copies: {len(done)} copies of puzzles held with their grid{' (dry run)' if argv[1:] else ''}, their clue files kept")
        return 0
    if argv[:1] == ["check"]:
        import puzzle_integrity
        failed = 0
        for path in files():
            try:
                puzzle_integrity.refuse_bad_clues_only(
                    json.loads(path.read_text(encoding="utf-8")))
            except puzzle_integrity.RefusedWrite as err:
                failed += 1
                print(err)
        print(f"clues-only: {len(files())} file(s), {failed} refused")
        return 1 if failed else 0
    print(__doc__.split("\n\n")[0], file=sys.stderr)
    return 2


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv[1:]))
