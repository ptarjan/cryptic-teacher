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
from _check import got_want_wanted_line as check, fails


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

# The other limits: absent when off, and their defaults when on.
import importlib

with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    local_config.PATH = cfg = t / "local.json"

    def units(value):
        cfg.write_text(json.dumps(value))
        import daily_units
        return importlib.reload(daily_units)

    d = units({})
    check("off: no ceilings, no floor", (footprint.unit_trees(), footprint.burn_width(), footprint.disk_short(t)),
          (None, None, False))
    check("off: six trees, no shared cap", (d.SLOTS, d.SHARED_CAP), (6, None))
    d = units({"small_footprint": True})
    check("on: one tree, four runs", (d.SLOTS, footprint.burn_width()), (1, 4))
    d = units({"small_footprint": True, "small_footprint_unit_trees": 2})
    check("two trees: heavy units take one at most", d.SHARED_CAP, (("claude", "backfill"), 1))
    cfg.write_text(json.dumps({"small_footprint": True, "small_footprint_free_gb": 10 ** 9}))
    check("on: under the floor", footprint.disk_short(t / "not-made-yet"), True)
    # A container's df shows its disk image; the host's own figure bounds it.
    host = t / "host-disk.json"
    cfg.write_text(json.dumps({"host_disk_file": str(host)}))
    check("a host figure that cannot be read is no room", footprint.free_bytes(t), 0)
    host.write_text('{"free_gb": 0.001}')
    check("the host's free space bounds df's", footprint.free_bytes(t), 10 ** 6)
    host.write_text('{"free_gb": 1000000}')
    check("df's bounds the host's", footprint.free_bytes(t) < 10 ** 15, True)
    cfg.write_text(json.dumps({"small_footprint": False, "small_footprint_free_gb": 10 ** 9}))
    check("off: the floor is not read", footprint.disk_short(t), False)
    # A whole tree where puzzles cannot be linked wants ample room above the floor.
    cfg.write_text(json.dumps({"small_footprint": True, "small_footprint_free_gb": 5}))
    really, floor = footprint.free_bytes, 5 * 1024 ** 3
    rooms = []
    for free in (floor + 1, floor + footprint.WHOLE_ROOM - 1, floor + footprint.WHOLE_ROOM):
        footprint.free_bytes = lambda path, free=free: free
        rooms.append((footprint.disk_short(t), footprint.main(["whole", str(t / "not-made-yet")])))
    footprint.free_bytes = really
    check("above the floor is not room for a whole tree; several trees' worth is", rooms, [(False, 1), (False, 1), (False, 0)])

    class Ledger:
        last_end = {"ft": {"at": 1000, "more": True}, "always": {"at": 1000, "more": True}}
        last_start = {"always": {"at": 1}, "late": {"at": 900}, "early": {"at": 100}}

    mk = d.Unit
    queue = [mk(key="annotate:a", argv=[], timeout=1, cls="claude", tag="backlog"),
             mk(key="ft", argv=[], timeout=1, cls="backfill"), mk(key="minute", argv=[], timeout=1),
             mk(key="annotate:b", argv=[], timeout=1, cls="claude", tag="fresh")]
    check("short units, then arrivals, the backfill, the backlog",
          [u.key for u in d.small_order(queue, Ledger, 1000 + d.BACKFILL_REST)],
          ["minute", "annotate:b", "ft", "annotate:a"])
    phases = [mk(key=k, argv=[], timeout=1) for k in ("always", "late", "early")] + [queue[0]]
    check("the short unit started longest ago goes first, one with work left last",
          [u.key for u in d.small_order(phases, Ledger, 1001)], ["early", "late", "annotate:a", "always"])
    check("a backfill just run with work left rests",
          [u.key for u in d.small_order(queue, Ledger, 1001)], ["minute", "annotate:b", "annotate:a"])

    # The hours in which hint runs and heavy daily work may start, Edmonton time.
    import datetime
    import subprocess

    from batch_hold import OWNER_TZ

    def at(hhmm):
        return datetime.datetime.fromisoformat(f"2026-12-25 {hhmm}").replace(tzinfo=OWNER_TZ).timestamp()

    said = []
    for text in ("", "01:00-07:00", "22:00-06:00", "7 to 9", "07:00-07:00", "01:60-07:00"):
        cfg.write_text(json.dumps({"small_footprint": True, "small_footprint_hours": text}))
        said.append("".join("-" if footprint.closed(at(h)) else "o" for h in ("00:59", "01:00", "06:59", "07:00", "21:59", "22:00")))
    check("open inside the hours alone, over midnight too; always when unset or not readable",
          said, ["oooooo", "-oo---", "oo---o", "oooooo", "oooooo", "oooooo"])

    def cli(*args, **more):
        got = subprocess.run([sys.executable, "tools/footprint.py", *args], capture_output=True, text=True, check=False,
                             env=dict(os.environ, CT_LOCAL_CONFIG=str(cfg), CT_WORKTREE_ROOT=str(t), **more))
        return got.stdout.strip(), got.returncode
    check("hours that do not read are said", cli("hours"), ("", 1))
    now = datetime.datetime.now(OWNER_TZ)
    shut = f"{(now + datetime.timedelta(hours=2)):%H:%M}-{(now + datetime.timedelta(hours=4)):%H:%M}"
    cfg.write_text(json.dumps({"small_footprint": True, "small_footprint_hours": shut, "small_footprint_free_gb": 0}))
    check("closed: no run but the hand requests", (cli("burn"), cli("hours")),
          (("0 closed 4", 0), (f"{shut} Edmonton time, now closed", 0)))
    check("closed, the disk under its floor: none at all", cli("burn", CT_SMALL_FOOTPRINT_FREE_GB=str(10 ** 9)), ("0", 0))
    check("off: the hours are not read", cli("hours", CT_SMALL_FOOTPRINT="0"), ("any time", 0))
    check("outside them the newest puzzle's hints and the light units start, the rest waits",
          [u.key for u in [*queue, mk(key="solutions", argv=[], timeout=1), mk(key="miss:p:1a", argv=[], timeout=1, cls="claude"),
                           mk(key="annotate:old", argv=[], timeout=1, cls="claude", tag="keyed")] if not d.waits_for_hours(u)],
          ["minute", "annotate:b", "miss:p:1a"])

    # The side jobs take turns: the holder is a live process, and memory must be there.
    record, me, other = t / "turn", os.getpid(), os.getppid()
    cfg.write_text(json.dumps({"small_footprint": False}))
    check("off: a side job never waits and leaves no record", (footprint.turn(0, me, record, lambda: False), record.exists()), (True, False))
    cfg.write_text(json.dumps({"small_footprint": True}))
    check("on: short of memory, no turn", footprint.turn(0, me, record, lambda: False), False)
    check("on: the first has it", footprint.turn(0, me, record, lambda: True), True)
    check("on: a second does not while the first lives", footprint.turn(0, other, record, lambda: True), False)
    record.write_text(f"{me} 1")   # a process of that number that started at another time
    check("on: a dead holder's turn is over", footprint.turn(0, other, record, lambda: True), True)

if fails:
    sys.exit(1)
print("ok: footprint off changes nothing; on, finished sessions are trimmed and resumable ones kept")
