#!/usr/bin/env python3
# Does the "small footprint" setting (tools/footprint.py) do nothing when off,
# and when on, cut a finished session's images at once while a run that may be
# resumed keeps them?
#
#     python3 tests/test_footprint.py
import json
import os
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
os.environ.pop("CT_SMALL_FOOTPRINT", None)
import _path  # puts tools/ on sys.path
import footprint
import local_config
import transcript_prune as tp

fails = []


def check(what, got, want):
    print(("ok   " if got == want else "FAIL ") + what + ("" if got == want else f": want {want!r}, got {got!r}"))
    if got != want:
        fails.append(what)


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    local_config.PATH = cfg = t / "local.json"

    def setting(value):
        cfg.write_text(json.dumps(value))

    check("no file: off", footprint.on(), False)
    setting({"small_footprint": False})
    check("false: off", footprint.on(), False)
    setting({"small_footprint": True})
    check("true: on, read at each use", footprint.on(), True)
    os.environ["CT_SMALL_FOOTPRINT"] = "0"
    check("the environment wins", footprint.on(), False)
    del os.environ["CT_SMALL_FOOTPRINT"]

    main, root = t / "main", t / "trees"
    projects = t / "claude" / "projects"
    job = projects / (tp.re.sub(r"[^A-Za-z0-9]", "-", str(root)) + "-prereset-backfill")
    job.mkdir(parents=True)
    done, kept, live, busy = (f"{n}0000000-0000-0000-0000-000000000000" for n in "abcd")
    image = "iVBOR" * 1000
    line = json.dumps({"type": "user", "message": {"content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image}}]}}) + "\n"

    def session(sid, age):
        path = job / f"{sid}.jsonl"
        path.write_text(line)
        os.utime(path, (time.time() - age, time.time() - age))
        return path

    paths = {sid: session(sid, 3600) for sid in (done, kept, live)}
    paths[busy] = session(busy, 10)
    (main / ".ct-runs" / "prereset_backfill").mkdir(parents=True)
    record = main / ".ct-runs" / "prereset_backfill" / "times-1.sid"
    record.write_text(f"{kept} solve\n")

    tp.CLAUDE_DIR, tp.STATE = projects.parent, t / "state"
    tp.tree_sweep.main_checkout = lambda: main
    tp.tree_sweep.worktree_root = lambda: str(root)
    tp.running_ids = lambda: {live}

    def has_images():
        return sorted(sid[0] for sid, p in paths.items() if image in p.read_text())

    setting({"small_footprint": False})
    tp.finished()
    check("off: nothing is cut and no state is written", (has_images(), tp.STATE.exists()), (list("abcd"), False))
    setting({"small_footprint": True})
    before = paths[done].stat().st_mtime_ns
    tp.finished()
    check("on: only the session nothing can resume or is running is cut", has_images(), list("bcd"))
    check("its age is unchanged, so the other readers still date it", paths[done].stat().st_mtime_ns, before)
    record.unlink()  # the run ended: worker_forget
    tp.finished()
    check("called again within FINISHED_EVERY it does nothing", has_images(), list("bcd"))
    tp.finished(now=time.time() + tp.FINISHED_EVERY + 1)
    check("once its record goes the run's images go at the next pass", has_images(), list("cd"))

if fails:
    sys.exit(1)
print("ok: footprint off changes nothing; on, finished sessions are trimmed and resumable ones kept")
