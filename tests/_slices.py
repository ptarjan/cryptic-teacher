"""Run one long test script as slices side by side, every assertion still run.

A script that waits in real time (processes, TERMs, re-execs) opts in with, right at its top,

    import _slices; _slices.start(__file__, globals())

and fences the self-contained clusters of its top-level code with comment lines

    # ci-part: 1
    ...statements...
    # ci-part-end

Run plain, it starts SLICES copies of itself (CI_SLICE=i/n), prints each one's output whole and
exits with the worst status. A copy with CI_SLICE=i/n runs the whole script except the fenced
parts whose number is not i (mod n): part 1 runs only in slice 1, part 2 only in slice 2, and
slice 0 runs every unfenced statement alone. Unfenced code runs in every slice, so a fenced
part must bind nothing, and leave no state, that later unfenced code reads.
"""
import ast
import os
import re
import subprocess
import sys

SLICES = 3


def fences(lines):
    """[(part, first line, last line)] of the `# ci-part: K` ... `# ci-part-end` fences."""
    out, open_ = [], None
    for no, text in enumerate(lines, 1):
        m = re.fullmatch(r"# ci-part: (\d+)\s*", text.rstrip("\n"))
        if m:
            assert open_ is None, f"ci-part fence opened twice at line {no}"
            open_ = (int(m.group(1)), no)
        elif text.startswith("# ci-part-end"):
            assert open_ is not None, f"ci-part-end without a fence at line {no}"
            out.append((open_[0], open_[1], no))
            open_ = None
    assert open_ is None, "a ci-part fence is never closed"
    return out


def start(path, namespace):
    if namespace.get("_CI_SLICED"):
        return  # the script's own copy of the call, run again inside the slice
    spec = os.environ.get("CI_SLICE", "")
    if not spec:
        procs = [subprocess.Popen([sys.executable, "-u", path], env={**os.environ, "CI_SLICE": f"{i}/{SLICES}"},
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
                 for i in range(SLICES)]
        worst = 0
        for i, proc in enumerate(procs):
            out = proc.communicate()[0]
            print(f"===== slice {i}/{SLICES} (exit {proc.returncode})")
            print(out, end="")
            worst = max(worst, proc.returncode)
        sys.exit(worst)
    i, n = (int(x) for x in spec.split("/"))
    source = open(path, encoding="utf-8").read()
    skip = [(a, b) for part, a, b in fences(source.splitlines(True)) if part % n != i]
    tree = ast.parse(source, path)
    tree.body = [s for s in tree.body if not any(a <= s.lineno <= b for a, b in skip)]
    namespace["_CI_SLICED"] = True
    exec(compile(tree, path, "exec"), namespace)
    sys.exit(0)
