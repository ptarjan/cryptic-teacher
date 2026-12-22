"""Run one long test script as slices side by side, every assertion still run.

A script that waits in real time (processes, TERMs, re-execs) opts in with, right at its top,

    import _slices; _slices.start(__file__, globals())

and fences the self-contained clusters of its top-level code with comment lines

    # ci-part: 1
    ...statements...
    # ci-part-end

Run plain, it starts SLICES copies of itself (or `slices=`) (CI_SLICE=i/n), prints each one's output whole and
exits with the worst status. A copy with CI_SLICE=i/n runs the whole script except the fenced
parts whose number is not i (mod n): part 1 runs only in slice 1, part 2 only in slice 2, and
slice 0 runs every unfenced statement alone. Unfenced code runs in every slice, so a fenced
part must bind nothing, and leave no state, that later unfenced code reads.

A script whose top level is a long run of bare `check(...)` calls can have those dealt too:
`_slices.start(__file__, globals(), slices=2, deal="check")`. Such a call binds nothing, so each one that no
fence holds runs in one slice only: the first run of them, by length of file, in slice 0, the next in slice 1.
Everything else unfenced still runs in every slice. Such a call may leave nothing that a later one reads.
"""
import ast
import os
import re
import subprocess
import sys
import threading
import time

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


def kept(source, i, n, path="<script>", deal=None):
    """The top-level statements of `source` that slice i of n runs: every unfenced one, and the
    fenced ones whose part falls to it; of the bare calls of `deal` that no fence holds, its own run of them."""
    held = fences(source.splitlines(True))
    skip = [(a, b) for part, a, b in held if part % n != i]
    body = ast.parse(source, path).body
    dealt = [s for s in body if deal and isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
             and isinstance(s.value.func, ast.Name) and s.value.func.id == deal
             and not any(a <= s.lineno <= b for _, a, b in held)]
    others = {s.lineno for k, s in enumerate(dealt) if k * n // len(dealt) != i}
    return [s for s in body if s.lineno not in others and not any(a <= s.lineno <= b for a, b in skip)]


def start(path, namespace, slices=SLICES, deal=None):
    if namespace.get("_CI_SLICED"):
        return  # the script's own copy of the call, run again inside the slice
    spec = os.environ.get("CI_SLICE", "")
    if not spec:
        began = time.monotonic()
        procs = [subprocess.Popen([sys.executable, "-u", path], env={**os.environ, "CI_SLICE": f"{i}/{slices}"},
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
                 for i in range(slices)]
        worst, outs = 0, [None] * slices

        def drain(i):  # every slice's pipe is read as it fills, and its own end is timed
            outs[i] = (procs[i].communicate()[0], time.monotonic() - began)
        readers = [threading.Thread(target=drain, args=(i,)) for i in range(slices)]
        for t in readers:
            t.start()
        for t in readers:
            t.join()
        for i, proc in enumerate(procs):
            out = outs[i][0]
            print(f"===== slice {i}/{slices} (exit {proc.returncode})")
            print(out, end="")
            worst = max(worst, proc.returncode)
        # The runner keeps the last 20,000 characters of a script's output: each slice's seconds and where
        # it waited go last, so a log shows every slice's, not only the final one's.
        for i, (out, secs) in enumerate(outs):
            print(f"===== slice {i}/{slices}: ended {secs:.0f}s in")
            lines = out.splitlines()
            if "slowest stretches before a check (s):" in lines:
                at = lines.index("slowest stretches before a check (s):")
                print("\n".join(lines[at:at + 43]))
        sys.exit(worst)
    i, n = (int(x) for x in spec.split("/"))
    source = open(path, encoding="utf-8").read()
    tree = ast.Module(kept(source, i, n, path, deal), [])
    namespace["_CI_SLICED"] = True
    exec(compile(tree, path, "exec"), namespace)
    sys.exit(0)
