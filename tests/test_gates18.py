"""Rules of tools/file_typed_pages.py for a black-square grid printed lopsided, and a look that saw no count. Made-up words."""
import _calls
import _path  # puts tools/ on sys.path
import enumeration
import file_typed_pages as typed


LOPSIDED = ["...#.", ".#...", ".....", ".#.#.", "....."]


def full_clues(rows):
    return {light: ("Words here", str(n)) for light, n in typed.lengths_of(rows).items()}


def test_a_lopsided_grid_stands_only_where_every_count_is_its_lights():
    clues = full_clues(LOPSIDED)
    assert typed.lopsided(LOPSIDED, clues)
    light = next(iter(clues))
    assert not typed.lopsided(LOPSIDED, {**clues, light: ("Words here", None)})
    assert not typed.lopsided(LOPSIDED, {**clues, light: ("Words here", "2")})
    assert not typed.lopsided(LOPSIDED, {k: v for k, v in clues.items() if k != light})
    assert not typed.lopsided(LOPSIDED, None)


def test_a_look_that_saw_no_count_drops_a_typed_one():
    def left(look, row=True, more=None, reader="Iron used so."):
        readings, looks = {"sonnet": {"4-down": (reader, "7")}}, {"opus-1": {"4-down": (look, None)}, **(more or {})}
        typed.counts_unseen("x-1", readings, looks, {"x-1": {"4-down": "seen"}} if row else {})
        return readings["sonnet"]["4-down"][1], looks["opus-1"]["4-down"][0]
    assert left("Iron used so. (no count printed)") == (None, "Iron used so.")
    assert left("Iron used so.") == ("7", "Iron used so.")  # a look that says nothing of the count
    assert left("Iron used so. (no count printed)", row=False)[0] == "7"
    assert left("Tin used so. (no count printed)")[0] == "7"
    assert left("Iron used so. (no count printed)", more={"opus-2": {"4-down": ("Iron used so.", "7")}})[0] == "7"


def test_a_figure_that_is_a_digit_total_is_no_count():
    said = {"opus": {"9-down": ("K + L", "1"), "10-down": ("M + N (j)", None)}}
    says = "solvers must use the answer's SDT (given in parentheses)."
    typed.totals_not_counts(said, [says, "Another preamble."])
    assert said["opus"]["9-down"] == ("K + L", "1")
    typed.totals_not_counts(said, [says, says])
    assert said["opus"] == {"9-down": ("K + L (1)", None), "10-down": ("M + N (j)", None)}


def test_the_lengths_of_answer_and_entry_go_back_into_the_words():
    says = ("The first number in brackets is the number of digits in the clue answer; the second number is the length of the "
            "grid entry.")
    said = {"opus": {"1-across": ("26", "4,4"), "2-down": ("7", None)}}
    typed.totals_not_counts(said, [says, "Another preamble."], typed.settled_grid.ANSWER_ENTRY)
    assert said["opus"]["1-across"] == ("26", "4,4")
    typed.totals_not_counts(said, [says, says], typed.settled_grid.ANSWER_ENTRY)
    assert said["opus"] == {"1-across": ("26 (4,4)", None), "2-down": ("7", None)}
    for preamble, text, marked in ((says, "26 (4,4)", True), (says, "26 (4)", None), ("Another.", "26 (4,4)", None)):
        puzzle = {"preamble": preamble, "entries": [{"clue": {"text": text}}]}
        typed.totals_marked(puzzle)
        assert puzzle["entries"][0]["clue"].get("pairedCount") is marked, text


def test_the_score_of_the_last_guess_is_no_count():
    says = "In this puzzle, every six-letter word is clued by four guess-words, each given its respective score."
    guesses, plain = ("LATEST (4,2) GRAFTS (3,1) CRANED", "3,0"), ("Simple American machine", "8")
    def read(preamble, clue):
        said = {"opus": {"1-across": clue, "2-down": plain}}
        typed.scores_not_counts(said, [says, preamble])
        assert said["opus"]["2-down"] == plain
        return said["opus"]["1-across"]
    assert read(says, guesses) == ("LATEST (4,2) GRAFTS (3,1) CRANED (3,0)", None)
    assert read("Every word is clued normally.", guesses) == guesses
    for other in (("LATEST (4,2) GRAFT (3,1) CRANED", "3,0"), ("LATEST (4,2) GRAFTS (3,1) CRANED", "6"),
                  ("LATEST (4,2) GRAFTS (3,1) CRANED", "7,0"), ("LATEST (4,2) grafts CRANED", "3,0"), ("CRANED", "3,0")):
        assert read(says, other) == other, other
    for preamble, marked in ((says, True), ("Another.", None)):
        puzzle = {"preamble": preamble, "entries": [{"clue": {"text": "LATEST (4,2) CRANED (3,0)"}}]}
        typed.totals_marked(puzzle)
        assert puzzle["entries"][0]["clue"].get("pairedCount") is marked


def test_a_digit_total_is_marked_so_the_writer_keeps_it():
    def marked(preamble, **clue):
        puzzle = {"preamble": preamble, "entries": [{"clue": clue}]}
        typed.totals_marked(puzzle)
        return clue.get("pairedCount")
    says = "using the answer's SDT (given in parentheses)."
    assert marked(says, text="K,L,M (2)") is True
    assert marked(says, text="K,L,M (j)") is None
    assert marked(says, text="K,L,M (2)", enumeration="3") is None
    assert marked("Another preamble.", text="K,L,M (2)") is None


def test_a_marked_figure_that_is_no_lights_length_stays_on_the_words():
    kept = {"text": "K,L,M,N,P (2)", "pairedCount": True}
    assert not enumeration.unsplit(kept, {5})
    assert enumeration.unsplit(kept, {2})  # it fills the light: a count
    assert enumeration.unsplit(kept)
    assert enumeration.unsplit({"text": "K,L,M,N,P (2)"}, {5})


if __name__ == "__main__":
    _calls.run(globals())
