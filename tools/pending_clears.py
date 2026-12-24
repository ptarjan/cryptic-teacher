#!/usr/bin/env python3
"""Run the `clear` calls owed to pushed fixes for withdrawn puzzles, once each fix is proven.

The pending file holds one `<sha> <puzzle ids...>` line per fix. A line is run only when
both test workflows succeeded on one commit that contains the sha (a burn push runs
neither, and a cancelled run proves nothing), and the burn's tree has the sha too (it
would otherwise buy the run again without the fix). Then each id's `annotate` row is
cleared through tools/failed_inputs.py, held or not; `solve` rows are never touched.

    python3 tools/pending_clears.py --pending FILE --burn-tree DIR --ledger FILE [--dry-run]

or CT_PENDING_CLEARS, CT_BURN_TREE, FAILED_INPUTS_FILE. The burn tree is only read.

Writers append to the pending file with a bare `>>`, which no lock stops, so it is never
truncated or replaced: a finished id is overwritten with spaces where it stands, and a
finished line is left blank. Each id is blanked as soon as it is cleared, so a later run
cannot clear a failure recorded after that. A lock keeps two runs of this script apart.

Exit 0 when every ready clear worked (lines still waiting are not an error), 1 when a
clear or a run lookup failed, 2 when a path is missing or unreadable.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import json_merge
from git_ancestry import is_ancestor

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = {"fast-tests.yml": "Run the fast test scripts", "tests.yml": "Run the test scripts"}
RUNS = 100        # successful runs asked of each workflow
NEWEST = 10       # commits tried per question: master is linear, so an older green commit holds no more
TIMEOUT = 60      # seconds for one gh or git fetch call
SHA = re.compile(r"[0-9a-f]{7,40}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")   # never a flag: `--all` would clear everything


def green_shas(repo, workflow):
    """Commits of master where `workflow` succeeded, newest run first."""
    out = subprocess.run(["gh", "run", "list", "--workflow", workflow, "--branch", "master",
                          "--status", "success", "--limit", str(RUNS), "--json", "headSha,event,conclusion"],
                         cwd=repo, capture_output=True, text=True, timeout=TIMEOUT, check=False)
    if out.returncode:
        raise RuntimeError(f"gh run list {workflow}: {out.stderr.strip()[:300]}")
    # A pull request's run tests a merge commit, not the head it is listed under.
    return list(dict.fromkeys(r["headSha"] for r in json.loads(out.stdout)
                              if r["conclusion"] == "success" and r["event"] != "pull_request"))


def ci_unmet(repo, sha, green):
    """Why CI has not proven `sha`, or None."""
    def holds(commits):
        return any(is_ancestor(repo, sha, c) for c in commits[:NEWEST])

    fast, full = green.values()
    if holds([c for c in fast if c in set(full)]):
        return None
    missing = [f'"{WORKFLOWS[w]}"' for w, commits in green.items() if not holds(commits)]
    if missing:
        return f"no successful run of {' or '.join(missing)} contains it"
    return "the two test workflows have not both succeeded on one commit that contains it"


def clear(ledger, pid):
    """Clear one annotate row. True when failed_inputs.py did."""
    try:
        out = subprocess.run([sys.executable, str(ROOT / "tools" / "failed_inputs.py"), "clear", "annotate", pid],
                             env={**os.environ, "FAILED_INPUTS_FILE": str(ledger)},
                             capture_output=True, text=True, timeout=600, check=False)
    except subprocess.TimeoutExpired:
        print(f"    {pid}: clear timed out")
        return False
    if out.returncode:
        print(f"    {pid}: clear exited {out.returncode}: {out.stderr.strip()[-300:]}")
    return out.returncode == 0


def rows(ledger):
    """The ledger, read without writing it. A missing or damaged one raises: `clear` would
    call that a success and the pending line would be lost."""
    data = json.loads(Path(ledger).read_text())
    if not isinstance(data, dict) or not isinstance(data.get("annotate"), dict):
        raise ValueError("no annotate table")
    return data


def blank(pending, line, pid):
    """Overwrite `pid` in the pending file's `line` with spaces (the sha too once no id is
    left), moving no other byte. Returns the line as it now is, or None when it is gone."""
    with open(pending, "r+b") as f:
        offset = 0
        for held in f.read().splitlines(keepends=True):
            if held == line:
                break
            offset += len(held)
        else:
            return None
        new = re.sub(rb"(?<!\S)" + re.escape(pid.encode()) + rb"(?!\S)",
                     lambda m: b" " * len(m[0]), line, count=1)
        if len(new.split()) == 1:
            new = re.sub(rb"\S", b" ", new)
        os.pwrite(f.fileno(), new, offset)
    return new


def run_line(a, line, green):
    """Handle one line. False when a clear failed."""
    sha, *ids = line.decode(errors="replace").split()
    label = f"{sha} {' '.join(ids)}"
    if not (SHA.fullmatch(sha) and ids and all(ID.fullmatch(i) for i in ids)):
        print(f"{label}: kept, not a `<sha> <ids...>` line")
        return True
    unmet = [u for u in [
        ci_unmet(a.repo, sha, green) if green else "the CI runs could not be looked up",
        None if is_ancestor(a.burn_tree, sha, "HEAD") else "the burn tree does not have it yet",
    ] if u]
    if unmet:
        print(f"{label}: waiting: {'; '.join(unmet)}")
        return True
    print(f"{sha}: ready")
    ok = True
    for pid in ids:
        data = rows(a.ledger)
        row = data["annotate"].get(pid)
        note = ("was held" if row.get("hold") else "") if row else "no annotate row"
        if not row and pid in data.get("solve", {}):
            note += ", its solve row is left"
        note = f" ({note})" if note else ""
        if a.dry_run:
            print(f"    {pid}: would clear{note}")
        elif clear(a.ledger, pid):
            print(f"    {pid}: cleared{note}")
            line = blank(a.pending, line, pid)
            if line is None:
                print("    the line changed under this run; left as it is")
                break
        else:
            print(f"    {pid}: kept")
            ok = False
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pending", default=os.environ.get("CT_PENDING_CLEARS"), help="the pending file")
    ap.add_argument("--burn-tree", default=os.environ.get("CT_BURN_TREE"), help="the burn's live checkout")
    ap.add_argument("--ledger", default=os.environ.get("FAILED_INPUTS_FILE"), help="the failure ledger to clear")
    ap.add_argument("--repo", default=str(ROOT), help="checkout used for gh and CI ancestry (default: this one)")
    ap.add_argument("--dry-run", action="store_true", help="say what would be cleared; write nothing")
    a = ap.parse_args(argv)
    if not (a.pending and a.burn_tree and a.ledger):
        ap.error("--pending, --burn-tree and --ledger are all needed (or their environment variables)")
    with json_merge.locked(a.pending):
        try:
            lines = [x for x in Path(a.pending).read_bytes().splitlines(keepends=True) if x.strip()]
            if not lines:
                print("nothing pending")
                return 0
            rows(a.ledger)
            if not Path(a.burn_tree).is_dir():
                raise ValueError(f"{a.burn_tree} is not a directory")
        except (OSError, ValueError) as err:
            print(f"pending_clears: {err}", file=sys.stderr)
            return 2
        ok = True
        green = None
        try:
            # The green commits must be known here for ancestry to be answered.
            if subprocess.run(["git", "-C", a.repo, "fetch", "-q", "origin", "master"],
                              capture_output=True, timeout=TIMEOUT, check=False).returncode:
                print("pending_clears: fetch failed; a commit not yet here reads as unproven", file=sys.stderr)
            green = {w: green_shas(a.repo, w) for w in WORKFLOWS}
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as err:
            print(f"pending_clears: {err}", file=sys.stderr)
            ok = False
        for line in lines:
            ok &= run_line(a, line, green)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
