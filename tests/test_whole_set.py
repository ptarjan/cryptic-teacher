#!/usr/bin/env python3
"""tools/whole_set.py: one pass at a time, no parent waiting on a child that waits on it, the turn freed when its holder
is killed, a wait counted in no limit; and cross_validate.py's walk of the model-solved files, which stops at its
deadline and goes on from there. Every step waits for the event before it; the sleeps are only polls."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
from _check import quiet_got_want as check, fails

#: What whole_set.py uses of the household's tools/hostslots.py.
HOSTSLOTS = '''
import json, os
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "slots"
def slot_dir(): return D
def record_holder(fd, argv):
    os.ftruncate(fd, 0)
    os.pwrite(fd, json.dumps({"pid": os.getpid(), "cmd": " ".join(argv)}).encode(), 0)
def holders(kind, slots, d=None): return [json.loads((D / f"{kind}-0.lock").read_text() or "{}")]
def describe(held): return "; ".join(h.get("cmd", "?") for h in held)
def memory_short(): return "short" if (D / "short").exists() else ""
'''
PASS = '''
import os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import whole_set
name, d = sys.argv[2], Path(sys.argv[3])
with whole_set.turn(name, most_held=float(os.environ["HELD"]) if "HELD" in os.environ else None):
    with open(d / "events", "a") as f: f.write(f"{name} in\\n")
    (d / f"{name}.in").touch()
    while not (d / f"{name}.go").exists(): time.sleep(0.02)
    with open(d / "events", "a") as f: f.write(f"{name} out\\n")
'''


def until(what, true, seconds=60):
    end = time.monotonic() + seconds
    while not true():
        if time.monotonic() > end:
            check(f"{what}, in time", False, True)
            return
        time.sleep(0.02)


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / "household/tools").mkdir(parents=True)
    (t / "household/tools/hostslots.py").write_text(HOSTSLOTS)
    os.environ["CT_HOUSEHOLD_DIR"] = str(t / "household")
    os.environ.pop("CT_DEADLINE", None)
    os.environ.pop("UNIT_QUEUED", None)
    said = {}

    def start(name, **env):
        said[name] = open(t / f"{name}.err", "w+")
        return subprocess.Popen([sys.executable, "-c", PASS, str(TOOLS), name, str(t)], stderr=said[name],
                                env={**os.environ, **env})

    def waiting(name):
        return lambda: "waits" in (t / f"{name}.err").read_text()

    # Two passes: the second begins when the first is over, and what it waited is counted for its unit.
    a = start("a")
    until("the first pass begins", (t / "a.in").exists)
    b = start("b", UNIT_QUEUED=str(t / "queued"))
    until("the second waits", waiting("b"))
    check("and says behind whom", "behind a" in (t / "b.err").read_text(), True)
    until("its wait is counted while it lasts", (t / "queued").exists)
    check("it has not begun", (t / "b.in").exists(), False)
    (t / "a.go").touch()
    until("the second begins", (t / "b.in").exists)
    (t / "b.go").touch()
    check("both end well", (a.wait(60), b.wait(60)), (0, 0))
    check("one after the other", (t / "events").read_text().split("\n")[:4], ["a in", "a out", "b in", "b out"])

    # A holder that is killed outright leaves the turn to the next.
    c = start("c")
    until("a pass begins", (t / "c.in").exists)
    d = start("d")
    until("another waits", waiting("d"))
    c.kill()
    c.wait()
    until("the turn of a killed holder is free", (t / "d.in").exists)
    (t / "d.go").touch()
    check("and the next ends well", d.wait(60), 0)

    # One that may hold it only so long goes on without it, and the next begins meanwhile.
    e = start("e", HELD="0.2")
    until("a pass with a limit begins", (t / "e.in").exists)
    f = start("f")
    until("the next begins while it still runs", (t / "f.in").exists)
    check("the first is not over", e.poll(), None)
    (t / "e.go").touch()
    (t / "f.go").touch()
    check("both of these end well", (e.wait(60), f.wait(60)), (0, 0))

    # A shell's turn lasts as long as the subshell and what it runs, and ends with them.
    lane = subprocess.run(["bash", "-c", f'''cd "{TOOLS.parent}"
        eval "$(sed -n '/^whole_set_turn() {{/,/^}}/p' tools/cloud_lane.sh)"
        free() {{ flock -n "{t}/household/slots/whole-set-0.lock" true && echo free || echo held; }}
        ( whole_set_turn "a shell's"; free; ( whole_set_turn "another's" 1; echo ahead ) )
        free'''], capture_output=True, text=True)
    check("a shell holds it for its subshell alone, and one that waits so long at most goes ahead", lane.stdout.split(),
          ["held", "ahead", "free"])

    import index_build
    import whole_set
    lock = t / "household" / "slots" / "whole-set-0.lock"
    real, home = (index_build.reindex_from_deploy, index_build._fresh_stamp), os.environ.get("HOME")
    index_build._fresh_stamp = lambda: None
    index_build.reindex_from_deploy = lambda lazy: subprocess.run(["flock", "-n", str(lock), "true"]).returncode
    os.environ["HOME"] = str(t)   # its own lock is kept in ~/.cache
    try:
        check("an index made off the deploy's has the turn", index_build.reindex_from_deploy_once(), 1)
    finally:
        index_build.reindex_from_deploy, index_build._fresh_stamp = real
        os.environ["HOME"] = home or ""
    with whole_set.turn("another"), whole_set.turn("one that others stand still for", most=1):
        check("and one that waits so long at most goes ahead", True, True)

    # The Gale downloader waits for a child that takes the turn: the parent holds nothing, its limit counts from the
    # child's turn, and an end asked for while the child waits ends it.
    import budget
    import gale_fetch
    import whole_set
    began = t / "child.began"
    child = [sys.executable, "-c", f"""import sys; sys.path.insert(0, {str(TOOLS)!r})
import whole_set; from pathlib import Path
with whole_set.turn('child'): Path({str(began)!r}).touch()"""]
    gale_fetch.plan_process(child, timeout=60, began=began)
    check("a child has its turn while its parent waits for it", began.exists(), True)
    began.unlink()
    import threading
    with whole_set.turn("another"):
        got = []

        def plan():
            try:
                gale_fetch.plan_process(child, timeout=0, began=began)
            except BaseException as err:
                got.append(type(err).__name__)
        planner = threading.Thread(target=plan)
        planner.start()
        until("a child is planning", lambda: gale_fetch._PLANNING)
        planner.join(1)
        check("a child in the queue is not out of time", got, [])
        gale_fetch.stop_planning()
        planner.join(60)
        check("and is stopped there when the run ends", got, ["Reload"])

    # Short memory holds a pass back, but not for ever; the wait moves its deadline.
    (t / "household/slots/short").touch()
    was, whole_set.MEMORY_S, whole_set.POLL_S = whole_set.MEMORY_S, 0.2, 0.05
    os.environ["CT_DEADLINE"] = "1000"
    with contextlib.redirect_stderr(io.StringIO()) as err, whole_set.turn("x"):
        check("a pass goes ahead over short memory", "though short" in err.getvalue(), True)
    check("its deadline is as much later", 1000.2 <= budget.deadline() < 1060, True)
    os.environ["CT_DEADLINE"], os.environ["UNIT_QUEUED"] = "1000", str(t / "unit")
    with contextlib.redirect_stderr(io.StringIO()):
        for _ in range(2):   # two steps of one unit
            with whole_set.turn("x"):
                pass
    check("a unit's deadline is later by the waits of all its steps, each once",
          (os.environ["CT_DEADLINE"], 1000.4 <= budget.deadline() < 1060), ("1000", True))
    del os.environ["UNIT_QUEUED"]
    os.environ["CT_DEADLINE"] = "0"
    with contextlib.redirect_stderr(io.StringIO()), whole_set.turn("x"):
        check("a deadline of 0 stays it", budget.spent(), True)
    del os.environ["CT_DEADLINE"]
    whole_set.MEMORY_S = was
    os.environ["CT_HOUSEHOLD_DIR"] = str(t / "nowhere")
    with whole_set.turn("x"):
        check("with no slot tool nothing waits", whole_set.tool(), None)

    # The walk of the model-solved files: a runner's part, and home's.
    import cross_validate as cv
    root = Path(cv.__file__).resolve().parent.parent
    disk = {f"x-{n}": root / f"puzzles/x/2001/x-{n}.json" for n in range(1, 7)}
    read, asked = [], []

    class Blog(cv.Adapter):
        """A source with a copy of each puzzle but x-3."""
        name, series = "blog", ("x",)

        def ids(self):
            asked.append(sorted(self.only))
            return {p: p for p in cv.held(self) if p != "x-3"}

        def puzzle(self, key):
            return None

    class Disk(Blog):
        """One at home, that may hold x-4 and x-5; x-5 is its own."""
        name, at_home = "disk", True

        def may_hold(self, pid, ours):
            return pid in ("x-4", "x-5")

        def covers(self, ours):
            return ours["id"] != "x-5"

    cv.ADAPTERS, cv.REPORTS = {"blog": Blog, "disk": Disk}, t / "reports"
    cv.LEADS, cv.CURSOR = (cv.REPORTS / n for n in ("leads.jsonl", "cursor.json"))
    cv.held_paths = lambda series: dict(disk) if "x" in series else {}
    cv.model_solved_ids = lambda held: [p for p in sorted(held) if p != "x-6"]
    cv.read_puzzle_file = lambda path: read.append(path.stem) or {"id": path.stem}

    def walk(**how):
        """What a run says, or why it failed."""
        read.clear()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                cv.corroborate_all(write=True, **how)
            except SystemExit as err:
                return f"FAILED {err.code}"
        return out.getvalue()
    out = walk(model=True, runner=t / "home.json")
    left = json.loads((t / "home.json").read_text())
    check("a runner compares what no source at home may hold", ("visited 4;" in out, asked[-1]),
          (True, ["x-1", "x-2", "x-3", "x-5"]))
    check("and lists the rest with its files", (left["ids"], left["files"], left["twins"]),
          (["x-4"], ["puzzles/x/2001/x-4.json"], {}))
    disk = {}
    check("a walk that read nothing is no walk", walk(model=True, runner=t / "none.json")[:6], "FAILED")

    import branch_file
    cv.held_paths = lambda series: {p.stem: p for p in cv._GIVEN}
    branch_file.fetch = lambda *a: json.dumps(left)
    import gitio
    asked_gh, runs, down = [], [], []

    def gh(args, **how):
        asked_gh.append(args[:2])
        return subprocess.CompletedProcess(args, int(bool(down) and args[:2] == down[0]), json.dumps(runs), "no")
    gitio.gh = gh
    out = walk(home=True)
    check("a fresh list starts nothing", asked_gh, [])
    check("home compares those alone, with every source", ("visited 1;" in out, asked[-2:], read),
          (True, [["x-4"], ["x-4"]], ["x-4"]))
    left["ids"] = []
    check("an empty list fails the unit", "it has stopped" in walk(home=True), True)
    left["ids"], left["at"] = ["x-4"], time.time() - cv.START_S - 60
    look, run = ["run", "list"], ["workflow", "run"]
    for name, have, broken, want in (
            ("an ageing list with no run live starts one", [{"status": "completed"}], None, [look, run]),
            ("not while one is queued", [{"status": "queued"}, {"status": "completed"}], None, [look]),
            ("nor while one runs", [{"status": "in_progress"}], None, [look]),
            ("nor when the runs cannot be listed", [], look, [look]),
            ("a start refused does not fail the unit", [], run, [look, run])):
        asked_gh.clear()
        runs[:], down[:] = have, [broken] if broken else []
        out = walk(home=True)
        check(name, (asked_gh, "visited 1;" in out), (want, True))
    asked_gh.clear()
    runs[:], down[:] = [], []
    left["at"] = time.time() - cv.LEFT_OLD_S - 60
    check("and so does an old one, which starts a run", ("it has stopped" in walk(home=True), asked_gh),
          (True, [look, run]))
    cv._GIVEN = cv._TWINS = None

    # A blog's records: those asked about, or every one.
    posts = t / "parsed.jsonl"
    posts.write_text("".join(json.dumps({"series": "telegraph", "number": n, "clue": "caf\u00e9"}) + "\n" for n in (1, 2, 2, 3)))

    class Blog(cv.BigDave44):
        parsed = posts
    blog = Blog()
    check("a blog's every record", (sorted(blog.ids()), len(blog._recs["telegraph-2"])),
          (["telegraph-1", "telegraph-2", "telegraph-3"], 2))
    blog = Blog()
    blog.only = {"telegraph-2", "telegraph-9"}
    check("a blog's records of the puzzles asked about", {p: len(r) for p, r in blog._recs.items()} if blog.ids() else None,
          {"telegraph-2": 2})

print("whole_set: ok" if not fails else f"whole_set: {len(fails)} failed")
sys.exit(1 if fails else 0)
