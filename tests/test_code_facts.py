#!/usr/bin/env python3
"""Does tools/code_facts.py give code_reach the same answers as parsing the files, whatever state its store is in?

    python3 tests/test_code_facts.py

A key that moved with no code changed would drop every saved plan, or scan thousands of editions again; one that did not
move with the code would keep stale ones. So: a made-up tree and this repo's own, keys off the kept facts against keys off
the parsed files; every kind of edit; and a store with damaged, cut-off, foreign and unwritable records."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import code_facts
import code_reach

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {str(want)[:600]}, got {str(got)[:600]}")


tmp = Path(tempfile.mkdtemp())
real_tools = code_reach.TOOLS
tree = tmp / "tools"
tree.mkdir()


def put(name, text, age=100):
    """tools file `name`, written `age` seconds ago (code_reach.RACY: one just written is never trusted by its stat)."""
    (tree / f"{name}.py").write_text(text)
    t = time.time() - age - put.n
    put.n += 1  # no two writes of a file share an mtime
    os.utime(tree / f"{name}.py", (t, t))


put.n = 0
A = '''"""Docs."""
import json
import helper
import os.path as osp
from helper import shared as renamed, Base
from nowhere import gone

LIMIT = 3
LIMIT += 1
if LIMIT:
    LATE = [n for n in range(LIMIT)]


class Thing(Base):
    """A class."""
    size = LIMIT

    def __init__(self):
        self.x = json.dumps({})

    def called(self):
        return renamed(self.x) + helper.other()

    def never(self):
        return only_in_never()


def twice(x):
    return 1


def twice(x):
    return len(x) + helper.other.attr


def root(t):
    json = t.called()
    return twice(json) + osp.join("a", "é")


def only_in_never():
    return gone()
'''
HELPER = '''import main


class Base:
    def called(self):
        return main.LATE

    def __repr__(self):
        return "b"


def shared(x):
    def inner(x):
        return other()
    return inner


def other():
    return Base


def unused():
    return 9
'''
put("main", A)
put("helper", HELPER)
put("empty", "")
ROOTS = [("main", ["root"]), ("main", ["Thing"]), ("main", ["Thing", "root", "LIMIT"]), ("main", ["only_in_never", "absent"]),
         ("helper", ["shared"]), ("helper", ["unused"]), ("empty", ["x"])]
OPAQUE = [code_reach.TRANSPORT, (), ("helper",), ("helper.other", "main.LIMIT")]


def fresh():
    """Nothing this process holds: the next ask reads the store and the files."""
    code_reach._PARSED.clear()
    code_reach._MEMO.clear()
    code_reach._TREE.clear()


def answers(kept, roots=ROOTS, opaque=OPAQUE):
    fresh()
    if kept:
        code_facts.seed()
    return [sorted(code_reach.reach(m, r, opaque=o).items()) for m, r in roots for o in opaque]


def tops():
    """code_facts' statement hash and module closure, and the same worked out from the text here."""
    import ast
    import hashlib
    fresh()
    want = []
    for p in sorted(tree.glob("*.py")):
        body = ast.parse(p.read_text()).body
        keep = [ast.dump(n) for i, n in enumerate(body) if not isinstance(n, (
            ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Import, ast.ImportFrom))
            and not (i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
        want.append(hashlib.sha1("\n".join(keep).encode()).hexdigest())
    return want, [code_facts.facts(p).top for p in sorted(tree.glob("*.py"))]


code_reach.TOOLS, code_reach.STORE = tree, tmp / "store"
files = code_reach.STORE / "files"
plain = answers(False)
check("the made-up tree reaches across modules, methods and repeats", True,
      {k for k, _ in plain[0]} >= {("main", "root"), ("main", "twice"), ("helper", "other")} and len(plain[8]) > 5)
check("cold: reach off the facts is reach off the parsed files, text for text", plain, answers(True))
check("a record is kept for each file read", {"main", "helper", "empty"}, {p.name.split(".")[0] for p in files.glob("*.z")})
made = []
real_make = code_facts._make
code_facts._make = lambda *a: made.append(a[1]) or real_make(*a)
check("warm: the same again, no file parsed", (plain, []), (answers(True), made))
check("the statements outside definitions, a leading docstring left out", *tops())
fresh()
check("modules() is code_reach's", (code_reach._modules("main"), {"main", "helper"}), (code_facts.modules("main"), code_facts.modules("main")))

KEPT, code_facts.KEEP = code_facts.KEEP, 100  # no version made below is dropped before it is asked for again
# --- an edit costs the file edited, and every kind of edit moves what it moved
for what, name, old, new in (
        ("a reached function's body", "helper", "return Base\n", "return Base()\n"),
        ("a comment and a docstring", "main", "def root(t):\n", "def root(t):\n    '''why'''\n    # because\n"),
        ("an import renamed", "main", "from helper import shared as renamed", "from helper import unused as renamed"),
        ("a definition added that a used name now finds", "main", "LIMIT = 3\n", "LIMIT = 3\ndef len(x):\n    return 2\n"),
        ("a definition of the name an import had", "main", "LIMIT = 3\n", "LIMIT = 3\nhelper = None\n"),
        ("a definition taken out of the other module", "helper", "def other():\n    return Base\n", "")):
    path = tree / f"{name}.py"
    before = path.read_text()
    assert old in before, what
    put(name, before.replace(old, new, 1))
    made.clear()
    got = answers(True)
    check(f"{what}: as parsing gives, the edited file alone parsed again", (answers(False), [name]), (got, made))
    put(name, before)
check("put back, the first answers", plain, answers(True))
put("nowhere", "def gone():\n    return main\n")
check("a module that was not there and now is: found, though the file naming it did not change", (answers(False), True),
      (answers(True), any(k[0] == "nowhere" for a in answers(True) for k, _ in a)))
(tree / "nowhere.py").unlink()

# --- the store in any state gives the same answers
records = sorted(files.glob("*.z"))
whole = {p: p.read_bytes() for p in records}
damage = {"cut off half way": lambda b: b[:len(b) // 2], "empty": lambda b: b"", "a byte flipped": lambda b: b[:-9] + bytes([b[-9] ^ 1]) + b[-8:],
          "only its hash": lambda b: b[:32], "another text": lambda b: b"{}"}
for what, spoil in damage.items():
    for p in records:
        p.write_bytes(spoil(whole[p]))
    made.clear()
    got = answers(True)
    check(f"records {what}: made again, the same answers", (plain, ["helper", "main"]), (got, sorted(set(made) - {"empty"})))
    made.clear()
    check(f"... and mended ({what})", (plain, []), (answers(True), made))
helper_rec = max((p for p in files.glob("helper.*.z")), key=lambda p: p.stat().st_mtime)
for p in files.glob("main.*.z"):
    p.write_bytes(helper_rec.read_bytes())  # whole, but another file's
check("a whole record under another file's name is not taken", plain, answers(True))
check("a file edited within its mtime tick is told by its bytes", True, (lambda st: (
    (tree / "helper.py").write_text(HELPER.replace("return 9", "return 8")), os.utime(tree / "helper.py", ns=(st.st_mtime_ns, st.st_mtime_ns)),
    dict(answers(True, [("helper", ["unused"])], [()])[0])[("helper", "unused")])[2].count("value=8") == 1)((tree / "helper.py").stat()))
put("helper", HELPER)
code_facts._MADE_BY[:] = ["other code"]
made.clear()
check("facts other code made are not taken", (plain, True), (answers(True), {"main", "helper"} <= set(made)))
code_facts._MADE_BY.clear()
code_facts.KEEP = KEPT
for i in range(code_facts.KEEP + 3):
    put("empty", f"X = {i}\n")
    answers(True, [("empty", ["X"])], [()])
check("a module's old records go, the newest KEEP stay", code_facts.KEEP, len(list(files.glob("empty.*.z"))))
put("empty", "")
code_reach.STORE = tmp / "a-file"
code_reach.STORE.write_text("")
check("a store that cannot be written: the same answers", plain, answers(True))
code_reach.STORE = tmp / "store"

# --- writers at once: each process reads and writes the same records, over a store that starts empty
prog = ("import sys, json\nsys.path.insert(0, sys.argv[1])\nimport code_reach, code_facts\nfrom pathlib import Path\n"
        "code_reach.TOOLS, code_reach.STORE = Path(sys.argv[2]), Path(sys.argv[3])\n"
        "for n in range(6):\n    code_reach._PARSED.clear(); code_facts.seed()\n"
        "    if n % 2:\n        for p in (code_reach.STORE / 'files').glob('*.z'): p.unlink(missing_ok=True)\n"
        "    got = json.dumps(sorted([list(k), v] for k, v in code_reach.reach('main', ['Thing', 'root']).items()))\n"
        "    kept = code_facts.kept_many([['q', i] for i in range(9)], lambda i: i * 2)\n"
        "    print(json.dumps([got, kept]))\n")
procs = [subprocess.Popen([sys.executable, "-c", prog, str(TOOLS), str(tree), str(tmp / "busy")], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) for _ in range(6)]
outs = [p.communicate(timeout=300) for p in procs]
fresh()
want = json.dumps([json.dumps(sorted([list(k), v] for k, v in code_reach.reach("main", ["Thing", "root"]).items())), [i * 2 for i in range(9)]])
check("six processes writing and deleting the same records at once all answer alike", ([0] * 6, {want}, ""),
      ([p.returncode for p in procs], {line for out, _ in outs for line in out.splitlines()}, "".join(e for _, e in outs)))
check("none leaves a half-written file behind", [], [p.name for p in (tmp / "busy").rglob("*.tmp")])

# --- kept_many is code_reach._kept, many at once
fresh()
asked = []
check("kept_many answers in order, and asks only what is not kept", ([0, 10, 20], [0, 10, 20, 30], [0, 1, 2, 3]),
      (code_facts.kept_many([["m", i] for i in range(3)], lambda i: asked.append(i) or i * 10),
       code_facts.kept_many([["m", i] for i in range(4)], lambda i: asked.append(i) or i * 10), asked))
check("... under code_reach._kept's own questions", 20, code_reach._kept(["m", 2], lambda: "asked again"))
(code_reach.STORE / f"{code_reach._tree()}.json").write_text('{"[\\"m\\", 0')
check("... and a store cut off is asked again", [0, 10], code_facts.kept_many([["m", i] for i in range(2)], lambda i: i * 10))
put("helper", HELPER + "\n# edited\n")
check("... as is one of another tree", [7], code_facts.kept_many([["m", 0]], lambda i: 7))

# --- `asked` and `warm`: what one tree was asked is answered for the next in one process, and by its own code
fresh()
QS = [("main", ["Thing"]), ("helper", ["shared"])]
was = [code_reach.key(m, set(r)) for m, r in QS]
code_reach.modules("main")
was_text = code_reach.text_key("helper", {"shared"})
check("asked: the questions of this tree are kept for the next", True, code_facts.keep_asked() >= 4)
put("helper", (tree / "helper.py").read_text() + "\n\ndef shared(x):\n    return x, 'edited'\n")
fresh()
check("warm answers each of them", True, code_facts.warm() >= 4)
following, code_reach.reach = code_reach.reach, None   # an answer not kept would call it
code_reach._MEMO.clear()
kept = [code_reach.key(m, set(r)) for m, r in QS]
kept_text = code_reach.text_key("helper", {"shared"})
code_reach.reach = following
parsed = [code_reach.key(m, set(r), texts={"": ""}) for m, r in QS]
check("... for the code as it now is", (True, False), (kept == parsed, kept[1] == was[1]))
check("... text_key's among them", (True, False),
      (kept_text == code_reach.text_key_of(code_reach.reach("helper", ["shared"])), kept_text == was_text))
code_facts._asked().write_text('["[')
check("... and a list cut off is no list", 0, code_facts.warm())

# --- this repo's own tree: the keys the live queue, the desktop reader and the row caches are kept under
code_facts._make = real_make
code_reach.TOOLS, code_reach.STORE = real_tools, tmp / "real"
SIZED = code_reach.TRANSPORT + code_reach.SIZING
FA = "file_archive_org_puzzles"
KEYS = [(FA, ["plan"], code_reach.TRANSPORT), (FA, ["read_edition"], SIZED), (FA, ["scan_anywhere"], SIZED), (FA, ["read_solution"], SIZED),
        ("letter_facts", ["_puzzle_facts"], code_reach.TRANSPORT), ("trove_solution_ocr", ["crop_strips"], code_reach.TRANSPORT),
        ("shape_queue", ["verdict"], ())]


def real_reach(kept):
    fresh()
    if kept:
        code_facts.seed()
    return [code_reach.reach(m, r, opaque=o) for m, r, o in KEYS]


off, on = real_reach(False), real_reach(True)
for (m, r, _), a, b in zip(KEYS, off, on):
    check(f"this repo: what {m}.{r[0]} reaches ({len(a)} definitions) is the same off the kept facts", (True, []),
          (a.keys() == b.keys() and len(a) > 1, [k for k in a if a[k] != b.get(k)]))
# code_reach reaches itself through fa.scan_keys: were it to use this module, or this module's to change its code, each edit
# here would drop the saved plans and the warmed reads.
mine = {"code_facts", "plan_saved", "plan_verdicts"}
check("no key reaches the module that keeps the facts", set(), {k for a in off for k in a if k[0] in mine})

# --- what the queue's reload watcher reads of each file (hot_reload._read_file), kept in the same folder
import hot_reload

src = {"a.py": b'import os, helper\nX = {"m": "table"}\ndef f():\n    """Runs doc.sh."""\n    import lazy\n    run(["bash", "x/go.sh"])\n',
       "bad.py": b"def (:\n", "w.sh": b"# old.sh\nbash next.sh\n"}
code_reach.STORE = tmp / "hot"
want = {"a.py": ({"os.py", "helper.py", "m.py", "table.py", "go.sh"}, {"os", "helper", "lazy"}), "bad.py": (set(), set()),
        "w.sh": ({"next.sh"}, set())}
for when in ("made", "kept"):
    if when == "kept":
        hot_reload._needs_of, real = None, hot_reload._needs_of  # a kept answer parses nothing (a .sh has no record)
    got = {n: hot_reload._read_file(n, b) for n, b in src.items() if when == "made" or n.endswith(".py")}
    check(f"what each file needs and imports, {when}", {n: want[n] for n in got},
          {n: (r["needs"], set(r["imports"])) for n, r in got.items()})
hot_reload._needs_of = real
check("an edited file is read afresh", {"other.py"}, hot_reload._read_file("a.py", b"import other\n")["needs"])
for rec in (tmp / "hot" / "files").glob("hot-a.*.z"):
    rec.write_bytes(rec.read_bytes()[:40])
check("a cut-off record is made again", want["a.py"][0], hot_reload._read_file("a.py", src["a.py"])["needs"])

print("test_code_facts: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
