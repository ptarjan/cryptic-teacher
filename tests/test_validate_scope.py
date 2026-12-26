#!/usr/bin/env python3
# The deploy's validate job checks only what a push could have changed
# (tools/validate_scope.py): a puzzle edit, or a tools/ edit nothing the check
# reaches calls, stays incremental; a change to a rule, a table it reads, the
# authored puzzle's inputs or the workflow is a full check. And the full check
# spread across cores prints exactly what the serial one does.
#
#     python3 tests/test_validate_scope.py
# Three slices (tests/_slices.py): two compare half of the sample each, the third has all the rest.
import _slices; _slices.start(__file__, globals(), slices=3)
import ast
import difflib
import glob
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path
import code_reach
import validate_scope as v
import _solved
import code_facts; code_facts.seed()  # what tools/ code reaches is read from the facts kept by each file's bytes, not parsed again here

src = open("tools/validate_annotations.py", encoding="utf-8").read()

# ci-part: 2

def decide(changes, new_src=None):
    return v.decide(changes, lambda p: new_src if new_src is not None else src)


def expect(label, got, mode, text=""):
    if got[0] != mode or (text and text not in str(got[1])):
        sys.exit(f"test_validate_scope: {label}: wanted {mode} {text!r}, got {got}")


P = "puzzles/times/2002/times-21965.json"
expect("puzzle edits", decide([("A", P), ("M", "puzzles/nation/2013/nation-3270.json"),
                               ("D", "clues_only/nation/nation-3269.json"), ("D", "puzzles/x/2001/x-1.json")]),
       "files")
expect("the puzzles are named", v.decide([("A", P), ("M", "docs/NIGHTLY.md")]), "files")
assert v.decide([("A", P), ("M", "docs/NIGHTLY.md")])[1] == [P]
expect("a rename-looking status", v.decide([("R", P)]), "full", "R " + P)
expect("a fetcher nothing reaches", v.decide([("M", "tools/fetch_telegraph.py")]), "files")
expect("a test and a doc", v.decide([("M", "tests/test_row_handover.py"), ("M", "README.md")]), "files")
expect("the burn's queue state", v.decide([("A", P), ("M", "tools/data/shape_reannotate.json")]), "files")
expect("the annotator's prompts", v.decide([("M", "tools/annotate_prompt.md"),
                                             ("M", "tools/annotate_bag_prompt.md")]), "files")
expect("a rule table", v.decide([("M", "tools/data/clue_types.json")]), "full", "clue_types.json")
expect("the backlog", v.decide([("M", "tools/annotation_backlog.json")]), "full", "annotation_backlog.json")
expect("another workflow", v.decide([("M", ".github/workflows/tests.yml"), ("A", ".github/workflows/x.yaml")]), "files")
expect("a workflow's name elsewhere", v.decide([("M", "tools/data/tests.yml")]), "full", "tests.yml")


def workflow_strings(text):
    """The strings of a module, docstrings aside, that could name a workflow file."""
    tree = ast.parse(text)
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and n.body and isinstance(n.body[0], ast.Expr)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in docs and re.search(r"\.ya?ml\b|(?<!\w)\.github\b|\bworkflows\b", n.value)]


# Another workflow is no input of the check only while nothing the check
# reaches can open one.
assert workflow_strings('"""tests.yml"""\nx = 1  # tests.yml\n') == []
assert sorted(workflow_strings('open(ROOT / ".github" / "workflows" / n)')) == [".github", "workflows"]
for mod, text in v.sources({m for m, _ in v.reached()}).items():
    if workflow_strings(text):
        sys.exit(f"test_validate_scope: tools/{mod}.py, which the check reaches, names a workflow file: "
                 f"{workflow_strings(text)}. If it opens one, take that file out of OTHER_WORKFLOW.")
OLD = '{"_why": "x", "indicators.note": {"times-21965": 3, "times-1": 2}}'
B = "tools/annotation_backlog.json"


PATHS = {"times-21965": P, "times-1": "puzzles/times/2001/times-1.json", "times-9": "puzzles/times/2001/times-9.json"}


def where(stems):
    return {s: PATHS[s] for s in stems if s in PATHS}


def backlog(old, new, extra=(), resolve=where):
    return v.decide([("M", B), *extra], lambda p: old, lambda p: new, resolve)


tight = '{"_why": "y", "indicators.note": {"times-21965": 1, "times-1": 2}}'
gone = '{"_why": "x", "indicators.note": {"times-1": 2}}'
expect("a tightened backlog with its puzzle", backlog(OLD, tight, [("M", P)]), "files")
expect("a dropped entry with its puzzle", backlog(OLD, gone, [("M", P)]), "files")
expect("a tightened backlog, puzzle unchanged", backlog(OLD, tight), "files")
assert backlog(OLD, tight)[1] == [P]
raised = backlog(OLD, OLD.replace('"times-1": 2', '"times-1": 5'), [("M", P)])
expect("a raised allowance", raised, "files")
assert raised[1] == [P, PATHS["times-1"]], raised
expect("a new entry", backlog(OLD, OLD.replace('"times-1": 2', '"times-1": 2, "times-9": 1')), "files")
expect("an allowance for a puzzle with no file", backlog(OLD, tight, resolve=lambda s: {}), "full", "times-21965")
expect("a new field", backlog(OLD, OLD[:-1] + ', "other": {}}', [("M", P)]), "full", "annotation_backlog.json")
expect("a backlog that is not json", backlog(OLD, "{", [("M", P)]), "full", "annotation_backlog.json")
T = "tools/data/blog_disagree/times-21.json"
ROWS = '{"times-21965/1-across": ["type", "a"], "times-1/2-down": ["type", "b"]}'


def rows(new, extra=()):
    return v.decide([("M", T), *extra], lambda p: ROWS, lambda p: new, where)


more = ROWS[:-1] + ', "times-21965/3-down": ["definition", "c"]}'
expect("an added row with its puzzle", rows(more, [("M", P)]), "files")
expect("an added row, puzzle unchanged", rows(more), "files")
assert rows(more)[1] == [P]
expect("a row removed", rows('{"times-1/2-down": ["type", "b"]}', [("M", P)]), "full", "times-21.json")
expect("a new shard with its puzzle", v.decide([("A", T), ("M", P)], lambda p: None, lambda p: more, where), "files")
TW = "tools/data/book_twins.json"
RN = "tools/data/renamed_ids.json"
expect("a twin dropped, renamed_ids row added (a renumbering)",
       v.decide([("M", TW), ("M", RN), ("A", P)], lambda p: '{"book-1": "t-1", "book-2": "t-2"}' if p == TW else '{"a": "b"}',
                lambda p: '{"book-2": "t-2"}' if p == TW else '{"a": "b", "c": "d"}', where), "files")
expect("a renamed_ids row changed", v.decide([("M", RN)], lambda p: '{"a": "b"}', lambda p: '{"a": "z"}'), "full", "renamed_ids.json")
expect("a table that is not json", rows("{", [("M", P)]), "full", "times-21.json")
expect("the authored clues",v.decide([("M", "tools/data/authored_A001_clues.json")]), "full", "authored_A001_clues.json")
expect("the workflow", v.decide([("M", ".github/workflows/pages.yml")]), "full", "pages.yml")
FLOW = "name: x\njobs:\n  build:\n    steps:\n      - run: a\n  # note\n  validate:\n    steps:\n      - run: check\n  deploy:\n    steps:\n      - run: d\n"
expect("a build-job edit of the workflow", v.decide([("M", ".github/workflows/pages.yml")], lambda p: FLOW, lambda p: FLOW.replace("run: a", "run: b")), "files")
expect("a deploy-job edit of the workflow", v.decide([("M", ".github/workflows/pages.yml")], lambda p: FLOW, lambda p: FLOW.replace("run: d", "run: e")), "files")
expect("a validate-job edit of the workflow", v.decide([("M", ".github/workflows/pages.yml")], lambda p: FLOW, lambda p: FLOW.replace("run: check", "run: other")), "full", "runs the check")
expect("a reached module with no old text", v.decide([("M", "tools/validate_annotations.py")]), "full", "old text")
expect("a comment in the validator", decide([("M", "tools/validate_annotations.py")], src + "\n# a comment\n"), "files")
expect("a new rule", decide([("M", "tools/validate_annotations.py")], src.replace("POOL_MIN = 200", "POOL_MIN = 7")),
       "full", "POOL_MIN")
# HEAD's POOL_MIN as if the base had it in a file of its own, now deleted.
for was, mode, why in ((200, "files", ""), (7, "full", "POOL_MIN")):
    expect(f"a definition moved between files, {was} before the move", v.decide(
        [("M", "tools/validate_annotations.py"), ("D", "tools/no_such_module.py")],
        lambda p, was=was: f"POOL_MIN = {was}\n" if p == "tools/no_such_module.py"
        else src.replace("POOL_MIN = 200", "from no_such_module import POOL_MIN")), mode, why)
expect("an added reached module", v.decide([("A", "tools/validate_annotations.py")]), "full")

# The reach leaves scan_crop out (v.UNREACHED), which is right only while validate_committed.scan_read, the one
# way into it, is asked of nothing but a clue that differs from HEAD's (the deploy checks HEAD).
assert "scan_crop" not in {m for m, _ in v.reached()}
import validate_committed as vc


def scan_reads(now):
    """The lights scan_read is asked about when an annotated OCR'd clue, "Pride goes first" at HEAD, reads `now`."""
    def entry(text):
        return {"number": 1, "direction": "across", "annotation": {}, "clue": {"text": text, "enumeration": "5"}}
    real = vc.committed_entries, vc.corrected_clue, vc.scan_read
    asked = []
    vc.committed_entries = lambda path: {"1-across": entry("Pride goes first")}
    vc.corrected_clue = lambda pid, eid: now
    vc.scan_read = lambda pid, eid: asked.append(eid) or True
    try:
        vc.check_clue_unchanged({"id": "x-1", "source": {"retrievedFrom": "newspaper"}, "entries": [entry(now)]},
                                Path("x"), [])
    finally:
        vc.committed_entries, vc.corrected_clue, vc.scan_read = real
    return asked


assert scan_reads("Pride goes first") == [], "scan_read asked of an unchanged clue"
assert scan_reads("Another clue altogether") == ["1-across"], "scan_read not asked of a changed clue"
print("test_validate_scope: scope ok")
# ci-part-end

# The pool prints what the serial run prints, on 500 puzzles spread evenly over the series, oldest to newest:
# every other one of them in each half. In CI what the serial run printed of the same files by the same code is kept
# (tests/_solved.py), and the pool runs every time; where the two differ the serial one is run again and has the word.
COMPARED, HALVES = 500, 2


def compared(half):
    files = sorted(glob.glob("puzzles/times/*/*.json"))
    if min(len(files), COMPARED) < COMPARED or COMPARED // HALVES <= int(re.search(r"^POOL_MIN = (\d+)$", src, re.M)[1]):
        sys.exit("test_validate_scope: too few puzzles to reach the pool")
    files = [files[i * len(files) // COMPARED] for i in range(half, COMPARED, HALVES)]
    listing = "\n".join(files) + "\n"

    def run(jobs):
        r = subprocess.run(["xargs", "python3", "tools/validate_annotations.py", "--deploy"],
                           input=listing, capture_output=True, text=True,
                           env={**os.environ, "VALIDATE_JOBS": jobs})
        return r.stdout + r.stderr

    folder, serial = os.environ.get("CT_SOLVED"), None
    if folder:
        asked = hashlib.sha256(repr((sys.version, code_reach.key("validate_annotations", {"main"}), files)).encode())
        for file in files:
            asked.update(hashlib.sha256(Path(file).read_bytes()).digest())
        kept = Path(folder) / f"{asked.hexdigest()}.json"
        try:
            serial = _solved._held(kept)["serial"]
        except (OSError, ValueError, KeyError, TypeError):
            pass  # these files by this code are new
    asked_before = serial
    if serial is None:
        # Side by side: the two runs read nothing of each other's.
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as both:
            serial, pool = [f.result() for f in [both.submit(run, "1"), both.submit(run, "2")]]
    else:
        pool = run("2")
        if serial != pool:
            serial = run("1")
        print(f"test_validate_scope: the serial run's lines {'are those kept' if serial == asked_before else 'were kept, and made again'}")
    if folder and serial == pool and serial != asked_before:
        _solved._keep(kept, {"serial": serial})
    if serial != pool:
        print("test_validate_scope: pool output differs from serial")
        print("\n".join(list(difflib.unified_diff(serial.splitlines(), pool.splitlines(),
                                                  "serial", "pool", lineterm=""))[:10]))
        sys.exit(1)
    if not serial:
        sys.exit("test_validate_scope: no output")
    print(f"test_validate_scope: the pool and the serial run print the same of {len(files)} puzzles")


# ci-part: 0
compared(0)
# ci-part-end
# ci-part: 1
compared(1)
# ci-part-end
print("test_validate_scope: all passed")
