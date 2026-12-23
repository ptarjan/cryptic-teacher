#!/usr/bin/env python3
"""Keep the job trees' session transcripts small: cut the page images out of
idle ones, and delete the ones older than KEEP_DAYS.

    python3 tools/transcript_prune.py [--days D] [--dry-run]
    python3 tools/transcript_prune.py --only FILE     # cut one transcript's images, delete nothing
    python3 tools/transcript_prune.py --finished      # small footprint only: see below

The burn and the daily units write one Claude Code transcript a session under
$CLAUDE_CONFIG_DIR/projects/<the job tree's path>/: 2-3 GB a day, 17 GB on a
full-width day, nearly all of it page-scan images the CLI stores three times.
Run daily by the checks unit (tools/daily_update.sh).

What reads them, and how far back:
  a resumed run (tools/claude_session.sh)                        1 day
  burn_review.py, burn_waste.py                                  1 day
  annotate_audit.py (48h against the 48h before), its ledger     4 days
  prereset_plan.py's bridge mean, household's usage meter        7 days
  puzzle_worker.sh's salvage records (a session id to look up)  14 days
  household's log-audit/tokenspend.py (this week against last)  14 days
  turn_cost.py                   35 days, from its own cache of each session
So KEEP_DAYS is 14.

Nothing reads an image once its session cannot be resumed, so a session idle
STRIP_IDLE_HOURS has each image's base64 replaced, in all three copies the CLI
writes (the tool result, toolUseResult and the logged API request). Only those
strings change: every other byte of the line, and the file's mtime, stay. The
file is replaced atomically; household's usage meter counts a shrunk transcript
once (ef777c0cd) and prereset_plan.py's reader tells a replaced one by its inode.

With the machine's small footprint on (tools/footprint.py), --finished cuts
the images of a session as soon as it can no longer be resumed, instead of
after STRIP_IDLE_HOURS: one no run record names (.ct-runs/<job>/*.sid in the
main checkout, which every --resume is read from: tools/puzzle_worker.sh,
tools/claude_session.sh), no running process names, and idle FINISHED_IDLE_SECS.
A run that failed and may be resumed keeps its record, so it keeps its images
until the record goes or the 24 hours pass. It deletes nothing, works at most
once per FINISHED_EVERY however often it is called (each queue tick and the
burn's loop call it), and does nothing with the setting off.

Only the project folders of trees under the job worktree root
(tools/nightly_worktree.sh) are touched: never a person's or a room's
sessions, never a memory/ folder, and nothing written within KEEP_DAYS.
"""
import argparse
import fcntl
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import footprint
import tree_sweep
from turn_cost import CLAUDE_DIR

KEEP_DAYS = 14
STRIP_IDLE_HOURS = 24  # a resumed run is at most a day old (tools/claude_session.sh)
#: --finished: a session no run record names is done once idle this long (a
#: run without a record, the burn's side lanes, is written as it goes).
FINISHED_IDLE_SECS = 300
FINISHED_EVERY = 270
#: Where --finished keeps what it has already read, so a pass reads new files only.
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "cryptic-teacher"
PLACEHOLDER = "aW1hZ2UgcmVtb3ZlZA=="  # "image removed", still base64
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def job_projects(projects, root):
    """The CLI's project folders of sessions run in a tree under `root`: the
    CLI names one for its cwd, every character but a letter or digit a dash."""
    prefix = re.sub(r"[^A-Za-z0-9]", "-", str(root)) + "-"
    try:
        return sorted(Path(e.path) for e in os.scandir(projects)
                      if e.name.startswith(prefix) and e.is_dir(follow_symlinks=False))
    except FileNotFoundError:
        return []


def images(node, found):
    """Add to `found` the base64 text of every image in a parsed record: a
    content block's source {type: base64, media_type, data} and a
    toolUseResult's file {type: image/..., base64}."""
    if isinstance(node, dict):
        if node.get("type") == "base64" and str(node.get("media_type")).startswith("image/"):
            found.add(node.get("data"))
        if str(node.get("type")).startswith("image/"):
            found.add(node.get("base64"))
        node = node.values()
    elif not isinstance(node, list):
        return
    for child in node:
        images(child, found)


def strip_line(line):
    """`line` (bytes) with its images' base64 replaced by PLACEHOLDER; the same
    line when it has none or is not whole JSON."""
    if b"base64" not in line:
        return line
    try:
        record = json.loads(line)
    except ValueError:
        return line
    found = set()
    images(record, found)
    for data in found:
        if isinstance(data, str) and len(data) > len(PLACEHOLDER):
            line = line.replace(f'"{data}"'.encode(), f'"{PLACEHOLDER}"'.encode())
    return line


def strip_file(path, dry=False):
    """Cut the images out of one transcript. Bytes saved; 0 when it has none, or
    was written to meanwhile (it is then left as it is)."""
    before = os.stat(path)
    with open(path, "rb") as src:
        if not any(strip_line(line) != line for line in src):
            return 0
    tmp = f"{path}.{os.getpid()}.strip"  # not *.jsonl: no reader takes it for a session
    saved = 0
    try:
        with open(path, "rb") as src, open(os.devnull if dry else tmp, "wb") as dst:
            for line in src:
                new = strip_line(line)
                saved += len(line) - len(new)
                dst.write(new)
        if dry:
            return saved
        shutil.copystat(path, tmp)  # mode and ACL
        os.utime(tmp, ns=(before.st_atime_ns, before.st_mtime_ns))
        now = os.stat(path)
        if (now.st_ino, now.st_size, now.st_mtime_ns) != (before.st_ino, before.st_size, before.st_mtime_ns):
            return 0
        os.replace(tmp, path)
        return saved
    finally:
        if not dry and os.path.exists(tmp):
            os.unlink(tmp)


def session_args(argv):
    """The session ids an argv resumes or starts. Only those: a command line that
    merely names a transcript (--only) is not a session running."""
    ids = set()
    for flag, value in zip(argv, [*argv[1:], ""]):
        if flag in ("--resume", "--session-id", "-r"):
            ids.update(UUID.findall(value))
        elif flag.startswith(("--resume=", "--session-id=")):
            ids.update(UUID.findall(flag))
    return ids


def running_ids():
    """Every session id a running process resumed or started by name."""
    ids = set()
    for cmdline in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            ids |= session_args(cmdline.read_bytes().decode(errors="ignore").split("\0"))
        except OSError:
            pass
    return ids


def idle_transcripts(folder, cut, live=()):
    """The *.jsonl of each session of project folder `folder` (<id>.jsonl and
    what is under <id>/) none of whose files was written since `cut` and whose
    id is not in `live`."""
    sessions = {}
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "memory"]
        for name in names:
            path = Path(dirpath) / name
            try:
                at = path.lstat().st_mtime
            except FileNotFoundError:
                continue
            first = path.relative_to(folder).parts[0]
            sid = first.removesuffix(".jsonl")
            newest, files = sessions.get(sid, (0, []))
            if path.suffix == ".jsonl" and not path.is_symlink():
                files.append(path)
            sessions[sid] = (max(newest, at), files)
    return [f for sid, (newest, files) in sorted(sessions.items()) if newest < cut and sid not in live for f in files]


def prune(folder, cut, dry=False):
    """Delete the regular files under `folder` last written before `cut`, and the
    folders that leaves empty. memory/ and symlinks are left. (files, bytes)."""
    n = size = 0
    with os.scandir(folder) as entries:
        for e in list(entries):
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name == "memory":
                        continue
                    got = prune(e.path, cut, dry)
                    n, size = n + got[0], size + got[1]
                    if got[0] and not dry and not os.listdir(e.path):
                        os.rmdir(e.path)
                elif e.is_file(follow_symlinks=False):
                    st = e.stat(follow_symlinks=False)
                    if st.st_mtime >= cut:
                        continue
                    if not dry:
                        os.unlink(e.path)
                    n, size = n + 1, size + st.st_blocks * 512
            except FileNotFoundError:
                continue  # gone while we looked (the CLI's own cleanup)
    return n, size


def recorded_ids(main):
    """Every session id a run record of any job names: the ones a later run may
    resume. A record's first word is the id (tools/puzzle_worker.sh)."""
    ids = set()
    for record in (Path(main) / ".ct-runs").glob("*/*.sid"):
        try:
            ids.update(UUID.findall(record.read_text(errors="ignore")))
        except FileNotFoundError:
            continue  # forgotten while we looked: that run is over
    return ids


def cut_finished(folders, keep, now, state):
    """Cut the images from every session of `folders` that is not in `keep` and
    has been idle FINISHED_IDLE_SECS. `state` is {path: [mtime_ns, size]} of the
    files already cut or found without images, updated here. (files, bytes)."""
    stripped = saved = 0
    seen = {}
    for folder in folders:
        for path in idle_transcripts(folder, now - FINISHED_IDLE_SECS, keep):
            try:
                st = path.stat()
                if state.get(str(path)) != [st.st_mtime_ns, st.st_size]:
                    got = strip_file(path)
                    stripped, saved = stripped + bool(got), saved + got
                    st = path.stat()
            except FileNotFoundError:
                continue
            seen[str(path)] = [st.st_mtime_ns, st.st_size]
    state.clear()
    state.update(seen)
    return stripped, saved


def finished(now=None):
    """The --finished pass (module docstring). 0 always."""
    if not footprint.on():
        return 0
    now = time.time() if now is None else now
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / "transcripts.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0  # another pass is at it
        stamp, memo = STATE / "transcripts.stamp", STATE / "transcripts.json"
        try:
            if now - stamp.stat().st_mtime < FINISHED_EVERY:
                return 0
        except FileNotFoundError:
            pass
        stamp.touch()
        try:
            state = json.loads(memo.read_text())
        except (OSError, ValueError):
            state = {}
        # The records are read before the files: a run writes its record before
        # its transcript exists, so one that starts meanwhile is not idle.
        keep = recorded_ids(tree_sweep.main_checkout()) | running_ids()
        stripped, saved = cut_finished(job_projects(CLAUDE_DIR / "projects", tree_sweep.worktree_root()),
                                       keep, now, state)
        tmp = memo.with_suffix(".tmp")
        tmp.write_text(json.dumps(state))
        tmp.replace(memo)
    if stripped:
        print(f"transcript prune: cut images from {stripped} finished session file(s), {saved / 1e9:.2f} GB")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=float, default=KEEP_DAYS)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", type=Path, help="cut the images of this one job-tree transcript and do nothing else")
    ap.add_argument("--finished", action="store_true",
                    help="small footprint only: cut the images of sessions that can no longer be resumed")
    a = ap.parse_args(argv)
    if a.finished:
        return finished()
    cut, idle = time.time() - a.days * 86400, time.time() - STRIP_IDLE_HOURS * 3600
    folders = job_projects(CLAUDE_DIR / "projects", tree_sweep.worktree_root())
    live = running_ids()
    if a.only:
        if not any(a.only in idle_transcripts(f, idle, live) for f in folders):
            print(f"transcript prune: {a.only} is no idle job-tree transcript", file=sys.stderr)
            return 1
        print(f"transcript prune: cut {strip_file(a.only, a.dry_run)} bytes of images from {a.only}")
        return 0
    files = size = stripped = saved = 0
    for folder in folders:
        n, b = prune(folder, cut, a.dry_run)
        files, size = files + n, size + b
        for path in idle_transcripts(folder, idle, live):
            try:
                got = strip_file(path, a.dry_run)
            except FileNotFoundError:
                continue  # the CLI's own cleanup took it
            stripped, saved = stripped + bool(got), saved + got
    would = "would have " if a.dry_run else ""
    print(f"transcript prune: {would}removed {files} file(s), {size / 1e9:.1f} GB, older than {a.days:g} days; "
          f"{would}cut images from {stripped} transcript(s), {saved / 1e9:.1f} GB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
