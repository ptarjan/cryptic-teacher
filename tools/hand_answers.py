#!/usr/bin/env python3
"""File answers a person read by eye off a paper's printed solution grid.

    python3 tools/hand_answers.py answers.txt          # check only
    python3 tools/hand_answers.py --apply answers.txt  # write
    python3 tools/hand_answers.py --apply -            # lines on stdin

Each line is "<puzzle id> <light> <ANSWER>", e.g. "times-1234 14A MARSHALL". The light is the clue
number and A (across) or D (down); blank lines and "#" comments are skipped. A line is refused,
and nothing of it written, unless the answer is letters only, as long as the light, agrees with
every letter its crossings already hold, and the light is blank (a held answer is replaced only
with --replace). With --replace a puzzle's lines are judged together as one final state: a new word
must agree with the other new words at shared cells and with every crossing answer not itself replaced
in the same run, so a crossing pair goes in one run. Anything else is refused, the puzzle still
all-or-nothing, and no crossing is ever blanked. --blog-post records answers read from a write-up as
that blog's (solutions.blog/url/date, or graded on a model's file) instead of hand. --model replaces
wrong answers of a model's full solve with ones worked out from the clue (a clue that was blank when the
grid was solved, read since): no source gave them, so they stay the model's, logged in solutions.corrected
as an annotate run's own correction is (apply_annotations.model_corrections, whose gates they pass), and
the light's hint goes, so its clue is annotated again. A light the file marks `alteration` (a Genius or
Azed whose rule enters a letter other than the answer's) is never replaced with its alteration.from:
that word is the answer before the puzzle's alteration, and its crossing partners are altered too. A filled light is marked in the file's solutions.hand ({entry id: date}): the
print's answer, certain, which no reread, repair or merge changes or drops
(file_archive_org_puzzles._merge_answers and improves, repair_fetched's blankers). The file's
origin stays as it was; a model-solved file's solutions.printed takes the answer too. A linked answer's
hint that no longer checks against a replaced light goes, so its leader is annotated again.

    python3 tools/hand_answers.py --grids typed --pages pages.tsv [--apply]

files whole solution grids that readers typed off later pages: typed/<reader>/<number>.json holds {"grids": [{"caption",
"number", "grid"}]}, every solved grid on the cut as typed, a row a string, '#' a block and '?' a letter not read. A row
of pages.tsv is "<puzzle id> <the page's date> <the page's URL>". A reader is never told which puzzle is wanted. A puzzle takes
a grid's answers, all or none, only when (typed_answers): at least two readers typed one grid each under its number, that number
stands in the printed caption, and fewer readers read another over the same grid; the blocks are the puzzle's own square for
square; each letter stands on three readings alike, more than any other letter has (a model's solve of the puzzle, made from
the clues alone, counts as one: two readers both typed ADELE for ABELE, and MY PAIR and POYER for MY FAIR and FOYER, in 2 of
52 puzzles a model had solved); the page is later than the puzzle, no held answer says otherwise, and the answers pass the checks a scan's reading does: file_archive_org_puzzles.wrong_grid (the clues' word counts, a
neighbour's grid) and misread_word (a light no word but one letter off one stands only where the file holds the same
answer, or a person looked). The answers are the paper's, as a scan's own reading files them: origin published, no light
marked hand; a model's solve is graded by them (puzzle_write.grade_model_fill). An answer the model has otherwise holds
the puzzle until a person has looked at the print (--replace). A number too blurred to read (as many readers typed
another, or none) does not hold a puzzle whose letters name it (named_by_letters): they are set against a solve made from the
clues, never the blocks and the date alone. A puzzle with no such solve is refused as waiting for one, and a run made once it
is solved takes it. The page and its readers are printed for the commit's message.

    python3 tools/hand_answers.py --grids typed --bars bars --pages pages.tsv [--apply]

does the same for barred grids, which have no blocks to match: bars/<number>.json holds {"bars": [...]}, the thick lines
of the printed solution, found apart from the letters, in the puzzle format's own rows. Every side between two squares of
lights must be thick or thin as the puzzle's is (bars_fault), and no clue may count another length than its light
(count_fault: the count is then the answer's, altered on entry). Bars that all agree name the puzzle as surely as a
number, so a grid no reader finds a number near is taken; one under another number is not. A model's own solve, made from
the clues before the print was read, names the puzzle too (solve_agrees): where the print spells nine in ten of its lights,
a number, a count or bars read otherwise do not hold it. A puzzle whose instructions
change an answer before entry (a cipher, a jumble, a misprint) prints its entries there, not its answers. --altered names
a JSON file with those answers, {"<number>": {"<entry id>": <the entry's `alteration`: {"from": ANSWER, "steps": [...]}>}},
read off the note under the solution or worked out from the rule it states. Each must turn its answer into the entry
printed (puzzle_integrity.check_alterations), its clue's count is then the answer's, and an alteration the file holds on
a light the print enters otherwise goes. Leave out a puzzle that alters its answers and has none of them here or in its file.
"""
import argparse
import collections
import datetime
import json
import re
import sys
from pathlib import Path

import answer_typo
import file_blog_puzzles
import provenance
import puzzle_integrity
import puzzle_paths
import puzzle_write
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file
from groups import cells, entry_id, unaltered_answer

LINE = re.compile(r"^(?P<id>[a-z]+-[\w.-]+)\s+(?P<num>\d+)\s*(?P<dir>[ADad]|across|down)\s+(?P<word>[A-Za-z][A-Za-z '\-]*)$", re.I)


def parse(text):
    """[(puzzle id, number, direction, ANSWER)] of the lines of `text`; ValueError on a bad line."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = LINE.match(line)
        if not m:
            raise ValueError(f"line {n}: {raw!r} is not '<puzzle id> <light> <ANSWER>'")
        d = "across" if m["dir"].lower() in ("a", "across") else "down"
        out.append((m["id"].lower(), int(m["num"]), d, re.sub(r"[^A-Z]", "", m["word"].upper())))
    return out


def drop_refuted(solutions, lid):
    """Take `lid` out of solutions.refuted: its word has just been read from a source."""
    refuted = solutions.get("refuted")
    if refuted and refuted.pop(lid, None) is not None and not refuted:
        del solutions["refuted"]


def fill(puzzle, number, direction, word, replace=False, today=None, together=(), blog=None):
    """Put `word` in the light in place and mark it solutions.hand; the refusal as a string, else None.
    `together` is the (number, direction) lights replaced in the same run: their held answers are not
    crossings to agree with (apply has checked the new words against each other).
    `blog` is the name of the write-up the word was read from (--blog-post): the light is marked
    solutions.graded with it, not hand, and a mark an earlier run gave it goes."""
    light = next((e for e in puzzle["entries"] if e["number"] == number and e["direction"] == direction), None)
    if light is None:
        return f"no {number} {direction} in {puzzle['id']}"
    if len(word) != light["length"]:
        return f"{number} {direction} is {light['length']} long, {word} is {len(word)}"
    altered = unaltered_answer(light, word)
    if altered:
        return altered
    held = {}
    for e in puzzle["entries"]:
        if e is not light and (e["number"], e["direction"]) not in together and e.get("solution") and len(e["solution"]) == e["length"]:
            held.update(zip(cells(e), e["solution"].upper()))
    clash = [(i, held[rc], ch) for i, (rc, ch) in enumerate(zip(cells(light), word)) if held.get(rc, ch) != ch]
    if clash:
        i, was, ch = clash[0]
        return f"{word} puts {ch} where a crossing holds {was} (letter {i + 1})"
    was = (light.get("solution") or "").strip()
    if was and was != word and not replace:
        return f"{number} {direction} already holds {was} (--replace to take {word})"
    lid = entry_id(light)
    if was != word:
        light["solution"] = word
        light.pop("annotation", None)
        light.pop("annotationWithheld", None)  # argued against the old answer; an older note names none, so would stand
    solutions = puzzle.setdefault("solutions", {})
    if blog:
        for key in ("hand", "printed"):
            held_marks = solutions.get(key)
            if isinstance(held_marks, dict) and held_marks.pop(lid, None) is not None and not held_marks:
                del solutions[key]
        # On a model's file this is what confirmed the light; else what writeup_detail counts.
        solutions.setdefault("graded", {})[lid] = blog
        drop_refuted(solutions, lid)    # the write-up's own word is in the light now
    else:
        solutions.setdefault("hand", {})[lid] = today or datetime.date.today().isoformat()
        graded = solutions.get("graded")
        # The print's answer now, on a model's file too (where sync_printed lists it, below).
        if graded and graded.pop(lid, None) is not None and not graded:
            del solutions["graded"]
        drop_refuted(solutions, lid)
    if solutions.get("origin") == "unsolved":
        solutions["origin"] = "published"  # the print's answers are now the file's first
    listed = solutions.get("partial")
    if isinstance(listed, list):
        left = [i for i in listed if i != lid]
        if left:
            solutions["partial"] = left
        else:
            del solutions["partial"]
    if not blog and "model" in provenance.solution_detail(puzzle):
        import file_archive_org_puzzles as archive
        archive.sync_printed(puzzle, {lid: word})
        # The print settles what a second solve doubted; write_puzzle_file does this too, after apply's check.
        provenance.drop_second_looks(puzzle, [lid])
    return None


def clashing(puzzle, items):
    """The refusal, else None, when the new words of `items` disagree at a shared cell (or name a light twice)."""
    seen = {}
    for _, number, direction, word in items:
        light = next((e for e in puzzle["entries"] if e["number"] == number and e["direction"] == direction), None)
        if light is None or len(word) != light["length"]:
            continue  # fill words that refusal
        if (number, direction) in seen:
            return f"{number} {direction} is given twice"
        seen[(number, direction)] = None
        for i, (rc, ch) in enumerate(zip(cells(light), word)):
            if seen.setdefault(rc, (number, direction, ch))[2] != ch:
                o = seen[rc]
                return f"{number} {direction} puts {ch} where {o[0]} {o[1]} puts {o[2]} (letter {i + 1})"
    return None


def adopt_writeup(puzzle, post):
    """Mark graded, before a run fills any, the lights of a file that already names `post` and marks
    none by hand or graded: it took every answer it holds from that write-up (apply_blog_answers)."""
    detail = provenance.solution_detail(puzzle)
    if "model" in detail or "graded" in detail or provenance.hand_lights(puzzle) or detail.get("url") != post["url"]:
        return
    marks = {entry_id(e): post["blog"] for e in puzzle["entries"] if (e.get("solution") or "").strip()}
    if marks:
        puzzle["solutions"]["graded"] = marks


def writeup_detail(puzzle, post):
    """Name `post` ({"blog", "url", "date"}) as the write-up behind `puzzle`'s answers that are not
    hand-read, the way tools/apply_blog_answers.py records one; the refusal as a string, else None."""
    detail = provenance.solution_detail(puzzle)
    if "model" in detail:
        return None
    if detail.get("url", post["url"]) != post["url"]:
        return f"{puzzle['id']} already names another write-up: {detail['url']}"
    entries = puzzle["entries"]
    blank = [entry_id(e) for e in entries if not (e.get("solution") or "").strip()]
    hand = provenance.hand_lights(puzzle)
    graded = detail.get("graded") or {}
    read = sum(blog == post["blog"] for blog in graded.values())
    held = len(entries) - len(blank) - len(hand) - read
    new = {**post, "check": f"{read} of {len(entries)} entries read from the write-up, every crossing agreeing"
                            + (f"; {len(hand)} read from the print" if hand else "")
                            + (f"; {held} already in the file" if held else "")}
    if graded:
        new["graded"] = graded
    if blank:
        new["partial"] = blank
    puzzle["solutions"] = {**provenance.with_solution_detail(puzzle, new)["solutions"], "origin": "writeup"}
    return None


def correct_model(puzzle, items):
    """Replace, in a model's solve, the answers `items` name with ones worked out from the clues, judged together
    and still the model's (apply_annotations.model_corrections); (the puzzle, the refusal or None)."""
    import apply_annotations
    lights = {entry_id(e): e for e in puzzle["entries"]}
    want = {f"{number}-{direction}": word for _, number, direction, word in items}
    if len(want) != len(items):
        return puzzle, "a light is given twice"
    for lid, word in want.items():
        if lid not in lights:
            return puzzle, f"no {lid} in {puzzle['id']}"
        if len(lights[lid].get("group") or []) > 1:
            return puzzle, f"{lid} is part of a linked answer, which an annotate run corrects whole"
    fixes, problems = apply_annotations.model_corrections(puzzle, {i: {"answer": w} for i, w in want.items()})
    if problems:
        return puzzle, "; ".join(problems)
    if fixes != want:
        return puzzle, (f"{', '.join(sorted(set(want) - set(fixes)))}: not a new answer of the light's length "
                        f"in a grid a model solved in full")
    puzzle = apply_annotations.with_corrections(puzzle, fixes)
    for e in puzzle["entries"]:
        if entry_id(e) in fixes:
            e.pop("annotation", None)
            e.pop("annotationWithheld", None)  # both were about the old answer
    return puzzle, None


def apply(rows, write=False, replace=False, post=None, model=False):
    """Fill `rows` (parse's); {"done": [...], "refused": [(row, why)]}. Each puzzle is written once, only
    if every line of it was taken and the file's provenance findings gain none."""
    by_puzzle = {}
    for row in rows:
        by_puzzle.setdefault(row[0], []).append(row)
    out = {"done": [], "refused": []}
    for pid, items in by_puzzle.items():
        path = puzzle_paths.find(pid)
        if path is None:
            out["refused"] += [(r, f"{pid} is not filed") for r in items]
            continue
        puzzle = read_puzzle_file(path)
        before = set(provenance.check(puzzle))
        had_hand = bool(provenance.hand_lights(puzzle))
        failed = False
        was = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
        together = {(r[1], r[2]) for r in items} if replace else set()
        mutual = clashing(puzzle, items) if replace else None
        if model:
            puzzle, mutual = correct_model(puzzle, items)
        if mutual:
            out["refused"] += [(r, mutual) for r in items]
            continue
        if post:
            adopt_writeup(puzzle, post)
        for r in () if model else items:
            why = fill(puzzle, r[1], r[2], r[3], replace, together=together, blog=post and post["blog"])
            if why:
                out["refused"].append((r, why))
                failed = True
        if failed:
            out["refused"] += [(r, "another line of its puzzle was refused") for r in items
                               if not any(r == x[0] for x in out["refused"])]
            continue
        why = post and writeup_detail(puzzle, post)
        if why:
            out["refused"] += [(r, why) for r in items]
            continue
        gained = set(provenance.check(puzzle)) - before
        if gained:
            out["refused"] += [(r, "provenance: " + "; ".join(sorted(gained))) for r in items]
            continue
        changed = {entry_id(e) for e in puzzle["entries"] if e.get("solution") != was[entry_id(e)]}
        answer_typo.drop_stale_linked(puzzle, changed)
        if write:
            if had_hand and "hand" not in puzzle["solutions"]:
                # The write path keeps a file's marks a writer leaves out; an empty one says they went (and is pruned).
                puzzle["solutions"]["hand"] = {}
            try:
                write_puzzle_file(path, puzzle)
            except puzzle_integrity.RefusedWrite as err:
                out["refused"] += [(r, f"write refused: {err}") for r in items]
                continue
        out["done"] += items
    return out


def squares(entry):
    """The (x, y) of each square of `entry`."""
    x, y = entry["position"]["x"], entry["position"]["y"]
    return [(x + i, y) if entry["direction"] == "across" else (x, y + i) for i in range(entry["length"])]


def bars_fault(puzzle, bars):
    """Why `bars`, a printed solution's thick lines, are not `puzzle`'s own, or None: each side between two squares of its
    lights is compared."""
    if not bars:
        return "a barred grid, and no bars were read off the print"
    held = puzzle["bars"]
    if [len(r) for r in bars] != [len(r) for r in held]:
        return f"{len(bars)} rows of bars were read, the puzzle has {len(held)}"
    inside = {c for e in puzzle["entries"] for c in squares(e)}
    off = [f"row {y + 1} column {x + 1} {'right' if side == 'r' else 'below'}"
           for y, row in enumerate(held) for x, ch in enumerate(row) for side, over in (("r", (x + 1, y)), ("b", (x, y + 1)))
           if (x, y) in inside and over in inside and (ch in (side, "+")) != (bars[y][x] in (side, "+"))]
    return f"{len(off)} bars are not the puzzle's: {', '.join(off[:4])}" if off else None


def plain(entry, altered):
    """The answer `altered` (--altered's of this puzzle) or the file gives a light whose entry is another word, or None."""
    return ((altered or {}).get(entry_id(entry)) or entry.get("alteration") or {}).get("from")


def count_fault(puzzle, altered=None):
    """The clue, of one light alone, that counts another length than its light, or the answer altered to fill it, has; or None."""
    for e in puzzle["entries"]:
        count = re.findall(r"\d+", (e.get("clue") or {}).get("enumeration") or "")
        lengths = {e["length"], len(re.sub(r"[^A-Z0-9]", "", (plain(e, altered) or "").upper()))}
        if count and len(e.get("group") or ()) < 2 and sum(map(int, count)) not in lengths \
                and (puzzle["id"], f"{entry_id(e)}: clue says ({e['clue']['enumeration']}) = {sum(map(int, count))}, answer holds "
                                   f"{e['length']}") not in puzzle_integrity.PUBLISHED_WRONG:
            return f"{entry_id(e)} counts {'-'.join(count)} on a light of {e['length']}: altered on entry, or a misread count"
    return None


def solve_agrees(puzzle, readings):
    """Whether `puzzle` holds a model's solve of 20 lights or more, and two readers' grids or more, each alone on its page,
    spell nine in ten of them or more: no other puzzle's solution does."""
    if puzzle["solutions"].get("origin") != "model":
        return False
    held = [(squares(e), e["solution"].upper()) for e in puzzle["entries"] if len(e.get("solution") or "") == e["length"]]
    size = puzzle["dimensions"]

    def spells(grids):
        rows = [str(r).upper() for r in grids[0].get("grid") or ()] if len(grids) == 1 else []
        return [len(r) for r in rows] == [size["cols"]] * size["rows"] \
            and sum("".join(rows[y][x] for x, y in at) == word for at, word in held) >= .9 * len(held)
    return len(held) >= 20 and sum(map(spells, readings.values())) >= 2


def typed_grid(puzzle, grids, known=False):
    """(the rows, None) of the one grid of `grids`, a reader's, printed as the solution of `puzzle`'s number and on its
    own blocks; (None, why) when there is none. A barred puzzle's may stand under no number: its bars name it. The one grid
    of a puzzle `known` by solve_agrees may stand under any."""
    import file_archive_org_puzzles as archive
    number = str(puzzle["number"])
    mine = [g for g in grids if str(g.get("number")) == number
            and number in re.findall(r"\d+", re.sub(r"(?<=\d)[.,]?\s?(?=\d{3})", "", g.get("caption") or ""))]
    if not mine and len(grids) == 1 and (known or "bars" in puzzle and grids[0].get("number") is None):
        mine = grids
    if len(mine) != 1:
        return None, f"{len(mine)} grids under No {number} (typed: {', '.join(str(g.get('number')) for g in grids) or 'none'})"
    rows = [str(r).upper() for r in mine[0].get("grid") or ()]
    figures = puzzle.get("numeric") or puzzle_integrity.digits_waived(puzzle)
    held = ("" if puzzle.get("numeric") else "ABCDEFGHIJKLMNOPQRSTUVWXYZ") + ("0123456789" if figures else "")
    if any(ch not in held + "#?" for r in rows for ch in r):
        return None, f"a square holds neither a {'figure' if puzzle.get('numeric') else 'letter'}, a block nor '?'"
    if "bars" in puzzle:
        size = puzzle["dimensions"]
        if [len(r) for r in rows] != [size["cols"]] * size["rows"]:
            wide = "/".join(sorted({str(len(r)) for r in rows}))
            return None, f"{len(rows)} rows of {wide} typed on a grid of {size['rows']} by {size['cols']}"
        dark = sorted({(y + 1, x + 1) for e in puzzle["entries"] for x, y in squares(e) if rows[y][x] == "#"})
        return (None, f"a block typed in a light, row and column {dark[0]}") if dark else (rows, None)
    want = archive.trove_solution_ocr.puzzle_grid(puzzle)
    if ["".join("#" if ch == "#" else "." for ch in r) for r in rows] != want:
        off = [f"row {i + 1}" for i, w in enumerate(want)
               if i >= len(rows) or "".join("#" if ch == "#" else "." for ch in rows[i]) != w]
        return None, f"its blocks are not the puzzle's ({len(rows)} rows typed; {', '.join(off[:4]) or 'more rows'})"
    return rows, None


#: The least share of a puzzle's lights a solve made from the clues must answer to name its printed grid (named_by_letters).
NAMING_SHARE = 0.8


def printed_slip(puzzle, entry, theirs):
    """Whether `theirs`, one letter off the solve's answer at `entry`, is a proven misprint of it: filed so
    (source_answer_wrong), or no answer the filed hint's exact wordplay can spell where it spells ours."""
    import answer_typo
    import source_rows
    eid, ours = entry_id(entry), entry["solution"]
    if tuple(source_rows.SOURCE_ANSWER_WRONG.get((puzzle["id"], eid)) or ())[:2] == (theirs, ours):
        return True
    return (bool(entry.get("annotation"))
            and answer_typo.exact_wordplay_builds(puzzle, entry, entry["annotation"], ours, theirs)
            and not answer_typo.answer_typo_problems(puzzle, eid, ours, theirs, {eid: ours}))


def named_by_letters(puzzle, readings):
    """({reader: rows}, {"agreed", "solved", "lights"}, None) of a printed grid whose number no one can read for sure and
    whose letters are `puzzle`'s, or ({}, None, why). Blocks alone name nothing: a paper uses its grids again. A solve made
    from the clues does: it answers NAMING_SHARE of the lights, none of them off a page (provenance.model_answers), three
    readers or more typed one grid on the puzzle's blocks, and each solved light reads as it was solved, but for one square
    the readers do not agree on, or a proven misprint (printed_slip)."""
    number = str(puzzle["number"])
    typed = {}
    for reader, grids in sorted(readings.items()):
        fits = [rows for g in grids for rows in [typed_grid(puzzle, [{**g, "number": number, "caption": number}])[0]] if rows]
        if len(fits) == 1:
            typed[reader] = fits[0]
    if len(typed) < 3:
        return {}, None, f"{len(typed)} readers typed a grid on its blocks, three are wanted to name it by its letters"
    guessed = provenance.model_answers(puzzle)
    solved = [e for e in puzzle["entries"] if len(guessed.get(entry_id(e)) or "") == e["length"]]
    if len(solved) < NAMING_SHARE * len(puzzle["entries"]):
        return {}, None, f"it waits for a solve from the clues ({len(solved)} of {len(puzzle['entries'])} lights solved)"
    agreed = 0
    for e in solved:
        ours, doubtful, other = e["solution"].upper(), 0, {}
        for i, (x, y) in enumerate(squares(e)):
            said = collections.Counter(rows[y][x] for rows in typed.values() if rows[y][x] != "?")
            if said[ours[i]] >= 3 and all(n < said[ours[i]] for ch, n in said.items() if ch != ours[i]):
                continue
            if len(said) == 1 and not said[ours[i]] and sum(said.values()) >= 3:
                other[i] = next(iter(said))
            else:
                doubtful += 1
        if other:
            theirs = "".join(other.get(i, ch) for i, ch in enumerate(ours))
            if doubtful or len(other) > 1 or not printed_slip(puzzle, e, theirs):
                return {}, None, f"its letters are not the solve's: {entry_id(e)} is solved {ours}, typed {theirs}"
        elif doubtful > 1:
            return {}, None, f"{entry_id(e)} has {doubtful} squares not read for sure"
        agreed += not other and not doubtful
    if not agreed:
        return {}, None, "no light reads as it was solved"
    return typed, {"agreed": agreed, "solved": len(solved), "lights": len(puzzle["entries"])}, None


def typed_answers(puzzle, readings, day, replace=False, bars=None, altered=None):
    """({entry id: ANSWER}, [the readers whose grid was used], None) of the solution grid `readings` ({reader: its grids})
    typed off a page of `day` (`bars`: those of a barred one), or (None, readers, why): the conditions of --grids, all of them, in the module's words."""
    import file_archive_org_puzzles as archive
    if str(day) <= str(puzzle.get("date") or "9999"):
        return None, [], f"the page of {day} is no later than the puzzle ({puzzle.get('date')})"
    known = solve_agrees(puzzle, readings)
    why = not known and "bars" in puzzle and (bars_fault(puzzle, bars) or count_fault(puzzle, altered))
    if why:
        return None, [], why
    lit = {c for e in puzzle["entries"] for c in squares(e)}
    typed, whys = {}, []
    for reader, grids in sorted(readings.items()):
        rows, why = typed_grid(puzzle, grids, known)
        if rows:
            typed[reader] = rows
        else:
            whys.append(f"{reader}: {why}")
    # A reader who typed another number over the very same grid read the blurred print otherwise
    others = sorted(reader for reader, grids in readings.items() if reader not in typed and any(
        [str(r).upper() for r in g.get("grid") or ()] and typed_grid(
            puzzle, [{**g, "number": puzzle["number"], "caption": str(puzzle["number"])}])[0] for g in grids))
    if len(typed) < 2 or len(others) >= len(typed):
        why = f"the number over the grid is read otherwise by {', '.join(others)}" if len(typed) > 1 else (
            "; ".join(whys) or "one reader alone")
        if not others or "bars" in puzzle:
            return None, sorted(typed), why
        named, _, unnamed = named_by_letters(puzzle, readings)
        if not named:
            return None, sorted(typed), f"{why}; {unnamed}"
        typed = named
    solve = {}
    if puzzle["solutions"].get("origin") == "model":
        solve = {rc: ch for e in puzzle["entries"] if len(e.get("solution") or "") == e["length"]
                 for rc, ch in zip(cells(e), e["solution"].upper())}
    letters, open_ = {}, []
    for y, row in enumerate(next(iter(typed.values()))):
        for x, ch in enumerate(row):
            if ch == "#" or (x, y) not in lit:
                continue
            said = [rows[y][x] for rows in typed.values() if rows[y][x] != "?"]
            votes = collections.Counter(said + [solve[rc] for rc in [(x, y)] if rc in solve]).most_common(2)
            if not votes or votes[0][1] < 3 or len(votes) > 1 and votes[1][1] >= votes[0][1]:
                open_.append(f"row {y + 1} column {x + 1} {'/'.join(rows[y][x] for rows in typed.values())}")
            else:
                letters[x, y] = votes[0][0]
    if open_:
        return None, sorted(typed), f"{len(open_)} letters not settled: {', '.join(open_[:6])}"

    def spelled(entry, at):
        return "".join(at(x, y) for x, y in squares(entry))
    fill_ = {entry_id(e): spelled(e, lambda x, y: letters[x, y]) for e in puzzle["entries"]}
    for e in puzzle["entries"]:
        held = (e.get("solution") or "").strip().upper()
        if held and held != fill_[entry_id(e)] and not replace:
            return None, sorted(typed), f"{entry_id(e)} is held as {held}, typed {fill_[entry_id(e)]}"
    why = archive.wrong_grid(puzzle["entries"], fill_, puzzle["id"].rsplit("-", 1)[0], int(puzzle["number"]), printed=str(day))
    if why:
        return None, sorted(typed), why
    own = {entry_id(e): (e.get("solution") or "").upper() for e in puzzle["entries"]}
    words = {**fill_, **{k: a["from"] for k, a in (altered or {}).items()}}
    doubtful = [] if replace else [k for k in archive.flagged_lights(
        words, archive.trove_solution_ocr.light_enums(puzzle["entries"]), puzzle["entries"]) if fill_[k] != own[k]]
    if doubtful:
        return None, sorted(typed), "no word, and one letter off one: " + ", ".join(f"{k} {fill_[k]}" for k in doubtful)
    return fill_, sorted(typed), None


def alter(puzzle, was, altered):
    """Put `altered`'s alterations on the lights just filled, and take off any on a light that no longer holds the entry
    (`was`, {entry id: entry}) it ended on. The hint of a light whose plain answer changes goes; the refusal as a string, else None."""
    ids = {entry_id(e) for e in puzzle["entries"]}
    if set(altered) - ids:
        return f"--altered names no light of the puzzle: {', '.join(sorted(set(altered) - ids))}"
    for e in puzzle["entries"]:
        lid = entry_id(e)
        if was.get(lid) != e["solution"]:
            e.pop("alteration", None)
        if lid in altered:
            if (e.get("alteration") or {}).get("from") != altered[lid]["from"]:
                e.pop("annotation", None)    # it explained another answer
            e["alteration"] = altered[lid]
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return "; ".join(why for _, _, why in flags) or None


def apply_grids(folder, pages, write=False, replace=False, bars=None, altered=None):
    """{"done": [(puzzle id, its evidence)], "refused": [(puzzle id, why)]} of the typed solution grids under `folder` for the
    puzzles of `pages` ([(puzzle id, date, URL)]); `bars` is the folder of the barred ones' bars, `altered` --altered's answers."""
    import apply_solution
    out = {"done": [], "refused": []}
    for pid, day, url in pages:
        path = puzzle_paths.find(pid)
        if path is None:
            out["refused"].append((pid, "not filed"))
            continue
        puzzle = read_puzzle_file(path)
        guessed = provenance.model_answers(puzzle)
        if (puzzle.get("solutions") or {}).get("origin") not in ("unsolved", "published", "model"):
            out["refused"].append((pid, f"its answers are {puzzle['solutions'].get('origin')}'s, which this does not replace"))
            continue
        if not guessed and all((e.get("solution") or "").strip() for e in puzzle["entries"]):
            out["refused"].append((pid, "every light is answered"))
            continue
        readings = {f.parent.name: json.loads(f.read_text())["grids"]
                    for f in sorted(Path(folder).glob(f"*/{puzzle['number']}.json"))}
        lines = Path(bars) / f"{puzzle['number']}.json" if bars else None
        thick = json.loads(lines.read_text())["bars"] if lines and lines.exists() else None
        mine = (altered or {}).get(str(puzzle["number"])) or {}
        answers, readers, why = typed_answers(puzzle, readings, day, replace, thick, mine)
        # Readers taken who read no number of the puzzle's: its letters named it, and the file says so
        named = None if why or all(typed_grid(puzzle, readings[r])[0] for r in readers) else named_by_letters(puzzle, readings)[1]
        if why:
            out["refused"].append((pid, why))
            continue
        _, crossings, bad = apply_solution.check_fill(puzzle, answers)
        bad += apply_solution.check_off_grid(puzzle, answers)
        if bad:
            out["refused"].append((pid, f"{len(bad)} problems, first: {bad[0]}"))
            continue
        before = set(provenance.check(puzzle))
        before_fill = json.loads(json.dumps(puzzle))
        was = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
        for e in puzzle["entries"]:
            e["solution"] = answers[entry_id(e)]
        why = alter(puzzle, was, mine)
        if why:
            out["refused"].append((pid, why))
            continue
        if guessed:
            held, puzzle = json.loads(json.dumps(puzzle)), provenance.drop_solution_detail(puzzle)
            for e in held["entries"]:
                e["solution"] = guessed.get(entry_id(e))
        puzzle["solutions"]["origin"] = "published"
        puzzle["solutions"].pop("partial", None)
        if named:
            puzzle["solutions"]["namedByLetters"] = named
        gained = set(provenance.check(puzzle)) - before
        if gained:
            out["refused"].append((pid, "provenance: " + "; ".join(sorted(gained))))
            continue
        if write:
            if guessed:
                puzzle_write.grade_model_fill(puzzle, guessed, held=held)
            try:
                write_puzzle_file(path, puzzle)
            except puzzle_integrity.RefusedWrite as err:
                out["refused"].append((pid, f"write refused: {err}"))
                continue
        out["done"].append((pid, f"{len(puzzle['entries'])} entries, {crossings} crossings; the grid printed on {day}, {url}, "
                                 f"typed alike by {', '.join(readers)}{', on the bars of the puzzle' if thick and not bars_fault(puzzle, thick) else ''}"
                                 f"{', nine lights in ten or more as the model solved them' if solve_agrees(before_fill, readings) else ''}"
                                 + (f"; its number is blurred, and it is named by its letters: {named['agreed']} of the "
                                    f"{named['solved']} lights solved from the clues read the same" if named else "")))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", nargs="?", help="lines of '<puzzle id> <light> <ANSWER>', or - for stdin")
    ap.add_argument("--apply", action="store_true", help="write the files (default: check only)")
    ap.add_argument("--replace", action="store_true", help="take a hand answer over a held one")
    ap.add_argument("--model", action="store_true",
                    help="these correct a model's wrong answers from their clues: recorded as the model's, not the print's")
    ap.add_argument("--blog-post", help="the URL of the one write-up these answers were read from: they are "
                                        "recorded as the blog's, not as read from the print (one puzzle a run)")
    ap.add_argument("--post-date", help="that post's date, YYYY-MM-DD")
    ap.add_argument("--grids", help="a folder of typed solution grids, <reader>/<number>.json, filed whole (with --pages)")
    ap.add_argument("--bars", help="--grids: a folder of the barred grids' printed bars, <number>.json")
    ap.add_argument("--pages", help="--grids: a TSV of puzzle id, the page's date, the page's URL")
    ap.add_argument("--altered", help="--grids: a JSON file of the plain answers of lights altered before entry")
    args = ap.parse_args(argv)
    if args.grids or args.pages or not args.file:
        if not (args.grids and args.pages) or args.file or args.model or args.blog_post:
            print("hand_answers: give a file of answers, or --grids with --pages and nothing else", file=sys.stderr)
            return 2
        got = apply_grids(args.grids, [line.split("\t") for line in Path(args.pages).read_text().splitlines() if line],
                          args.apply, args.replace, args.bars,
                          json.loads(Path(args.altered).read_text()) if args.altered else None)
        for pid, said in got["done"]:
            print(f"hand_answers: {'filed' if args.apply else 'would file'} {pid}: {said}")
        for pid, why in got["refused"]:
            print(f"hand_answers: REFUSED {pid}: {why}", file=sys.stderr)
        return 1 if got["refused"] else 0
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text()
    try:
        rows = parse(text)
    except ValueError as err:
        print(f"hand_answers: {err}", file=sys.stderr)
        return 2
    post = None
    if args.model and (args.blog_post or args.replace):
        print("hand_answers: --model goes with neither --replace nor --blog-post", file=sys.stderr)
        return 2
    if args.blog_post:
        blog = file_blog_puzzles.blog_name(None, args.blog_post)
        if blog not in provenance.WRITEUP_KINDS or not provenance.ISO_DATE.fullmatch(args.post_date or "") \
                or len({r[0] for r in rows}) != 1:
            print("hand_answers: --blog-post takes one puzzle's lines, a known write-up's URL and --post-date",
                  file=sys.stderr)
            return 2
        post = {"blog": blog, "url": args.blog_post, "date": args.post_date}
    got = apply(rows, write=args.apply, replace=args.replace, post=post, model=args.model)
    verb = "filed" if args.apply else "would file"
    for pid, n, d, word in got["done"]:
        print(f"hand_answers: {verb} {pid} {n} {d} {word}")
    for (pid, n, d, word), why in got["refused"]:
        print(f"hand_answers: REFUSED {pid} {n} {d} {word}: {why}", file=sys.stderr)
    return 1 if got["refused"] else 0


if __name__ == "__main__":
    sys.exit(main())
