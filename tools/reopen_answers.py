#!/usr/bin/env python3
"""Send a model-solved grid's unparseable answers back to be solved again.

    python3 tools/reopen_answers.py <ID> --which    # the ids to reopen, one line
    python3 tools/reopen_answers.py <ID> <id> ...   # blank them in the file
    python3 tools/reopen_answers.py <ID> --ran <run's file> <id> ...
    python3 tools/reopen_answers.py --alone <ID>... # the puzzles a bag left unanswered, one line

A cold solve's answer can satisfy every crossing and still be wrong, and the
annotator that cannot parse it leaves the clue null, or writes a hint that
doubts it ("unconfirmed until the published key"), and either fails validation.
Parked in tools/failed_inputs.py, that puzzle would wait forever, because
nothing changes its inputs. So the burn blanks those answers instead: the
puzzle is unsolved again, the queue solves it cold around everything else, and
the solve is shown the answer that failed (tools/solve_packet.py).

Once per entry. Each answer blanked is kept in solutions.reopened, which
apply_solution.py carries across the re-solve, and --which leaves out every
entry already in it, so a second null on the same clue is not sent back: the
validator lets it ship with answers only (check_every_clue_is_annotated).
The paper's printed answers are never reopened; provenance.check refuses it.

--which reads the file as the annotate run left it, before the burn discards
the run: the nulls it lists are the run's. It prints nothing for a grid that is
not a model's.

--ran names a copy of that file. The run's answers and solution detail are
taken from the copy first: a puzzle solved and hinted in one run has no
committed solve to blank, and a re-solve's answers are newer than the
committed ones. Every hint the run wrote for a clue not being reopened is kept,
with its credit, when the file then passes the run's own validation
(validate_annotations.run_errors, the reopened lights pending): only the
clues sent back are bought again. A clue an error names loses its hint and the
rest are checked again, so one bad clue does not cost the others; only a
failure no clue is named for keeps none. The kept file's keys are put in the
schema's order first: annotatedBy added after entries used to fail the check
on key order alone and drop every hint (nation-3405, nation-3419, 10-12). A clues-only puzzle
that run promoted has no grid file once discarded: its grid is built again
from the copy's answers (clues_only.promote), and writing it retires the
clues-only file.

A light sent back may be answered by a bag of clues (apply_solution.file_reopened), once. --alone marks each
light a bag has not answered (annotationWithheld, apply_solution.ALONE_WHY, with `recheck`, so it stays due):
its puzzle goes in no bag then (reopened_lights) and is solved by itself. The solve takes the mark off.
"""
import copy
import re
import sys
from pathlib import Path

import annotate_check
import apply_solution
import await_preamble
import clues_only
import full_squares
import source_rows
import puzzle_io
import groups
import provenance
import puzzle_integrity
import puzzle_paths
import puzzle_schema
import ring_lights
import two_routes
import validate_annotations
import validate_committed
from fetch_puzzle import resolve_puzzle
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file
from groups import entry_id

#: What an entry's answer is made of: its letters, how they are cut over the squares, and the word altered to make them.
ANSWER_KEYS = ("solution", "split", "alteration")


def reopenable(puzzle):
    """The leader ids of the model answers left null that may be reopened. None where the whole fill proved which
    squares take several letters (full_squares.worked_out): with one light blank nothing proves them, and every
    clash of the setter's is refused as a wrong answer's (listener-3660)."""
    if provenance.solution_origin_from_file(puzzle) != "model" or full_squares.filed_by_fill(
            {**puzzle, full_squares.KEY: []}, puzzle):
        return []
    printed = {*provenance.printed_answers(puzzle), *provenance.writeup_answers(puzzle)}
    done =(puzzle.get("solutions") or {}).get("reopened") or {}
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    out = []
    # A null the run left, or an answer its annotation doubts
    # (validate_annotations.doubted_model_answers): both are a parse the
    # annotator could not stand behind, and both fail validation.
    doubted = validate_annotations.doubted_model_answers(puzzle)
    # Or a light the blind second look flagged (tools/second_look.py,
    # solutions.looked): answered and parsed, but a second solver from the clue
    # and crossings alone disagreed or was unsure. --which lists it and reopen()
    # accepts it only so: an id this function does not list is refused.
    looked = (puzzle.get("solutions") or {}).get("looked") or {}
    flagged = [e for e in puzzle["entries"] if (looked.get(entry_id(e)) or {}).get("flag")]
    if flagged:
        # Not on a published puzzle: blanking a light unpublishes it. Its flagged
        # lights are re-solved with their answers left in place (resolve_flagged.py).
        import second_look
        if second_look.published(puzzle["id"]):
            flagged = []
    for e in annotate_check.unsolved(puzzle) + [e for e in puzzle["entries"] if entry_id(e) in doubted] + flagged:
        lights = [entry_id(e)] + [i for i in e.get("group") or [] if i != entry_id(e)]
        back = lights[:1]
        if len(lights) > 1 and not by_id[lights[0]].get("group"):
            # A linked clue on a light with a plain clue of its own (alsoLeads): that clue answers for the light's
            # letters, so what goes back is the rest of the run.
            back = lights = [i for i in lights[1:] if i not in groups.self_clued(e)]
        if back and back[0] not in out and all(i in by_id and by_id[i].get("solution") and i not in printed
                                               and i not in done for i in lights):
            out += back
    return out


def with_runs_answers(puzzle, ran):
    """`puzzle` carrying `ran`'s model solve, when the run holds one, and the marks the solve filed for what its
    squares hold (`digits`, `symbols`, `alphabet`): the answers are refused without them. A light that runs round its number
    (`startHidden`) keeps the squares its answer was read on: from the clues alone nothing says where it starts."""
    if provenance.solution_origin_from_file(ran) != "model":
        return puzzle
    answers = {entry_id(e): {key: copy.deepcopy(e[key]) for key in ANSWER_KEYS if key in e}
               for e in ran["entries"] if e.get("solution")}
    laid = {entry_id(e): groups.cells(e) for e in ran["entries"]} if "startHidden" in puzzle else {}
    for e in puzzle["entries"]:
        if entry_id(e) in answers:
            e.update(answers[entry_id(e)])
            if two_routes.KEY in e:    # and one of two ways the way its answer was read on
                two_routes.lay(e, groups.cells(next(x for x in ran["entries"] if entry_id(x) == entry_id(e))))
            if laid:
                ring_lights.set_cells(e, laid[entry_id(e)])
        elif e.get("solution") and provenance.set_aside(ran).get(entry_id(e)) == e["solution"]:
            # The run found the scan's word misread and left the light blank (solutions.setAside).
            del e["solution"]
    marked = ("digits", "symbols", "sharedSigns", "unannouncedSigns", "figuresAsLetters", "alphabet", "respelt", "punctuationSquares")
    marks = {key: ran[key] for key in marked if key in ran}
    return puzzle_schema.order({**puzzle, **marks, "solutions": ran["solutions"]})


def hint_holders(puzzle):
    """[(clue id, the object its annotation sits on)]: each light, each further
    clue of one (groups.further), each answer entered off the grid."""
    return ([(entry_id(e), e) for e in puzzle["entries"]]
            + [(cid, item) for cid, _, _, item in groups.also_clues(puzzle["entries"])]
            + groups.line_clues(puzzle))


def run_corrected(pid, entry):
    """Whether `entry`'s clue reads as its source_clue_wrong row prints it: a correction the run filed."""
    row = source_rows.SOURCE_CLUE_WRONG.get((pid, entry_id(entry)))
    return bool(row) and not validate_committed.clue_row_disk_problems(entry["clue"].get("text") or "", *row)


def forget_unshown(puzzle):
    """Take out of this process's table each clue row of `puzzle` its file will not show: the correction of a light
    sent back, or of a hint dropped. The caller's staging takes the same rows off the disk (discard_clue_rows.py)."""
    for e in puzzle["entries"]:
        key = puzzle["id"], entry_id(e)
        if key in source_rows.SOURCE_CLUE_WRONG and not run_corrected(puzzle["id"], e):
            del source_rows.SOURCE_CLUE_WRONG[key]


def with_runs_hints(puzzle, ran, ids, drop=()):
    """`puzzle` carrying each hint `ran` wrote but those on the lights of `ids`
    and the clues in `drop`, and the credit and messages that came with them,
    its keys in the schema's order. A hint explains the clue as the run read it, so
    the clue it corrected (run_corrected) comes with it; and so does the record of a
    clue it withheld, which is no blank. The clue of a light sent back stays as
    committed: a correction may have been read into it to fit the refused answer."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    sent_back = {light for eid in ids for light in by_id[eid].get("group") or [eid]}
    sent_back |= set(drop)
    theirs = dict(hint_holders(ran))
    out = copy.deepcopy(puzzle)
    for e in out["entries"]:
        run = theirs.get(entry_id(e)) or {}
        if entry_id(e) not in sent_back and run.get("clue") != e["clue"] and run_corrected(ran["id"], run):
            e["clue"] = copy.deepcopy(run["clue"])
    for cid, item in hint_holders(out):
        run = theirs.get(cid) or {}
        if cid.split("/")[0] in sent_back:
            continue
        for key, other in (("annotation", puzzle_io.WITHHELD), (puzzle_io.WITHHELD, "annotation")):
            if run.get(key) is not None:
                item.pop(other, None)
                item[key] = copy.deepcopy(run[key])
    for key in ("annotatedBy", "messages"):
        if key in ran and provenance.has_hints(out):
            out[key] = copy.deepcopy(ran[key])
    return puzzle_schema.order(out)


def named_clues(errors, puzzle, restored=False):
    """The entry ids the validator's `errors` lead with ("15A: ...",
    "3D,5A: ..."), each light of a linked answer included; None
    when any error names no clue, so no subset of the hints can be trusted.
    The entry id written out ("15-across: ...") is how the checks against the
    committed file name a clue whose own text or answer changed: a caller that
    only takes the hint off leaves that change in, so it counts as a clue named
    only for one that puts the whole clue back (`restored`)."""
    by_tag = {f"{e['number']}{'A' if e['direction'] == 'across' else 'D'}": e
              for e in puzzle["entries"]}
    if restored:
        by_tag.update({entry_id(e): e for e in puzzle["entries"]})
    out = set()
    for err in errors:
        m = re.match(r"((?:TAG)(?:, ?(?:TAG))*)(?:/[0-9]+)?: ".replace("TAG", "[0-9]+(?:[AD]|-across|-down)"), err)
        if not m:
            return None
        for tag in m.group(1).split(","):
            e = by_tag.get(tag.strip())
            if e is None:
                return None
            out.update(e.get("group") or [entry_id(e)])
    return out


def hinted_if_valid(path, puzzle, ran, ids):
    """with_runs_hints, when it holds a hint and passes the run's own validation
    as the file at `path`. A failure that names its clues drops their hints and
    is checked again, for as long as that names new ones; else None, and no hint
    is kept. A clue left with no hint is due, not a failure (await_preamble.BLANK)."""
    drop = set()
    while True:
        hinted = with_runs_hints(puzzle, ran, ids, drop)
        if not provenance.has_hints(hinted):
            return None
        forget_unshown(hinted)
        errors = [e for e in validate_annotations.run_errors(path, hinted) if not await_preamble.BLANK.match(e)]
        if not errors:
            return hinted
        named = named_clues(errors, hinted, restored=True)
        if not named or named <= drop:
            return None
        drop |= named


def jigsaw_answers(record, ran):
    """{"unplaced": [...]}: the run's answer to each of jigsaw `record`'s
    clues, in the printed order. The run filed each clue on whichever light
    its answer fitted, so a clue is found by its text, on its leader or its
    off-grid item; a linked answer is the leader's letters, then each
    continuation's ("See N" lights carry no clue of their own)."""
    by_id = {entry_id(e): e for e in ran["entries"]}
    found = {}
    for e in ran["entries"]:
        lights = [entry_id(e)] + [i for i in e.get("group") or [] if i != entry_id(e)]
        found.setdefault(clue_text(e.get("clue")),
                         "".join(by_id[i].get("solution") or "" for i in lights if i in by_id))
    for item in ran.get("offGrid") or []:
        found.setdefault(clue_text(item.get("clue")), item.get("solution") or "")
    return {"unplaced": [found.get(clue_text(light["clue"]), "")
                         for light in record["clues"]["unplaced"]]}


def clue_text(clue):
    """A clue's words, from a file's {"text": ...} or a string, its count dropped."""
    text = (clue.get("text") if isinstance(clue, dict) else clue) or ""
    return re.sub(r"\s*\([\d,\-\s]+\)$", "", text).strip()


def promoted(record, ran):
    """Clues-only `record`'s grid, unsolved, as the run `ran` promoted it."""
    if "unplaced" in record["clues"]:
        answers = jigsaw_answers(record, ran)
    else:
        answers = {d: [e.get("solution") or "" for e in sorted(
            (e for e in ran["entries"] if e["direction"] == d), key=lambda e: e["number"])]
            for d in clues_only.DIRECTIONS}
    puzzle, problems = clues_only.promote(record, answers)
    if problems:
        raise SystemExit(f"reopen_answers: {record['id']}: the run's answers do not rebuild "
                         f"its grid: {'; '.join(problems[:3])}")
    return puzzle


def reopen(puzzle, ids, ran=None, force=False):
    """`puzzle` with the lights of `ids` blanked and listed in solutions.reopened.
    `force` (tools/resolve_flagged.py, a published puzzle's flagged lights) skips
    the check that --which lists them: the blank is only in the working file,
    never committed."""
    if ran is not None:
        puzzle = with_runs_answers(puzzle, ran)
    # What may go back is read off the file the run left, as --which reads it.
    allowed = set(ids) if force else set(reopenable(ran if ran is not None else puzzle))
    refused = [i for i in ids if i not in allowed]
    if refused:
        raise SystemExit(f"reopen_answers: {puzzle['id']}: {', '.join(refused)} cannot be "
                         f"reopened — only a model answer left null, doubted by its annotation or "
                         f"flagged by the second look before it was published, once")
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    log = dict((puzzle.get("solutions") or {}).get("reopened") or {})
    for eid in ids:
        for light in by_id[eid].get("group") or [eid]:
            log[light] = by_id[light]["solution"]
            for key in ANSWER_KEYS:
                by_id[light].pop(key, None)
            # A hedged hint for the word being sent back explains nothing.
            by_id[light].pop("annotation", None)
            if "startHidden" in puzzle:
                ring_lights.set_cells(by_id[light], ring_lights.unlaid(puzzle, by_id[light]))
            two_routes.lay(by_id[light], two_routes.routes(by_id[light])[0])
    detail = {**provenance.solution_detail(puzzle), "reopened": log}
    # A model's partial solve holds its blank lights out of the solve queue
    # (provenance.model_partial), and partial must list every blank: the next
    # solve tries them all and lists afresh the ones it is refused for.
    if "model" in detail:
        detail.pop("partial", None)
    return provenance.with_solution_detail(puzzle, detail)


def leave_alone(puzzle):
    """Mark, in place, each light of `puzzle` that a bag was to answer and did not; their ids."""
    lights = apply_solution.reopened_lights(puzzle)
    for entry in puzzle["entries"]:
        if entry_id(entry) in lights:
            entry[puzzle_io.WITHHELD] = {**puzzle_io.withheld_note(apply_solution.ALONE_WHY, entry),
                                            puzzle_io.RECHECK: "its solve is still to come"}
    return lights


def main(argv):
    if argv[:1] == ["--alone"]:
        marked = []
        for pid in argv[1:]:
            try:
                path = resolve_puzzle(pid)
                puzzle = read_puzzle_file(path)
                if leave_alone(puzzle):
                    write_puzzle_file(path, puzzle)
                    marked.append(pid)
            except (SystemExit, OSError, ValueError, KeyError) as err:   # one that does not read costs only itself
                print(f"reopen_answers: {pid}: {err}", file=sys.stderr)
        print(" ".join(marked))
        return 0
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    ran = generator = None
    if argv[1] == "--ran":
        ran = read_puzzle_file(Path(argv[2]))
        argv = argv[:1] + argv[3:]
    record = ran and not puzzle_paths.find(argv[0]) and clues_only.read(argv[0])
    if record:
        puzzle = promoted(record, ran)
        path, generator = puzzle_paths.file_for(puzzle), record["source"]["acquiredBy"]
    else:
        path = resolve_puzzle(argv[0])
        puzzle = read_puzzle_file(path)
    if argv[1] == "--which":
        print(" ".join(reopenable(puzzle)))
        return 0
    out = reopen(puzzle, argv[1:], ran)
    kept = ""
    if ran is not None:
        hinted = hinted_if_valid(path, out, ran, argv[1:])
        if hinted is not None:
            try:
                write_puzzle_file(path, hinted, generator=generator)
                n = sum(1 for _, item in hint_holders(hinted) if item.get("annotation"))
                kept = f"; the run's {n} other hints kept"
            except puzzle_integrity.RefusedWrite:
                pass
    if not kept:
        write_puzzle_file(path, out, generator=generator)
    print(f"reopen_answers: {puzzle['id']}: {', '.join(argv[1:])} blanked to be solved again{kept}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv[1:]))
