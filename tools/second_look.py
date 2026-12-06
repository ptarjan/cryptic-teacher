#!/usr/bin/env python3
"""A blind second solve of a cold-solved puzzle's cryptic and double definitions.

    python3 tools/second_look.py ID            # the puzzle's file, as the worker left it
    python3 tools/second_look.py ID --sweep    # the same for a published puzzle (logged as the sweep's)
    python3 tools/second_look.py --report      # lights looked at, flagged, re-solved, changed (old -> new), off this tree's files
    python3 tools/second_look.py --switch      # the file whose existence turns the sweep on

A cold solve can fit every crossing and still be wrong, and a definition-only
clue (a cryptic or double definition) has no wordplay to prove the word. So,
once the puzzle has passed validation, one Opus call at medium effort solves
those lights again from the clue, its enumeration and the crossing letters
alone: never our answer, no tools, no repo (measured 2026-12-06,
memory cryptic-archive/cryptic-definition-second-look.md: 6-8 of 10 wrong
definition lights caught, 0-2 of 300 right ones flagged). A light is flagged
when the second solver's word differs from ours or it is 70% sure or less.
A flagged light goes to the existing reopen route (tools/reopen_answers.py), which
blanks it once and has the solve decide afresh; the second solver's word is
never shown to that solve, so a right answer can stand, and one that stands
ships (solutions.reopened settles the light: nothing doubts it again).

The prompt below is the one that was measured. Rewording it voids the numbers.

Each light is second-solved once: `solutions.looked` (entry id -> {answer, sure,
flag}, provenance.SOLUTION_DETAIL) is written into the puzzle file, which is
where a sweep of published puzzles sees it too. A flagged light later carries
`now`, the answer after its re-solve, so `changed` is counted off the files.

A call that fails, is slow or comes back unparseable is logged and the puzzle
ships as it is; the light stays unlooked. The log is one JSON line per puzzle in
.second_look.jsonl (checked, flagged, changed old -> new, cost).

The sweep of the published puzzles is the burn's last stage
(tools/puzzle_worker.sh worker_second_look_sweep, candidates from
tools/prereset_plan.py --second-look) and stays off until the file named by
switch_path() exists. A published puzzle (published(): HEAD holds every
answer) is never blanked, by the sweep or by the live hook on a re-annotated
one: its `looked` and flags are recorded, the log names them (`held`), and its
answers stay. tools/resolve_flagged.py then solves the flagged lights again
with the answers in place (the sweep's last step, worker_resolve_flagged): a new
answer is taken only where it fits every crossing and its hint validates.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import provenance
from groups import entry_id, leader_of

ROOT = Path(__file__).resolve().parent.parent
MODEL, EFFORT = "opus", "medium"
SURE_MAX = 70          # flagged at this much surety or less
TIMEOUT = int(os.environ.get("CT_SECOND_LOOK_TIMEOUT") or 420)

# Verbatim from the trial (/tmp/defcheck.2/run.py SYS_BLIND).
SYSTEM_PROMPT = """You are an expert solver of British cryptic crosswords. You get unrelated clues, each with its enumeration and a letter pattern (known letters come from crossing answers, ? is unknown). For each, find the answer that fits the pattern and that the clue truly gives. Before settling for a cryptic or double definition, try other words that fit the pattern for letter wordplay (anagram, charade, container, hidden, homophone, deletion, reversal). Letters in the pattern are very probably right.
Reply with one JSON array and nothing else, an object per clue:
{"id": <id>, "answer": "LETTERSONLY", "type": "letters"|"double"|"cryptic"|"guess", "parse": "<at most 12 words>", "sure": <0-100 chance the answer is right>, "other": "<another fitting word nearly as good, or empty>"}"""


def log_path():
    return Path(os.environ.get("CT_MAIN_CHECKOUT") or ROOT) / ".second_look.jsonl"


def scanned_path():
    """The ids the sweep's picker has seen with no light left to look at, one a line
    (prereset_plan.second_look_ids), so a call never reads those files again."""
    return log_path().with_name(".second_look.scanned")


def switch_path():
    """The sweep's one switch: the sweep runs only while this file exists."""
    return Path(os.environ.get("CT_WORKTREE_ROOT") or Path.home() / ".cryptic-teacher") / "second-look.sweep"


def letters(s):
    return re.sub(r"[^A-Z]", "", (s or "").upper())


def cells(e):
    x, y = e["position"]["x"], e["position"]["y"]
    return [(x + i, y) if e["direction"] == "across" else (x, y + i) for i in range(e["length"])]


def settled_ids(puzzle):
    d = puzzle.get("solutions") or {}
    return (set(provenance.printed_answers(puzzle)) | set(d.get("graded") or {})
            | set(d.get("reopened") or {}) | set(d.get("looked") or {}))


def definition_lights(puzzle):
    """The entries to second-solve: a model's own answer to an annotated clue
    with no wordplay or a cryptic one, not printed, graded, reopened or looked
    at, and not part of a linked answer."""
    if provenance.solution_origin_from_file(puzzle) != "model" or puzzle.get("numeric") is True:
        return []
    skip = settled_ids(puzzle) | set(leader_of(puzzle["entries"]))
    out = []
    for e in puzzle["entries"]:
        ann = e.get("annotation")
        if (entry_id(e) in skip or not isinstance(ann, dict) or not letters(e.get("solution"))
                or len(e.get("group") or []) > 1 or not (e.get("clue") or {}).get("text")):
            continue
        wp = ann.get("wordplay")
        if wp is None or (isinstance(wp, dict) and wp.get("op") == "cryptic"):
            out.append(e)
    return out


def pattern(puzzle, entry):
    """The light's letters as the crossing answers give them, ? elsewhere. Its
    own answer never goes in: a cell nothing crosses stays ?."""
    held = {}
    for o in puzzle["entries"]:
        if entry_id(o) == entry_id(entry):
            continue
        sol = o.get("solution") or ""
        for i, c in enumerate(cells(o)):
            if i < len(sol) and sol[i].isalpha():
                held.setdefault(c, sol[i].upper())
    return "".join(held.get(c, "?") for c in cells(entry))


def prompt_text(puzzle, entries):
    """One line a clue: `n | clue (enumeration) | pattern`. Nothing else is shown."""
    return "\n".join(f"{n} | {e['clue']['text']} ({e['clue'].get('enumeration') or e['length']}) | "
                     f"{pattern(puzzle, e)}" for n, e in enumerate(entries))


def parse_replies(txt):
    """The reply's objects one by one: an unescaped quote broke whole-array
    JSON twice in 8 trial calls."""
    out = []
    for m in re.finditer(r"\{[^{}]*\}", txt or ""):
        t = m.group(0)
        try:
            out.append(json.loads(t))
            continue
        except ValueError:
            pass
        t = re.sub(r'("parse"\s*:\s*")(.*?)("\s*(?:,\s*"sure"|\}))',
                   lambda k: k.group(1) + k.group(2).replace('"', "'") + k.group(3), t)
        try:
            out.append(json.loads(t))
        except ValueError:
            pass
    return out


def verdict(ours, reply):
    """(their answer, sure, flagged), or None when the reply has no usable answer or surety."""
    answer, sure = letters(str(reply.get("answer") or "")), reply.get("sure")
    if not answer or isinstance(sure, bool) or not isinstance(sure, (int, float)):
        return None
    return answer, int(sure), answer != letters(ours) or sure <= SURE_MAX


def call_claude(text):
    """(reply text, cost) from one tool-less `claude -p` in an empty directory;
    raises on any failure."""
    out = subprocess.run(["bash", "-c", ". tools/claude_path.sh; env -0"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    env = dict(kv.split("=", 1) for kv in out.split("\0") if "=" in kv)
    env.update(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1")
    with tempfile.TemporaryDirectory() as cwd:
        r = subprocess.run([os.environ.get("CT_SECOND_LOOK_CLAUDE") or "claude", "-p", "--session-id", str(uuid.uuid4()),
                            "--model", MODEL, "--effort", EFFORT, "--tools", "", "--strict-mcp-config",
                            "--setting-sources", "project", "--system-prompt", SYSTEM_PROMPT,
                            "--output-format", "json"],
                           input=text, capture_output=True, text=True, cwd=cwd, env=env,
                           timeout=TIMEOUT, check=False)
    if r.returncode:
        raise RuntimeError(f"claude exited {r.returncode}: {r.stderr[-300:]}")
    o = json.loads(r.stdout)
    return o["result"], o.get("total_cost_usd")


def look(puzzle, ask=call_claude):
    """(puzzle with `solutions.looked` filled for the lights answered, report).
    `ask(text) -> (reply text, cost)` may raise: nothing is recorded then."""
    entries = definition_lights(puzzle)
    rep = {"id": puzzle["id"], "checked": 0, "flagged": [], "eligible": len(entries)}
    if not entries:
        return puzzle, rep
    try:
        txt, rep["cost"] = ask(prompt_text(puzzle, entries))
    except Exception as x:   # a failed, slow or garbled call never holds the puzzle
        rep["failed"] = f"{type(x).__name__}: {str(x)[:200]}"
        return puzzle, rep
    got = {}
    for r in parse_replies(txt):
        n = r.get("id")
        if isinstance(n, int) and 0 <= n < len(entries) and n not in got:
            v = verdict(entries[n]["solution"], r)
            if v:
                got[n] = v
    looked = dict((puzzle.get("solutions") or {}).get("looked") or {})
    for n, (answer, sure, flag) in sorted(got.items()):
        eid = entry_id(entries[n])
        looked[eid] = {"answer": answer, "sure": sure, "flag": flag}
        rep["flagged"] += [eid] if flag else []
    rep["checked"] = len(got)
    if len(got) < len(entries):
        rep["unanswered"] = len(entries) - len(got)
    if not got:
        return puzzle, rep
    detail = provenance.solution_detail(puzzle)
    return provenance.with_solution_detail(puzzle, {**detail, "looked": looked}), rep


def committed_puzzle(pid):
    """The puzzle's file as HEAD holds it, or None when HEAD has none."""
    from fetch_puzzle import resolve_puzzle
    rel = Path(resolve_puzzle(pid)).resolve().relative_to(ROOT.resolve())
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, text=True, check=False)
    return json.loads(r.stdout) if r.returncode == 0 else None


def published(pid):
    """Whether the puzzle already ships with all its answers: HEAD's file has
    every light answered. A puzzle solved in this very run has no such file
    (its solve is not committed; one with no HEAD file was never published at
    all), so its flagged lights may be blanked and solved again; a published
    one is never blanked, since a blank light makes it unsolved on the site.
    An error reading HEAD says published: the safe side."""
    from fetch_puzzle import puzzle_is_solved
    try:
        head = committed_puzzle(pid)
        return head is not None and bool(puzzle_is_solved(head))
    except (Exception, SystemExit):   # resolve_puzzle exits on a puzzle it cannot find
        return True


def settle(puzzle):
    """(puzzle, [{light, was, now}]): each flagged light whose re-solve is in
    gets `now`, once. `was` is solutions.reopened's answer."""
    d = provenance.solution_detail(puzzle)
    looked, done = dict(d.get("looked") or {}), []
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for eid, rec in list(looked.items()):
        was, e = (d.get("reopened") or {}).get(eid), by_id.get(eid)
        if rec.get("flag") and "now" not in rec and was and e and e.get("solution"):
            looked[eid] = {**rec, "now": e["solution"]}
            done.append({"light": eid, "was": was, "now": e["solution"]})
    if not done:
        return puzzle, []
    return provenance.with_solution_detail(puzzle, {**d, "looked": looked}), done


def log(rec):
    rec = {"at": time.strftime("%FT%T"), **rec}
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass
    print("second_look: " + json.dumps(rec, ensure_ascii=False), file=sys.stderr)


def second_look(pid, via="live", ask=call_claude, rep_out=None):
    """Look at puzzle `pid`'s file in place; the flagged light ids (leader ids)
    the caller may reopen. A published puzzle's are none: its look and flags
    are recorded and its answers stay (see published()). `rep_out`, a dict,
    gets the report (checked, failed, ...) for a caller that must tell a call
    that failed from one with nothing flagged."""
    from fetch_puzzle import read_puzzle_file, resolve_puzzle, write_puzzle_file
    path = resolve_puzzle(pid)
    puzzle = read_puzzle_file(path)
    out, changed = settle(puzzle)
    out, rep = look(out, ask)
    rep.update(via=via, changed=changed)
    if rep["flagged"] and published(pid):
        rep.update(published=True, held=rep["flagged"], flagged=[])
    if out is not puzzle:
        try:
            write_puzzle_file(path, out)
        except Exception as x:   # refused write: the puzzle ships as it was
            rep.update(failed=f"write: {str(x)[:200]}", flagged=[], checked=0)
    if rep["checked"] or changed or rep.get("failed") or via == "sweep":
        log(rep)
    if rep_out is not None:
        rep_out.update(rep)
    return rep["flagged"]


def report(root=None):
    """Counts of looked, flagged, re-solved and changed lights over the files
    under `root`, and each change as {puzzle, light, was, now}: `was` is
    solutions.reopened's answer, `now` the answer after the re-solve."""
    n = {"puzzles": 0, "lights": 0, "flagged": 0, "resolved": 0, "changed": 0, "changes": []}
    for f in sorted(Path(root or ROOT / "puzzles").rglob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8")).get("solutions") or {}
        except (OSError, ValueError, AttributeError):
            continue
        looked = d.get("looked")
        if not isinstance(looked, dict) or not looked:
            continue
        n["puzzles"] += 1
        for eid, r in looked.items():
            n["lights"] += 1
            n["flagged"] += bool(r.get("flag"))
            if "now" in r:
                n["resolved"] += 1
                was = (d.get("reopened") or {}).get(eid)
                if was and was != r["now"]:
                    n["changed"] += 1
                    n["changes"].append({"puzzle": f.stem, "light": eid, "was": was, "now": r["now"]})
    return n


def main(argv):
    if argv[:1] == ["--report"]:
        r = report()
        print(json.dumps({k: v for k, v in r.items() if k != "changes"}))
        for c in r["changes"]:
            print(f"{c['puzzle']} {c['light']}: {c['was']} -> {c['now']}")
        return 0
    if argv[:1] == ["--switch"]:
        print(switch_path())
        return 0
    if len(argv) not in (1, 2) or (len(argv) == 2 and argv[1] != "--sweep"):
        print(__doc__)
        return 2
    rep = {}
    try:
        flagged = second_look(argv[0], via="sweep" if argv[1:] else "live", rep_out=rep)
    except Exception as x:   # whatever goes wrong here, the puzzle ships
        print(f"second_look: {argv[0]}: {type(x).__name__}: {x}", file=sys.stderr)
        flagged, rep = [], {"failed": f"{type(x).__name__}: {x}"}
    print("flagged: " + " ".join(flagged))
    # The sweep's caller (puzzle_worker.sh worker_look_child) must know a call that
    # failed (a spent window, a timeout) from one that answered: 3. The live hook
    # always ships the puzzle, so it stays 0.
    return 3 if argv[1:] and rep.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
