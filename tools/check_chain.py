#!/usr/bin/env python3
"""One puzzle's back-to-back checks (tools/puzzle_worker.sh) in one Python start.

    python3 tools/check_chain.py fill DIR ID FILL MODEL EFFORT LOG SESSION [--by MODEL]
    python3 tools/check_chain.py finish DIR ID [--asked FILE] [--no-validate] [--no-loss] [--no-reread]

`fill` is apply_solution --fill, solve_misses keep-log, annotate_check; `finish` is validate_annotations,
second_look, check_annotation_loss, annotate_check --reread. Each step is the same command, run as the program in
a fork of this process: what they import is loaded once, and nothing a step does in memory reaches the next. A step
runs only where the worker would run it (the conditions below); the first that would not ends the chain.

A step's exit status, output and command line are left in DIR (<step>.rc, .out, .err, .argv) for the worker's
worker_check, which runs for itself any step that is not there. If a file read while loading the modules has
changed since, the step is started as a new Python instead (changed()).
"""
import regex_cache  # before the heavy imports: their patterns come compiled
import builtins
import contextlib
import gc
import importlib
import importlib.util
import os
import sys
import types
from pathlib import Path

import check_slot

TOOLS = Path(__file__).resolve().parent
PREAMBLE_LEFT = "left to the preamble's reading:"   # apply_solution.UNREAD_NOTE's opening, as the worker greps it

_opened = set()
_watching = False
_loaded = {}   # {path: stamp} of every file read while loading, as first seen


def _hook(event, args):
    if _watching and event == "open" and isinstance(args[0], str):
        _opened.add(os.path.abspath(args[0]))


def stamp(path):
    try:
        s = os.stat(path)
    except OSError:
        return None
    return s.st_mtime_ns, s.st_size, s.st_ino


def load(module):
    """Import `module` here, so that this step and the later ones start with it, and note what that read."""
    global _watching
    _watching = True
    # A module that does not load is the step's own failure to report, in the child.
    with contextlib.suppress(BaseException):
        importlib.import_module(module)
    _watching = False
    # The caches (compiled patterns, built tables) are rebuilt from the files that are watched.
    caches = os.path.join(os.path.expanduser("~"), ".cache") + os.sep
    lean = os.path.dirname(regex_cache.path()) + os.sep
    files = _opened | {m.__file__ for m in list(sys.modules.values())
                       if getattr(m, "__file__", None) and m.__file__.startswith(str(TOOLS) + os.sep)}
    for path in files:
        if not path.startswith((caches, lean)) and path not in _loaded:
            _loaded[path] = stamp(path)
    _opened.clear()


def changed():
    """The files read while loading that are not as they were: a step must then read them afresh."""
    return [p for p, was in _loaded.items() if stamp(p) != was]


def become(argv):
    """Run `argv` (["tools/x.py", ...]) as `python3 argv` would, in this forked child. Ends by SystemExit."""
    module = Path(argv[0]).stem
    if changed():
        os.execv(sys.executable, [sys.executable, *argv])
    sys.argv = list(argv)
    check_slot.PARENT = os.getppid()
    check_slot.as_program()
    spec = importlib.util.find_spec(module)
    code = spec.loader.get_code(module)
    main = types.ModuleType("__main__")
    main.__dict__.update(__file__=spec.origin, __builtins__=builtins, __loader__=spec.loader)
    sys.modules["__main__"] = main
    try:
        exec(code, main.__dict__)
    except SystemExit:
        raise
    except Exception as e:   # the traceback a program's own would be, without this file's frames
        sys.excepthook(type(e), e, e.__traceback__.tb_next)
        sys.exit(1)
    sys.exit(0)


def run(folder, name, argv, capture, env=None):
    """One step in a fork, its result left in `folder`; its exit status as a shell would say it.

    capture: "merged" (the caller sends 2>&1), "out" (the caller drops stderr), "split", or "direct" (the caller
    takes neither, and nothing is between this step and the step before: it writes straight out)."""
    load(Path(argv[0]).stem)
    out, err = folder / f"{name}.out", folder / f"{name}.err"
    (folder / f"{name}.argv").write_text(" ".join(argv), encoding="utf-8")
    out.write_bytes(b"")
    err.write_bytes(b"")
    sys.stdout.flush()
    sys.stderr.flush()
    gc.freeze()   # a child's collections leave the shared pages shared
    child = os.fork()
    if child == 0:
        if capture != "direct":
            with open(out, "wb") as o:
                os.dup2(o.fileno(), 1)
            if capture == "merged":
                os.dup2(1, 2)   # one file offset, as 2>&1 gives: neither writes over the other
            else:
                with open(os.devnull if capture == "out" else err, "wb") as e:
                    os.dup2(e.fileno(), 2)
            sys.stdout.reconfigure(line_buffering=False)
        os.environ.update(env or {})
        become(argv)
    status = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
    status = status if status >= 0 else 128 - status
    (folder / f"{name}.rc").write_text(f"{status}\n", encoding="utf-8")
    return status


def lines(folder, name):
    return (folder / f"{name}.out").read_text(encoding="utf-8", errors="replace").split("\n")


def fill(folder, pid, fill_path, model, effort, log, session, *by):
    """worker_apply: the applier's check of the run's fill, then its hints."""
    if run(folder, "apply", ["tools/apply_solution.py", pid, "--fill", fill_path, "--model", model,
                             "--effort", effort, "--no-reindex"], "merged"):
        return
    run(folder, "keep-log", ["tools/solve_misses.py", "keep-log", pid, log], "direct")
    if any(line.startswith(PREAMBLE_LEFT) for line in lines(folder, "apply")):
        return
    run(folder, "by", ["tools/annotate_check.py", pid, *by], "merged", {"CLAUDE_CODE_SESSION_ID": session})


def finish(folder, pid, *options):
    """_worker_finish for a puzzle that validates: the check, the second look, the loss check, the re-read."""
    options = list(options)
    asked = []
    if "--asked" in options:
        at = options.index("--asked")
        asked = options[at:at + 2]
        del options[at:at + 2]
    if "--no-validate" not in options and run(folder, "validate", ["tools/validate_annotations.py", pid], "merged"):
        return
    run(folder, "look", ["tools/second_look.py", pid, *asked], "out")
    if any(line.startswith("flagged: ") and line[len("flagged: "):] for line in lines(folder, "look")):
        return   # the worker reopens those lights first
    if "--no-loss" not in options and run(folder, "loss", ["tools/check_annotation_loss.py", pid], "merged"):
        return   # the worker alerts first
    if "--no-reread" not in options:
        run(folder, "reread", ["tools/annotate_check.py", "--reread", pid], "split")


def main(argv):
    if len(argv) < 3 or argv[0] not in ("fill", "finish"):
        print(__doc__)
        return 2
    sys.addaudithook(_hook)
    {"fill": fill, "finish": finish}[argv[0]](Path(argv[1]), *argv[2:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
