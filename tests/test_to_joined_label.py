"""A label naming two linked answers with "to" between them, "3, 4 to 3, 22, 15." (Canberra Times 1986-10-17)."""
import _calls
import _path  # puts tools/ on sys.path

import file_held_copies
import file_penguin_puzzle
import file_trove_puzzles


def typed(tmp_path, line):
    path = tmp_path / "read.txt"
    path.write_text(line + "\n", encoding="utf-8")
    clues, why = file_held_copies.typed_clues([path])
    assert why is None
    return clues


def test_the_label_is_one_label_and_the_counts_are_two_answers(tmp_path):
    clues = typed(tmp_path, "D 3,4 to 3,22,15. Extent of the week? (3, 3, 6, 9: 3, 3, 5, 8)")
    assert clues == {"3-down": ("(3, 4, 3, 22, 15) Extent of the week?", "3,3,6,9;3,3,5,8")}


def test_words_with_to_and_one_count_are_no_label(tmp_path):
    clues = typed(tmp_path, "D 3,4 to 3,22,15. Extent of the week? (9)")
    assert clues["3-down"] != ("(3, 4, 3, 22, 15) Extent of the week?", "9")


def test_the_long_count_of_two_answers_ends_the_clue():
    parsed, why = file_trove_puzzles.clues("3, 4, 3, 22, 15 Extent of the week? (3,3,6,9;3,3,5,8) 22 See 3.")
    assert why is None
    assert parsed[0]["enums"] == {"3,3,6,9;3,3,5,8"}
    assert parsed[0]["text"] == "Extent of the week?"


def test_a_light_read_twice_has_each_break_once():
    by_id = {"3-down": {"length": 6}, "4-down": {"length": 4}}
    out = file_penguin_puzzle.separators(["3-down", "4-down", "3-down"], by_id, "3,3,4,3,3")
    assert out["3-down"] == [{"at": 3, "mark": ","}, {"at": 6, "mark": ","}]


if __name__ == "__main__":
    _calls.run(globals())
