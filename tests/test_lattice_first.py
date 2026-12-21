#!/usr/bin/env python3
# LATTICE_FIRST: the lattice window leads the alternate windows of read_page's loop.
#
#     python3 tests/test_lattice_first.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa


def test_lattice_leads():
    kinds = ["lead", "underleft", "ringed", "titlequarters", "latticegrid", "grow", "sideright"]
    got = sorted(kinds, key=fa.alt_rank)
    assert got[0] == "latticegrid", got
    assert got[1] == "titlequarters" and got[2] == "ringed", got


def test_rest_keep_their_order():
    kinds = ["lead", "underleft", "grow", "sideright", "headrow"]
    assert sorted(kinds, key=fa.alt_rank) == kinds  # sorted() is stable: no kind of the rest moves


def test_ranks():
    assert fa.alt_rank("latticegrid") < fa.alt_rank("titlequarters") < fa.alt_rank("ringed") < fa.alt_rank("lead")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
