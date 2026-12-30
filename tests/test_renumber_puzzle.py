#!/usr/bin/env python3
"""`renumber_puzzle.py --swap` exchanges the side-list rows of two puzzles filed under each other's number."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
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


if __name__ == "__main__":
    test_a_swap_exchanges_the_rows_of_both()
    print("ok")
