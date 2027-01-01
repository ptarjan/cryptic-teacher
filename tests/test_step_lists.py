"""A page whose clues are the steps of one numbered list (`steps`, tools/step_lists.py): what holds the list and the table to
each other, and how the solve packet and the static page show it."""
import copy

import _calls
import _path  # puts tools/ on sys.path
import page_puzzle
import puzzle_integrity as pi
import solve_packet
import step_lists

PUZZLE = {"id": "x-1", "preamble": "Each step is suggested by its predecessor.", "steps": {
    "list": ["Court.", "1-4 Across.", "**2 Down.", "5 Back-i-6 Across.", "_Salt._"],
    "marks": {"**": "Two letters transposed"}, "notes": [{"steps": [1, 5], "text": "See <here>!"}], "ditto": ["4-across", "5-across"]},
    "entries": [{"number": n, "direction": way, "clue": {"text": text}, **more} for n, way, text, more in (
        (1, "across", "Step 2", {}), (4, "across", "Step 2", {}), (5, "across", "Step 4", {"group": ["5-across", "6-across"]}),
        (6, "across", "See 5", {}), (2, "down", "Step 3", {}))]}


def faults(change=lambda p: None):
    puzzle = copy.deepcopy(PUZZLE)
    change(puzzle)
    return step_lists.faults(puzzle)


def test_the_steps_and_the_table_agree():
    assert faults() == []
    assert step_lists.faults({"entries": PUZZLE["entries"]}) == []
    assert step_lists.named("41 Across in 6 Up.") == ["41-across", "6-down"]


def test_each_way_they_can_disagree_is_said():
    def clue(at, text):
        return lambda p: p["entries"][at]["clue"].update(text=text)
    for change, needle in (
            (clue(0, "Step 3"), "step 3, the clue of 1-across, does not name 1-across"),
            (clue(0, "Step 6"), "is no step of the list"), (clue(0, "Step 0"), "is no step of the list"), (clue(0, ",, 2"), "is no step of the list"),
            (lambda p: p["steps"]["list"].__setitem__(3, "5 Back."), "does not name 6-across"),
            (lambda p: p["steps"]["list"].__setitem__(0, "9 Up."), "names 9-down, no light of the grid"),
            (lambda p: p["steps"].pop("marks"), "the footnote's []"),
            (lambda p: p["steps"]["marks"].update({"*": "One letter misplaced"}), "marks before steps"),
            (lambda p: p["steps"]["notes"][0].update(steps=[6]), "a note on step 6"),
            (lambda p: p["steps"]["ditto"].append("2-down"), "a ditto mark at 2-down"),
            (lambda p: p["steps"]["ditto"].append("6-across"), "a ditto mark at 6-across")):
        said = faults(change)
        assert len(said) == 1 and needle in said[0], (needle, said)


def test_the_filing_gate_asks():
    flags = []
    pi.check_also_printed({**PUZZLE, "steps": {**PUZZLE["steps"], "notes": [{"steps": [9], "text": "x"}]}}, flags)
    assert [f[2] for f in flags] == ["steps: a note on step 9, which is not in the list"], flags


def test_the_list_is_shown():
    said = "\n".join(solve_packet.preamble_lines(PUZZLE))
    assert "  3. **2 Down.\n" in said and "  ** Two letters transposed\n  Note on 1, 5: See <here>!" in said, said
    page = "".join(page_puzzle.steps_list(PUZZLE))
    assert "<li>**2 Down.</li>" in page and "1, 5. See &lt;here&gt;!" in page and "<i>Salt.</i>" in page, page
    assert page_puzzle.steps_list({}) == []


UNTABLED = {"id": "x-2", "steps": {"list": ["Court.", "1-4A.", "Beaten by 2D, _i.e._ 5-Back-s", "5-B of 32U", "1A again.", "Court."],
                                   "table": False, "numbers": {"5": 15, "6": 1}},
            "entries": [{"number": n, "direction": way, "clue": {"text": text}} for n, way, text in (
                (1, "across", "Steps 2 and 5"), (4, "across", "Step 2"), (5, "across", "Step 4"), (2, "down", "Step 3"),
                (32, "down", "Step 4"), (6, "across", ""))]}


def test_a_page_with_no_table_has_the_steps_that_name_a_light_for_its_clue():
    assert step_lists.faults(UNTABLED) == []
    assert step_lists.lines(UNTABLED["steps"])[3:] == ["4. 5-B of 32U", "15. 1A again.", "1. Court."]
    page = "".join(page_puzzle.steps_list(UNTABLED))
    assert '<li>5-B of 32U</li><li value="15">1A again.</li><li value="1">Court.</li>' in page, page
    for change, needle in (
            (lambda p: p["entries"][0]["clue"].update(text="Step 2"), "make it 'Steps 2 and 5'"),
            (lambda p: p["entries"][5]["clue"].update(text="Step 1"), "make it ''"),
            (lambda p: p["entries"].pop(3), "a step names 2-down, no light of the grid"),
            (lambda p: p["steps"]["numbers"].update({"4": 6}), "number 6 at step 4"),
            (lambda p: p["steps"]["numbers"].update({"4": 2}), "number 2 at step 4"),
            (lambda p: p["steps"].update(ditto=["1-across"]), "ditto with no table"),
            (lambda p: p["steps"].pop("table"), "`numbers` is of a page with no table")):
        puzzle = copy.deepcopy(UNTABLED)
        change(puzzle)
        assert needle in "\n".join(step_lists.faults(puzzle)), (needle, step_lists.faults(puzzle))


if __name__ == "__main__":
    _calls.run(globals())
