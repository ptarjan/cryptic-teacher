#!/usr/bin/env python3
"""tools/check_slot.py: the number of checks follows the cgroup's limit, what takes a
slot, one holder a lock, and a burn session's orphaned check ends."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import check_slot as C

bad = 0


def check(label, got, want):
    global bad
    if got != want:
        print(f"FAIL {label}: {got!r} (want {want!r})")
        bad += 1


check("no limit, no cap", C.slots(None), 0)
check("6.8 GB room", C.slots(6798422016 // 1024), 4)
check("small room still checks", C.slots(1024), 2)

with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / "self").write_text("0::/rooms/r\n")
    room = t / "cg" / "rooms" / "r"
    room.mkdir(parents=True)
    (room / "memory.high").write_text("max\n")
    (room / "memory.max").write_text("max\n")
    check("unlimited", C.limit_kb(t / "cg", t / "self"), None)
    (room / "memory.high").write_text("4096000\n")
    (room / "memory.max").write_text("8192000\n")
    check("tightest limit", C.limit_kb(t / "cg", t / "self"), 4000)
    (room / "memory.high").write_text("max\n")
    check("a hard limit alone keeps a third free", C.limit_kb(t / "cg", t / "self"), 8192000 * 2 // 3 // 1024)

    lock = t / "slot"
    check("a free lock is taken", C._lock(lock), True)
    probe = f"import sys; sys.path.insert(0, {str(TOOLS)!r}); import check_slot as C; print(C._lock({str(lock)!r}))"
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, close_fds=False)
    check("a held lock is not", out.stdout.strip(), "False")

for script, args, want in (
        ("annotate_bag.py", ["check", "tools/_ann_bag_x-1.json", "--patch", "p"], "_ann_bag_x-1.json"),
        ("annotate_bag.py", ["view", "x-1"], ""),
        ("annotate_check.py", ["x-1", "--partial"], "x-1"),
        ("annotate_check.py", ["--show", "x-1", "6-down"], ""),
        ("annotate_check.py", ["--unhinted", "x-1"], None),
        ("annotate_check.py", ["x-1", "--withdraw", "why"], None),
        ("annotate_check.py", [], None)):
    check(f"{script} {args}", C.key(script, args), want)

os.environ.pop("CT_TASK_PUZZLE", None)
C.PARENT = -1
C.leave_if_orphaned()  # not a burn session: carries on
os.environ["CT_TASK_PUZZLE"] = "x-1"
try:
    C.leave_if_orphaned()
    check("an orphan ends", "carried on", "ended")
except SystemExit as e:
    check("an orphan ends", e.code, 3)

print("FAILED" if bad else "ok")
sys.exit(1 if bad else 0)
