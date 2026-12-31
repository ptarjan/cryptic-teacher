#!/usr/bin/env python3
"""Say, after the push, that a commit put files back to an older version.

    tools/clobber_guard.py [--fetch <url>] <before> [<after>]     # the commits of <before>..<after>
    exit 0 none did; 4 one did; 5 cannot see far enough back to say

A commit whose parent is current but whose files are an older checkout's
reverts everything pushed since, and its diff looks like any other. It
happened as `git reset --soft origin/master` followed by `git commit`: the
index still held the old tree (b5f290e9f9e, 2026-12-23: 83 files of 35
commits; 456d5a0397, 10-16: 61 files).

For every file that a commit of the range changes, this asks: is the new
content exactly what the file held before one of the WINDOW commits behind it
that changed it? A file one of them added and the commit deletes counts too.
Reads `git log --raw` only (no blobs), but for a commit that hits by deleting a
file: git's rename detection (-M, 50%) then reads that commit's blobs, so that a
file renamed and edited is not taken for one removed.

Not counted, because they happen in normal work: tools/data/ (ledgers and
queues) and *.blog (cached pages) going back; a clues_only/ file removed (its
puzzle was promoted); a file moved, i.e. removed by a commit that adds one of
the same name, or renamed by it. One puzzle alone passes (a redo drops an annotation back to the
same bytes); PUZZLES_RED puzzle or clues-only files, or one file of any other
kind, make the run red.

A roll-back that is meant: `git revert`, or a subject starting "Revert",
"Reapply" or "Restore" (that commit is not looked at).

Run by CI (check.yml for the burn's pushes, tests.yml for the rest), after the
push. It changes nothing; it prints the commands that restore the files. --fetch
reads from a blobless shallow clone of its own, deepened once if need be.

Before a push made by hand, tools/push_checks.py asks taken_back(), the same
question of the unpushed commits, and refuses (e8eafdf8dab, 2026-12-31: one
puzzle filed, four commits of others taken back). It also reads the tables of
tools/data/, by their rows, and passes a roll-back only where the message names
each commit undone.
"""
import collections
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

import gitio

RED = 4
BLIND = 5
WINDOW = 400               # commits behind each one looked back over
DEPTHS = (600, 3000)       # --fetch: tried in turn
PUZZLES_RED = 2
MEANT = ("Revert", "Reapply", "Restore")
PUZZLE_DIRS = ("puzzles/", "clues_only/")
ZERO = "0" * 40            # git's blob id for "no file"
PUSH_WINDOW = 200          # taken_back(): commits behind the push looked back over
QUEUES = ("tools/data/shape_reannotate",)      # every re-annotation takes its own rows out: not judged by taken_back()
#: The subjects of what tools/push_checks.py --hold itself takes out of a push: putting that back is the work, done.
HOLDS = re.compile(r"Hold \d+ correction row|Revert \d+ puzzle\(s\)")
HASH = re.compile(r"\b[0-9a-f]{7,40}\b")


class Blind(Exception):
    pass


def git(repo, *args):
    return gitio.out("-c", "core.quotePath=false", *args, repo=repo, errors="surrogateescape")


def log(repo, tip, count):
    """[(sha, parents, subject, [(path, old blob, new blob)])], newest first."""
    out = git(repo, "log", "-n", str(count), "--first-parent", "--diff-merges=first-parent", "--raw",
              "--no-renames", "--no-abbrev", "--format=C%x09%H%x09%P%x09%s", tip, "--")
    commits = []
    for line in out.split("\n"):
        if line.startswith("C\t"):
            _, sha, parents, subject = line.split("\t", 3)
            commits.append((sha, parents.split(), subject, []))
        elif line.startswith(":"):
            meta, path = line.split("\t", 1)
            fields = meta.split()
            commits[-1][3].append((path, fields[2], fields[3]))
    return commits


def line_to(repo, before, after):
    """[(sha, parent)] from `after` down to the child of `before`, or None if `before` is not found behind it.
    It takes first parents wherever they lead there, and another parent only where they do not: a merge of
    origin/master into a branch, pushed to master, has the old master tip as its second parent."""
    out = git(repo, "log", "-n", str(DEPTHS[-1]), "--format=%H %P", after, "--")
    parents = {words[0]: words[1:] for words in (line.split() for line in out.splitlines())}
    start = git(repo, "rev-parse", "--verify", after + "^{commit}").strip()
    queue, best, child = collections.deque([(0, start)]), {start: 0}, {}
    while queue:                       # 0-1 BFS: the fewest steps to another parent
        cost, sha = queue.popleft()
        if cost > best[sha]:
            continue
        if sha == before:
            line = []
            while sha != start:
                line.append((child[sha], sha))
                sha = child[sha]
            return line[::-1]
        for n, parent in enumerate(parents.get(sha, ())):
            step = cost + (n > 0)
            if step < best.get(parent, step + 1):
                best[parent], child[parent] = step, sha
                if n:
                    queue.append((step, parent))
                else:
                    queue.appendleft((step, parent))
    return None


def changed(repo, parent, sha):
    """[(path, old blob, new blob)] from `parent` to `sha`."""
    out = git(repo, "diff-tree", "-r", "--raw", "--no-renames", "--no-abbrev", parent, sha, "--")
    rows = (line.split("\t", 1) for line in out.splitlines() if line.startswith(":"))
    return [(path, meta.split()[2], meta.split()[3]) for meta, path in rows]


def history(repo, before, after):
    """(commits of `after`'s line back through `before`, newest first, how many of them are newer than
    `before`); a merge on it is compared with its parent on that line. Blind unless WINDOW commits from
    `before` back are there."""
    try:
        before = git(repo, "rev-parse", "--verify", "-q", before + "^{commit}").strip()
        line = line_to(repo, before, after)
        if line is None:
            raise Blind(f"{before[:11]} is not among the last {DEPTHS[-1]} commits behind {after[:11]}")
        newer = []
        for sha, parent in line:
            _, parents, subject, changes = log(repo, sha, 1)[0]
            if parents[0] != parent:
                parents, changes = [parent], changed(repo, parent, sha)
            newer.append((sha, parents, subject, changes))
        commits = newer + log(repo, before, DEPTHS[-1])
    except subprocess.CalledProcessError:
        raise Blind(f"{before} or {after} is not in this clone")
    pushed = len(newer)
    shallow = git(repo, "rev-parse", "--is-shallow-repository").strip() == "true"
    if commits and shallow and not commits[-1][1]:
        commits = commits[:-1]      # the clone's edge lists every file as added
    if shallow and len(commits) - pushed < WINDOW:
        raise Blind(f"only {max(len(commits) - pushed, 0)} of the {WINDOW} commits from {before[:11]} back are here")
    return commits, pushed


def fetched(url, before, after):
    """(a clone of `url` made for it, *history() of it), deepened until it will do."""
    repo = tempfile.mkdtemp()
    git(repo, "init", "-q", "--bare")
    git(repo, "remote", "add", "origin", url)
    git(repo, "config", "remote.origin.promisor", "true")      # a blob left out is fetched when asked for
    git(repo, "config", "remote.origin.partialclonefilter", "blob:none")
    for depth in DEPTHS:
        try:
            git(repo, "fetch", "-q", "--no-tags", "--filter=blob:none", f"--depth={depth}", "origin", after)
        except subprocess.CalledProcessError as e:
            raise Blind(f"the fetch of {after[:11]} failed: {e.stderr.strip()[-300:]}")
        try:
            return (repo, *history(repo, before, after))
        except Blind:
            if depth == DEPTHS[-1]:
                raise


def counted(path, new, added):
    if path.startswith("tools/data/") or path.endswith(".blog"):
        return False
    return new != ZERO or not (path.startswith("clues_only/") or os.path.basename(path) in added)


def renamed(repo, parent, sha):
    """The paths `sha` moved elsewhere, edited or not, by git's rename detection."""
    out = git(repo, "diff-tree", "-r", "-M", "--name-status", "--no-commit-id", "--diff-filter=R",
              parent, sha, "--")
    return {line.split("\t")[1] for line in out.splitlines()}


def put_back(repo, commits, pushed):
    """[(position, {path: the commit undone})] for the `pushed` newest of
    `commits` that put counted files back, oldest first."""
    found, seen = [], {}
    for i in range(len(commits) - 1, -1, -1):
        sha, parents, subject, changes = commits[i]
        if i < pushed and not subject.startswith(MEANT):
            added = {os.path.basename(path) for path, old, _ in changes if old == ZERO}
            hits = {path: seen[path, new][1] for path, old, new in changes
                    if old != new and (path, new) in seen and seen[path, new][0] - i <= WINDOW
                    and counted(path, new, added)}
            if any(new == ZERO and path in hits for path, _, new in changes):
                for path in renamed(repo, parents[0], sha):
                    hits.pop(path, None)
            if hits:
                found.append((i, hits))
        for path, old, new in changes:
            if old != new:
                seen[path, old] = (i, commits[i])
    paths = [p for _, hits in found for p in hits]
    if all(p.startswith(PUZZLE_DIRS) for p in paths) and len(paths) < PUZZLES_RED:
        return []
    return found


def table_keys(path, data):
    """What the rows of a table are known by: a .json's top-level keys or its rows' ids, a .tsv's first column."""
    text = (data or b"").decode("utf-8", "replace")
    if path.endswith(".tsv"):
        return {line.split("\t")[0] for line in text.splitlines() if line.strip()}
    try:
        held = json.loads(text or "{}")
    except ValueError:
        return set()
    if isinstance(held, list):
        return {str(row["id"]) for row in held if isinstance(row, dict) and "id" in row}
    return set(held) if isinstance(held, dict) else set()


def rows_undone(repo, path, was, now, behind, named):
    """The commits of `behind`, [(commit, old blob, new blob)] of `path`, of whose rows still there in blob `was` none is
    left in blob `now`. One row of several gone is a row taken out on purpose; so is one whose puzzle `named` says."""
    ids = sorted({was, now, *(blob for _, *pair in behind for blob in pair)} - {ZERO})
    keys = {ZERO: set(), **{i: table_keys(path, data) for i, data in zip(ids, gitio.blobs(ids, repo=repo))}}
    gone = {key for key in keys[was] - keys[now] if not named(key)}
    if not gone:
        return []
    return [commit for commit, old, new in behind if (added := (keys[new] - keys[old]) & keys[was]) and added <= gone]


def taken_back(repo, unpushed, tip="HEAD"):
    """[(commit, {path: [the commits undone there]}, [every commit undone, newest first])] for the commits `unpushed` (full
    ids) on `tip`'s line that take back what others pushed, oldest first. A commit is as log() gives it.

    A file is taken back that a commit sets to the bytes it held, or deletes though it was added, before one of the
    PUSH_WINDOW pushed commits behind (a hold of tools/push_checks.py aside); so is a table of tools/data/ that loses
    every row one of them added. It passes where the commit's message names each commit undone, or the puzzle, where a later unpushed commit mends it, and
    where all a commit takes back is the text of one puzzle (a redo)."""
    commits = [c for c in log(repo, tip, len(unpushed) + PUSH_WINDOW) if c[1]]    # none: a shallow clone's edge
    mine, found, latest = set(unpushed), [], {}
    pushed = collections.defaultdict(list)       # {path: [(commit, old blob, new blob)]}, newest first
    for commit in commits:
        for path, old, new in commit[3] if commit[0] not in mine and not HOLDS.match(commit[2]) else ():
            pushed[path].append((commit, old, new))
    for commit in commits:
        sha, parents, _, changes = commit
        if sha not in mine or len(parents) > 1:
            continue
        added = {os.path.basename(path) for path, old, _ in changes if old == ZERO}
        message = None
        hits = {}
        for path, old, new in changes:
            end = latest.setdefault(path, new)         # what the push leaves there
            if path not in pushed or end == old or path.startswith(QUEUES):
                continue
            table = path.startswith("tools/data/")
            behind = pushed[path]
            at = next((n for n, (_, before, _) in enumerate(behind) if before == new), None)
            if message is None:
                message = git(repo, "log", "-1", "--format=%B", sha)

            def named(key, message=message):
                return re.search(rf"(?<![\w-]){re.escape(re.split('[/#]', key)[0])}(?![\w-])", message)

            if at is not None and (table or counted(path, new, added)):
                undone = [c for c, *_ in behind[:at + 1]]
            elif table and path.endswith((".json", ".tsv")):
                undone = rows_undone(repo, path, old, new, behind, named)
            else:
                continue
            if table and at is not None and path.endswith((".json", ".tsv")):
                # Back to its old bytes by a row taken out on purpose, or by the rows of others lost?
                was, now = (table_keys(path, b) for b in gitio.blobs([old, new], repo=repo))
                if was - now and all(map(named, was - now)):
                    continue
            if path.startswith(PUZZLE_DIRS) and named(os.path.splitext(os.path.basename(path))[0]):
                continue
            said = HASH.findall(message)
            if undone and not all(any(c[0].startswith(h) for h in said) for c in undone):
                hits[path] = undone
        if any(new == ZERO and path in hits for path, _, new in changes):
            for path in renamed(repo, parents[0], sha):
                hits.pop(path, None)
        gone = {path for path, _, new in changes if new == ZERO}
        if hits and not (len(hits) == 1 and all(p.startswith(PUZZLE_DIRS) and p not in gone for p in hits)):
            shas = {c[0] for behind in hits.values() for c in behind}
            found.append((commit, hits, [c for c in commits if c[0] in shas]))
    return found[::-1]


def refusal(commit, hits, undone):
    """What to tell the pusher of `commit`, which takes back `hits`, and how to push only their own work."""
    sha, _, subject, _ = commit
    names = " ".join(c[0][:11] for c in undone)
    return "\n".join([
        f"{sha[:11]} \"{subject}\" takes back what {len(undone)} pushed commit(s) did, as a commit from a stale index does "
        "(`git reset --soft` onto a newer master):",
        *(f"    undone: {c[0][:11]} {c[2][:80]}" for c in undone),
        *(f"    {path}  ({' '.join(c[0][:11] for c in behind)})" for path, behind in sorted(hits.items())),
        "  To push only your own work, commit it on the master your files are from; the push merges it onto today's:",
        f"    git reset -q --soft {undone[-1][1][0][:11]} && git diff --cached --stat     # your own files, no others",
        "    tools/push_checked.sh -m \"<message>\"",
        "  Other files listed there? `git reset -q`, and `git add` your own alone.",
        f"  If it is meant, name what it undoes in the commit message: {names}"])


def report(commits, i, hits):
    """What one commit put back, and the commands that restore it."""
    sha, parents, subject, changes = commits[i]
    short, parent = sha[:11], parents[0][:11]
    old = {path: before for path, before, _ in changes}
    since = {path for c in commits[:i] for path, _, _ in c[3]}
    paths = sorted(hits, key=lambda p: (p.startswith(PUZZLE_DIRS), p))
    lines = [f"FAIL: clobber_guard: {short} \"{subject}\" put {len(hits)} file(s) back to older versions:"]
    lines += [f"    {p}  (undoes {hits[p][0][:11]} {hits[p][2][:60]})" for p in paths]
    restore = [p for p in paths if p not in since and old[p] != ZERO]
    remove = [p for p in paths if p not in since and old[p] == ZERO]
    later = [p for p in paths if p in since]
    if restore or remove:
        dirs = sorted({os.path.dirname(p) for p in restore + remove if p.startswith("puzzles/")})
        lines += ["  To restore them, in a tree of your own, one command at a time (nothing else is reverted):",
                  "    git fetch -q origin master && git checkout -q --detach origin/master"]
        if dirs:
            lines.append(f"    git sparse-checkout add {shlex.join(dirs)}      # only in a sparse tree")
        if restore:
            lines.append(f"    git checkout {parent} -- {shlex.join(restore)}")
        if remove:
            lines.append(f"    git rm -q -- {shlex.join(remove)}")
        lines += [f"    git commit -q -m 'Restore what {short} put back'", "    tools/push_checked.sh"]
    if later:
        lines.append(f"  Changed again since {short}, so merge these by hand (`git diff {parent} {short} -- <path>`):")
        lines += [f"    {p}" for p in later]
    lines.append(f"  `git show --stat {short}` lists the rest of it: tools/data/ and .blog files are not judged. "
                 "If the roll-back was meant, there is nothing to do (`git revert` or a subject starting "
                 "Revert or Restore says so next time).")
    return "\n".join(lines)


def main(argv):
    args = argv[1:]
    url = None
    if args[:1] == ["--fetch"]:
        url, args = args[1], args[2:]
    before, after = args[0], args[1] if len(args) > 1 else "HEAD"
    try:
        repo, commits, pushed = fetched(url, before, after) if url else (".", *history(".", before, after))
    except Blind as why:
        print(f"::error::clobber_guard cannot see far enough back to judge {before[:11]}..{after[:11]}: {why}")
        return BLIND
    found = put_back(repo, commits, pushed)
    for i, hits in found:
        print(f"::error::clobber_guard: {commits[i][0][:11]} put {len(hits)} file(s) back to older versions")
        print(report(commits, i, hits))
    if not found:
        print(f"clobber_guard: {pushed} commit(s) of {before[:11]}..{after[:11]}, none puts files back")
    return RED if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
