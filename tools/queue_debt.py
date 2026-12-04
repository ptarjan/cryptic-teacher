#!/usr/bin/env python3
"""Queue the grandfathered shape allowances of modern papers for re-annotation, and measure the
warn-only rules (Paul 12-03: "get the rules as strict as they should be for modern papers").

    python3 tools/queue_debt.py survey OUT.json [--only ID ...]   # the one corpus pass
    python3 tools/queue_debt.py sample OUT.json RULE [N] [SEED]   # N random modern hits to judge by hand
    python3 tools/queue_debt.py queue OUT.json [--write] [--promote RULE ...]

`survey` runs the validator over every puzzle once (slowly: run it niced, when /proc/pressure/io is
quiet) and stores, per puzzle, the clues each wordplay rule flags, the puzzle's year and whether it
prints a preamble. `queue` reads that file; it never reads the corpus.

What `queue` lists in tools/data/shape_reannotate.json (one row per flagged clue, reason
"<rule>: <why>"; shape_queue.WHY["noIndicator"] opens "noIndicator debt"):

  * wordplay.noIndicator: every clue of a puzzle that has an allowance, outside Azed and Genius
    (shape_queue.exempt), whatever its era, except where the puzzle prints a preamble: docs/STYLE_PROFILES.md
    2.2 and 4.4 license an unindicated op under a preamble that removes or replaces indicators.
    Nothing in 2.3 licenses the rest: 0 of 21 sampled were a setter dropping an indicator.
  * every other gated wordplay field with an allowance (shape_queue.gated()), on a puzzle of 1990 or later
    outside Azed and Genius. docs/STYLE_PROFILES.md justifies no convention for them outside those two.
  * each rule in --promote: every hit of any puzzle (modern or not, the rule counts everywhere), and the
    rule's allowances seeded from the survey's count (tools/annotation_backlog.json).

The queue and the allowances are only ever written by the existing mechanisms: requeue_drift.requeue
for the rows, and a backlog list that only ever holds what the survey found, so an allowance is never
widened by hand. A redo lowers it: the redo gate (shape_queue.findings) refuses a tree that still has
the fault, and `validate_annotations.py --tighten <ids>` (the pre-reset backfill runs it on what it
committed) takes min(observed, allowed) for the puzzle (validate_annotations.ratchet_backlog)."""
import argparse
import json
import multiprocessing
import os
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import shape_queue as Q
import validate_annotations as V

#: The first year the queue treats as a modern paper (the brief: "about 1990 onward").
MODERN = 1990

#: Warn-only rules with no backlog field yet: their warning's marker, so the survey can read them.
UNMARKED = {"wordplay.unindicatedBare": V.UNINDICATED_BARE, "wordplay.charadeOrder": V.CHARADE_ORDER,
            "wordplay.cutInLeaf": V.CUT_IN_LEAF, "wordplay.nonWordOperand": V.NON_WORD_OPERAND,
            "wordplay.selectPhraseInLeaf": V.SELECT_PHRASE_IN_LEAF}


def markers():
    """{field: marker strings} the survey reads: every backlog field of wordplay.*, plus the unmarked rules."""
    out = {f: ms for f, ms in V.BACKLOG_MARKERS.items() if f.startswith("wordplay.")}
    out.update({f: (m,) for f, m in UNMARKED.items()})
    return out


def year_of(puzzle):
    m = re.match(r"(\d{4})", str(puzzle.get("date") or ""))
    return int(m.group(1)) if m else 0


def survey_one(path):
    puzzle = V.read_puzzle_file(path)
    annotated, errors, warnings = V.validate_puzzle(puzzle, corpus=True)
    if not annotated:
        return None
    ms = markers()
    got = {f: sorted({w.split(":", 1)[0].lower() for w in warnings if any(m in w for m in mm)}) for f, mm in ms.items()}
    got = {f: k for f, k in got.items() if k}
    return puzzle["id"], {"year": year_of(puzzle), "preamble": bool(puzzle.get("preamble")), "flagged": got}


def survey(paths, jobs):
    if jobs < 2 or "fork" not in multiprocessing.get_all_start_methods():
        yield from map(survey_one, paths)
        return
    with multiprocessing.get_context("fork").Pool(jobs) as pool:
        yield from pool.imap(survey_one, paths, V.POOL_CHUNK)


def rule_of(field):
    import requeue_drift as R
    return R.RULE_OF_FIELD.get(field, field.removeprefix("wordplay."))


def modern(pid, info):
    return info["year"] >= MODERN and not Q.exempt(pid)


def plan(surveyed, allowed, promote=()):
    """({field: {puzzle: [clue keys]}} to queue, {field: {puzzle: count}} to seed, {what: n} skipped)."""
    gated = {f"wordplay.{r}" if r not in ("anaCharade", "anaSynonym") else
             {"anaCharade": "wordplay.anagramCharade", "anaSynonym": "wordplay.anagramSynonym"}[r]
             for r in Q.gated() if r not in Q.MECHANICAL}
    promoted = {f"wordplay.{r}" for r in promote}
    over, seed, skipped = {}, {}, {"noIndicator in a preamble puzzle": 0}
    for pid, info in surveyed.items():
        for field, keys in info["flagged"].items():
            if field == "wordplay.noIndicator":
                if Q.exempt(pid) or pid not in allowed.get(field, {}):
                    continue
                if info["preamble"]:
                    skipped["noIndicator in a preamble puzzle"] += len(keys)
                    continue
            elif field in promoted:
                if Q.exempt(pid, rule_of(field)):     # the rule's own exemption, not "any shape rule" (azed-genius-shape)
                    continue
                seed.setdefault(field, {})[pid] = len(keys)
            elif field in gated:
                if not modern(pid, info) or pid not in allowed.get(field, {}):
                    continue
            else:
                continue
            over.setdefault(field, {})[pid] = keys
    return over, seed, skipped


def plan_exempted(surveyed, allowed, fields=None):
    """The same for the Azed and Genius puzzles, the series Q.exempt reads per rule now (the blanket exemption is gone:
    9 named rules only). ({field: {puzzle: [clue keys]}} to queue, {field: {puzzle: count}} to set, {what: n} skipped).
    For each gated field whose rule the puzzle's profile does NOT exempt (a preamble puzzle is exempt from noIndicator):
      * the allowance is set to the count found (the real count, never wider: a raise only for clues the burn is
        queued to redo, a wider one cut back to what the survey saw; 0 drops the entry);
      * every flagged clue is queued when the count passes the allowance (none stored = 0), and every noIndicator clue
        of a puzzle that has an allowance, as plan() does for the other series (the debt pass skipped Azed and Genius while
        they were exempt). Other fields within an allowance already held are left to the ordinary drain."""
    gated = {"wordplay." + Q.FIELD_OF_RULE.get(r, r) for r in Q.gated() if r not in Q.MECHANICAL}
    over, seed, skipped = {}, {}, {"within an allowance already held": 0}
    for pid, info in surveyed.items():
        if not Q.exempt(pid):
            continue
        stub = {"id": pid, "preamble": info["preamble"]}
        for field in sorted(gated if fields is None else gated & {f"wordplay.{r}" for r in fields}):
            if Q.exempt(pid, rule_of(field), stub):
                continue
            keys = info["flagged"].get(field, [])
            cap = allowed.get(field, {}).get(pid)
            if cap != len(keys) and (cap is not None or keys):
                seed.setdefault(field, {})[pid] = len(keys)
            if not keys:
                continue
            if len(keys) > (cap or 0) or (cap is not None and field == "wordplay.noIndicator"):
                over.setdefault(field, {})[pid] = keys
            else:
                skipped["within an allowance already held"] += len(keys)
    return over, seed, skipped


def fields_for(over):
    return {f: rule_of(f) for f in over}


def cmd_survey(a):
    if a.only:
        from fetch_puzzle import resolve_puzzle
        paths = [resolve_puzzle(p) for p in a.only]
    else:
        paths = V.puzzle_files(*(a.series or ()))
    out, n = {}, 0
    for r in survey(paths, a.jobs):
        n += 1
        if r:
            out[r[0]] = r[1]
    Path(a.out).write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(f"surveyed {n} files, {len(out)} annotated")


def cmd_sample(a):
    import clue_shapes as cs
    data = json.loads(Path(a.survey).read_text())
    field = "wordplay." + a.rule
    hits = [(pid, k) for pid, i in sorted(data.items()) if i["flagged"].get(field) and modern(pid, i) for k in i["flagged"][field]]
    print(f"{a.rule}: {len(hits)} modern hits in {len({p for p, _ in hits})} puzzles")
    from fetch_puzzle import resolve_puzzle
    for pid, key in random.Random(a.seed).sample(hits, min(a.n, len(hits))):
        puzzle = V.read_puzzle_file(resolve_puzzle(pid))
        e = next(e for e in puzzle["entries"] if f"{e['number']}{e['direction'][0]}" == key)
        ann = e["annotation"]
        print(f"--- {pid}#{key} {e['clue'].get('text')} = {e.get('solution')}")
        print("    def:", [d.get("text") for d in ann.get("definitions") or []], "wp:", cs.compact(ann["wordplay"]))


def cmd_queue(a):
    import requeue_drift as R
    data = json.loads(Path(a.survey).read_text())
    allowed = V.load_backlog()
    over, seed, skipped = (plan_exempted(data, allowed, a.fields) if a.exempted else plan(data, allowed, a.promote))
    for f, ps in sorted(over.items()):
        print(f"{f}: {len(ps)} puzzle(s), {sum(map(len, ps.values()))} clue(s)")
    print("skipped:", skipped)
    if not a.write:
        return
    with Q.locked():
        rows, added = R.requeue(over, fields_for(over), Q.load_all())
        Q.save_all(rows)
    print(f"queued {added} clue(s)")
    # Seeds: a promoted rule's allowance is what the survey saw, written once by the ratchet's own rule.
    if seed:
        text = V.BACKLOG_PATH.read_text()
        data = json.loads(text)
        for f, ps in seed.items():
            # The rule was uncounted until now: the count is its first allowance (--exempted: the real count, wider or narrower).
            data[f] = {**data.get(f, {}), **ps}
            data[f] = dict(sorted(((p, n) for p, n in data[f].items() if n), key=V._sort_key))
        # The file's layout: _why, then the fields in BACKLOG_MARKERS order (the order the backfill drains in).
        data = {k: data[k] for k in ["_why", *V.BACKLOG_MARKERS, *data] if k in data}
        V.store_backlog(data)
        print("seeded allowances:", {f: (len(ps), sum(ps.values())) for f, ps in seed.items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("survey")
    s.add_argument("out")
    s.add_argument("--only", nargs="*")
    s.add_argument("--series", nargs="*", help="survey only these series (azed genius)")
    s.add_argument("--jobs", type=int, default=int(os.environ.get("VALIDATE_JOBS") or 2))
    p = sub.add_parser("sample")
    p.add_argument("survey")
    p.add_argument("rule")
    p.add_argument("n", nargs="?", type=int, default=30)
    p.add_argument("seed", nargs="?", type=int, default=1)
    q = sub.add_parser("queue")
    q.add_argument("survey")
    q.add_argument("--write", action="store_true")
    q.add_argument("--promote", nargs="*", default=[])
    q.add_argument("--fields", nargs="*", help="with --exempted: only these rules (a survey of just them)")
    q.add_argument("--exempted", action="store_true", help="queue the Azed/Genius clues past their allowance (plan_exempted)")
    a = ap.parse_args()
    {"survey": cmd_survey, "sample": cmd_sample, "queue": cmd_queue}[a.cmd](a)


if __name__ == "__main__":
    main()
