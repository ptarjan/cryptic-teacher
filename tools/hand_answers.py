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
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

import answer_typo
import file_blog_puzzles
import provenance
import puzzle_integrity
import puzzle_paths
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", help="lines of '<puzzle id> <light> <ANSWER>', or - for stdin")
    ap.add_argument("--apply", action="store_true", help="write the files (default: check only)")
    ap.add_argument("--replace", action="store_true", help="take a hand answer over a held one")
    ap.add_argument("--model", action="store_true",
                    help="these correct a model's wrong answers from their clues: recorded as the model's, not the print's")
    ap.add_argument("--blog-post", help="the URL of the one write-up these answers were read from: they are "
                                        "recorded as the blog's, not as read from the print (one puzzle a run)")
    ap.add_argument("--post-date", help="that post's date, YYYY-MM-DD")
    args = ap.parse_args(argv)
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
