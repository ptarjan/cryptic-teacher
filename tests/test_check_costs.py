#!/usr/bin/env python3
# What annotate_check.py and apply_annotations.py keep or share to run cheaply answers as the plain way does:
# compiled patterns kept between processes, the apply run in a forked child, HEAD's files held for one check,
# one puzzle's redo rows read from its own shard, and the note pre-test.
#
#     python3 tests/test_check_costs.py
import _path  # puts tools/ on sys.path
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(_path.__file__).resolve().parent.parent / "tools"
fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


# ---- regex_cache: a module's patterns are kept, a run's own are not, and a torn file is no file
MODULE = """import re
A = re.compile(r"(?i)^(?P<w>caf\\u00e9|[a-z]+)\\s*(\\d+)?$")
B = re.compile(rb"x[^y]{2,}z", re.S)
def later(s): return re.compile(s)
"""
MAIN = """import sys
import regex_cache, json, re, asked
def main():
    own = asked.later("made from a clue")
    m = asked.A.match("CAF\\u00c9 12")
    print(json.dumps([m.groupdict(), m.groups(), asked.A.flags, asked.A.groups, dict(asked.A.groupindex),
                      asked.B.findall(b"xaaz"  ).__len__(), bool(own.match("made from a clue")),
                      ("made from a clue", 0) in regex_cache._new,
                      (asked.A.pattern, 0) in regex_cache._held]))
main()
"""
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "asked.py").write_text(MODULE, encoding="utf-8")
    (d / "main.py").write_text(MAIN, encoding="utf-8")
    env = {**os.environ, "CT_LEAN_CACHE": str(d / "kept"), "PYTHONPATH": str(TOOLS)}

    def go():
        r = subprocess.run([sys.executable, str(d / "main.py")], env=env, capture_output=True, text=True)
        return json.loads(r.stdout) if r.returncode == 0 and not r.stderr else [r.stdout, r.stderr]
    first, second = go(), go()
    files = list((d / "kept").glob("regex-*.marshal"))
    check("a pattern answers the same compiled and kept", first[:7] == second[:7] and first[6] is True)
    check("a pattern the run built is not kept", first[7] is False)
    if files:       # none where Python's regex engine is not the one known
        check("a module's pattern is answered from the file the second time", (first[8], second[8]) == (False, True))
        files[0].write_bytes(files[0].read_bytes()[:40])
        check("a torn file means Python compiles", go()[:7] == first[:7])

# ---- run_apply: status and output as a process of its own gives them, and nothing left behind
import annotate_check
import annotation
import shape_queue
import validate_committed

real = annotate_check.apply_annotations.main
state = {"n": 0}


def child(what):
    def main(args):
        state["n"] += 1
        print("said", *args)
        print("warned", file=sys.stderr)
        if isinstance(what, BaseException):
            raise what
        return what
    annotate_check.apply_annotations.main = main
    return annotate_check.run_apply(["a", "b"])


if hasattr(os, "fork") and sys.platform == "linux":
    try:
        check("run_apply gives the status and both streams", child(3) == (3, "said a b\nwarned"))
        check("None is success", child(None)[0] == 0)
        check("SystemExit's code is the status", child(SystemExit(5))[0] == 5)
        check("SystemExit's words go to stderr with status 1", child(SystemExit("no such")) == (1, "said a b\nwarned\nno such"))
        rc, out = child(ValueError("broken"))
        check("a crash is a traceback and status 1", rc == 1 and out.endswith("ValueError: broken") and "Traceback" in out)
        check("the child's state is its own", state["n"] == 0)
    finally:
        annotate_check.apply_annotations.main = real

# ---- steady_head: one git call a file, a fresh parse a question, and nothing held after
asked = []
git = subprocess.run


class Shown:
    returncode, stdout = 0, '{"entries": []}'


def counted(cmd, **kw):
    asked.append(cmd)
    return Shown()


validate_committed.subprocess.run = counted
try:
    path = validate_committed.ROOT / "puzzles" / "none-1.json"
    with validate_committed.steady_head():
        one, two = validate_committed.committed_top(path), validate_committed.committed_top(path)
        one["entries"].append("changed")
        check("HEAD's file is read once and parsed for each caller", len(asked) == 1 and two == {"entries": []})
    validate_committed.committed_top(path)
    validate_committed.committed_top(path)
    check("outside it every question asks git", len(asked) == 3)
finally:
    validate_committed.subprocess.run = git

# ---- shape_queue: one puzzle's rows from its own file are the whole list's
pids = {r["id"].partition("#")[0] for r in shape_queue.rows()} | {"cryptic-1"}
check("a puzzle's own shard holds all its redo rows",
      all(shape_queue._own_listed(p) == (shape_queue._listed_by_puzzle().get(p) or {}) for p in pids))

# ---- annotation: no form a pair's own pattern matches is lost to the pre-test
FORMS = ("{G} is the standard abbreviation for {W}", "{G} abbreviates the {W}", "short for {W}", "{W} is shortened to {G}",
         "the {W} = {G}", "'{G}' -> \"{W}\"", "Abbreviation", "{G}.", "a usual crossword short form of {W}", "from Latin")
got = [(bool(annotation._restate_re(g, w).match(t)), bool(annotation._RESTATE_ANY.match(t)))
       for g, w in (("W", "with"), ("RA", "artist (in short)"), ("NY", "New York"))
       for t in (f.replace("{G}", g).replace("{W}", w) for f in FORMS)]
check("the note pre-test passes every note a pair's pattern matches", all(wide for own, wide in got if own) and sum(o for o, _ in got) >= 21)

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
