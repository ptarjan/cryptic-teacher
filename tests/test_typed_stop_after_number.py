"""A stop after a typed clue's number does not stop the line being a clue."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import _calls
import file_held_copies


def test_stop_after_number(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("D 3. (rev.). Cunning (twice beheaded).\nA 1 Offensive defence.\n", encoding="utf-8")
    clues, why = file_held_copies.typed_clues([path])
    assert why is None
    assert clues["3-down"][0] == "(rev.). Cunning (twice beheaded)."
    assert file_held_copies.vanishing(path) is None


if __name__ == "__main__":
    _calls.run(globals())
