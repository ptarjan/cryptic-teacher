#!/usr/bin/env python3
# Does tools/transcript_prune.py delete only a job tree's old transcripts, cut
# only the images out of its idle ones, and leave tools/turn_cost.py counting a
# session whose transcript it deleted?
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

    sid = "11111111-1111-1111-1111-111111111111"
    check("a resumed or started session is running; a command naming its file is not",
          (tp.session_args(["claude", "--resume", sid]), tp.session_args(["claude", f"--session-id={sid}"]),
           tp.session_args(["prune", "--only", f"/p/{sid}.jsonl"])), ({sid}, {sid}, set()))

    # The images: the three copies the CLI writes of one Read of a page scan.
    data = "iVBORw0KGgo" + "A" * 4000
    source = {"type": "base64", "media_type": "image/jpeg", "data": data}
    block = {"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "image", "source": source}]}
    records = [
        {"type": "user", "uuid": "u1", "timestamp": started, "message": {"role": "user", "content": [block]},
         "toolUseResult": {"type": "image", "file": {"type": "image/jpeg", "base64": data, "originalSize": 9}}},
        {"type": "api-request-blob", "hash": "h", "message": {"role": "user", "content": [block]}},
        {"type": "assistant", "requestId": "r", "message": {"id": "m", "usage": {"input_tokens": 7}, "content": [
            {"type": "text", "text": "base64 \u00e9 kept"}, {"type": "thinking", "signature": "B" * 4000}]}},
    ]
    lines = "".join(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n" for r in records)
    scan = job / "11111111-1111-1111-1111-111111111111.jsonl"
    live = job / "22222222-2222-2222-2222-222222222222.jsonl"
    busy = job / "33333333-3333-3333-3333-333333333333"
    day_old = time.time() - 2 * 86400
    for path, at in ((scan, day_old), (live, day_old), (busy.with_suffix(".jsonl"), day_old),
                     (busy / "subagents" / "a.jsonl", new)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((lines + '{"torn base64 line').encode())
        os.utime(path, (at, at))
    idle = tp.idle_transcripts(job, time.time() - tp.STRIP_IDLE_HOURS * 3600, {live.stem})
    check("a running session, a fresh one and one with a fresh subagent are not idle", idle, [scan])

    mtime, size = scan.stat().st_mtime_ns, scan.stat().st_size
    would = tp.strip_file(scan, dry=True)
    check("a dry run changes nothing", (would > 0, scan.stat().st_size), (True, size))
    check("the images are cut", tp.strip_file(scan), would)
    after = scan.read_bytes()
    check("every copy, and nothing else: each line is the old one with the image text swapped",
          after, (lines.replace(data, tp.PLACEHOLDER) + '{"torn base64 line').encode())
    check("each whole line is still JSON", [json.loads(line)["type"] for line in after.splitlines()[:3]],
          ["user", "api-request-blob", "assistant"])
    check("the mtime stays", scan.stat().st_mtime_ns, mtime)
    inode = scan.stat().st_ino
    check("a second run does nothing", (tp.strip_file(scan), scan.stat().st_ino), (0, inode))
    check("no temporary file is left", sorted(p.name for p in job.glob("*.strip")), [])

    real_utime = os.utime
    def written_meanwhile(path, *a, **kw):
        with open(live, "ab") as fh:
            fh.write(b"\n")
        real_utime(path, *a, **kw)
    tp.os.utime = written_meanwhile
    got = tp.strip_file(live)
    tp.os.utime = real_utime
    check("a file written to meanwhile is left as it is",
          (got, data.encode() in live.read_bytes(), sorted(job.glob("*.strip"))), (0, True, []))

print("TRANSCRIPT PRUNE PASSED" if not fails else f"{len(fails)} check(s) failed")
sys.exit(1 if fails else 0)
