#!/usr/bin/env python3
"""`renamed_ids.py --stage` carries every side list of tools/data to a renamed puzzle's new id (12-28: seven
renumbered Telegraphs kept their lattice and source_clue_wrong rows under the old numbers until mended by hand)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import renamed_ids
import sharded_table


def test_a_staged_rename_takes_its_side_lists_with_it():
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": "/dev/null"}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        data = root / "tools" / "data"
        data.mkdir(parents=True)
        (root / "puzzles").mkdir()

        def git(*a):
            return subprocess.run(["git", "-C", tmp, *a], env=env, check=True, capture_output=True, text=True).stdout

        (root / "puzzles" / "telegraph-13761.json").write_text('{"id": "telegraph-13761", "entries": [1, 2, 3]}\n')
        renamed_ids.write({}, data / "renamed_ids.json")
        sharded_table.update("source_clue_wrong", {"telegraph-13761/3-down": ["a", "b", "c"],
                                                   "telegraph-137610/1-across": ["d", "e", "f"]}, data)
        (data / "own_lattice_ids.json").write_text('{"note": "n", "ids": ["telegraph-13761", "telegraph-137610"]}\n')
        (data / "printed_letters.json").write_text('{\n "telegraph-13761/1-across": "x"\n}\n')
        (data / "typed_pages.tsv").write_text("telegraph-13761\topus\ntelegraph-137610\topus\n")
        (data / "reflag_queue.json").write_text('{"telegraph":[13761,137610]}')
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "a")
        git("mv", "puzzles/telegraph-13761.json", "puzzles/telegraph-13764.json")

        was = renamed_ids.ROOT, renamed_ids.MAP
        renamed_ids.ROOT, renamed_ids.MAP = root, data / "renamed_ids.json"
        try:
            assert renamed_ids.main(["--stage"]) == 0
        finally:
            renamed_ids.ROOT, renamed_ids.MAP = was
        assert renamed_ids.read(data / "renamed_ids.json") == {"telegraph-13761": "telegraph-13764"}
        assert sorted(sharded_table.load("source_clue_wrong", data)) == \
            ["telegraph-137610/1-across", "telegraph-13764/3-down"]
        assert json.loads((data / "own_lattice_ids.json").read_text())["ids"] == ["telegraph-13764", "telegraph-137610"]
        assert list(json.loads((data / "printed_letters.json").read_text())) == ["telegraph-13764/1-across"]
        assert (data / "typed_pages.tsv").read_text() == "telegraph-13764\topus\ntelegraph-137610\topus\n"
        assert json.loads((data / "reflag_queue.json").read_text()) == {"telegraph": [13764, 137610]}
        assert not git("diff", "--name-only")


def shown(renamed, *held, listed=()):
    """The ids without_copies leaves of the files `held`."""
    return [p.stem for p in renamed_ids.without_copies([Path(f"{i}.json") for i in held], renamed,
                                                       {frozenset(pair) for pair in listed})]


def test_a_book_copy_of_a_live_book_is_hidden_for_a_listed_pair_only():
    pair = ("book-23185", "book-19005")
    row = dict([pair])
    assert shown(row, *pair, listed=[pair]) == ["book-19005"]
    assert shown(row, *pair) == [*pair], "an unlisted row between books only corrects a position"
    assert shown(row, "book-23185", listed=[pair]) == ["book-23185"], "the kept book must be held"
    both_ways = {"book-23185": "book-19005", "book-19005": "book-23185"}
    assert shown(both_ways, *pair, listed=[pair]) == [*pair], "a loop hides neither"
    third = ("book-19005", "book-40001")
    chain = dict([pair, third])
    assert shown(chain, *pair, "book-40001", listed=[pair, third]) == ["book-23185", "book-40001"], \
        "a book that is hidden itself hides no other"
    paper = {"book-23005": "telegraph-19859"}
    assert shown(paper, "book-23005", "telegraph-19859") == ["telegraph-19859"], "a newspaper's needs no listing"


def test_every_hidden_book_copy_keeps_a_reprint_row():
    """The index counts a source as listed, or as a `reprints` row: a copy that is neither fails the whole build."""
    pair, unlisted, paper = ("book-23185", "book-19005"), ("book-23186", "book-19006"), ("book-23005", "telegraph-19859")
    rows, held = dict([pair, unlisted, paper]), [*pair, *unlisted, *paper]
    live = shown(rows, *held, listed=[pair])
    assert renamed_ids.reprinted_in(rows, set(live), {frozenset(pair)}) == dict([pair, paper])
    assert set(held) - set(live) == {pair[0], paper[0]}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
