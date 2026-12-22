"""SUB_SOLVED: a solution list's answer numbers measure no sub-column cut on the second read."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

H = 30


def box(x, y, text, width=600):
    return (x, y, x + width, y + H, text)


def column():
    clues = [box(100, 100 + 50 * i, f"{n} A clue that runs the width of it (5)") for i, n in enumerate((5, 6, 7, 8, 9))]
    heading = [box(200, 400, "SOLUTION TO PUZZLE No. 341")]
    answers = [box(x, 450 + 50 * i, f"{n} ADMIRER;", 150) for x in (330, 560) for i, n in enumerate((1, 9, 12, 31))]
    return clues + heading + answers


def test_answer_numbers_cut_only_the_first_read():
    boxes = column()
    seen = []
    token = fa.SUB_ANSWERS.set(seen)
    try:
        assert fa.window_cuts(boxes, H)
    finally:
        fa.SUB_ANSWERS.reset(token)
    assert seen
    token = fa.SUB_SOLVED.set(True)
    try:
        assert fa.window_cuts(boxes, H) == []
    finally:
        fa.SUB_SOLVED.reset(token)


def test_heading_read_a_word_a_box():
    words = [(200, 400, 290, 430, "SOLUTION"), (300, 400, 340, 430, "TO"), (350, 400, 470, 430, "PUZZLE")]
    assert fa.under_solution(words, H) == [(200, 430, 470)]
    assert fa.under_solution([box(0, 0, "Solution of the problem (5)")], H) == []


def test_solved_better():
    first = ({"blank": {"3-down": "x", "4-down": "x"}, "clues": 30}, {"entries": []})
    assert fa.solved_better(first, ({"clues": 31}, {"entries": []}))
    assert not fa.solved_better(first, ({"blank": {"3-down": "x"}, "clues": 29}, {"entries": []}))
    assert not fa.solved_better(first, ({"refused": "no reading parses"}, None))


def test_unlinked_head():
    puzzle = {"entries": [{"number": 19, "clue": {"text": "And down Only the blameless should."}},
                          {"number": 8, "clue": {"text": "See 19"}},
                          {"number": 2, "clue": {"text": "And down Under it goes."}}]}
    texts = [e["clue"]["text"] for e in fa.unlinked_head(puzzle)["entries"]]
    assert texts == ["Only the blameless should.", "See 19", "And down Under it goes."]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
