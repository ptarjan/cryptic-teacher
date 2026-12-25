#!/usr/bin/env python3
"""Hold back from a commit the staged source_clue_wrong rows whose puzzle file does not show the printed text.

    python3 tools/hold_rows_without_file.py TREE     # tools/durable.sh and nightly_worktree.sh, at every checkpoint

A run that corrects a clue files the row first and the puzzle file after (mend_garbled_clues.file_rows,
file_archive_org_puzzles.cut_mended), so a checkpoint that commits whatever is staged can carry a row whose file
never got the text (12-21: sundaytimes-1921 and -1941, four rows, master red in test_source_answer_wrong). For each
staged shard of the table this takes the rows the index adds or changes and, for those whose puzzle file as the
index holds it fails validate_committed.clue_row_disk_problems (discard_clue_rows.shown_texts), puts the shard in
the index without them: the working tree keeps them, so nothing is lost. The rows named are printed, one line each.
A held row is staged again by the next checkpoint's `git add`, and goes into a commit as soon as its file shows the
text (the same commit or a later one). A row whose file never will (a refused run, a file reverted) stays out of
every commit and is named at each checkpoint; it never reaches master. Held HELD_FOR seconds (longer than any read
takes to file after its row), it leaves the working tree too and is kept in the git folder's dropped-clue-rows.jsonl:
a tracked file left changed stops the tree moving to origin/master once master changes the same shard (12-24: two such
rows kept the queue on code 6 hours old). A correction that is real is filed again by the puzzle's next read.
Quick: a checkpoint with no staged shard costs one git call, and only changed rows are read."""
import json
import subprocess
import sys
import time
from pathlib import Path

TABLE = "source_clue_wrong"
FOLDER = "tools/data/source_clue_wrong/"
HELD_FOR = 1800


def git(tree, *args, stdin=None):
    return subprocess.run(["git", "-C", str(tree), *args], input=stdin, capture_output=True, text=True)


def rows_at(tree, spec):
    out = git(tree, "show", spec)
    return json.loads(out.stdout) if out.returncode == 0 and out.stdout.strip() else {}


def hold(tree):
    """[(row key, why)] of the rows taken out of the index."""
    tree = Path(tree)
    shards = [p for p in git(tree, "diff", "--cached", "--name-only", "--diff-filter=AM", "--", FOLDER + "*.json")
              .stdout.split("\n") if p]
    if not shards:
        return []
    sys.path.insert(0, str(tree / "tools"))
    import discard_clue_rows
    import json_merge
    import validate_committed
    held, shown = [], {}
    for shard in shards:
        new, old = rows_at(tree, f":{shard}"), rows_at(tree, f"HEAD:{shard}")
        keep = dict(new)
        for key, row in new.items():
            if old.get(key) == row:
                continue
            pid, _, eid = key.partition("/")
            if pid not in shown:
                shown[pid] = discard_clue_rows.shown_texts(pid, staged=tree)
            text = shown[pid].get(eid)
            why = ("its puzzle file as staged has no such light" if text is None else
                   "; ".join(validate_committed.clue_row_disk_problems(text, *row)))
            if why:
                held.append((key, why))
                if key in old:
                    keep[key] = old[key]
                else:
                    del keep[key]
        if keep != new:
            blob = git(tree, "hash-object", "-w", "--stdin", stdin=json_merge.dump_lines(keep)).stdout.strip()
            if keep or old:
                git(tree, "update-index", "--cacheinfo", f"100644,{blob},{shard}")
            else:
                git(tree, "update-index", "--force-remove", "--", shard)
    return held


def drop_stale(tree, held, now=None):
    """The keys of `held` whose same row was first held HELD_FOR seconds ago or more, dropped from the working tree. The
    first-held times stand in the git folder (held-clue-rows.json), only for the rows held now."""
    now = time.time() if now is None else now
    tree = Path(tree)
    folder = Path(git(tree, "rev-parse", "--absolute-git-dir").stdout.strip())
    seen_at = folder / "held-clue-rows.json"
    if not held and not seen_at.exists():
        return []
    import sharded_table
    seen = json.loads(seen_at.read_text()) if seen_at.exists() else {}
    data = tree / "tools" / "data"
    rows = {key: sharded_table.of_puzzle(TABLE, key.partition("/")[0], data).get(key) for key, _ in held}
    first = {key: seen[key] if key in seen and seen[key][1] == row else [now, row] for key, row in rows.items() if row}
    stale = [key for key, (at, _) in first.items() if now - at >= HELD_FOR]
    if stale:
        with open(folder / "dropped-clue-rows.jsonl", "a") as out:
            for key in stale:
                out.write(json.dumps({"key": key, "row": first.pop(key)[1], "dropped": now}) + "\n")
        before = {}   # a row HEAD already has goes back to HEAD's
        for shard in git(tree, "diff", "--name-only", "HEAD", "--", FOLDER + "*.json").stdout.split():
            before.update(rows_at(tree, f"HEAD:{shard}"))
        sharded_table.update(TABLE, {key: before.get(key) for key in stale}, data)
    seen_at.write_text(json.dumps(first))
    return stale


def main(argv):
    try:
        held = hold(argv[0])
    except Exception as err:  # the pre-push and the tests still judge the commit
        print(f"hold_rows_without_file failed, committing unchecked: {err!r}", file=sys.stderr)
        return 0
    for key, why in held:
        print(f"row held out of the commit, its file does not show it: {key}: {why}", file=sys.stderr)
    try:
        for key in drop_stale(argv[0], held):
            print(f"row dropped from the tree, held {HELD_FOR // 60} minutes: {key}", file=sys.stderr)
    except Exception as err:  # the rows stay, held again next time
        print(f"hold_rows_without_file: stale rows not dropped: {err!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
