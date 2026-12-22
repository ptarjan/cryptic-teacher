#!/usr/bin/env python3
# Does tools/transcript_prune.py delete only a job tree's old transcripts, and
# does tools/turn_cost.py still count a session whose transcript it deleted?
#
#     python3 tests/test_transcript_prune.py
import datetime
import json
import os
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path
import transcript_prune as tp
import turn_cost as tc

fails = []


def check(what, got, want):
    print(("ok   " if got == want else "FAIL ") + what + ("" if got == want else f": want {want!r}, got {got!r}"))
    if got != want:
        fails.append(what)


with tempfile.TemporaryDirectory() as t:
    projects = Path(t) / "claude" / "projects"
    root = "/home/x/.cryptic-teacher"
    job = projects / "-home-x--cryptic-teacher-prereset-backfill"
    other = projects / "-home-x-github"
    old, new = time.time() - 30 * 86400, time.time() - 3600
    started = datetime.datetime.fromtimestamp(old, datetime.timezone.utc).isoformat()
    transcript = json.dumps({"type": "user", "timestamp": started,
                             "message": {"content": tc.ANNOTATE_PREFIX + " times-1"}}) + "\n"
    made = {job / "old.jsonl": old, job / "new.jsonl": new, job / "old" / "subagents" / "a.jsonl": old,
            job / "memory" / "MEMORY.md": old, other / "old.jsonl": old}
    for path, at in made.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(transcript)
        os.utime(path, (at, at))

    check("only the job trees' folders are pruned", tp.job_projects(projects, root), [job])

    tc.CLAUDE_DIR, tc.CACHE = projects.parent, Path(t) / "turn_cost.json"
    tc.transcripts.cache_clear()
    before = len(list(tc.sessions(since_days=35)))

    check("a dry run removes nothing", (tp.prune(job, time.time() - 14 * 86400, dry=True)[0],
                                        all(p.exists() for p in made)), (2, True))
    check("the old transcripts go", tp.prune(job, time.time() - 14 * 86400)[0], 2)
    check("the new one, memory/ and another project stay", sorted(p for p in made if p.exists()),
          sorted([job / "new.jsonl", job / "memory" / "MEMORY.md", other / "old.jsonl"]))
    check("the emptied session folder goes too", (job / "old").exists(), False)

    tc.transcripts.cache_clear()
    check("turn_cost still counts the deleted sessions", len(list(tc.sessions(since_days=35))), before)

print("TRANSCRIPT PRUNE PASSED" if not fails else f"{len(fails)} check(s) failed")
sys.exit(1 if fails else 0)
