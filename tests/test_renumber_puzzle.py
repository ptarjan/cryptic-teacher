#!/usr/bin/env python3
"""`renumber_puzzle.py --swap` exchanges the side-list rows of two puzzles filed under each other's number."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import provenance
import renumber_puzzle
import sharded_table


def test_a_swap_exchanges_the_rows_of_both():
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp) / "tools" / "data"
        data.mkdir(parents=True)
        sharded_table.update("source_clue_wrong", {"times-17199/3-down": ["a", "b", "c"],
                                                   "times-17200/1-across": ["d", "e", "f"]}, data)
        (data / "lone.json").write_text('["times-17199"]\n')
        renumber_puzzle.swap_rows("times-17199", "times-17200", data)
        assert sharded_table.load("source_clue_wrong", data) == {"times-17200/3-down": ["a", "b", "c"],
                                                                 "times-17199/1-across": ["d", "e", "f"]}
        assert json.loads((data / "lone.json").read_text()) == ["times-17200"]


def test_a_book_s_puzzle_moved_to_its_paper_has_no_book_block():
    url = "https://archive.org/details/listenercrosswor0000unse"
    book = provenance.stamp({"id": "book-31044", "number": 31044, "year": 2002, "entries": [], "source": {"url": url}}, "tools/acquire_book.py")
    assert book["source"]["book"]["numberInBook"] == 44
    paper = renumber_puzzle.moved(book, "listener-3098", "1991-05-18")
    assert "book" not in paper["source"] and "year" not in paper and paper["source"]["acquiredBy"] == "tools/acquire_book.py"
    assert not [fault for fault in provenance.check(paper) if "book" in fault]
    try:
        renumber_puzzle.moved(paper, "times-17199", "1991-05-18")
    except SystemExit:
        return
    raise AssertionError("a paper's puzzle was moved to another series")


if __name__ == "__main__":
    test_a_book_s_puzzle_moved_to_its_paper_has_no_book_block()
    test_a_swap_exchanges_the_rows_of_both()
    print("ok")
