#!/usr/bin/env python3
# Does a bag's check read its own puzzles and the named stores, and no more of the set?
#
#     python3 tests/test_bag_reads.py
#
# A scratch checkout holds a series of puzzles, the stores in a scratch home. A clue of a puzzle is corrected, which is
# what has the write gate ask after other puzzles: which share its clues (clue_index.Covered), and what those numbered
# near it answer (peer_puzzles). git must not be asked to list all of puzzles, no other puzzle may be opened, and every
# verdict must be the one the whole listing gives. Then what changes under the stores: commits, writes not committed
# yet, deleted files, another checkout's rows dropped, a store that is broken.
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import annotate_bag
import annotate_check
import clue_index
import peer_puzzles
import puzzle_integrity
import puzzle_paths
import puzzle_write

WORDS = "amber birch cedar daisy elder fennel garlic hazel iris jasmine kale lemon".split()
SEEN, WATCH = [], [False]


def watch(event, args):
    """Every file opened and every program started while WATCH is on."""
    if WATCH[0] and event == "open" and isinstance(args[0], (str, os.PathLike)):
        SEEN.append(os.fspath(args[0]))
    elif WATCH[0] and event == "subprocess.Popen":
        SEEN.append("$ " + " ".join(map(str, args[1])))


sys.addaudithook(watch)


@contextlib.contextmanager
def watched():
    SEEN.clear()
    WATCH[0] = True
    try:
        yield SEEN
    finally:
        WATCH[0] = False


def puzzle(number, tag):
    """Twelve clues that only `tag` shares."""
    return {"id": f"times-{number}", "entries": [
        {"number": i, "direction": "across", "position": {"x": 0, "y": i}, "length": len(w), "solution": w.upper(),
         "clue": {"text": f"The {w} seen by {tag} at dusk"}} for i, w in enumerate(WORDS, 1)]}


def corrected(p, n=1):
    """`p` with its first `n` clues reworded."""
    return {**p, "entries": [{**e, "clue": {"text": e["clue"]["text"] + " corrected"}} if i < n else e
                             for i, e in enumerate(p["entries"])]}


class Tree:
    def __init__(self, tmp, monkeypatch):
        self.root = tmp / "repo"
        self.store = tmp / "store"
        monkeypatch.setattr(puzzle_paths, "PUZZLE_DIR", self.root / "puzzles")
        monkeypatch.setattr(puzzle_paths, "ROOT", self.root)
        monkeypatch.setattr(clue_index, "STORE_DIR", self.store)
        monkeypatch.setattr(peer_puzzles, "STORE", self.store / "peers.sqlite")
        monkeypatch.setattr(puzzle_write, "_CLUE_INDEX", None)
        monkeypatch.setattr(puzzle_write, "_DRY_INDEX", None)
        for n in range(100, 140):
            self.file(puzzle(n, f"walker {n}"))
        self.git("init", "-q")
        self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                              check=True, capture_output=True, text=True).stdout

    def file(self, p):
        path = self.root / "puzzles" / "times" / "2020" / f"{p['id']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(p))
        return path

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "puzzles")

    def verdict(self, old, new):
        """What check_not_become_copy says; it must be what the index of every file says."""
        def said():
            try:
                puzzle_write.check_not_become_copy(old, new)
                return ""
            except puzzle_integrity.RefusedWrite as err:
                return str(err)
        got = said()
        rewrite, puzzle_write.rewrite_index = puzzle_write.rewrite_index, clue_index.ClueIndex.build
        try:
            assert said() == got, (said(), got)
        finally:
            puzzle_write.rewrite_index = rewrite
        return got


def outside(seen, *bag):
    """What `seen` names that a check of `bag` may not read."""
    return [s for s in seen if ("ls-files" in s and s.startswith("$"))
            or ("/puzzles/" in s and s.endswith(".json") and Path(s).stem not in bag)]


def gate(old, new):
    """What a write that corrects a clue asks of other puzzles."""
    puzzle_write.check_not_become_copy(old, new)
    flags = []
    puzzle_integrity.check_new_foreign_answers(old, new, flags)
    return flags


def test_a_corrected_clue_reads_only_its_own_puzzle(tmp_path, monkeypatch):
    Tree(tmp_path, monkeypatch)
    old = puzzle(120, "walker 120")
    first = gate(old, corrected(old))   # fills the stores
    with watched() as seen:
        # The next of the bag, its neighbours in the store: 100 to 139 less itself, all but those over 20 away.
        assert gate(old, corrected(old, 2)) == first
    assert seen and not outside(seen, "times-120"), outside(seen, "times-120")


def test_a_gate_on_one_puzzle_lists_no_series(tmp_path, monkeypatch):
    # c90a69ec287: after 16 of the ~60 neighbours it listed every year of the series, held or not.
    Tree(tmp_path, monkeypatch)
    listed, real = [], puzzle_paths._folder_listing
    monkeypatch.setattr(puzzle_paths, "_folder_listing", lambda series: listed.append(series) or real(series))
    old = puzzle(120, "walker 120")
    for _ in range(2):
        gate(old, corrected(old))
    assert not listed, listed


def test_a_commit_since_is_taken_from_git(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    old = puzzle(120, "walker 120")
    assert tree.verdict(old, corrected(old)) == ""
    tree.file(puzzle(139, "nobody"))
    tree.file(puzzle(90, "a newcomer"))
    tree.commit()
    with watched() as seen:
        puzzle_write.check_not_become_copy(old, corrected(old))
    assert not outside(seen), outside(seen)
    said = tree.verdict(old, {**puzzle(120, "a newcomer")})
    assert "times-90" in said, said
    assert tree.verdict(old, puzzle(120, "walker 139")) == "", "what 139 no longer holds"
    assert "times-139" in tree.verdict(old, puzzle(120, "nobody"))


def test_a_write_not_committed_yet_is_seen(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    old = puzzle(120, "walker 120")
    assert tree.verdict(old, corrected(old)) == ""
    beside = puzzle(121, "someone else")
    clue_index.keep(tree.file(beside).read_text())   # as write_puzzle_file does
    assert "times-121" in tree.verdict(old, puzzle(120, "someone else"))
    tree.file(puzzle(121, "walker 121")).unlink()
    assert tree.verdict(old, puzzle(120, "someone else")) == "", "a deleted puzzle is no copy"


def test_the_writer_keeps_what_it_writes(tmp_path, monkeypatch):
    Tree(tmp_path, monkeypatch)
    old, kept = puzzle(120, "walker 120"), []
    monkeypatch.setattr(puzzle_write, "prepared", lambda path, p, *a: p)
    monkeypatch.setattr(puzzle_write, "write_shim", lambda *a: None)
    monkeypatch.setattr(puzzle_paths, "file_for", lambda p: puzzle_paths.find(p["id"]))
    monkeypatch.setattr(clue_index, "keep", lambda text: kept.append(json.loads(text)["id"]))
    path = puzzle_paths.find("times-120")
    puzzle_write.write_puzzle_file(path, {**old, "setter": "Z"})
    assert kept == [], "the same clues are in the store"
    puzzle_write.write_puzzle_file(path, corrected(old))
    assert kept == ["times-120"], kept


def test_a_near_copy_is_refused_as_by_the_whole_index(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    twin = corrected(puzzle(130, "walker 120"), 3)
    tree.file(twin)
    tree.commit()
    old = puzzle(120, "walker 120")
    # Clues 4 on differ from the twin's where they are corrected: 8 of 12 are its, 9 (under the bar), then 10.
    assert tree.verdict(corrected(old, 7), corrected(old, 6)) == ""
    assert "times-130" in tree.verdict(corrected(old, 6), corrected(old, 5))
    assert tree.verdict(corrected(old, 5), corrected(old, 4)) == "", "one that matched already is left"


def test_a_dry_run_of_a_new_puzzle_lists_nothing_and_says_what_a_write_does(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    misread = puzzle(131, "walker 131")
    for e in misread["entries"][5:]:
        e["clue"]["text"] = e["clue"]["text"][:-2] + "xk"
    fresh, copies = puzzle(900, "nobody yet"), [puzzle(901, "walker 130"), {**misread, "id": "book-902"}]
    puzzle_write.rewrite_index()   # fills the store
    monkeypatch.setattr(puzzle_write, "_CLUE_INDEX", None)
    whole = clue_index.ClueIndex.build()

    def said(p, index):
        try:
            return puzzle_write.check_not_copy(p, record=False, index=index)
        except puzzle_integrity.RefusedWrite as err:
            return str(err)
    with watched() as seen:
        got = [said(p, puzzle_write.dry_index()) for p in (fresh, *copies)]
    # the puzzles its clues are found in are read as they are on the disk
    assert not outside(seen, "times-130", "times-131"), outside(seen, "times-130", "times-131")
    assert got == [said(p, whole) for p in (fresh, *copies)]
    assert got[0] == [] and "times-130" in got[1] and "times-131" in got[2], got
    clue_index.keep(tree.file(puzzle(903, "a run beside this one")).read_text())
    monkeypatch.setattr(puzzle_write, "_DRY_INDEX", None)
    assert "times-903" in said(puzzle(904, "a run beside this one"), puzzle_write.dry_index())


def test_dropped_rows_and_a_broken_store(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    old = puzzle(120, "walker 120")
    tree.verdict(old, corrected(old))
    [store] = [p for p in tree.store.glob("clue-keys-*.sqlite")]
    conn = clue_index._connect(store)
    while clue_index._fold(conn, None):
        pass
    assert clue_index._covers(conn)
    conn.executemany("INSERT INTO rows(blob, pid, nkeys) VALUES(?,?,?)",
                     [(bytes([i // 256, i % 256]), "x-1", 0) for i in range(2000)])
    assert clue_index._drop_dead(conn, set()) and not clue_index._covers(conn), "it vouches for no commit now"
    conn.close()
    assert "times-130" in tree.verdict(old, puzzle(120, "walker 130"))
    for path in (store, peer_puzzles.STORE):
        path.write_bytes(b"not a database" * 100)
        for f in path.parent.glob(path.name + "-*"):
            f.unlink()
    with contextlib.redirect_stderr(io.StringIO()):
        assert "times-130" in tree.verdict(old, puzzle(120, "walker 130"))
        assert gate(old, corrected(old)) == []


def test_a_peer_is_as_the_disk_has_it(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    with peer_puzzles.peers() as get:
        assert get("times-121")["entries"][0]["solution"] == "AMBER" and get("times-999") is None
    p = puzzle(121, "walker 121")
    p["entries"][0].update(solution="UMBER", annotation={"blocks": []})
    tree.file(p)
    tree.file(puzzle(999, "late"))
    with peer_puzzles.peers() as get:
        assert get("times-121")["entries"][0]["solution"] == "UMBER"
        assert "annotation" not in get("times-121")["entries"][0] and get("times-999")
    puzzle_paths.find("times-121").unlink()
    with peer_puzzles.peers() as get:
        assert get("times-121") is None


def test_foreign_answers_are_still_named(tmp_path, monkeypatch):
    tree = Tree(tmp_path, monkeypatch)
    old = {**puzzle(120, "walker 120"), "entries": puzzle(120, "walker 120")["entries"][:6]}
    for e, w in zip(old["entries"], "QUIET ROUND STOLE TOWER UNION VOTES".split()):
        e["solution"] = w
    owner = puzzle(125, "x")
    for e in owner["entries"]:
        e["clue"]["text"] = f"Wholly different words {e['number']}"
    tree.file(owner)
    new = {**old, "entries": puzzle(120, "walker 120")["entries"][:6]}
    for _ in range(2):   # read from the file, then from the store
        flags = []
        puzzle_integrity.check_new_foreign_answers(old, new, flags)
        assert [f[0] for f in flags] == ["FIT"], flags
        assert "times-1" in flags[0][2]


def test_a_bag_check_lists_the_series_once(tmp_path, monkeypatch):
    Tree(tmp_path, monkeypatch)
    monkeypatch.setattr(annotate_bag, "TOOLS", tmp_path)
    monkeypatch.setattr(annotate_bag, "bag_redo_gate", lambda pid, part: [])

    def main(argv):
        for _ in range(40):   # as the shape rules do, a clue at a time
            assert puzzle_paths.find_listed(argv[0])
        old = puzzle(int(argv[0][6:]), f"walker {argv[0][6:]}")
        assert gate(old, corrected(old)) == []
        print(f"annotate_check {argv[0]}: {annotate_bag.DONE}")
        return 0
    monkeypatch.setattr(annotate_check, "main", main)
    bag = [f"times-{n}" for n in range(118, 123)]
    path = tmp_path / "_ann_bag_times-118.json"
    path.write_text(json.dumps({pid: {} for pid in bag}))
    listed, real = [], puzzle_paths._folder_listing
    monkeypatch.setattr(puzzle_paths, "_folder_listing", lambda series: listed.append(series) or real(series))
    gate(puzzle(120, "walker 120"), corrected(puzzle(120, "walker 120")))   # the stores a machine has
    for n in (98, 141, 142, *range(100, 140)):
        with peer_puzzles.peers() as get:
            get(f"times-{n}")
    listed.clear()
    with watched() as seen, contextlib.redirect_stdout(io.StringIO()):
        assert annotate_bag.check(path) == 0
    assert listed == ["times"], listed
    assert not outside(seen, *bag), outside(seen, *bag)
    assert [s for s in seen if s.endswith("_ann_times-118.json")], "the watch saw the check"


if __name__ == "__main__":
    _calls.run(globals())
