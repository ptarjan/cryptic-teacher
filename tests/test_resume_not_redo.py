#!/usr/bin/env python3
"""Pins the two fixes for burn waste found in the 10-16 audit of .prereset.log.

1. A transient failure (drop_failed) and a cut-off validation-fix run keep their
   conversation, so the next start resumes it instead of buying it fresh.
2. The field and blog backfill prompts carry the shape exception, so the run
   rewrites the clues the view lists as `flagged` and the shape tier does not
   redo the puzzle.

    python3 tests/test_resume_not_redo.py
"""
import _path  # puts tools/ on sys.path
import os
import re
import subprocess
import tempfile
from pathlib import Path

import backfill_fields

TOOLS = Path(__file__).resolve().parent.parent / "tools"
burn = (TOOLS / "prereset_backfill.sh").read_text()


def fn(text, name):
    m = re.search(rf"^{name}\(\) \{{.*?^\}}", text, re.S | re.M)
    assert m, name
    return m.group(0)


ID = f"resume-test-{os.getpid()}"   # no puzzle's: the functions keep files under /tmp named by it


def shell(functions, script, **env):
    """The lines `script` notes (note WORDS...), run with the burn's `functions` and stubs that note each call."""
    with tempfile.TemporaryDirectory() as tmp:
        stubs = "\n".join(f'{name}() {{ note {name} "$@"; {then}; }}' for name, then in (
            ("worker_forget", ":"), ("worker_clean", ":"), ("discard_puzzle", ":"), ("worker_failed", ":"),
            ("worker_finish", 'note keep "${WORKER_KEEP_CUTOFF_FIX:-}"; return "$RC"')))
        done = subprocess.run(["bash", "-c", f"""
note() {{ echo "$*" >> {tmp}/noted; }}
RUNS={tmp} DRY_RUN=0 WAVE_WHAT=Annotate EXHAUSTED=99 at=0 queue=() WAVE_FAILED_IDS=()
declare -A POOL_RUNS POOL_LANDING
{stubs}
worker_bag_ids() {{ echo {ID}; }}
pool_what() {{ echo Annotate; }}
""" + "\n".join(fn(burn, f) for f in functions) + "\n" + script], cwd=tmp, capture_output=True, text=True, timeout=60,
                              env={**os.environ, "HOME": tmp, "RC": "0", **env})
        noted = Path(tmp, "noted")
        return [line.replace(f"{tmp}/", "") for line in noted.read_text().splitlines()] if noted.exists() else done.stderr


def dropped(rc):
    """What drop_failed does with a failed run whose record tools/failed_inputs.py answers with `rc`."""
    return shell(["drop_failed"], f'python3() {{ return {rc}; }}\nWAVE_FAILED_IDS=({ID})\ndrop_failed')


# A transient record (exit 3) keeps the session; any other forgets it.
assert dropped(3) == [f"discard_puzzle {ID}"], dropped(3)
assert dropped(0) == [f"worker_forget {ID}.sid", f"discard_puzzle {ID}", f"worker_clean {ID}"], dropped(0)

# Both ways to land a run, in the pool's shell and in a landing: a cut-off fix run (3) is asked to keep its conversation
# and the puzzle fails the wave, to be resumed; a run that landed is neither.
LANDING = ["finish_puzzle", "finished_puzzle"]
WAYS = {"commit_puzzle": (["commit_puzzle"], f"commit_puzzle {ID} Annotate"),
        "a landing": (["pool_land_job", "pool_landed"],
                      f"pool_land_job {ID} Annotate ok; POOL_RUNS[1]={ID} POOL_LANDING[1]=ok; pool_landed 1")}
for way, (functions, run) in WAYS.items():
    for rc, after in (("3", [f"worker_failed {ID} Annotate /tmp/ct-prereset-{ID}.resume {ID}.sid", f"failed {ID}"]), ("0", ["failed"])):
        got = shell(LANDING + functions, run + '\nnote failed "${WAVE_FAILED_IDS[@]}"', RC=rc)
        assert got == [f"worker_finish {ID} Annotate {ID}.sid /tmp/ct-prereset-{ID}.txt", "keep 1", *after], (way, rc, got)


def finished(rc):
    """What the worker's own worker_finish does with the conversation when its checks end with `rc`, and what it returns."""
    return shell([], f"""unset -f worker_finish
. "{TOOLS}/puzzle_worker.sh"
_worker_finish() {{ return {rc}; }}
worker_forget() {{ note forget "$@"; }}
worker_clean() {{ note clean "$@"; }}
worker_finish {ID} Annotate "$RUNS/{ID}.sid" log
note rc $?""")


assert finished(3) == ["rc 3"], finished(3)
for rc in (0, 1):
    assert finished(rc) == [f"forget {ID}.sid", f"clean {ID}", f"rc {rc}"], finished(rc)

# Every "change nothing else" backfill prompt carries the shape exception.
exc = re.search(r'^SHAPE_EXCEPTION="(.*)"$', burn, re.M)
assert exc and "flagged" in exc.group(1) and "annotate_check.py --view" in exc.group(1)
assert " EXCEPTION" in backfill_fields.prompt("features", " EXCEPTION")[1]
for marker in ("has clues whose definition, type or building blocks disagree",):
    line = next(l for l in burn.splitlines() if marker in l)
    assert "$SHAPE_EXCEPTION" in line, marker
print("resume not redo: all checks passed")
