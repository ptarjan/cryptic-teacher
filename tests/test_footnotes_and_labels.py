"""Marks a page prints outside its clues' words: footnotes under a page of no preamble, and a label that runs on in words."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import puzzle_write


def test_footnotes_alone_are_filed_and_a_label_in_words_is_not_said_twice():
    kept = dict(puzzle_write.PREAMBLE_ROWS)
    puzzle_write.PREAMBLE_ROWS.update({"p-1": {"preamble": "* Last letter missing."}, "p-2": {"preamble": "Fill it in."}})
    try:
        for pid, filed in (("p-1", "* Last letter missing."), ("p-2", None)):
            puzzle = {"id": pid, "entries": []}
            assert typed.typed_preamble(puzzle, {}, {}, "p") is None
            assert puzzle.get("preamble") == filed, pid
    finally:
        puzzle_write.PREAMBLE_ROWS.clear()
        puzzle_write.PREAMBLE_ROWS.update(kept)
    label = "36 rev. and 2 letters transposed."
    assert typed.without_copy("and 2 letters transposed. quam tua ne", label) == "quam tua ne"
    assert typed.without_copy("and 20 Goes on", "14 and 20") == "Goes on"


def test_what_a_row_reads_of_the_preamble_goes_on_a_fresh_filing_of_it():
    """Listener 3329's bases are its row's; its first filing carried the grants alone and was refused."""
    row = {"preambleGrants": [], "noteNames": {"A": "la"}, "numberBases": {"across": [9]}}
    kept = dict(puzzle_write.PREAMBLE_ROWS)
    puzzle_write.PREAMBLE_ROWS.update({"p-1": row, "p-2": {**row, "preamble": "Another wording."}})
    try:
        for pid, preamble, filed in (("p-1", "Fill it in.", row), ("p-1", None, {}), ("p-2", "Fill it in.", {}),
                                     ("p-3", "Fill it in.", {})):
            puzzle = {"id": pid, "entries": [], **({"preamble": preamble} if preamble else {})}
            before = dict(puzzle)
            puzzle_write.lay_reading(puzzle)
            assert puzzle == {**before, **filed}, (pid, preamble)
    finally:
        puzzle_write.PREAMBLE_ROWS.clear()
        puzzle_write.PREAMBLE_ROWS.update(kept)


if __name__ == "__main__":
    _calls.run(globals())
