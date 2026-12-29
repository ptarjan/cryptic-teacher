#!/usr/bin/env python3
"""One puzzle's rows of the shared source-correction tables, and no one else's.

    python3 tools/own_rows.py stage ID...   # index: HEAD's file + each ID's rows as the tree has them
    python3 tools/own_rows.py revert ID   # tree: ID's rows put back as HEAD has them
    python3 tools/own_rows.py paths       # the files holding those rows, one per line
    python3 tools/own_rows.py graft ID DIR  # tree: ID's rows put back as DIR's copies have them

The pre-reset backfill runs several puzzles at once in one tree, and every run
files its source corrections as rows of shared files: SOURCE_CLUE_WRONG and
SOURCE_ANSWER_WRONG in tools/data/source_clue_wrong/ and
tools/data/source_answer_wrong/, a setter's slips in
tools/data/setter_error.json (each keyed "puzzle id/entry id"), a wrong grid's
answers in tools/data/wrong_grids.json (keyed by puzzle id), the other
SOURCE_* tables (SOURCE_LIGHT_WRONG, ...) in tools/source_rows.py. So a
puzzle's commit never stages those files from the tree: `stage` writes HEAD's
version with only ID's rows changed straight into the index, and the rows the
puzzles still in flight filed stay in the tree for their own commits. `revert`
is the discard: the puzzle file goes back to HEAD, so its rows do too. `paths`
is the list every other commit of the burn leaves out, so no row reaches
master before the clue it corrects. `graft` is the restore of a run that was
interrupted: DIR holds copies of those files from the tree it ran in
(tools/puzzle_worker.sh worker_set_aside), and ID's rows come back from them
onto whatever the tree holds now.

A row is keyed by its puzzle id: the key itself when it is a string, its first
element when it is a tuple. Its text is its whole lines, with the comment lines
directly above it. Everything outside ID's rows is copied byte for byte, and
the result is checked to hold exactly the donor's rows for ID and the base's
for everyone else before anything is written.
"""
import ast
import contextlib
import json
import sys
from pathlib import Path

import gitio
import sharded_table

TOOLS = Path(__file__).resolve().parent
FETCHER = TOOLS / "source_rows.py"
REL = "tools/source_rows.py"
TABLES = ("setter_error", "source_answer_wrong", "source_clue_wrong", "blog_disagree", "wrong_grids")
#: The pathspecs of those tables, for git: a file, or the folder of a sharded one
#: (tools/sharded_table.py).
DATA_PATHS = tuple(f"tools/data/{n}" if sharded_table.sharded(n) else f"tools/data/{n}.json"
                   for n in TABLES)


def data_rels(pid):
    """The files of the tables that hold puzzle `pid`'s rows: one shard of a
    sharded table, the table's file otherwise."""
    return tuple(f"tools/data/{n}/{sharded_table.shard_of(pid)}.json" if sharded_table.sharded(n)
                 else f"tools/data/{n}.json" for n in TABLES)


def _is_shard(rel):
    return rel.count("/") == 3


def _empty(rel):
    return "[]" if is_list(rel) else "{}"


def _head(rel):
    """HEAD's text of `rel`; a shard HEAD lacks is an empty table."""
    if _is_shard(rel):
        r = gitio.run("show", f"HEAD:{rel}", repo=TOOLS.parent)
        return r.stdout if r.returncode == 0 else _empty(rel)
    return git("show", f"HEAD:{rel}")


def _tree_text(rel, path=None):
    path = path or TOOLS.parent / rel
    if _is_shard(rel) and not path.is_file():
        return _empty(rel)
    return path.read_text()
#: Lists of {"id": "<puzzle>#<clue>", ...} rows, spliced by tools/shape_queue.splice:
#: the shape re-annotation list, whose rows a run prunes as it files their trees.
#: A folder of shards (tools/shape_queue.py), so a puzzle's rows are in one shard
#: (list_rels); the one-file list of old where a tree still has it. Skipped where
#: neither is there (a test repo without it).
LIST_DIR = "tools/data/shape_reannotate"
LEGACY_LIST = "tools/data/shape_reannotate.json"
#: The pathspecs every other commit leaves out: the folder, and the old file, so a
#: stray copy a tree kept across the split is never re-added.
LIST_RELS = (LIST_DIR, LEGACY_LIST)


def is_list(rel):
    """True for a file of the re-annotation list (a shard, or the old one file)."""
    return rel == LEGACY_LIST or (rel.startswith(LIST_DIR + "/") and rel.endswith(".json"))


def list_rels(pid):
    """The list file holding puzzle `pid`'s rows in this tree: its shard when the folder is
    here (or HEAD has it), else the one file."""
    if (TOOLS.parent / LIST_DIR).is_dir() or not (TOOLS.parent / LEGACY_LIST).is_file():
        return (f"{LIST_DIR}/{sharded_table.shard_of(pid)}.json",)
    return (LEGACY_LIST,)


def tables(source):
    """{table name: (line of its `{`, [(pid, key node, value node, first line,
    last line)])}, 1-based and inclusive, a row's lead comments included."""
    lines = source.splitlines()
    out = {}
    for node in ast.parse(source).body:
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id.startswith("SOURCE_")):
            continue
        rows, floor = [], node.value.lineno
        for k, v in zip(node.value.keys, node.value.values):
            key = ast.literal_eval(k)
            pid = key if isinstance(key, str) else key[0]
            first = k.lineno
            while first - 1 > floor and lines[first - 2].lstrip().startswith("#"):
                first -= 1
            rows.append((pid, k, v, first, v.end_lineno))
            floor = v.end_lineno
        out[node.targets[0].id] = (node.value.lineno, rows)
    return out


def _sig(row):
    return ast.dump(row[1]) + ast.dump(row[2])


def splice(base, donor, pid):
    """`base` with pid's rows of every SOURCE_* table replaced by `donor`'s. A
    row new to base goes after the nearest row above it in donor that base
    also holds, so a donor that differs from base only in pid's rows comes
    back byte for byte."""
    base_t, donor_t = tables(base), tables(donor)
    blines = base.splitlines(keepends=True)
    dlines = donor.splitlines(keepends=True)
    cut, after = set(), {}
    for name, (dopen, drows) in donor_t.items():
        if name not in base_t:
            if any(r[0] == pid for r in drows):
                raise SystemExit(f"own_rows: {name} is not in the base {REL}")
            continue
        bopen, brows = base_t[name]
        ends = {_key(r): r[4] for r in brows if r[0] != pid}
        for r in brows:
            if r[0] == pid:
                cut.update(range(r[3], r[4] + 1))
        anchor = bopen
        for r in drows:
            if r[0] != pid:
                anchor = ends.get(_key(r), anchor)
                continue
            after.setdefault(anchor, []).append("".join(dlines[r[3] - 1:r[4]]))
    for name, (_o, brows) in base_t.items():
        if name not in donor_t and any(r[0] == pid for r in brows):
            raise SystemExit(f"own_rows: {name} is not in the donor {REL}")
    out = []
    for n, line in enumerate(blines, 1):
        if n not in cut:
            out.append(line)
        out.extend(after.get(n, []))
    result = "".join(out)
    got = tables(result)
    for name, (_o, rrows) in got.items():
        want = [_sig(r) for r in base_t[name][1] if r[0] != pid]
        want += [_sig(r) for r in donor_t.get(name, (0, []))[1] if r[0] == pid]
        if sorted(_sig(r) for r in rrows) != sorted(want):
            raise SystemExit(f"own_rows: splicing {pid}'s rows of {name} went wrong; "
                             f"{REL} left as it was")
    return result


def _key(row):
    return ast.dump(row[1])


def git(*args, **how):
    return gitio.out(*args, repo=TOOLS.parent, **how)


def splice_json(base, donor, pid):
    """`base` (a keyed-JSON text) with pid's rows replaced by `donor`'s."""
    from json_merge import dump_lines
    held = {k: v for k, v in json.loads(base).items() if k.split("/", 1)[0] != pid}
    held.update({k: v for k, v in json.loads(donor).items()
                 if k.split("/", 1)[0] == pid})
    return dump_lines(held)


def _stage_blob(rel, blob):
    """The `--index-info` line that stages `blob` as `rel`; the caller feeds all of
    a stage's lines to one update-index, because every update-index rewrites the
    tree's whole (split) index: six of them per commit were ~18 MB of disk writes."""
    held = git("ls-tree", "HEAD", "--", rel).split()
    if _is_shard(rel) and not json.loads(blob or _empty(rel)):
        # a shard left with no rows is deleted, or never made
        return f"0 {'0' * 40}\t{rel}\n" if held else ""
    sha = git("hash-object", "-w", "--stdin", "--path", rel, input=blob).strip()
    mode = held[0] if held else "100644"
    return f"{mode} {sha}\t{rel}\n"


def splice_list(base, donor, pid):
    import shape_queue
    return shape_queue.splice(base, donor, pid)


def _lists(*pids):
    """The list files holding `pids`' rows that this tree and its HEAD both hold as a JSON list
    (a test repo may hold none, or a symlink, whose blob is its target's path). A shard either
    side lacks is an empty list, since a puzzle's first row makes it and its last removes it."""
    out = []
    for rel in dict.fromkeys(r for p in pids for r in list_rels(p)):
        path = TOOLS.parent / rel
        if _is_shard(rel):
            if not path.parent.is_dir() or path.parent.is_symlink() or path.is_symlink():
                continue
            out.append(rel)
            continue
        head = gitio.run("show", f"HEAD:{rel}", repo=TOOLS.parent)
        try:
            ok = (path.is_file() and not path.is_symlink() and head.returncode == 0
                  and isinstance(json.loads(head.stdout), list)
                  and isinstance(json.loads(path.read_text()), list))
        except ValueError:
            ok = False
        if ok:
            out.append(rel)
    return out


def files_changed():
    """The table files (a shard is one) the tree holds that differ from HEAD's,
    new ones too: what a worker sets aside with its run."""
    out = gitio.out("ls-files", "-m", "-o", "--exclude-standard", "--", REL, *DATA_PATHS, *LIST_RELS, repo=TOOLS.parent)
    return out.split()


def _merger(rel):
    return splice if rel == REL else splice_list if is_list(rel) else splice_json


def _landed(pid, clue):
    """Whether puzzle `pid`'s file in the tree holds a new annotation of clue key
    `clue` ("22a") that the shape detectors pass. By id only: one file is read."""
    import puzzle_paths
    import shape_queue
    try:
        path = puzzle_paths.find(pid)
        entries = json.loads(path.read_text(encoding="utf-8")).get("entries") or [] if path else []
    except (OSError, ValueError, SystemExit):
        return False
    for e in entries:
        if shape_queue.clue_key(e) == clue:
            return bool(e.get("annotation")) and not shape_queue.findings(e, pid=pid)
    return False


def keep_unlanded(base, text, pids):
    """`text` (the list as staged) with back every row of `pids` that `base` (HEAD)
    holds and `text` dropped, unless its clue's new annotation is in the puzzle's
    file and passes. A row leaves the queue in its puzzle's own commit and only
    with the annotation that settled it: a run that was withdrawn, or failed
    validation, has pruned its rows in the tree (done() runs at apply, before the
    check), and those pruned rows must not ride out in anyone's commit
    (mephisto-3304, book-26025, mephisto-3388 lost theirs that way, 10-17)."""
    import shape_queue
    b, t = json.loads(base or "[]"), json.loads(text or "[]")
    have = {r["id"] for r in t}
    back = [r for r in b if r["id"] not in have and r["id"].partition("#")[0] in pids
            and not _landed(*r["id"].partition("#")[::2])]
    if not back:
        return text
    out = list(t)
    for r in back:
        before = [x["id"] for x in b[:b.index(r)]]
        at = max((i + 1 for i, x in enumerate(out) if x["id"] in before), default=0)
        out.insert(at, r)
        have.add(r["id"])
    return shape_queue.dump(out)


def drop_pruned(text, rel, pids):
    """`text` (the list as staged) without the rows the planner's prune dropped from the
    burn tree (prune_shape_queue.take_pending): nothing else commits that edit, so the
    committed list kept its ghost rows (1804 on master against 677 in the burn).
    A row is judged on the puzzle as this commit leaves it: the tree's file for one
    of `pids`, HEAD's for any other. The tree holds other runs' uncommitted hints,
    and a row dropped on one of those left master its old, refused hint with no row
    (times-6645 25d, 12-23: withheld by a bag still in flight, dropped by a
    sibling's commit)."""
    import prune_shape_queue
    import shape_queue
    rows = json.loads(text or "[]")
    def load(pid):
        return (prune_shape_queue._load if pid in pids else prune_shape_queue.load_committed)(pid)
    gone = prune_shape_queue.take_pending(rows, Path(rel).stem if _is_shard(rel) else None, load)
    if not gone:
        return text
    return shape_queue.dump([r for r in rows if r["id"] not in gone])


#: The tables whose row is a claim about its entry's own text, answer or annotation
#: (validate_annotations checks the two together): a row ships only with an entry
#: that changed. blog_disagree is left out: it records that a kept, unchanged
#: annotation was checked against a blog.
BOUND_TABLES = ("setter_error", "source_answer_wrong", "source_clue_wrong")


def _bound_rel(rel):
    return not is_list(rel) and rel != REL and any(f"/{n}" in rel for n in BOUND_TABLES)


def changed_entries(pid):
    """The entry ids ("9-across") of puzzle `pid` whose entry (clue, solution,
    annotation) in this tree differs from HEAD's; None when the tree or HEAD
    holds no such puzzle file, so nothing can be said."""
    import puzzle_paths
    try:
        path = puzzle_paths.find(pid)
        if path is None:
            return None
        now = json.loads(path.read_text(encoding="utf-8")).get("entries") or []
        rel = path.resolve().relative_to(TOOLS.parent.resolve()).as_posix()
        was = gitio.run("show", f"HEAD:{rel}", repo=TOOLS.parent)
        if was.returncode:
            return None
        before = json.loads(was.stdout).get("entries") or []
    except (OSError, ValueError, SystemExit):
        return None
    key = lambda e: f"{e.get('number')}-{e.get('direction')}"
    held = {key(e): e for e in before}
    return {key(e) for e in now if held.get(key(e)) != e}


def hold_unchanged(base, new, pid):
    """`new` (a keyed-JSON table text with pid's rows from the tree) with the rows
    of entries this tree did not change put back as `base` has them. A session's
    row lands in the tree when it is filed, but a bag run whose annotation of
    that entry was refused keeps the old annotation: shipped, the row broke the
    puzzle's validation (canberra-850505 9-across, 12-10: HESITATE became
    TIEHATES over an annotation of TIETHESA)."""
    changed = changed_entries(pid)
    if changed is None:
        return new
    b, n = json.loads(base), json.loads(new)
    out = dict(n)
    for k in set(b) | set(n):
        pid_, _, eid = k.partition("/")
        if pid_ != pid or eid in changed or b.get(k) == n.get(k):
            continue
        if k in b:
            out[k] = b[k]
        else:
            out.pop(k, None)
    if out == n:
        return new
    from json_merge import dump_lines
    return dump_lines(out)


def drop_unfit(base, new, pid):
    """`new` (setter_error.json's text) without the rows of pid's withheld, unannotated
    entries that fit no shape: a row's fodder may be a word only a block of the
    annotation reads off the clue, so it falls with that annotation
    (ftcryptic-11821 9-down, BUDDEN off "Buddenbrooks"). `base`'s row stays where
    it fits. The source_*_wrong rows mend the clue or grid the file holds, hinted
    or not, and are not judged here."""
    import puzzle_paths
    path = puzzle_paths.find(pid)
    if path is None:
        return new
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    bare = {f"{e.get('number')}-{e.get('direction')}" for e in puzzle.get("entries") or []
            if e.get("annotationWithheld") and not e.get("annotation")}
    b, n = json.loads(base), json.loads(new)
    keys = [k for k in n if k.partition("/")[0] == pid and k.partition("/")[2] in bare]
    if not keys:
        return new
    from validate_annotations import setter_error_problems
    out = dict(n)
    for k in keys:
        eid = k.partition("/")[2]
        fits = [r for r in (n[k], b.get(k)) if r and not setter_error_problems(puzzle, eid, r)]
        if fits:
            out[k] = fits[0]
        else:
            del out[k]
    if out == n:
        return new
    from json_merge import dump_lines
    return dump_lines(out)


def stage(*pids):
    """Several ids chain onto one another's result, so a batch commit holds every
    one's rows (staged one at a time, each would rebuild from HEAD and undo the last)."""
    import shape_queue
    info = []
    rels = list(dict.fromkeys(r for p in pids for r in data_rels(p)))
    for rel in (REL, *rels, *_lists(*pids)):
        head = git("show", f"HEAD:{rel}") if rel == REL else _head(rel)
        if is_list(rel):
            with shape_queue.locked():
                donor = _tree_text(rel)
        else:
            donor = _tree_text(rel)
        text = head
        for pid in pids:
            new = _merger(rel)(text, donor, pid)
            if _bound_rel(rel):
                new = hold_unchanged(text, new, pid)
            if rel.endswith("/setter_error.json"):
                new = drop_unfit(text, new, pid)
            text = new
        if is_list(rel):
            text = drop_pruned(text, rel, set(pids))
            text = keep_unlanded(head, text, set(pids))   # after the drop: a pid's unsettled row stays
        info.append(_stage_blob(rel, text))
    git("update-index", "--index-info", input="".join(info))


def _guard(rel):
    """The lock around a read-modify-write of `rel`: the queue's for a LIST_RELS file, the
    tables' for one of theirs, where a sibling's check files rows meanwhile."""
    if rel == REL:
        return contextlib.nullcontext()
    if not is_list(rel):
        return sharded_table.locked(TOOLS / "data")
    import shape_queue
    return shape_queue.locked()


def _write(rel, path, text):
    """The list file is replaced atomically (git add takes no lock and must
    never see it half written); the others as before."""
    if is_list(rel):
        import shape_queue
        if _is_shard(rel) and not json.loads(text or "[]"):
            path.unlink(missing_ok=True)   # a shard with no rows left is not kept
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        shape_queue.write(text, path)
    else:
        from json_merge import write_atomic
        if _is_shard(rel) and not json.loads(text):
            path.unlink(missing_ok=True)   # a shard with no rows left is not kept
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, text)


def revert(pid):
    tree = FETCHER.read_text()
    kept = splice(tree, git("show", f"HEAD:{REL}"), pid)
    if kept != tree:
        FETCHER.write_text(kept)
        print(f"  [{pid}] put its rows of {REL} back as HEAD has them")
    for rel in (*data_rels(pid), *_lists(pid)):
        path = TOOLS.parent / rel
        with _guard(rel):
            text = _tree_text(rel)
            kept = _merger(rel)(text, _head(rel), pid)
            if kept != text:
                _write(rel, path, kept)
                print(f"  [{pid}] put its rows of {rel} back as HEAD has them")


def graft(pid, donor_dir):
    for rel in (REL, *data_rels(pid), *list_rels(pid)):
        donor = Path(donor_dir) / rel
        if is_list(rel) and not donor.is_file():
            donor = Path(donor_dir) / LEGACY_LIST   # set aside before the split: its rows are in the one file
        if not donor.is_file() or not (_is_shard(rel) or (TOOLS.parent / rel).is_file()):
            continue
        path = TOOLS.parent / rel
        with _guard(rel):
            text = _tree_text(rel)
            merge = _merger(rel)
            kept = merge(text, donor.read_text(), pid)
            if kept != text:
                _write(rel, path, kept)
                print(f"  [{pid}] put its rows of {rel} back as the interrupted run left them")


def main(argv):
    if argv == ["paths"]:
        print("\n".join((REL, *DATA_PATHS, *LIST_RELS)))
        return
    if argv == ["files"]:
        # One line each, so none at all when nothing changed: an empty line is a path to its readers.
        for rel in files_changed():
            print(rel)
        return
    if len(argv) == 3 and argv[0] == "graft":
        graft(argv[1], argv[2])
        return
    if argv[:1] == ["stage"] and len(argv) >= 2:
        stage(*argv[1:])
        return
    if len(argv) != 2 or argv[0] != "revert":
        raise SystemExit(__doc__)
    revert(argv[1])


if __name__ == "__main__":
    main(sys.argv[1:])
