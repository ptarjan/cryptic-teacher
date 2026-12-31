"""A page whose numbered clues are for words lying somewhere down the columns (`columnWords`, tools/column_words.py): a made-up page on
the shape of one, filed from two readers' typing and held to its bars, its preamble and, once solved, its columns."""
import _calls
import _listener_page  # before any tool: it sets the media folder

import copy

import column_words
import groups
import puzzle_integrity
import puzzle_tags

GRID = "r..\n...\n...\n...\n"
ROWS = GRID.split()
PREAMBLE = ("The following narrative contains the Across clues and they provide five pairs of homonyms of from one to three letters. One only of each "
            "pair is to be fitted into the diagram, with the help of a number of words which read downwards. There is at least one of these in each "
            "column (there are two in each of columns one, and three), and they are clued as they occur column by column from left to right, but their "
            "exact position is not indicated on the diagram. The unclued letters in each column do not form words but may be arranged as follows: XI "
            "The completed puzzle is a list.")
LINES = ["= The first man you meet on the road is a tall soldier who sold a brown horse to a farmer.", "= [1] See 4.", "- [2] Upon the river (2)",
         "- [3] Live as a stone (2)", "- [4 and 1] Home, by the table (2,2)", "- [5 rev.] Leave the garden (2)"]
FILL, ANSWERS = ["ABI", "TEN", "OXO", "NIG"], {"2": "ON", "3": "BE", "4 and 1": "INAT", "5 rev.": "GO"}


def filed(folder, patch, lines=LINES, preamble=PREAMBLE, txt="", second=None, grid=GRID):
    files = [f"typed/{reader}/{_listener_page.PID}.grid" for reader in ("one", "two")]
    return _listener_page.filed(folder, patch, {"txt": txt, "grid": grid, "loose": "\n".join(lines) + "\n",
                                                "note.txt": f"title: Made up\npreamble: {preamble}\n"}, second=second,
                                settled={"method": "readings", "rows": grid.split(), "files": files})


def solved(p, fill=FILL, answers=ANSWERS):
    p = copy.deepcopy(p)
    for e in p["entries"]:
        e["solution"] = "".join(fill[y][x] for x, y in groups.cells(e))
    for line in p["offGrid"]:
        if line.get("label") in answers:
            line["solution"] = answers[line["label"]]
    return p


def test_the_page_files_and_its_answers_are_held_to_the_columns(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions"), result
    assert p["columnWords"] == {"1": 2, "3": 2} and p["noNumbers"] is True and "columnWords" in puzzle_tags.KEY_TAGS["puzzle"]
    assert [e["length"] for e in p["entries"]] == [1, 2, 3, 3, 3] and {e["direction"] for e in p["entries"]} == {"across"}
    assert [line.get("label") for line in p["offGrid"]] == [None, "1", "2", "3", "4 and 1", "5 rev."]
    for q in (p, solved(p)):
        flags = []
        for check in (puzzle_integrity.check_paths, puzzle_integrity.check_grid):
            check(q, flags)
        assert not flags and not puzzle_integrity.loose_faults(q), flags
    for why, q in (("do not lie down", solved(p, ["ABI", "TEN", "OXG", "NIO"])),             # the "rev." word reads down
                   ("do not lie down", solved(p, ["OBI", "NEN", "AXO", "TIG"])),             # 2 above 1
                   ("letters left over", solved(p, ["ABI", "TEN", "OXO", "NOG"])),
                   ("have no answer: 3", solved(p, answers={k: v for k, v in ANSWERS.items() if k != "3"})),
                   ("not as long as its count", solved(p, answers={**ANSWERS, "3": "BEX"}))):
        assert any(why in f for f in column_words.faults(q, ROWS)), why


WRONG = [
    lambda p: p.update(columnWords={"1": 2}), lambda p: p.pop("noNumbers"), lambda p: p["entries"].pop(),
    lambda p: p["entries"][3]["clue"]["lines"].append(1), lambda p: p["offGrid"].pop(), lambda p: p["offGrid"].append(p["offGrid"].pop(0)),
    lambda p: p["offGrid"][2].update(label="6"), lambda p: p["offGrid"][1].pop("noAnswer")]


def test_a_page_that_is_not_what_its_preamble_says_fails(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch)[1]
    assert not column_words.faults(p, ROWS)
    for k, wrong in enumerate(WRONG):
        wrong(q := copy.deepcopy(p))
        assert column_words.faults(q, ROWS), k


def test_a_printed_solution_gives_the_lines_answers(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch)[1]
    done = solved(p)
    lights = {groups.entry_id(e): e["solution"] for e in done["entries"]}
    told = {cid: line["solution"] for cid, line in groups.off_grid(done)}
    assert column_words.answered(p, ROWS, lights, told) == (done, [])
    assert column_words.answered(p, ROWS, lights, {**told, "3-offgrid": "NO"})[1]
    assert column_words.answered(p, ROWS, lights, {"3-offgrid": "ON"})[1]


def test_what_does_not_fit_the_page_holds_it(tmp_path, monkeypatch):
    for said in ({"lines": LINES[:-1]}, {"grid": "...\n" * 4}, {"preamble": PREAMBLE.replace(": XI", ": XII")},
                 {"preamble": PREAMBLE.replace("five pairs", "six pairs")}, {"txt": "D 1 Upon the river (2)\n"},
                 {"second": {"loose": "\n".join([*LINES[:2], "- [2] Upon the lake (2)", *LINES[3:]]) + "\n"}}):
        result, p = filed(tmp_path, monkeypatch, **said)
        assert p is None and result.startswith(("held", "gate")), (said, result)


if __name__ == "__main__":
    _calls.run(globals())
