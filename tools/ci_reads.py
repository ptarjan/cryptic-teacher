#!/usr/bin/env python3
"""Which test scripts a push can change: those whose recorded inputs moved.

    python3 tools/ci_reads.py pick --record FILE --shard I --shards N --out DIR

quick-tests.yml asks this first on every push, so a red script is known in about a minute; the
full set (tests.yml, fast-tests.yml) runs behind it on the same push and is the verdict.

The record is one JSON file made by tools/ci_trace.py (trace-reads.yml), which runs each script
under a watch on the files the kernel opens for it:

    {"version": 1, "commit": sha, "tree": {path: "mode blob"},
     "items": {"tests/test_x.py": {"s": seconds, "files": [path numbers], "dirs": [directories it
               listed], "names": it asked git which files there are, "any": it read git objects this
               cannot name, "index": it needs what the index build makes}}}

`files` numbers the sorted paths of `tree`. The commit's tree holds every script's inputs as they
were when it last passed under the watch, so comparing it with the pushed tree needs no other
commit, and a push whose own run was superseded or never traced loses nothing: its changes still
differ from the record.

A script runs when
  * it has no entry: it is new, or failed when it was last traced;
  * a file it opened changed (its own file always counts as one);
  * a file came or went in a directory it listed, or anywhere if it asked git for names;
  * a file came or went whose name stands in a file it opened: a probe such as `exists()` is not
    seen by the watch, but the name it asks for is written somewhere it read;
  * it read git objects that cannot be named, and anything changed;
  * it reads the index, and an input of the index build changed.
Everything runs when the record is missing or cannot be read, or the harness itself changed
(HARNESS). The paths quick-tests.yml ignores (puzzle data, as in tests.yml) select nothing: check.yml
judges those.
"""
import argparse
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = 1
WORKFLOW = ".github/workflows/quick-tests.yml"
#: The index build's own entry in the record (tools/ci_corpus_index.sh).
INDEX = "(index)"
#: What runs every script: a change here can turn any of them, whatever each one reads.
HARNESS = {WORKFLOW, "tools/ci_reads.py", "tools/run_scripts.py", ".github/offline.sh",
           ".github/actions/setup/action.yml"}
#: Test entry points, as tests.yml's loop globs them (tests/test_ci_reads.py holds the two equal).
ENTRY = re.compile(r"tests/test_[^/]*\.(?:sh|js|py)|tools/[^/]*_test\.(?:sh|js)")
#: The two that read the built pages, or are the smoke test: the full run's own jobs.
NOT_HERE = {"tools/smoke_test.js", "tests/test_og_tags.js"}
#: Scripts at a time on one runner (run_scripts.py's default), and the recorded seconds one runner takes on
#: before another is worth its setup: four at a time, about 20 s on an Arm runner, which is twice as fast as
#: the x64 one the record is timed on.
AT_ONCE, RUNNER_SECONDS = 4, 160
#: What an unrecorded script is taken to cost.
UNKNOWN_SECONDS = 15
NO_RECORD = "no record of its reads"


class Unreadable(Exception):
    """The record cannot be used; every script runs."""


def git(*args, root=ROOT):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


def ignored_paths(text):
    """A test for the paths a workflow's push trigger ignores, from the workflow's own text."""
    block = re.search(r"^    paths-ignore:\n((?:      (?:-|#).*\n)+)", text, re.M)
    globs = re.findall(r'^      - "([^"]+)"$', block.group(1), re.M) if block else []
    if not globs:
        raise ValueError(f"{WORKFLOW} names no ignored paths")

    def rx(glob):
        parts = re.split(r"(\*\*/|\*\*|\*)", glob)
        return "".join({"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}.get(p, re.escape(p)) for p in parts)
    return re.compile("|".join(rx(g) for g in globs)).fullmatch


def tree_of(rev="HEAD", root=ROOT):
    """{path: "mode blob"} of every file of `rev` but the ignored ones."""
    skip = ignored_paths(git("show", f"{rev}:{WORKFLOW}", root=root))
    out = {}
    for line in git("ls-tree", "-r", "-z", rev, root=root).split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            if not skip(path):
                mode, _, blob = meta.split()
                out[path] = f"{mode} {blob}"
    return out


def slices(shards_js):
    """{script: slices} as tools/ci_shards.js deals them."""
    table = re.search(r"^const SLICED = \{(.*?)\};", shards_js, re.M | re.S)
    if not table:
        raise ValueError("tools/ci_shards.js has no SLICED table")
    return {k: int(n) for k, n in re.findall(r'"([^"]+)":\s*(\d+)', table.group(1))}


def browsers(shards_js):
    """The scripts tools/ci_shards.js keeps for a runner with Chrome."""
    table = re.search(r"^const CHROME = new Set\(\[(.*?)\]\);", shards_js, re.M | re.S)
    if not table:
        raise ValueError("tools/ci_shards.js has no CHROME table")
    return set(re.findall(r'"([^"]+)"', table.group(1)))


def universe(tree, sliced):
    """Every item there is to run, sliced scripts one by one."""
    out = []
    for path in sorted(tree):
        if ENTRY.fullmatch(path) and path not in NOT_HERE:
            n = sliced.get(path)
            out += [f"{path} {i}/{n}" for i in range(n)] if n else [path]
    return out


def listed(text):
    """The paths a list file (tests/fast_tier.txt, tests/needs_index.txt) names."""
    return {x.strip() for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")}


def load(path):
    """The record in `path`, checked whole; Unreadable when any of it is not as made."""
    try:
        raw = Path(path).read_bytes()
        rec = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        if rec["version"] != VERSION:
            raise Unreadable(f"it is version {rec['version']}, not {VERSION}")
        tree, items = rec["tree"], rec["items"]
        if not (isinstance(tree, dict) and tree and isinstance(items, dict) and items):
            raise Unreadable("it is empty")
        if not all(isinstance(v, str) for v in tree.values()):
            raise Unreadable("a file's blob is not text")
        for name, e in items.items():
            if not (isinstance(e["files"], list) and e["files"] and isinstance(e["dirs"], list)
                    and all(type(n) is int and 0 <= n < len(tree) for n in e["files"])
                    and all(isinstance(d, str) for d in e["dirs"])
                    and all(isinstance(e[k], bool) for k in ("names", "any", "index"))
                    and isinstance(e["s"], (int, float))):
                raise Unreadable(f"the entry of {name} is not as made")
        return rec
    except Unreadable:
        raise
    except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise Unreadable(f"{type(err).__name__}: {err}") from err


def parent(path):
    return path.rpartition("/")[0] or "."


def naming(names, rev="HEAD", root=ROOT):
    """{path: files of `rev` whose text holds its name}, for files that came or went."""
    out = {}
    for path in names:
        base = path.rpartition("/")[2]
        word = base.split(".")[0] if base.endswith(".py") else base   # `import x`
        done = subprocess.run(["git", "grep", "-l", "-z", "-F", "-e", word or base, rev, "--",
                               ":!puzzles", ":!clues_only"], cwd=root, capture_output=True, text=True)
        if done.returncode not in (0, 1):
            raise RuntimeError(f"git grep: {done.stderr.strip()}")
        out[path] = {x.split(":", 1)[1] for x in done.stdout.split("\0") if x}
    return out


#: More files than this that came or went, and each is taken as named everywhere.
MOST_MOVED = 60


def select(record, tree, items, late=frozenset(), names_in=naming):
    """{item: why it runs}, of `items` against `tree`; record None runs them all."""
    if record is None:
        return dict.fromkeys(items, NO_RECORD)
    old = record["tree"]
    paths = sorted(old)
    changed = {p for p in {*old, *tree} if old.get(p) != tree.get(p)}
    if not changed:
        moved = set()
    elif hit := sorted(changed & HARNESS):
        return dict.fromkeys(items, f"{hit[0]} changed, which runs them all")
    else:
        moved = {p for p in changed if p not in old or p not in tree}
    named = names_in(sorted(moved)) if 0 < len(moved) <= MOST_MOVED else {}

    def dirs_of(files):
        out = {"."}
        for p in files:
            while (p := parent(p)) not in out:
                out.add(p)
        return out
    both = dirs_of(old) & dirs_of(tree) if moved else set()

    def seen_in(path):
        """The directory whose listing shows that `path` came or went: a new folder shows in its parent."""
        d = parent(path)
        shown = {d}
        while d not in both:
            d = parent(d)
            shown.add(d)
        return shown
    listing = {p: seen_in(p) for p in moved}

    def why(entry, own):
        if own and own in changed:
            return f"{own} changed"
        files = {paths[n] for n in entry["files"]}
        if hit := sorted(files & changed):
            return f"{hit[0]} changed"
        if entry["any"] and changed:
            return f"it reads git objects, and {min(changed)} changed"
        if moved and entry["names"]:
            return f"it lists the tracked files, and {min(moved)} came or went"
        dirs = set(entry["dirs"])
        for p in sorted(moved):
            if dirs & listing[p]:
                return f"it lists {min(dirs & listing[p])}/, and {p} came or went"
            if p not in named or files & named[p]:
                return f"it read the name of {p}, which came or went"
        return None

    index = record["items"].get(INDEX)
    index_why = why(index, None) if index else NO_RECORD
    out = {}
    for item in items:
        entry, own = record["items"].get(item), item.split(" ")[0]
        if entry is None:
            out[item] = NO_RECORD
        elif reason := why(entry, own):
            out[item] = reason
        elif index_why and (entry["index"] or own in late):
            out[item] = f"it reads the index: {index_why}"
    return out


def index_stale(record, tree):
    """Why the record of the index build does not hold for `tree`, if it does not."""
    return select(record, tree, [INDEX]).get(INDEX)


def deal(chosen, record, late, chrome, shards):
    """[(early, late)] of each shard: a pure function of its arguments, so the shards agree.

    Shard 0 has a browser and gets only the scripts that drive one; the others are twice as fast.
    The readers of the index go to as few shards as they fill, since each of those builds it."""
    entries = record["items"] if record else {}

    def cost(item):
        return entries[item]["s"] if item in entries else UNKNOWN_SECONDS

    def needs_index(item):
        own = item.split(" ")[0]
        return own in late or (entries[item]["index"] if item in entries else False)
    first = sorted(i for i in chosen if i.split(" ")[0] in chrome)
    after = [i for i in chosen if needs_index(i) and i not in first]
    before = [i for i in chosen if not needs_index(i) and i not in first]
    bins = [[0.0, [], []] for _ in range(shards - 1)]
    for part, slot in ((after, 2), (before, 1)):
        total = sum(b[0] for b in bins) + sum(map(cost, part))
        use = min(len(bins), max(1, -int(-total // RUNNER_SECONDS), sum(1 for b in bins if b[0])))
        for item in sorted(part, key=lambda i: (-cost(i), i)):
            one = min(bins[:use], key=lambda b: b[0])
            one[0] += cost(item)
            one[slot].append(item)
    return [([], first)] + [(b[1], b[2]) for b in bins]


def alone(dealt, shard):
    """The share of a shard that cannot know what the others take: all of it that its runner can run."""
    return dealt[0] if shard == 0 else ([i for a, _ in dealt[1:] for i in a], [i for _, b in dealt[1:] for i in b])


def pick(args):
    def text(path):
        return git("show", f"{args.rev}:{path}", root=args.repo)
    tree = tree_of(args.rev, args.repo)
    items = universe(tree, slices(text("tools/ci_shards.js")))
    chrome = browsers(text("tools/ci_shards.js"))
    late, fast = listed(text("tests/needs_index.txt")), listed(text("tests/fast_tier.txt"))
    try:
        record = load(args.record)
        chosen = select(record, tree, items, late, lambda names: naming(names, args.rev, args.repo))
        print(f"record of {record['commit'][:11]}: {len(record['items']) - 1} scripts")
    except Exception as err:   # whatever goes wrong here, the answer is to run everything
        print(f"::warning::quick run: no usable record of what the scripts read ({err}); every script runs")
        record, chosen = None, select(None, tree, items)
    if not items or set(chosen) - set(items):
        sys.exit("ci_reads: no test scripts in this commit")
    dealt = deal(chosen, record, late, chrome, args.shards)
    if sorted(i for a, b in dealt for i in a + b) != sorted(chosen):
        sys.exit("ci_reads: the shards do not add up to the choice")
    early, after = alone(dealt, args.shard) if args.alone else dealt[args.shard]
    print(f"{len(chosen)} of {len(items)} scripts can change with this push; {len(early) + len(after)} here")
    for item in sorted(chosen):
        print(f"  {item}: {chosen[item]}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "early").write_text("".join(f"{i}\n" for i in early), encoding="utf-8")
    (out / "late").write_text("".join(f"{i}\n" for i in after), encoding="utf-8")
    # A new or edited script may read the index without being known to: should it fail, it runs again
    # with the index built, and only that is its verdict.
    unsure = [i for i in early if i.split(" ")[0] not in fast
              and (chosen[i] == NO_RECORD or chosen[i] == f"{i.split(' ')[0]} changed")]
    (out / "unsure").write_text("".join(f"{i}\n" for i in unsure), encoding="utf-8")
    print(f"any={str(bool(early or after)).lower()}\nindex={str(bool(after)).lower()}\n"
          f"corpus={str(any(i.split(' ')[0] not in fast for i in early + after)).lower()}\n"
          f"chosen={len(chosen)}\nof={len(items)}", file=open(out / "outputs", "w", encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=["pick"])
    ap.add_argument("--record", required=True)
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--shards", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--alone", action="store_true", help="the other shards may choose from another record")
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--repo", default=ROOT, help="where the commit is, for a copy of this file run before the checkout")
    pick(ap.parse_args())


if __name__ == "__main__":
    main()
