#!/usr/bin/env python3
"""What the hint burn asks of the repository about each puzzle it may queue, answered on a GitHub runner.

    tools/burn_facts.py make FILE      # on the runner (.github/workflows/burn-facts.yml): judge them all, off this tree
    tools/burn_facts.py publish FILE   # push it as the one commit of the branch burn-facts
    tools/burn_facts.py fetch          # at home: the newest one, into the cloud's state folder
    tools/burn_facts.py fresh          # exit 0 when the newest one is new enough for a re-plan about to start
    tools/burn_facts.py waits          # exit 0 when it is not, and the next is to be waited for (SILENT_S)

A pick for the cloud (cloud_burn.py) read hundreds of puzzle files and the whole clue index at home: 426 MB and half an
hour of a busy disk on 2026-12-27, while ten of the fourteen batches it could fill stood empty. All of that is the
repository's, so a runner that has nothing else to do reads it, and home looks up the answers.

The burn's re-plan reads nothing else either (prereset_plan.replan, at_hand): it took 712 MB here to read what the file
says, and the reader of changed puzzles beside it 993 MB. So the first line also has, as "whole", what is made of every
puzzle there is (whole).

The file is gzipped lines: {"commit", "at", "whole"}, then "ID<TAB>{...}" for every puzzle a queue could hold (candidates), so
that home parses only the ids it asks for. A fact is of one version of the puzzle, its `blob`: load() leaves out one
that master has changed since, and the next file has it. What the runner cannot know is no part of a fact and is asked
at home: the ledgers, leases and fills kept there, and whether a page picture is on the share. The cached blog posts are
on both: the runner files the answers they give before it judges (tools/file_posts.sh), and a fact says, as "post", whether
one it has still gives some, which home then files.
"""
import contextlib
import functools
import gzip
import json
import os
import shutil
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
#: What a re-plan about to start may still wait before it reads the file.
START_S = 900
#: With the facts old, home waits for the runner's next file and reads no puzzle for them (a re-plan's read was 700 MB),
#: unless the newest is older than this.
SILENT_S = 6 * 3600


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
    return {r["id"]: r for r in [*(r for r in plan.queueable(rows) if not plan.row_hold(r)), *held]}, rows + held


def whole(rows, ids):
    """({what the queue's order asks of every puzzle, not of those in it}, {id: its part of the indicator cover}):
    `rows` is every puzzle's, `ids` those judged."""
    import indicator_cover
    import prereset_plan as plan

    def tried(what, fn, empty):
        """The order can do without either, and without this file there is no plan at all."""
        try:
            return fn()
        except Exception as err:
            print(f"::warning::facts: no {what} this time: {err!r}", flush=True)
            return empty
    unlinked, pairs = tried("indicator cover", lambda: indicator_cover.judged_pairs(ids), ([], {}))
    left = {}
    for r in rows:
        if not r["annotated"] and (why := plan.row_hold(r)):
            left.setdefault(why, []).append(r["id"])
    # Hinted whole, with an answer no solve is asked for: no queue holds it, and its pile still counts it.
    blank = [r["id"] for r in rows if r["annotated"] and not r.get("hasSolutions") and not r.get("modelPartial")
             and not plan.hinted_unsolved(r)]
    return {"priority": plan.priority_ids(rows), "oldest": plan.oldest_ids(rows), "unlinked": unlinked, "left": left, "blank": blank,
            "wanted": sorted(tried("showcase", lambda: plan.showcase_wanted(plan.INDEX), ()))}, pairs


def settle_copies(pid, fact, rows, ids):
    """Put in `fact` which held puzzles make `pid` a copy no cold solve is paid for (prereset_plan.without_copies), of
    those `like` it: "like_of", one that has answers or hints, or is no row, and before it in "like" those that do only
    while they are to be solved themselves, which is home's to say. `rows`: {id: row} of all, `ids`: those judged."""
    maybe = []
    for other in fact.pop("like", ()):
        row = rows.get(other)
        if row is None or row.get("hasSolutions") or row.get("annotated") or row.get("modelPartial"):
            fact["like_of"] = other
            break
        if other in ids:
            maybe.append(other)
    if maybe:
        fact["like"] = maybe


def post_gives(puzzle):
    """Whether a cached blog post gives answers `puzzle` lacks, or None when no post of it is here: home may have one."""
    import apply_blog_answers
    import media_manifest
    if (puzzle["id"].rsplit("-", 1)[0] not in apply_blog_answers.CACHE_SERIES
            or not media_manifest.path("posts-fifteensquared").exists()
            or not apply_blog_answers.cache_records(puzzle)):
        return None
    return apply_blog_answers.would_file(puzzle)


def judge(pids, posts=False):
    """{id: fact} for `pids`, without the row. One that does not read has none. With `posts` the cached blog posts are
    opened too, for those a solve is wanted of."""
    import annotate_check
    import apply_solution
    import clue_bag
    import clue_cutoff
    import clues_only
    import cloud_burn
    import edition_commit
    import launch_checks
    import prereset_plan
    import provenance
    import puzzle_paths
    import scan_crop
    import solutions_wanted
    from puzzle_io import blank_lights_asked_again, read_puzzle_file
    from puzzle_write import clue_index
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
                        "scan": bool(edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle)),
                        "again": blank_lights_asked_again(puzzle), "apart": prereset_plan.stands_apart(puzzle),
                        "reread": prereset_plan.reread_can_change(puzzle), "counts": solutions_wanted.answered_count(pid)}
                if cut := clue_cutoff.judged_row(puzzle):
                    fact["cut"] = cut
                if not fact["partial"] and not all(e.get("solution") for e in puzzle["entries"]):
                    fact["like"] = clues_only.like(puzzle, clue_index(edits=False))
                if posts and fact["solves"] and (gives := post_gives(puzzle)) is not None:
                    fact["post"] = gives
            out[pid] = {"path": str(Path(path).resolve().relative_to(REPO)), "refused": refused.get(pid, []), **fact}
        except cloud_burn.UNREAD as err:
            print(f"facts: {pid} is not judged: {err!r}", file=sys.stderr)
    return out


def make(path):
    """Write the facts of this tree to `path`. How many."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    began = time.time()
    rows, every = candidates()
    print(f"facts: {len(rows)} puzzles to judge after {time.time() - began:.0f}s", file=sys.stderr, flush=True)
    ids, facts = sorted(rows), {}
    # Spawned: a forked one would share this process's hold on the clue store.
    with ProcessPoolExecutor(os.cpu_count(), mp_context=multiprocessing.get_context("spawn")) as pool:
        for part in pool.map(functools.partial(judge, posts=True), [ids[i:i + PART] for i in range(0, len(ids), PART)]):
            facts.update(part)
    print(f"facts: judged after {time.time() - began:.0f}s", file=sys.stderr, flush=True)
    lists, pairs = whole(every, ids)
    lists["unread"] = sorted(set(ids) - set(facts))
    by_id = {r["id"]: r for r in every}
    for pid, fact in facts.items():
        settle_copies(pid, fact, by_id, rows)
        fact.update(pairs.get(pid, {}))
    blobs = {}
    for line in _git("ls-tree", "-r", "--format=%(objectname) %(path)", "HEAD", "--", "puzzles", "clues_only").splitlines():
        blob, _, name = line.partition(" ")
        blobs[name] = blob
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"commit": _git("rev-parse", "HEAD").strip(), "at": int(began), "whole": lists}) + "\n")
        for pid, fact in facts.items():
            if fact["path"] in blobs:
                f.write(f"{pid}\t{json.dumps({**fact, 'blob': blobs[fact['path']], 'row': rows[pid]}, separators=(',', ':'))}\n")
    print(f"facts: {len(facts)} of {len(rows)} puzzles judged in {time.time() - began:.0f}s, "
          f"{os.path.getsize(path) / 1e6:.1f} MB", file=sys.stderr, flush=True)
    return len(facts)


def room():
    """What this machine has left, for the commit's message: GitHub keeps no log of a runner it lost."""
    free = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:"))
    return f"Free on the runner: {free // 1024} MB of memory, {shutil.disk_usage(REPO).free // 2**20} MB of disk"


def publish(path):
    """Push `path` as the branch's one commit, which has no parent: only the newest is wanted."""
    blob = _git("hash-object", "-w", str(Path(path).resolve())).strip()
    tree = _git("mktree", data=f"100644 blob {blob}\t{FILE}\n").strip()
    commit = _git("commit-tree", tree, "-m", "What the hint burn asks of each puzzle", "-m", room()).strip()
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
    import json_merge
    json_merge.write_atomic(kept, data, sync=False)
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


class Judged:
    """The whole of a runner's file, for a plan (prereset_plan): what it found in every puzzle that may be queued."""

    def __init__(self, head, facts):
        self.commit, self.at, self.whole, self.facts = head["commit"], head["at"], head["whole"], facts

    def age(self):
        return time.time() - self.at

    def rows(self):
        return [f["row"] for f in self.facts.values() if "record" not in f]

    def held(self):
        """The rows of those held as their clues alone."""
        return [f["row"] for f in self.facts.values() if "record" in f]

    def says(self, pid, what):
        return bool(self.facts.get(pid, {}).get(what))

    def may_change(self, pid):
        """prereset_plan.reread_can_change; True, as there, of one with no file."""
        return self.facts.get(pid, {}).get("reread", True)

    def answered(self, pid):
        return self.facts.get(pid, {}).get("counts")

    def cut(self):
        return {pid: f["cut"] for pid, f in self.facts.items() if "cut" in f}

    def left(self):
        return {why: list(ids) for why, ids in self.whole["left"].items()}

    def copy_of(self, pid, solved_first):
        """The held puzzle that `pid` is a copy of, None for none; solved_first(id) of one that lacks answers too."""
        fact = self.facts.get(pid, {})
        return next((o for o in fact.get("like", ()) if solved_first(o)), fact.get("like_of"))

    def lacks(self, ids):
        return [i for i in ids if i not in self.facts]

    def settle(self, known):
        """Keep, beside the `known` ids, only the puzzles that are here and on master as the runner read them: any other
        waits for the next file. But one changed here that master does not have yet is judged here, if it has a clue to
        hint. When git does not say, none but the known are kept: one finished since would be queued again."""
        import cloud_burn
        others = [pid for pid in self.facts if pid not in known]
        try:
            names = [self.facts[pid]["path"] for pid in others]
            here, there = (_blobs([f"{rev}:{n}" for n in names]) for rev in ("HEAD", "origin/master"))
        except (OSError, subprocess.CalledProcessError) as err:
            print(f"facts: git does not say what has changed since ({err!r}): no puzzle joins by them", file=sys.stderr)
            here = there = [None] * len(others)
        moved = [pid for pid, a, b in zip(others, here, there, strict=True) if {a, b} != {self.facts[pid]["blob"]}]
        for pid in moved:
            del self.facts[pid]
        own = judged_here(sorted(cloud_burn.unpushed() - set(known)), self)
        self.facts.update(own)
        print(f"facts: {len(moved)} puzzles changed since they were judged and wait for the next file; {len(own)} changed here "
              "alone are judged here", file=sys.stderr)

    def finished(self, ids):
        """Those of `ids` with nothing to hint or solve: the runner read the very file that is here, and has no fact of
        it. So a puzzle hinted since it was queued, which until 12-27 stood in the queue and was looked at by every pick.
        And those renamed, which are in the runner's file under their new ids. One that has no file here and no new id
        says nothing: the tree is on the move, or was cut without the puzzles (2026-12-27: 139 ids counted as gone)."""
        import clues_only
        import cloud_burn
        import prereset_plan
        import puzzle_paths
        ids = [i for i in self.lacks(ids) if i not in self.whole["unread"]]
        ids = sorted(set(ids) - cloud_burn.unpushed()) if ids else []
        paths = {i: puzzle_paths.find_listed(i) or clues_only.find(i) for i in ids}
        names = {i: Path(p).resolve().relative_to(REPO) for i, p in paths.items() if p}
        was, now = (_blobs([f"{rev}:{n}" for n in names.values()]) for rev in (self.commit, "HEAD"))
        return {i for i, a, b in zip(names, was, now, strict=True) if a and a == b} | prereset_plan.renamed_away(ids)


def _blobs(names):
    """The blob each <rev>:<path> names, None for one there is not."""
    if not names:
        return []
    said = _git("cat-file", "--batch-check=%(objectname)", data="".join(f"{n}\n" for n in names)).splitlines()
    return [None if line.endswith(" missing") else line for line in said]


def judged_here(ids, judged):
    """{id: fact, its row in it} of those of `ids` with a clue to hint: the runner's own look, taken here."""
    import prereset_plan as plan
    import puzzle_paths
    due = []
    for pid in ids:
        path = puzzle_paths.find_listed(pid)
        puzzle = json.loads(path.read_text(encoding="utf-8")) if path else {}
        if any(not e.get("annotation") and not e.get("annotationWithheld") for e in puzzle.get("entries", ())):
            due.append(pid)
    if not due:
        return {}
    rows = {i: r for i, r in plan.rows_now(due).items() if not r["annotated"] and not plan.row_hold(r)}
    facts = judge(list(rows))
    left = {i for ids in judged.left().values() for i in ids}   # of these no copy is solved first
    known = {i: f["row"] for i, f in judged.facts.items()} | dict.fromkeys(left, {}) | rows
    for pid, fact in facts.items():
        settle_copies(pid, fact, known, judged.facts.keys() | rows.keys())
        fact["row"] = rows[pid]
    return facts


def _head(f, start=0):
    """The first line of the open file, None when home is not to plan by it: too old, or of a runner on older code."""
    head = json.loads(f.readline())
    age = time.time() - head["at"]
    if age + start > OLD_S or "whole" not in head:
        print(f"facts: not planned by: made {age / 60:.0f} min ago" + ("" if "whole" in head else ", with nothing for a plan in it"),
              file=sys.stderr)
        return None
    return head


def at_hand(start=None):
    """The newest file as Judged, None when there is none to plan by. `start`: only whether there is one that will still
    do in so many seconds."""
    _kept().parent.mkdir(parents=True, exist_ok=True)
    try:
        fetch()
    except (OSError, ValueError, subprocess.CalledProcessError) as err:   # the one here, while it is not old
        print(f"facts: the newest did not come: {err!r}", file=sys.stderr)
    try:
        with gzip.open(_kept(), "rt", encoding="utf-8") as f:
            head = _head(f, start or 0)
            if head is None or start is not None:
                return head
            return Judged(head, {pid: json.loads(fact) for pid, _, fact in (line.partition("\t") for line in f)})
    except (OSError, EOFError, ValueError, KeyError) as err:
        print(f"facts: none to plan by: {err!r}", file=sys.stderr)
        return None


def waits():
    """Whether there is no file to plan by and home is to wait for one: the newest is under SILENT_S old."""
    if at_hand(START_S) is not None:
        return False
    try:
        with gzip.open(_kept(), "rt", encoding="utf-8") as f:
            age = time.time() - json.loads(f.readline())["at"]
    except (OSError, EOFError, ValueError, KeyError):
        return False
    if age > OLD_S:
        start_runner()
    return age < SILENT_S


def start_runner():
    """Have the workflow run, asked once in START_S: its chain of runs breaks at one that fails, and GitHub's clock can
    leave it down for hours. One that runs already goes on."""
    import gitio
    asked = _kept().with_name("burn-facts.asked")
    with contextlib.suppress(OSError):
        if time.time() - asked.stat().st_mtime < START_S:
            return
    asked.touch()
    if why := gitio.start_workflow("burn-facts.yml", REPO):
        print(f"facts: the runner's workflow did not start: {why}")


def main(argv):
    if len(argv) == 2 and argv[0] == "make":
        return 0 if make(argv[1]) else 1
    if len(argv) == 2 and argv[0] == "publish":
        publish(argv[1])
        return 0
    if argv == ["fetch"]:
        fetch()
        return 0
    if argv == ["fresh"]:
        return 0 if at_hand(START_S) else 1
    if argv == ["waits"]:
        return 0 if waits() else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv[1:]))
