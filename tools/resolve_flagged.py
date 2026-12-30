#!/usr/bin/env python3
"""Solve again the lights the second look flagged on an already published puzzle,
with the published answers left in place.

    python3 tools/resolve_flagged.py --ids N     # up to N puzzle ids with flagged lights not yet re-solved
    python3 tools/resolve_flagged.py begin ID    # blank them in the working file (uncommitted); prints their ids
    python3 tools/resolve_flagged.py merge ID    # the run's answers onto HEAD's file: only those that hold
    python3 tools/resolve_flagged.py keep ID     # settle them all as kept on HEAD's file (the run came to nothing)
    python3 tools/resolve_flagged.py carry ID    # after merge: the changed lights, to ID's model-solved reprint partners
                                                 # that hold the old answer (reprints.corrected); prints the partners written

tools/second_look.py records a published puzzle's flagged lights
(solutions.looked, flag) and blanks nothing: a blank light makes the puzzle
unsolved on the site. The burn's own cold-solve and annotate run does the
solving (puzzle_worker.sh worker_resolve_flagged): `begin` blanks the lights in
the working tree only, so the run's packet has them open (tools/solve_packet.py,
neutral wording, the second solver's answer never shown) and the applier and
annotator work as for any reopened light. Nothing of that is committed.
`merge` then builds the committed file from HEAD's: a light takes the run's new
answer, with its new annotation, only when the answer has the light's length,
agrees with every crossing, and the file with it passes the annotation
validator (validate_annotations.run_errors) with no error HEAD's file did not
already have. Any other light keeps its old answer and its old hint. Either way
the light is settled (looked[...].now, the answer it ends with; reopened[...],
the answer it had), so nothing asks about it again, and a kept answer is never
looked at twice. A run that came to nothing (the fill refused, the run withdrew)
settles the same way with `keep`; one cut off by a lockout leaves them pending
(at most MAX_BEGINS tries a puzzle, counted in the second look's log).

The candidates are the puzzles the second look's log names (second_look.py
logs `held` for a published puzzle's flagged lights, from the hook on a
re-annotated puzzle and from the sweep alike) whose file still has one.
"""
import contextlib
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import full_squares
import gitio
import json_merge
import provenance
import puzzle_schema
import reopen_answers as R
import reprints
import second_look as S
import validate_annotations
from fetch_puzzle import resolve_puzzle
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file
from groups import entry_id

MAX_BEGINS = 2


def pending_lights(puzzle):
    """The leader ids flagged by the second look and not yet re-solved or kept."""
    d = puzzle.get("solutions") or {}
    printed = provenance.printed_answers(puzzle)
    done = d.get("reopened") or {}
    by = {entry_id(e): e for e in puzzle["entries"]}
    return [eid for eid, r in (d.get("looked") or {}).items()
            if isinstance(r, dict) and r.get("flag") and "now" not in r and eid in by
            and by[eid].get("solution") and eid not in printed and eid not in done
            and not by[eid].get("alteration")   # no blank may end one, and the crossings spell the altered answer
            and len(by[eid].get("group") or []) <= 1]


def pending_ids(limit, lines=None):
    """Up to `limit` ids, newest log line first, that the log names as holding
    flagged lights, that are published and still have one pending, and that
    have not been tried MAX_BEGINS times."""
    if lines is None:
        try:
            lines = S.log_path().read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
    begun, named = {}, []
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        pid = rec.get("id")
        if rec.get("resolve") == "begin":
            begun[pid] = begun.get(pid, 0) + 1
        elif rec.get("held") and pid not in named:
            named.append(pid)
    out, over = [], Settled()
    for pid in reversed(named):
        if len(out) >= limit:
            break
        if begun.get(pid, 0) >= MAX_BEGINS or over.still(pid):
            continue
        try:
            rel = S.committed_path(pid)
            head = S.committed_puzzle(pid, rel)   # what is committed: a look not yet committed waits
            if head and not pending_lights(head):
                over.add(pid, rel)
            elif head and S.published(pid):
                out.append(pid)
        except (Exception, SystemExit):
            continue
    over.save()
    return out


class Settled:
    """The puzzles found with no flagged light left to solve again, by the committed file that said so: {id: [its path, its
    blob]} beside the second look's log. The log names every puzzle that ever held one, nearly all settled long since, and
    each was read from git again every ten minutes, two gits a puzzle, to find the few that are not."""

    def __init__(self):
        self.path = S.log_path().with_name(".second_look.settled")
        # What judged them: another rule judges them all again.
        self.code = hashlib.sha256(b"".join(Path(m).read_bytes() for m in (__file__, S.__file__, provenance.__file__))).hexdigest()[:12]
        try:
            kept = json.loads(self.path.read_text(encoding="utf-8"))
            self.held = kept["settled"] if kept["code"] == self.code else {}
        except (OSError, ValueError, KeyError, TypeError):
            self.held = {}
        now = self._blobs([rel for rel, _ in self.held.values()])
        self.same = {pid for (pid, (_, blob)), is_ in zip(self.held.items(), now, strict=True) if blob == is_}
        self.new = {}

    def _blobs(self, rels):
        """HEAD's blob of each path, None where there is none, or git does not say."""
        if not rels:
            return []
        try:
            said = gitio.out("cat-file", "--batch-check=%(objectname)", repo=S.ROOT, input="".join(f"HEAD:{r}\n" for r in rels)).splitlines()
        except (OSError, subprocess.SubprocessError):
            return [None] * len(rels)
        return [None if line.endswith(" missing") else line for line in said]

    def still(self, pid):
        return pid in self.same

    def add(self, pid, rel):
        if rel:
            self.new[pid] = rel

    def save(self):
        if not self.new:
            return
        blobs = zip(self.new.items(), self._blobs(list(self.new.values())), strict=True)
        held = {**{p: self.held[p] for p in self.same}, **{pid: [rel, blob] for (pid, rel), blob in blobs if blob}}
        with contextlib.suppress(OSError):   # the next call judges them again
            json_merge.write_atomic(self.path, json.dumps({"code": self.code, "settled": held}), sync=False)


def settled(head, olds, final, taken=None, run=None):
    """HEAD's `head` with each light in `olds` ({id: the answer it had}) settled
    at its answer in `final`, and the entries in `taken` ({id: the run's entry,
    answer and hint both}) put in. `run` is the run's file, whose credit goes
    with a hint that was taken."""
    out = copy.deepcopy(head)
    where = {entry_id(e): i for i, e in enumerate(out["entries"])}
    for eid, e in (taken or {}).items():
        out["entries"][where[eid]] = copy.deepcopy(e)
    d = provenance.solution_detail(out)
    looked = {k: dict(v) for k, v in (d.get("looked") or {}).items()}
    reopened = dict(d.get("reopened") or {})
    for eid, was in olds.items():
        looked[eid]["now"] = final[eid]
        reopened[eid] = was
    out = provenance.with_solution_detail(out, {**d, "looked": looked, "reopened": reopened})
    if taken and run is not None:
        for key in ("annotatedBy", "messages"):
            if key in run:
                out[key] = copy.deepcopy(run[key])
    return puzzle_schema.order(out)


def crossing_conflicts(puzzle):
    """The ids of the lights sharing a cell on which two answers disagree."""
    cell, bad = {}, set()
    for e in puzzle["entries"]:
        for c, ch in full_squares.single(puzzle, e):
            if ch.isalpha():
                cell.setdefault(c, []).append((entry_id(e), ch.upper()))
    for held in cell.values():
        if len({letter for _, letter in held} ) > 1:
            bad |= {eid for eid, _ in held}
    return bad


def merge_plan(head, run, path, errors_of=validate_annotations.run_errors):
    """(the file to commit, {id: (was, now)}): HEAD's file with the run's answer
    for each pending light that holds, the old answer and hint for the rest."""
    lights = pending_lights(head)
    head_by = {entry_id(e): e for e in head["entries"]}
    run_by = {entry_id(e): e for e in run["entries"]}
    olds = {eid: head_by[eid]["solution"] for eid in lights}
    taken = {}
    for eid in lights:
        new, old = run_by[eid].get("solution") or "", olds[eid]
        if new and new != old and len(new) == len(old) and run_by[eid].get("annotation"):
            taken[eid] = run_by[eid]
    base = set(errors_of(path, head))
    for _ in range(len(taken) + 2):
        final = {eid: (taken[eid]["solution"] if eid in taken else olds[eid]) for eid in lights}
        trial = settled(head, olds, final, taken, run)
        drop = crossing_conflicts(trial) & set(taken)
        if not drop:
            errors = [x for x in errors_of(path, trial) if x not in base]
            if not errors:
                break
            named = R.named_clues(errors, trial)
            drop = set(taken) if named is None else named & set(taken)
            drop = drop or set(taken)
        for eid in drop:
            taken.pop(eid, None)
    else:
        taken = {}
        final = dict(olds)
        trial = settled(head, olds, final)
    return trial, {eid: (olds[eid], final[eid]) for eid in lights}


def carried_corrections(head, new, partners, errors_of=validate_annotations.run_errors):
    """{partner id: (path, the partner's file with `new`'s corrections)} for the
    reprint partners of `new`, the merged file of the puzzle whose HEAD file is
    `head`. `partners` is {id: (path, file as HEAD holds it)}. A light that
    changed (a new answer, with its new hint) goes to a model-solved partner
    holding the old answer (reprints.corrected); a partner that would then
    cross-clash or fail the annotation validator with an error it did not have
    is left as it was."""
    by = {entry_id(e): e for e in head["entries"]}
    changes = {entry_id(e): (by[entry_id(e)]["solution"], e["solution"]) for e in new["entries"]
               if entry_id(e) in by and by[entry_id(e)].get("solution") and e.get("solution")
               and by[entry_id(e)]["solution"] != e["solution"]}
    out = {}
    for pid, (path, held) in partners.items():
        got = reprints.corrected(held, new, changes) if changes else None
        if got is None or crossing_conflicts(got) - crossing_conflicts(held):
            continue
        if [x for x in errors_of(path, got) if x not in set(errors_of(path, held))]:
            continue
        out[pid] = (path, got)
    return out


def carry_corrections(pid):
    """Write what carried_corrections finds for puzzle `pid`; the ids written."""
    import carry_reprint_answers
    import puzzle_paths
    head, path = S.committed_puzzle(pid), resolve_puzzle(pid)
    partners = {}
    for a, b in carry_reprint_answers.pairs([pid]):
        other = b if a == pid else a
        opath = puzzle_paths.find(other)
        held = S.committed_puzzle(other) if opath else None
        # a partner another run has changed is not ours to write
        if held is not None and read_puzzle_file(opath) == held:
            partners[other] = (opath, held)
    done = []
    for other, (opath, got) in carried_corrections(head, read_puzzle_file(path), partners).items():
        write_puzzle_file(opath, got)
        done.append(other)
    return done


def main(argv):
    if len(argv) == 2 and argv[0] == "--ids":
        print(" ".join(pending_ids(int(argv[1]))))
        return 0
    if len(argv) == 2 and argv[0] == "carry":
        done = carry_corrections(argv[1])
        for other in done:
            S.log({"id": other, "resolve": "carry", "from": argv[1]})
        print(" ".join(done))
        return 0
    if len(argv) != 2 or argv[0] not in ("begin", "merge", "keep"):
        print(__doc__)
        return 2
    verb, pid = argv
    path = resolve_puzzle(pid)
    if verb == "begin":
        puzzle, head = read_puzzle_file(path), S.committed_puzzle(pid)
        if not S.published(pid):
            print(f"resolve_flagged: {pid} is not published; the hook reopens its lights", file=sys.stderr)
            return 1
        lights = pending_lights(head)
        if lights:
            write_puzzle_file(path, R.reopen(puzzle, lights, force=True))
            S.log({"id": pid, "resolve": "begin", "lights": lights})
        print(" ".join(lights))
        return 0
    head = S.committed_puzzle(pid)
    if head is None:
        print(f"resolve_flagged: {pid} has no committed file", file=sys.stderr)
        return 1
    if verb == "keep":
        olds = {eid: next(e["solution"] for e in head["entries"] if entry_id(e) == eid) for eid in pending_lights(head)}
        out, moved = settled(head, olds, olds), {eid: (w, w) for eid, w in olds.items()}
    else:
        out, moved = merge_plan(head, read_puzzle_file(path), path)
    if moved:
        write_puzzle_file(path, out)
    changed = [{"light": e, "was": w, "now": n} for e, (w, n) in moved.items() if w != n]
    S.log({"id": pid, "resolve": verb, "kept": [e for e, (w, n) in moved.items() if w == n], "changed": changed})
    print("changed: " + " ".join(f"{c['light']}:{c['was']}->{c['now']}" for c in changed))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
