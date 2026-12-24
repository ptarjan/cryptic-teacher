#!/usr/bin/env python3
# Does a test script cut in slices still run every case, each fenced one in exactly one slice?
#
#     python3 tests/test_slices.py
#
# tests/_slices.py (Python, `# ci-part` fences), tests/_slices.js (sections under `if (part())`) and
# tests/_slices.sh (sections under `if part K`) cut the long scripts; tests/test_ci_coverage.js holds the shards to running every slice. Here each script
# that is cut is cut as CI does it, and what the slices keep is held against the whole script.
import collections
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
import _slices

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f"\n    want {want}\n    got  {got}"))
    fails += not ok


def cut(source, n, deal=None):
    """What is wrong with `source` cut in n: a fenced statement, or a bare call of `deal`, that does not run in
    exactly one slice, any other that does not run in all, or one that a fence cuts through."""
    fences = _slices.fences(source.splitlines(True))
    whole = _slices.ast.parse(source).body
    runs = collections.Counter((s.lineno, s.col_offset) for i in range(n) for s in _slices.kept(source, i, n, deal=deal))
    wrong = []
    for s in whole:
        first = min([s.lineno] + [d.lineno for d in getattr(s, "decorator_list", [])])
        inside = [a <= first and s.end_lineno <= b for _, a, b in fences]
        if any(first < edge < s.end_lineno for _, a, b in fences for edge in (a, b)):
            wrong.append(f"line {s.lineno}: a fence cuts through it")
        elif runs[s.lineno, s.col_offset] != (1 if any(inside) or (deal and _slices.ast.unparse(s).startswith(deal + "(")) else n):
            wrong.append(f"line {s.lineno}: runs in {runs[s.lineno, s.col_offset]} of {n} slices")
    return wrong


sample = "a = 1\n# ci-part: 1\nb = 2\nc = 3\n# ci-part-end\n# ci-part: 5\nd = 4\n# ci-part-end\ne = 5\n"
check("a fenced case runs in one slice, whatever the number of slices", [[], [], []], [cut(sample, n) for n in (2, 3, 8)])
check("slice 1 of 3 runs part 1 and what is not fenced", [1, 3, 4, 9], [s.lineno for s in _slices.kept(sample, 1, 3)])
check("a fence through a statement is caught", ["line 1: a fence cuts through it"], cut("if a:\n    b\n# ci-part: 1\n    c\n# ci-part-end\n", 2)[:1])

bare = "a = check(0)\ncheck(1)\nb = 2\ncheck(2)\nif a:\n    check(3)\ncheck(4)\n# ci-part: 1\ncheck(5)\n# ci-part-end\n"
check("bare calls are dealt in runs, once each; one that binds, is nested or is fenced is not among them",
      [[1, 2, 3, 4, 5], [1, 3, 5, 7, 9], []],
      [*([s.lineno for s in _slices.kept(bare, i, 2, deal="check")] for i in (0, 1)), cut(bare, 2, "check")])

START = re.compile(r'^import _slices; _slices\.start\(__file__, globals\(\)(?:, slices=(\d+))?(?:, deal="(\w+)")?\)', re.M)
sliced = [(p, START.search(p.read_text(encoding="utf-8"))) for p in sorted(TESTS.glob("test_*.py"))]
sliced = [(p, int(m.group(1) or _slices.SLICES), m.group(2)) for p, m in sliced if m]
check("the queue's test is one of the scripts cut", True, "test_edition_queue.py" in [p.name for p, _, _ in sliced])
for p, n, deal in sliced:
    source = p.read_text(encoding="utf-8")
    check(f"{p.name} in {n}: every fenced case in one slice, the rest in all", [], cut(source, n, deal))
    used = {part % n for part, _, _ in _slices.fences(source.splitlines(True))}
    if used and not deal:   # every slice has its run of the dealt calls
        check(f"{p.name}: no slice of the {n} holds nothing of its own", set(range(n)), used)

# The JavaScript half: the turns the real helper hands out, for each script that asks it for them.
node = shutil.which("node")
if not node:
    check("node is here to run tests/_slices.js", True, False)
ASK = re.compile(r'require\("\./_slices\.js"\)\.parts\((\d+)\)')
for p in sorted(TESTS.glob("test_*.js")):
    source = p.read_text(encoding="utf-8")
    m = ASK.search(source)
    if not m or not node:
        continue
    n, sections = int(m.group(1)), len(re.findall(r"\bpart\(\)", source))
    # A loop's section takes a turn each time round, so more turns than sections: 40 covers any script here.
    code = ("const {parts} = require('./_slices.js'); const n = +process.argv[1]; const at = (spec) => { const p = parts(n, spec);"
            " return Array.from({length: 40}, () => p()); };"
            " console.log(JSON.stringify([at(''), ...Array.from({length: n}, (_, i) => at(i + '/' + n))]))")
    env = {k: v for k, v in os.environ.items() if k != "CI_SLICE"}
    out = json.loads(subprocess.run([node, "-e", code, str(n)], cwd=TESTS, env=env, text=True, capture_output=True, check=True).stdout)
    check(f"{p.name}: every section runs when it is not cut", [True] * 40, out[0])
    check(f"{p.name} in {n}: every section runs in exactly one slice", [1] * 40, [sum(turn) for turn in zip(*out[1:])])
    check(f"{p.name}: it has a section for each slice", True, sections >= n)
    loose = [i for i, line in enumerate(source.splitlines(), 1) if re.match(r"(check|assert)\(|\{$", line)]
    check(f"{p.name}: no check stands outside a section", [], loose)

# The shell half: which parts the real helper runs, and that every check of a script it cuts is in one.


def shell(code, spec=None):
    env = {k: v for k, v in os.environ.items() if k != "CI_SLICE"} | ({"CI_SLICE": spec} if spec else {})
    return subprocess.run(["bash", "-uc", ". ./_slices.sh; " + code], cwd=TESTS, env=env, text=True, capture_output=True)


def outside(source):
    """The lines that hold a check outside every `if part K; then` ... `fi  # part`, and the parts' numbers."""
    loose, numbers, within = [], [], False
    for i, line in enumerate(source.splitlines(), 1):
        opens = re.match(r"if part (\d+); then$", line)
        if opens:
            loose += [i] if within else []
            within = True
            numbers.append(int(opens.group(1)))
        elif line == "fi  # part":
            within = False
        elif re.search(r"(^|\s)check [^<\s]", line) and not within and not line.lstrip().startswith("#"):
            loose.append(i)
    return loose + (["the last part never ends"] if within else []), numbers


check("a shell check outside a part is caught", ([1], [0]), outside('check "a" 1 1\nif part 0; then\ncheck "b" 1 1\nfi  # part\n'))
check("an indented one is caught, and an indented comment is not one", ([2], []), outside('  # the check then fails\n  check "a" 1 1\n'))
check("a part with no number ends the script", 2, shell("parts 3; if part; then :; fi; echo on").returncode)
check("a slice of another count ends the script", 2, shell("parts 3; echo on", "0/4").returncode)
cut_shell = [(p, re.search(r"^parts (\d+)\b", p.read_text(encoding="utf-8"), re.M)) for p in sorted(TESTS.glob("test_*.sh"))]
cut_shell = [(p, int(m.group(1))) for p, m in cut_shell if m]
check("the Trove test is one of the shell scripts cut", True, "test_file_trove_puzzles.sh" in [p.name for p, _ in cut_shell])
for p, n in cut_shell:
    loose, numbers = outside(p.read_text(encoding="utf-8"))
    code = f"parts {n}; for k in {' '.join(map(str, numbers))}; do if part $k; then echo $k; fi; done"
    ran = lambda spec=None: [int(k) for k in shell(code, spec).stdout.split()]
    check(f"{p.name}: every check is in a part", [], loose)
    check(f"{p.name}: every part runs when it is not cut", numbers, ran())
    slices = [ran(f"{i}/{n}") for i in range(n)]
    check(f"{p.name} in {n}: every part runs in exactly one slice", sorted(numbers), sorted(k for s in slices for k in s))
    check(f"{p.name}: every slice has a part", True, all(slices))

if fails:
    sys.exit(f"{fails} failed")
print("ok")
