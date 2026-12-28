#!/usr/bin/env python3
"""What the hint burn asks of the repository about each puzzle it may queue, answered on a GitHub runner.

    tools/burn_facts.py make FILE      # on the runner (.github/workflows/burn-facts.yml): judge them all, off this tree
    tools/burn_facts.py publish FILE   # push it as the one commit of the branch burn-facts
    tools/burn_facts.py fetch          # at home: the newest one, into the cloud's state folder

A pick for the cloud (cloud_burn.py) read hundreds of puzzle files and the whole clue index at home: 426 MB and half an
hour of a busy disk on 2026-12-27, while ten of the fourteen batches it could fill stood empty. All of that is the
repository's, so a runner that has nothing else to do reads it, and home looks up the answers.

The file is gzipped lines: {"commit", "at"}, then "ID<TAB>{...}" for every puzzle a queue could hold (candidates), so
that home parses only the ids it asks for. A fact is of one version of the puzzle, its `blob`: load() leaves out one
that master has changed since, and the next file has it. What the runner cannot know is no part of a fact and is asked
at home: the ledgers, leases, fills and blog posts kept there, and whether a page picture is on the share.
"""
import gzip
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BRANCH, FILE = "burn-facts", "facts.jsonl.gz"
#: Facts older than this are not gone by: the workflow is down, and home reads the puzzles itself.
OLD_S = 5400
#: Puzzles a worker of the runner judges at a time.
PART = 200
#: What launch_checks says that is no fact of the repository's alone: home asks these itself.
HOMES = ("path", "held", "nightly")


def _git(*args, data=None):
    return subprocess.run(["git", "-C", str(REPO), *args], input=data, capture_output=True, text=True, check=True).stdout


# --- on the runner --------------------------------------------------------------

def candidates():
    """{id: its index row} of every puzzle the burn's queue could hold, its rows as the tree is now: those with a clue
    to hint or on the redo list, and those held as their clues alone."""
    import index_store
    import prereset_plan as plan
    from puzzle_write import clue_index
    rows = plan.rejudged(plan.fresh_rows(index_store.listed_rows(plan.INDEX)))
    held = plan.clues_only_rows({r["id"] for r in rows}, index=clue_index(edits=False))
    return {r["id"]: r for r in [*(r for r in plan.queueable(rows) if not plan.row_hold(r)), *held]}


def judge(pids):
    """{id: fact} for `pids`, without the row. One that does not read has none."""
    import annotate_check
    import apply_solution
    import clue_bag
    import clues_only
    import cloud_burn
    import edition_commit
    import launch_checks
    import prereset_plan
    import provenance
    import puzzle_paths
    import scan_crop
    from puzzle_io import read_puzzle_file
    refused, out = {}, {}
    for pid, kind, _ in launch_checks.lines_for(pids):
        if kind not in HOMES:
            refused.setdefault(pid, []).append(kind)
    for pid in pids:
        try:
            path = puzzle_paths.find_listed(pid)
            if path is None:
                path = clues_only.find(pid)
                fact = {"solves": True, "record": bool(clues_only.from_the_record(clues_only.read(pid)))}
            else:
                puzzle = read_puzzle_file(path)
                fact = {"solves": prereset_plan.unsolved(pid), "due": clue_bag.due_clues(puzzle),
                        "partial": bool(provenance.model_partial(puzzle)), "blank": bool(apply_solution.reopened_lights(puzzle)), "done": bool(annotate_check.nothing_due_id(pid)),
                        "page_unasked": cloud_burn.page_unasked(puzzle),
                        "scan": bool(edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle))}
            out[pid] = {"path": str(Path(path).resolve().relative_to(REPO)), "refused": refused.get(pid, []), **fact}
        except cloud_burn.UNREAD as err:
            print(f"facts: {pid} is not judged: {err!r}", file=sys.stderr)
    return out


def make(path):
    """Write the facts of this tree to `path`. How many."""
    from concurrent.futures import ProcessPoolExecutor
    began = time.time()
    rows = candidates()
    print(f"facts: {len(rows)} puzzles to judge after {time.time() - began:.0f}s", file=sys.stderr, flush=True)
    ids, facts = sorted(rows), {}
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        for part in pool.map(judge, [ids[i:i + PART] for i in range(0, len(ids), PART)]):
            facts.update(part)
    blobs = {}
    for line in _git("ls-tree", "-r", "--format=%(objectname) %(path)", "HEAD", "--", "puzzles", "clues_only").splitlines():
        blob, _, name = line.partition(" ")
        blobs[name] = blob
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"commit": _git("rev-parse", "HEAD").strip(), "at": int(began)}) + "\n")
        for pid, fact in facts.items():
            if fact["path"] in blobs:
                f.write(f"{pid}\t{json.dumps({**fact, 'blob': blobs[fact['path']], 'row': rows[pid]}, separators=(',', ':'))}\n")
    print(f"facts: {len(facts)} of {len(rows)} puzzles judged in {time.time() - began:.0f}s, "
          f"{os.path.getsize(path) / 1e6:.1f} MB", file=sys.stderr, flush=True)
    return len(facts)


def publish(path):
    """Push `path` as the branch's one commit, which has no parent: only the newest is wanted."""
    blob = _git("hash-object", "-w", str(Path(path).resolve())).strip()
    tree = _git("mktree", data=f"100644 blob {blob}\t{FILE}\n").strip()
    commit = _git("commit-tree", tree, "-m", "What the hint burn asks of each puzzle").strip()
    _git("push", "-q", "--no-verify", "--force", "origin", f"{commit}:refs/heads/{BRANCH}")


# --- at home --------------------------------------------------------------------

def _kept():
    import cloud_burn
    return cloud_burn.root() / FILE


def fetch():
    """Bring the newest facts here when these are not they. Over HTTP by the commit's name, so that no git object of
    them stays in the clone."""
    said = _git("ls-remote", "origin", f"refs/heads/{BRANCH}").split()
    kept, name = _kept(), _kept().with_name("facts.commit")
    if not said or (kept.exists() and name.exists() and name.read_text() == said[0]):
        return
    slug = "/".join(_git("remote", "get-url", "origin").strip().removesuffix(".git").replace(":", "/").split("/")[-2:])
    with urllib.request.urlopen(f"https://raw.githubusercontent.com/{slug}/{said[0]}/{FILE}", timeout=60) as r:
        data = r.read()
    part = kept.with_name(f"{FILE}.{os.getpid()}.part")
    part.write_bytes(data)
    part.replace(kept)
    name.write_text(said[0])


def load(ids, now=None):
    """{id: fact} for those of `ids` judged on the version master has, or None when there are no facts to go by."""
    wanted, facts = set(ids), {}
    try:
        with gzip.open(_kept(), "rt", encoding="utf-8") as f:
            if (now or time.time()) - json.loads(f.readline())["at"] > OLD_S:
                return None
            for line in f:
                pid, _, fact = line.partition("\t")
                if pid in wanted:
                    facts[pid] = json.loads(fact)
        said = _git("cat-file", "--batch-check=%(objectname)",
                    data="".join(f"origin/master:{f['path']}\n" for f in facts.values())).splitlines()
    except (OSError, EOFError, ValueError, KeyError, subprocess.CalledProcessError) as err:
        print(f"facts: none to go by: {err!r}", file=sys.stderr)
        return None
    return {pid: f for (pid, f), blob in zip(facts.items(), said, strict=True) if blob == f["blob"]}


def main(argv):
    if len(argv) == 2 and argv[0] == "make":
        return 0 if make(argv[1]) else 1
    if len(argv) == 2 and argv[0] == "publish":
        publish(argv[1])
        return 0
    if argv == ["fetch"]:
        fetch()
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
