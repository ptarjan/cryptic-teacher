#!/usr/bin/env python3
"""Ask again for the `joke` and `aptDefinition` flags of clues annotated while nobody was asked.

    python3 tools/reflag.py status                     # puzzles queued, done, applied; calls and cost so far
    python3 tools/reflag.py run [--calls N] [--width W]  # the model calls, newest puzzle first
    python3 tools/reflag.py apply [--limit N]          # write what they said into the puzzle files
    python3 tools/reflag.py switch                     # the file whose existence lets the burn run it

From 2026-11-04 to 2026-12-08 an annotate run left out a flag that was a no, to save
output. A question that need not be answered is not asked: clues with both flags fell from
15.7% to 5.5% (same papers and decades), so the "Nice clue" mark (tools/nice_clue.py)
told when a puzzle was annotated, not how witty it is. The puzzles first annotated in those
weeks are tools/data/reflag_queue.json; this re-asks for the flags alone.

Tried blind on 290 pairs of clues, one that solvers or Cracking the Cryptic picked and one
nobody did, from the same puzzle: both flags on 29.6% of the picked and 11.0% of the others, where
the annotators' own were 24.5% and 9.7%. Haiku marked the picked hardly more than the others; 160 clues a call
marked too few.

Cheap: one tool-less call reads CLUES clues (clue, answer, definition, pieces), with the same
words the annotate prompt asks with (its FLAGS block), and only the clues whose "Nice
clue" mark the answer can change (changes_mark): the rest would not show.

`run` touches no puzzle: each puzzle's answers are one line of ledger_path(), outside git,
so it resumes where it stopped and never meets the burn's commits. The burn
starts it (prereset_backfill.sh reflag_tick), one process at a time, while the switch file exists.
`apply` is a mechanical sweep for a checkout of its own: it writes at most N puzzles
and prints their paths for tools/push_checked.sh. A clue whose annotation changed since it
was asked about (a redo, which answers for itself) is left alone.
"""
import argparse
import concurrent.futures
import contextlib
import fcntl
import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import annotation
import nice_clue
import puzzle_schema
from fetch_puzzle import read_puzzle_file, resolve_puzzle
from groups import entry_id

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "tools" / "data" / "reflag_queue.json"
PROMPT = ROOT / "tools" / "annotate_prompt.md"
MODEL = "sonnet"
EFFORT = "low"
CLUES = 40             # a call takes puzzles until it has this many clues
TIMEOUT = 600
TRIES = 2              # calls a puzzle may be in before it is dropped

# "12 | hull: the ship's, not the city | pun | true". The words between are the model's thinking: without
# them a call at low effort often answers off the cuff, and two calls on the same clues disagree.
REPLY = re.compile(r"^\W*(\d+)\b.*\W(pun|absurd|none)\W+(true|false)\W*$", re.I | re.M)


def home():
    return Path(os.environ.get("CT_WORKTREE_ROOT") or Path.home() / ".cryptic-teacher")


def switch_path():
    return home() / "reflag.run"


def ledger_path():
    """One JSON line a puzzle: {"id", "flags": {entry id: [joke, apt, key]}}; or {"id", "missed": true}."""
    return home() / "reflag.jsonl"


def applied_path():
    return home() / "reflag.applied"


def flags_text():
    """The annotate prompt's definition of the two flags."""
    m = re.search(r"<!-- FLAGS-START.*?-->\n(.*?)<!-- FLAGS-END -->", PROMPT.read_text(encoding="utf-8"), re.S)
    return m[1].strip()


def system_prompt():
    return (f"You mark the wit in British cryptic crossword clues. For each numbered clue you get the clue, its "
            f"answer, the words that define it and how the wordplay builds it. Answer two questions about each:\n\n"
            f"{flags_text()}\n\nJudge each clue on its own. Reply with one line a clue and nothing else: its number; what the words play on, "
            f"in at most eight words, or - if nothing; joke (pun, absurd or none); aptDefinition (true or false). "
            f"For example:\n1 | - | none | false\n2 | hull: the ship's, not the city | pun | true")


def clue_line(n, clue, enum, answer, definitions, types, pieces):
    said = ", ".join(f"{words}={gives}" if gives else words for words, gives in pieces if words or gives)
    return (f"{n}. {clue} ({enum}) = {answer} | def: {' / '.join(definitions) or 'none'} | "
            f"{'+'.join(types)}{': ' + said if said else ''}")


def key(ann):
    """What the question was asked about: the stored annotation less its flags."""
    return hashlib.sha1(json.dumps({k: v for k, v in ann.items() if k != "features"},
                                   sort_keys=True).encode()).hexdigest()[:10]


def holders(puzzle):
    """(id, holder) of every annotated clue of `puzzle`, stored or viewed."""
    for e in puzzle["entries"]:
        for h in [e, *(e.get("alsoLeads") or [])]:
            a = h.get("annotation")
            if isinstance(a, dict) and isinstance(a.get("features"), dict):
                yield entry_id(h), h


def changes_mark(ann, mostly):
    """Whether the two flags decide a viewed annotation's "Nice clue" mark."""
    def marked(**flags):
        return nice_clue.is_nice({**ann, "features": {**ann["features"], **flags}}, mostly)
    return marked(joke="pun", aptDefinition=True) != marked(joke=None, aptDefinition=False)


def ask_about(puzzle):
    """[(entry id, key, clue_line's arguments)] of the clues to ask about."""
    seen = annotation.view_puzzle(puzzle)
    mostly = nice_clue.mostly_definitions(seen)
    stored = {eid: h["annotation"] for eid, h in holders(puzzle)}
    out = []
    for eid, h in holders(seen):
        a = h["annotation"]
        if eid not in stored or not changes_mark(a, mostly):
            continue
        clue = h.get("clue") or {}
        out.append((eid, key(stored[eid]), (
            clue.get("text") or "", clue.get("enumeration") or "", a.get("answer") or h.get("solution") or "",
            [d["text"] for d in a.get("definitions") or ()], a.get("type") or [],
            [(b.get("clueFragment"), b.get("gives")) for b in a.get("blocks") or ()])))
    return out


def call_claude(text, model=MODEL, effort=EFFORT):
    """(reply, cost) of one tool-less `claude -p` in an empty directory; raises on any failure."""
    out = subprocess.run(["bash", "-c", ". tools/claude_path.sh; env -0"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    env = dict(kv.split("=", 1) for kv in out.split("\0") if "=" in kv)
    env.update(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1")
    with tempfile.TemporaryDirectory() as cwd:
        r = subprocess.run(["claude", "-p", "--model", model, *(["--effort", effort] if effort else []),
                            "--tools", "", "--strict-mcp-config", "--setting-sources", "project",
                            "--no-session-persistence", "--system-prompt", system_prompt(), "--output-format", "json"],
                           input=text, capture_output=True, text=True, cwd=cwd, env=env, timeout=TIMEOUT, check=False)
    if r.returncode:
        raise RuntimeError(f"claude exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    o = json.loads(r.stdout)
    return o["result"], o.get("total_cost_usd")


def parse(reply):
    """{clue number: (joke, apt)} a reply gives, joke None for none."""
    return {int(n): (None if j.lower() == "none" else j.lower(), a.lower() == "true")
            for n, j, a in REPLY.findall(reply)}


def queued():
    """The queue's puzzle ids, newest number first within each series, series in turn."""
    lanes = [[f"{s}-{n}" for n in sorted(ns, reverse=True)] for s, ns in sorted(json.loads(QUEUE.read_text()).items())]
    for i in range(max(map(len, lanes), default=0)):
        for lane in lanes:
            if i < len(lane):
                yield lane[i]


def ledger():
    """Every ledger line."""
    with contextlib.suppress(FileNotFoundError), open(ledger_path(), encoding="utf-8") as f:
        for line in f:
            with contextlib.suppress(ValueError):      # a line a kill cut short
                yield json.loads(line)


def settled(rows):
    """The ids `rows` need no more calls for: answered, or missed TRIES times."""
    done, missed = set(), {}
    for r in rows:
        if "flags" in r:
            done.add(r["id"])
        elif r.get("missed"):
            missed[r["id"]] = missed.get(r["id"], 0) + 1
    return done | {p for p, n in missed.items() if n >= TRIES}


def bags(ids, log):
    """Lists of (id, ask_about()) holding about CLUES clues each; a puzzle with nothing to ask
    about, or no file, is logged done as it is met."""
    bag, n = [], 0
    for pid in ids:
        try:
            asks = ask_about(read_puzzle_file(resolve_puzzle(pid)))
        except (Exception, SystemExit) as err:      # no file, or one this code cannot view: not this sweep's to mend
            print(f"reflag: {pid} skipped: {str(err)[:120]}", file=sys.stderr)
            asks = []
        if not asks:
            log({"id": pid, "flags": {}})
            continue
        bag.append((pid, asks))
        n += len(asks)
        if n >= CLUES:
            yield bag
            bag, n = [], 0
    if bag:
        yield bag


def judge(bag, ask=call_claude):
    """The ledger rows of one call on `bag`; a puzzle the reply leaves a clue of out is missed."""
    flat = [(pid, eid, args) for pid, asks in bag for eid, _, args in asks]
    reply, cost = ask("\n".join(clue_line(n, *args) for n, (_, _, args) in enumerate(flat, 1)))
    got, n, rows = parse(reply), 0, []
    for pid, asks in bag:
        flags = {}
        for eid, k, _ in asks:
            n += 1
            if n in got:
                flags[eid] = [*got[n], k]
        rows.append({"id": pid, "flags": flags} if len(flags) == len(asks) else {"id": pid, "missed": True})
    rows[0]["cost"] = cost
    return rows


def run(calls, width, ask=call_claude):
    """Up to `calls` calls, `width` at a time; stops after three failures in a row. Exit code."""
    home().mkdir(parents=True, exist_ok=True)
    with open(home() / "reflag.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0      # one is running
        writing = threading.Lock()

        def log(row):
            with writing, open(ledger_path(), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")

        done = settled(ledger())
        todo = bags((p for p in queued() if p not in done), log)
        made = failed = 0
        with concurrent.futures.ThreadPoolExecutor(width) as pool:
            while made < calls and failed < 3:
                wave = list(itertools.islice(todo, min(width, calls - made)))
                if not wave:
                    break
                for job in [pool.submit(judge, b, ask) for b in wave]:
                    made += 1
                    try:
                        for row in job.result():
                            log(row)
                        failed = 0
                    except Exception as err:      # a spent window, a dead login: the bag is asked again another time
                        failed += 1
                        print(f"reflag: call failed: {str(err)[:200]}", file=sys.stderr)
    return 3 if failed >= 3 else 0


def put(puzzle, flags):
    """`puzzle` with `flags` ({entry id: [joke, apt, key]}) written in; how many clues changed."""
    changed = 0
    for eid, h in holders(puzzle):
        if eid not in flags:
            continue
        joke, apt, k = flags[eid]
        a = h["annotation"]
        if key(a) != k:
            continue
        new = {**a["features"], "aptDefinition": apt}
        new.pop("joke", None)
        if joke:
            new["joke"] = joke
        old = {k2: v for k2, v in a["features"].items() if not (k2 == "joke" and v is None)}
        new = {k2: v for k2, v in new.items() if k2 not in annotation.RETIRED_FLAGS}
        if new != {k2: v for k2, v in old.items() if k2 not in annotation.RETIRED_FLAGS}:
            a["features"] = new
            changed += 1
    return changed


def apply(limit):
    """Write up to `limit` puzzles' answers into their files; print each path."""
    try:
        done = set(applied_path().read_text(encoding="utf-8").split())
    except FileNotFoundError:
        done = set()
    n = clues = 0
    with open(applied_path(), "a", encoding="utf-8") as seen:
        for r in ledger():
            if n >= limit:
                break
            if "flags" not in r or r["id"] in done:
                continue
            done.add(r["id"])
            if r["flags"]:
                with contextlib.suppress(SystemExit, OSError, KeyError):
                    path = resolve_puzzle(r["id"])
                    puzzle = read_puzzle_file(path)
                    got = put(puzzle, r["flags"])
                    if got:
                        annotation.drop_retired_flags(puzzle)    # a file written loses the retired flag everywhere
                        path.write_text(json.dumps(puzzle_schema.order(puzzle), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                        print(path)
                        n, clues = n + 1, clues + got
            seen.write(r["id"] + "\n")
    print(f"reflag: {clues} clues of {n} puzzles changed", file=sys.stderr)


def status():
    rows = list(ledger())
    ids, done = set(queued()), settled(rows)
    asked = [f for r in rows for f in r.get("flags", {}).values()]
    calls = sum("cost" in r for r in rows)
    print(f"queued {len(ids)} puzzles, answered {len(ids & done)}, left {len(ids - done)}")
    print(f"calls {calls}, ${sum(r.get('cost') or 0 for r in rows):.2f}, clues asked {len(asked)}: joke "
          f"{sum(bool(f[0]) for f in asked)}, apt {sum(f[1] for f in asked)}, both {sum(bool(f[0]) and f[1] for f in asked)}")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=("status", "run", "apply", "switch"))
    ap.add_argument("--calls", type=int, default=10)
    ap.add_argument("--width", type=int, default=2)
    ap.add_argument("--limit", type=int, default=500)
    a = ap.parse_args(argv)
    if a.what == "run":
        return run(a.calls, a.width)
    if a.what == "apply":
        return apply(a.limit)
    if a.what == "switch":
        print(switch_path())
    else:
        status()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
