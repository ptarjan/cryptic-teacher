#!/usr/bin/env python3
"""A puzzle whose clue lines are tied to no one light (`looseClues`): the made-up fixture files as it is, one change
breaks each check, and the solve and filing tools read and write its lines."""
import copy
import json
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import annotation
import apply_solution
import file_gale_listener as fgl
import file_typed_pages as typed
import groups
import page_puzzle
import puzzle_integrity
import puzzle_io
import puzzle_schema
import puzzle_tags
import puzzle_write
import solve_packet
import source_rows
from groups import entry_id
import unclued_counts
from unclued_counts import as_said, loose_misfit, unentered, untallied

HELD = json.loads((Path(__file__).parent / "fixtures" / "loose-clues.json").read_text(encoding="utf-8"))
OPERA, TITLE, ALERT = 1, 2, 4   # places in `entries`


def made(change=None, base=HELD):
    out = copy.deepcopy(base)
    if change:
        change(out)
    return out


def refusal(change=None, base=HELD):
    """What the write says against the fixture so changed, "" when it files."""
    try:
        puzzle_integrity.refuse_bad_write(puzzle_schema.order(puzzle_schema.prune(made(change, base))))
    except puzzle_integrity.RefusedWrite as why:
        return str(why)
    return ""


def own_clues(p):
    """Every light with a clue printed at its number."""
    for e in p["entries"]:
        e["clue"] = {"text": f"The words at {entry_id(e).replace('-', ' ')}", "enumeration": "5"}


def read_in_print(p):
    """The answers of the lines no light holds, printed beside the solution grid: a published key shows them no other way."""
    lit = groups.line_lights(p)
    p["solutions"]["hand"] = {cid: "1990-06-09" for cid, item in groups.off_grid(p)
                              if item.get("solution") and not lit.get(int(cid.split("-")[0]))}


#: A made-up page whose lines name their lights: 1 across, 3 across reversed, 5 across in two pieces with 2 down.
NAMED = {"preamble": "Double lights are pairs. R = reversed.", "dimensions": {"cols": 3, "rows": 3}, "looseClues": True,
         "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "Own"}, "solution": "CAT"},
                     {"number": 3, "direction": "across", "position": {"x": 0, "y": 2}, "length": 3, "clue": {"lines": [1]}, "solution": "TEN"}],
         "offGrid": [{"label": "3 and 1", "answers": 2, "lights": [["3-across"], ["1-across"]], "clue": {"text": "(French, Latin 4)"},
                      "solution": "TENCAT"}]}


def test_a_line_names_its_lights():
    def faults(**keys):
        page = made(base=NAMED)
        page["offGrid"][0].update(keys)
        return puzzle_integrity.named_faults(page, page["offGrid"])
    assert faults() == []
    assert [entry_id(e) for e in groups.line_lights(NAMED)[1]] == ["3-across", "1-across"]
    for why, keys in (("its label does not name", {"label": "1 and 3"}), ("no light of the puzzle", {"lights": [["9-down"], ["1-across"]]}),
                      ("`answers` is 3", {"answers": 3}), ("2 answers", {"label": "3 and 3", "lights": [["3-across"], ["3-across"]]})):
        assert why in str(faults(**keys)), (why, faults(**keys))
    stray = made(lambda p: p["offGrid"][0].update(label="1 and 1", lights=[["1-across"], ["1-across"]]), NAMED)
    assert "3-across: names" in str(puzzle_integrity.named_faults(stray, stray["offGrid"]))
    assert "TENCAT" not in str(puzzle_integrity.loose_faults(NAMED))
    lines = "\n".join(solve_packet.line_lines(NAMED))
    assert "at 3-across; 1-across" in lines and "is part of the solve" not in lines


def test_labels_that_name_lights():
    def named(label, count=None):
        return typed.label_lights({"label": label, "clue": {"text": "Words", **({"enumeration": count} if count else {})}})
    assert named("11 and 70, 43R") == [[(11, "", None)], [(70, "", None), (43, "R", None)]]
    assert named("*5R and 67-66") == [[(5, "R", None)], [(67, "", 66)]]
    assert [named(label) for label in ("b", "3", "3, 4", None, "this and that")] == [None] * 5
    # two numbers head a pair of clues run together only over a count for each (Listener 3608)
    assert named("1,33", "7;7") == [[(1, "", None)], [(33, "", None)]] and named("1, 33.", "4,3;7") == named("1,33", "7;7")
    assert named("1,33", "7,7") is None and named("1,33,4", "7;7") is None


def test_a_page_of_named_lines_is_built():
    import file_gale_listener as fgl
    import reconstruct_grid as rg
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]   # the fixture's six lights
    numbers = {cells[0]: n for (n, _), cells in rg.light_cells(rows).items()}
    lines = [{"heading": "DOUBLE LIGHTS", "label": "4 and *5R", "clue": {"text": "(French, Latin 4)"}},
             {"label": "1 and 2, 3R", "clue": {"text": "(Latin, French 5)"}}]
    clues = {"1-across": ("Change a commercial fitting", "5")}

    def built(lines, numbers=numbers):
        laid = {"id": "listener-0", "number": HELD["number"], "name": "n", "date": HELD["date"], "source": HELD["source"],
                "clues": {k: {"text": t, "enumeration": n} for k, (t, n) in clues.items()}}
        return typed.named_puzzle(fgl, laid, rows, copy.deepcopy(lines), numbers, clues, "R = reversed.", {})
    puzzle, bent, why = built(lines)
    assert why is None and bent == {}, why
    assert [item["lights"] for item in puzzle["offGrid"]] == [[["4-across"], ["5-across"]], [["1-down"], ["2-down", "3-down"]]]
    assert {entry_id(e): e.get("label") for e in puzzle["entries"]} == {
        "1-across": None, "4-across": None, "5-across": "*5R", "1-down": None, "2-down": None, "3-down": "3R"}
    assert puzzle_integrity.named_faults(puzzle, puzzle["offGrid"]) == []
    assert "no line names" in built(lines[:1])[2] and "names no one light at 9" in built([{**lines[0], "label": "4 and 9"}])[2]
    assert "no light starts at" in built(lines, {**numbers, (1, 0): 8})[2]


def test_a_pair_headed_by_two_numbers_is_built_and_files():
    import file_gale_listener as fgl
    import reconstruct_grid as rg
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    numbers = {cells[0]: n for (n, _), cells in rg.light_cells(rows).items()}
    lines = [{"heading": "ACROSS", "label": "1,5", "clue": {"text": "Works set to music I sang", "enumeration": "5;5"}},
             {"label": "4 and 3D", "clue": {"text": "A tree and a bush"}},
             {"heading": "DOWN", "label": "1,2", "clue": {"text": "Watchful head of state", "enumeration": "5;5"}}]

    def built(lines, preamble="Clues are in pairs."):
        laid = {"id": "listener-0", "number": 1, "name": "n", "date": HELD["date"], "source": HELD["source"], "clues": {}}
        return typed.named_puzzle(fgl, laid, rows, copy.deepcopy(lines), numbers, {}, preamble, {})
    puzzle, _, why = built(lines)
    # 1 starts a light each way: the list's heading says which
    assert why is None and [item["lights"] for item in puzzle["offGrid"]] == [
        [["1-across"], ["5-across"]], [["4-across"], ["3-down"]], [["1-down"], ["2-down"]]], why
    assert puzzle["offGrid"][0]["answers"] == 2 and puzzle_integrity.loose_faults(puzzle) == []
    assert "at 1-across; 5-across" in "\n".join(solve_packet.line_lines(puzzle))
    assert "counts 4 letters at 1-across, 5 squares" in built([{**lines[0], "clue": {"text": "x", "enumeration": "4;5"}}])[2]
    # in either order: the two are the line's to choose among, and each count is one of theirs
    either, _, why = built(lines, "The two answers of a pair are entered in either order.")
    assert why is None and [(item["answers"], item["among"]) for item in either["offGrid"]] == [
        (2, ["1-across", "5-across"]), (2, ["4-across", "3-down"]), (2, ["1-down", "2-down"])], why
    assert puzzle_integrity.loose_faults(either) == [] and "lights" not in either["offGrid"][0]
    assert "counts [4, 5] letters" in built([{**lines[0], "clue": {"text": "x", "enumeration": "4;5"}}, *lines[1:]],
                                            "The two answers of a pair are entered in either order.")[2]
    assert "names no one light at 1" in built([{k: v for k, v in lines[0].items() if k != "heading"}])[2]


#: The rule of Listener 1583, where a clue's count is of a word that goes in no light.
WORD_PAIRS = ("Each of the clues prefixed by two numbers leads to a word of the number of letters indicated. At the first of the two "
              "numbers a synonym, at the second an antonym, of the word must be entered in the diagram. All other clues are normal.")


def test_two_numbers_of_one_word_may_share_a_light_and_read_it_backwards():
    import file_gale_listener as fgl
    import reconstruct_grid as rg
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    numbers = {cells[0]: n for (n, _), cells in rg.light_cells(rows).items()}
    lines = [{"heading": "ACROSS", "label": "1, 5", "clue": {"text": "A tree", "enumeration": "4"}},
             {"label": "4B-3, 1D", "clue": {"text": "A bush", "enumeration": "7"}},
             {"heading": "DOWN", "label": "2U, 5", "clue": {"text": "A hedge", "enumeration": "3"}}]
    laid = {"id": "listener-0", "number": 1, "name": "n", "date": HELD["date"], "source": HELD["source"], "clues": {}}
    puzzle, _, why = typed.named_puzzle(fgl, laid, rows, copy.deepcopy(lines), numbers, {}, WORD_PAIRS, {})
    assert why is None, why
    # 3 and 5 start no light of their list's own way, and 5 across is named twice
    assert [item["lights"] for item in puzzle["offGrid"]] == [
        [["1-across"], ["5-across"]], [["4-across", "3-down"], ["1-down"]], [["2-down"], ["5-across"]]]
    assert [item.get("backwards") for item in puzzle["offGrid"]] == [None, ["4-across"], ["2-down"]]
    puzzle["preamble"] = WORD_PAIRS
    assert puzzle_integrity.loose_faults(puzzle) == [] and groups.off_grid_count(puzzle, "1-offgrid") == 0
    assert "4-across read backwards then 3-down; 1-down" in "\n".join(solve_packet.line_lines(puzzle))

    def faults(k, preamble=WORD_PAIRS, **keys):
        page = {**copy.deepcopy(puzzle), "preamble": preamble}
        page["offGrid"][k].update(keys)
        return str(puzzle_integrity.named_faults(page, page["offGrid"]))
    assert faults(0) == "[]"
    assert "backwards is None" in faults(1, backwards=None) and "backwards is ['1-across']" in faults(0, backwards=["1-across"])
    assert "names one light twice" in faults(0, label="1, 1", lights=[["1-across"], ["1-across"]])
    assert "5-across: 2 answers" in faults(0, preamble="Clues are in pairs.")
    # the line's word has the light's letters from its far end
    for e in puzzle["entries"]:
        e["solution"] = {"2-down": "EGDEH", "5-across": "ABCDE"}.get(entry_id(e))
    assert [e["solution"] for e in groups.line_lights(puzzle)[3]] == ["HEDGE", "ABCDE"]


def test_a_settled_grid_asks_no_clue_of_a_light_such_a_line_names():
    lights = {"1-across": [1], "5-across": [2], "4-across": [3], "3-down": [4], "1-down": [5]}
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {name: Path(tmp) / name for name in ("a", "b")}
        for d in dirs.values():
            d.mkdir()
            (d / "p.loose").write_text("# ACROSS\n- [1, 5] A tree (4)\n- [4B-3, 1D] A bush (7)\n", encoding="utf-8")
            (d / "p.note.txt").write_text(f"preamble: {WORD_PAIRS}\n", encoding="utf-8")
        left = lambda bare: typed.clues_elsewhere(dirs, {}, "p", lambda lights, bare, agreed: list(bare), lights, bare, True)
        assert left(list(lights)) == [] and left([*lights, "2-down"]) == ["2-down"]
        (dirs["b"] / "p.loose").write_text("# ACROSS\n- [4B-3, 1D] A bush (7)\n", encoding="utf-8")
        assert left(list(lights)) == ["1-across", "5-across"], "both readers name it"


def test_only_that_rule_parts_two_numbers_over_one_count():
    line = {"label": "36, 45D-39", "clue": {"text": "x", "enumeration": "5"}}
    assert typed.label_lights(line, True) == [[(36, "", None)], [(45, "D", None), (39, "", None)]]
    assert typed.label_lights(line) is None
    assert typed.label_lights({**line, "label": "55U-57U"}, True) is None and typed.label_lights({**line, "label": "1, 2, 3"}, True) is None
    assert groups.word_pairs(WORD_PAIRS)
    assert not groups.word_pairs("Clues prefixed by two numbers lead to two answers, entered at the first and at the second.")


def test_a_light_marked_reversed_turns_and_one_named_by_two_numbers_bends():
    e = {"number": 4, "direction": "down", "position": {"x": 2, "y": 1}, "length": 2, "clue": {"lines": [1]}}
    other = {"number": 2, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": "x"}, "label": "2R", "solution": "TAC"}
    page = {"preamble": "R = reversed.", "dimensions": {"cols": 3, "rows": 3}, "entries": [e, other]}
    assert typed.marked_back(page) == {"2-across"} and typed.marked_back({**page, "preamble": "R = Right"}) == set()
    up = {**page, "entries": [{**e, "label": "4U"}, other]}     # "U = up" is a key of its own (Listener 1712)
    assert typed.marked_back(up) == {"2-across"} and typed.marked_back({**up, "preamble": "R = reversed, U = up"}) == {"2-across", "4-down"}
    assert typed.turn_lights(page, typed.marked_back(page)) is None
    typed.bend_lights(page, {"4-down": (7, (1, 1))}, {(1, 1): 7, (1, 2): 4, (0, 0): 2})
    laid = {entry_id(e): e for e in page["entries"]}
    assert laid["2-across"]["solution"] == "CAT" and groups.cells(laid["2-across"]) == [(2, 0), (1, 0), (0, 0)]
    assert groups.cells(laid["7-down"]) == [(1, 1), (2, 1), (2, 2)] and laid["7-down"]["label"] == "7-4"
    flags = []
    puzzle_integrity.check_paths(page, flags)
    assert flags == []


def test_lines_keyed_to_marked_letters_stand_beside_a_clued_grid():
    def keyed(marks):
        def change(p):
            own_clues(p)
            for item, mark in zip(p["offGrid"], "abcdefghij"):
                item.pop("heading", None)
                item["label"] = f"({mark})"
            p["marked"] = [{"x": k, "y": 0, "text": mark} for k, mark in enumerate(marks)]
        return "\n".join(puzzle_integrity.loose_faults(made(change)))
    assert "drop the flag" not in keyed("abcdefghij")
    assert "drop the flag" in keyed("")


def blank(p):
    """The fixture as its page gives it: no answers, and no light's line known."""
    p["solutions"] = {"origin": "unsolved"}
    for e in p["entries"]:
        del e["solution"]
        if "lines" in e["clue"]:
            e["clue"] = {"lines": []}
    for item in p["offGrid"]:
        item.pop("solution", None)


def test_a_line_under_a_numbered_clue():
    """`after` names a light with a clue of its own, and the line is called by it."""
    clued = next(entry_id(e) for e in HELD["entries"] if e["clue"].get("text"))
    bare = next(entry_id(e) for e in HELD["entries"] if not e["clue"].get("text"))
    at = next(k for k, item in enumerate(HELD["offGrid"]) if not item.get("noAnswer"))

    def under(light):
        return lambda p: p["offGrid"][at].update(after=light)
    assert refusal(under(clued)) == ""
    assert "no clue of its own" in refusal(under(bare))
    assert "no clue of its own" in refusal(under("99-down"))
    named = made(under(clued))
    named["offGrid"][at].pop("label", None)
    number, way = clued.split("-")
    assert groups.line_name(named, at + 1) == f"clue under {number} {way.title()}"


def test_it_files_as_it_is(tmp_path):
    assert refusal() == "", refusal()
    assert refusal(blank) == "", refusal(blank)
    for name, change in (("solved", None), ("unsolved", blank)):
        (tmp_path / name).mkdir()
        path = tmp_path / name / f"{HELD['id']}.json"
        puzzle_write.write_puzzle_file(path, made(change))
        kept = json.loads(path.read_text(encoding="utf-8"))
        assert (kept["entries"], kept["offGrid"]) == (made(change)["entries"], made(change)["offGrid"]), name


def test_one_change_breaks_each_check():
    def put(k, **keys):
        return lambda p: p["offGrid"][k - 1].update(keys)

    def light(at, clue):
        return lambda p: p["entries"][at].update(clue=clue)
    for change, want in (
            (lambda p: p.pop("looseClues"), "no looseClues"),
            (lambda p: p.pop("offGrid"), "no clue line"),
            (lambda p: (own_clues(p), p["offGrid"][0].pop("heading")), "drop the flag"),
            (lambda p: (own_clues(p), p["entries"][0].update(clue=dict(p["offGrid"][0]["clue"]))), "repeats one: drop the flag"),
            (light(OPERA, {"text": "Words", "lines": [1]}), "stands alone"),
            (light(OPERA, {"lines": [1, 9]}), "clue line 9, but there are 5"),
            (light(ALERT, {"lines": []}), "no light names this line"),
            (put(3, solution="ALARM"), "solution ALARM, but its lights (2-down) hold ALERT"),
            (lambda p: p["offGrid"][0].pop("solution"), "solution none"),
            (put(1, clue={"text": "Works", "enumeration": "6"}), "counts 6"),
            (put(5, solution="HOME"), "noAnswer with the solution"),
            (put(5, clue={"text": "Goes home", "enumeration": "4"}), "noAnswer, but it prints a count"),
            (lambda p: p["entries"][ALERT].update(number=7), "numbering does not match the grid")):
        assert want in refusal(change), (want, refusal(change))


def test_a_titled_list_beside_a_clue_for_every_light_files():
    """Listener 2636 prints code-words under a title of their own, which no light holds."""
    assert HELD["offGrid"][0]["heading"]
    def listed(p):
        own_clues(p)
        read_in_print(p)
    assert refusal(listed) == "", refusal(listed)
    assert refusal(lambda p: (blank(p), own_clues(p))) == ""


def runs_on(p):
    """The fixture with its last two answers on one path round the corner: TITLE along the foot, then TRADE up the side."""
    p["lightPaths"] = "line"
    p["squareLabels"] = [["1", "", "2", "", "3"], [""] * 5, ["4", "", "", "", ""], [""] * 5, ["5", "", "", "", ""]]
    del p["entries"][5]
    p["entries"][TITLE] = {
        "number": 5, "direction": "across", "position": {"x": 0, "y": 4}, "length": 8, "chain": True,
        "cells": [{"x": x, "y": 4} for x in range(5)] + [{"x": 4, "y": y} for y in (3, 2, 1)],
        "clue": {"lines": [4, 5]}, "solution": "TITLEDAR"}
    p["offGrid"][3:] = [{"heading": "Chain", "clue": {"text": "Name of a book"}, "solution": "TITLE"},
                        {"clue": {"text": "Wireless set in retreat, not new"}, "solution": "DAR"}]


def test_a_chain_holds_its_lines_answers_end_to_end():
    def then(change):
        return lambda p: (runs_on(p), change(p))

    def chain(**keys):
        return then(lambda p: p["entries"][TITLE].update(keys))
    assert refusal(runs_on) == "", refusal(runs_on)
    for name, change, said in (
            ("no path", then(lambda p: p.pop("lightPaths")), "a chain has its squares"),
            ("one line", chain(clue={"lines": [4]}), "names the two or more lines"),
            ("order", chain(clue={"lines": [5, 4]}), "end to end are not its letters"),
            ("shared line", then(lambda p: p["entries"][ALERT].update(clue={"lines": [4]})), "of its chain and of another light"),
            ("no flag", then(lambda p: p.pop("looseClues")), "chain, but the puzzle has no looseClues")):
        assert said in refusal(change), (name, refusal(change))


def test_a_count_is_of_the_across_light_where_the_preamble_says_so():
    """Listener 3746: each line's count is the length of the entry at its across number, its down light uncounted."""
    page = {"looseClues": True, "preamble": "Numbers in brackets refer to the length of the entry at the across number.",
            "entries": [{"number": 1, "direction": "across", "length": 6, "clue": {"lines": [1]}},
                        {"number": 6, "direction": "across", "length": 5, "clue": {"lines": [2]}},
                        {"number": 2, "direction": "down", "length": 8, "clue": {"lines": []}}],
            "offGrid": [{"label": "1", "answers": 2, "clue": {"text": "A clue", "enumeration": "6"}},
                        {"label": "6", "answers": 2, "clue": {"text": "Another (5; one of two words)"}}]}
    assert groups.across_count_faults(page) == [] and groups.off_grid_count(page, "1-offgrid") == 0
    plain = {**page, "preamble": "Two clues side by side."}
    assert groups.across_count_faults(plain) == [] and groups.off_grid_count(plain, "1-offgrid") == 6
    for change, says in ((lambda p: p["entries"][0].update(length=7), "it counts 6, and 1-across has 7 squares"),
                         (lambda p: p["entries"][1].update(length=6), "it counts 5, and 6-across has 6 squares"),
                         (lambda p: p["entries"][0].update(clue={"lines": []}), "no such light names it"),
                         (lambda p: p["offGrid"][1].update(label="2"), "no such light names it")):
        bad = copy.deepcopy(page)
        change(bad)
        assert says in str(groups.across_count_faults(bad)), says


def test_a_line_may_be_clue_to_several_answers():
    def two(p, n=2):
        p["offGrid"][3]["answers"] = n
        del p["offGrid"][3]["clue"]["enumeration"]
        for item in p["offGrid"][:2]:
            del item["clue"]["enumeration"]

    def open_two(p, n=2):
        two(p, n)
        blank(p)
    assert refusal(two) == "", refusal(two)
    assert refusal(open_two) == "", refusal(open_two)
    assert "3 answers, but 2 lights name it" in refusal(lambda p: two(p, 3))
    lines = made(open_two)["offGrid"]
    assert loose_misfit("", lines, [5] * 5) is None
    # a length the preamble leaves unclued is no light of a line's
    unclued = "all lights (including those of two and three letters, which are not clued)"
    assert loose_misfit(unclued, lines, [5] * 5 + [2, 3, 3]) is None
    assert loose_misfit(unclued, lines, [5] * 5 + [4]) and loose_misfit("", lines, [5] * 5 + [2, 3, 3])
    assert "5 lights with no clue, where the clue lines and preamble make 6" in loose_misfit("", made(lambda p: open_two(p, 3))["offGrid"], [5] * 5)
    lines[0]["clue"]["enumeration"] = "5"
    # one count for two lights of that length is each one's (Listener 4198); for lights of another it is the line's own
    pair = {"offGrid": [{"answers": 2, "clue": {"enumeration": "7"}}], "entries": [{"length": 7, "clue": {"lines": [1]}}] * 2}
    assert groups.off_grid_count(pair, "1-offgrid") == 14
    del pair["offGrid"][0]["answers"]
    assert groups.off_grid_count(pair, "1-offgrid") == 7
    assert groups.off_grid_count({"offGrid": [{"answers": 2, "clue": {"enumeration": "6,6"}}],
                                  "entries": [{"length": 6, "clue": {"lines": [1]}}] * 2}, "1-offgrid") == 12
    assert "beside a count they print" in loose_misfit("", lines, [5] * 5)
    assert "answers, but the puzzle has no looseClues" in refusal(lambda p: (two(p), own_clues(p), p.pop("looseClues")))


def test_the_lights_of_word_squares_and_of_clues_side_by_side():
    clue = lambda *sizes: [{"clue": {"text": "Clue", **({"enumeration": str(n)} if n else {})}} for n in sizes]
    lights = lambda across, down: [(n, way, size) for way, sizes in (("across", across), ("down", down)) for n, size in enumerate(sizes, 1)]
    # Listener 1068: each word of a word square goes in a light across and one down
    squares = "The diagram provides for three word-squares, two of four-letter words, and one of six-letter words."
    words = [4] * 8 + [6] * 6
    assert untallied(squares, clue(*words), lights(words, words)) is None
    lines = as_said(squares, clue(*words))
    assert all(line["bothWays"] for line in lines) and loose_misfit(squares, lines, words * 2) is None
    assert untallied(squares, clue(*words), lights(words, words[:-1] + [5])) and untallied(squares, clue(*words[:-1], 5), lights(words, words))
    assert loose_misfit(squares, lines[:-1], words * 2) and loose_misfit(squares, lines, words)
    assert "bothWays" not in as_said("The diagram provides for two word-squares, two of four-letter words, and one of six-letter words.", clue(*words))[0]
    # Listener 1004: a line for each square
    whole = "There are two four-letter word squares in the puzzle."
    assert untallied(whole, clue(0, 0), lights([4] * 8, [4] * 8)) is None and as_said(whole, clue(0, 0))[0]["noAnswer"]
    assert untallied(whole, clue(0, 0, 0), lights([4] * 8, [4] * 8))
    # Listener 4260, and 2495's three words less a letter
    beside = "Each clue is actually an across clue and a down clue side by side, in either order."
    assert untallied(beside, clue(0, 0), lights([5, 7], [6, 4])) is None and as_said(beside, clue(0, 0))[0]["answers"] == 2
    assert untallied(beside, clue(0, 0), lights([5, 7, 4], [6, 4]))
    three = ("Each of the 2 clues contains a definition of a six-letter word, definitions of two five-letter words, and a complete anagram of "
             "those three words after a letter common to each has been removed.")
    assert untallied(three, clue(0, 0), lights([5, 4, 4], [5, 4, 4])) is None and as_said(three, clue(0, 0))[0]["answers"] == 3
    assert untallied(three, clue(0, 0), lights([5, 4, 4], [5, 5, 4]))


def test_the_unclued_columns_at_the_sides_are_two_lights():
    said = "The star and director are placed in the unclued columns constituting the film clip's edges."   # Listener 3361
    lines = [{"clue": {"text": "A film"}} for _ in range(5)]
    lights = [(1, "across", 6), (4, "across", 6), (2, "down", 4), (3, "down", 5), (5, "across", 3), (1, "down", 7), (6, "down", 7)]
    twos = [(7, "across", 2), (8, "across", 2)]
    assert unclued_counts.unclued_said(said) == (2, None)
    assert untallied(said, lines, lights) is None and untallied(said, lines, lights + twos) is None
    assert untallied(said, lines, lights[1:]) and untallied(said, lines, lights + [(9, "across", 3)])
    assert "two side columns" in untallied(said, lines, [*lights[:-1], (6, "down", 6)])
    assert untallied("The star is placed in an unclued column.", lines, lights)
    assert unclued_counts.spare_twos(said, lines) and not unclued_counts.spare_twos("", lines)
    counted = [{"clue": {"text": "A film", "enumeration": n}} for n in ("5", "4")]
    assert unclued_counts.spare_twos("", counted) and not unclued_counts.spare_twos("", [*counted, {"clue": {"enumeration": "2"}}])


def test_a_count_of_the_word_clued_is_no_lights_length():
    # Listener 1727: a line clues one partner of a firm, with its count, and the other is entered
    lines = [{"clue": {"text": "Clue", "enumeration": str(n)}} for n in (5, 3)]
    partner = "Each leads to a business name whose partner is to be inserted in one of the unnumbered spaces."
    said = f"{partner} Numbers in brackets refer to the clued words."
    assert loose_misfit(said, lines, [6, 7]) is None
    assert "2 clue lines" in loose_misfit(said, lines, [6, 7, 8])
    assert "are not the counts" in loose_misfit(partner, lines, [6, 7])
    assert "are not the counts" in loose_misfit("Numbers in brackets refer to the clued words.", lines, [6, 7])


def test_a_numbered_clue_for_two_lights_among_loose_lines():
    # a 3x3 page that numbers its second and third rows alone, "1, 2" one clue (Listener 1727's "39, 40")
    def build(*group):
        laid = {"id": "listener-9999", "number": 9999, "name": "Made up", "date": "2000-01-01", "source": {"url": "u"},
                "clues": {"1-across": {"text": "Both", "enumeration": "6", "group": list(group)}, "2-across": {"text": "See 1"}}}
        lines = [{"label": ch, "clue": {"text": f"Clue {ch}"}} for ch in "abcd"]
        return typed.unnumbered_puzzle(fgl, laid, ["..."] * 3, lines, {(1, 0): 1, (2, 0): 2}, "")
    puzzle, _, why = build("1-across", "2-across")
    assert why is None
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    assert by_id["1-across"]["group"] == ["1-across", "2-across"] and by_id["1-across"]["position"] == {"x": 0, "y": 1}
    assert build("1-across", "3-across")[2] == "clues without a light: ['3-across']"


def test_unclued_lights_are_counted_where_the_page_leaves_them_to_be_seen():
    def lines(*counts):
        return [{"clue": {"text": "Clue", **({"enumeration": str(n)} if n else {})}} for n in counts]
    # the preamble speaks of them and gives no number: those left over, each printed count being a light's length
    said = "The unclued entries are thematic."
    assert loose_misfit(said, lines(5, 5, 7), [5, 5, 7, 9]) is None
    assert loose_misfit(said, lines(5, 5, 7), [5, 5, 7]) and loose_misfit(said, lines(5, 5, 4), [5, 5, 7, 9])
    assert loose_misfit(said, lines(0, 0, 0), [5, 5, 7, 9])
    assert loose_misfit("there will be four blank entries", lines(5), [5, 6, 6, 7, 7]) is None
    # lengths no light of which is clued, three of them named (Listener 1029)
    said = "Every light (including those of two, three and seven letters, which are not clued) is a word."
    assert loose_misfit(said, lines(0, 0), [5, 6, 2, 3, 3, 7]) is None
    assert loose_misfit(said, lines(0, 0), [5, 6, 4, 3, 3, 7]) and loose_misfit(said, lines(0, 0), [5, 2, 3, 7])
    # one in each section, and a light too long for a section (Listener 4231)
    said = "The grid has two 7x7 sections; in each section one appropriate 7-letter entry is unclued."
    assert loose_misfit(said, lines(5, 5), [5, 5, 7, 7, 14]) is None and loose_misfit(said, lines(5, 5), [5, 5, 7])
    # a chain clued at every other word, four letters of each entered (Listener 1314); two squares are no word's
    said = "Clues are given to alternate words only in the chain. The first four letters of each chain-word are to be entered across."
    assert loose_misfit(said, lines(0, 0), [4, 4, 4, 4, 2, 2]) is None
    assert loose_misfit(said, lines(0, 0), [4, 4, 4]) and loose_misfit(said, lines(0, 0), [4, 4, 4, 3])
    # the page's own row for counts that are not their light's
    said, row = "The unclued entries are thematic.", {"changed": 0, "most": 1}
    assert loose_misfit(said, lines(5, 5, 4), [5, 5, 7, 9], row) is None
    assert loose_misfit(said, lines(5, 3, 4), [5, 5, 7, 9], row)
    # clue lines no light left has the length of: what they give is not entered (Listener 4050)
    said, kept = "The unclued entries can be made using the ingredients.", [{**line, "notEntered": True} for line in lines(5, 7, 7)]
    assert unentered(said, kept, [5, 7, 9]) and loose_misfit(said, kept, [5, 7, 9]) is None
    assert loose_misfit(said, lines(5, 7, 7), [5, 7, 9])
    assert not unentered(said, kept, [5, 7, 7, 9]) and not unentered("Two unclued entries are thematic.", kept, [5, 7, 9])
    assert not unentered(said, lines(5, 7, 0), [5, 9])
    # answers split between two lights (Listener 3409)
    said = "There are 3 clues. Splits appear at hyphens."
    assert loose_misfit(said, lines(0, 0, 0), [5] * 5) is None and loose_misfit(said, lines(0, 0, 0), [5] * 7)


def test_an_unread_mark_in_a_clue_label_is_refused(tmp_path):
    path = tmp_path / "p.loose"
    # the mark's own "]" once ended the label, and ".R] Scan (4)" went in as the clue (Listener 1533)
    for line in ("- [[?].R] Scan (4)", "- [[?]] Scan (4)", "- [?] Scan (4)", "- [1[?]] Scan (4)"):
        path.write_text(line + "\n", encoding="utf-8")
        items, why = typed.loose_of(path)
        assert items is None and "no whole clue line" in why, (line, items)
        assert typed.loose_of(path, part=True)[0] == [{"unread": True, "clue": {"text": ""}}], line
    path.write_text("- [1.R] Scan (4)\n", encoding="utf-8")
    assert typed.loose_of(path)[0][0]["label"] == "1.R"


def test_titled_lists_with_no_numbers_build(tmp_path):
    import file_gale_listener as fgl
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]

    def built(text, clues, preamble):
        for n in "ab":
            (tmp_path / n).mkdir(exist_ok=True)
            (tmp_path / n / "p.loose").write_text(text, encoding="utf-8")
        lines, why = typed.loose_lines({n: tmp_path / n for n in "ab"}, {}, "p")
        assert why is None, why
        grid, why = typed.loose_grid(fgl, [], {}, {"a": rows, "b": rows}, clues, None, preamble)
        assert why is None, why
        laid = {"id": "listener-0", "number": 1, "name": "n", "date": HELD["date"], "source": HELD["source"],
                "clues": {k: {"text": t, "enumeration": n} for k, (t, n) in clues.items()}}
        page = {**typed.loose_puzzle(fgl, laid, grid, lines), "preamble": preamble}
        bare = [e["length"] for e in page["entries"] if "lines" in e["clue"]]
        return page, loose_misfit(preamble, lines, bare), puzzle_integrity.loose_faults(page)
    # misprinted definitions with no number and no count, a list of their own beside the numbered clues (Listener 3591)
    page, misfit, faults = built("# MISPRINTED DEFINITIONS\n- Fat animal\n- Sort drink\n- Ship of the dessert\n", {
        "1-across": ("One", "5"), "4-across": ("Two", "5"), "1-down": ("Three", "5")},
        "Definitions of the other three, each misprinted, are listed below in no order.")
    assert (misfit, faults) == (None, []) and page["offGrid"][0] == {"heading": "MISPRINTED DEFINITIONS", "clue": {"text": "Fat animal"}}
    assert "no line named yet: 5-across, 2-down, 3-down" in "\n".join(solve_packet.line_lines(page))
    # every clue in one of two sets, none with a number (Listener 3519)
    page, misfit, faults = built("# Set A\n- Fat animal (5)\n- Sort drink (5)\n- Ship (5)\n# Set B\n- Fish (5)\n- Bird (5)\n- Tree (5)\n",
                                 {}, "The clues are in two sets of three, in no order.")
    assert (misfit, faults) == (None, []) and [o.get("heading") for o in page["offGrid"]] == ["Set A", None, None, "Set B", None, None]


def test_the_flags_keys_are_refused_without_it():
    plain = made(own_clues)
    del plain["looseClues"], plain["offGrid"]
    assert refusal(base=plain) == "", refusal(base=plain)
    item = {"clue": {"text": "Off the grid", "enumeration": "3"}, "solution": "CAT"}
    assert refusal(lambda p: (p.update(offGrid=[item]), read_in_print(p)), plain) == ""
    for key, value in (("label", "a"), ("heading", "Threes"), ("noAnswer", True)):
        assert "no looseClues" in refusal(lambda p, k=key, v=value: p.update(offGrid=[{**item, k: v}]), plain), key
    assert "no enumeration" in refusal(lambda p: p.update(offGrid=[{"clue": {"text": "No count"}}]), plain)


def test_an_altered_light_gives_its_line_the_answer_before_it_was_altered():
    def alter(p):
        p["entries"][ALERT]["alteration"] = {"from": "ALTER", "steps": [{"op": "anagram"}]}
        p["offGrid"][2]["solution"] = "ALTER"
    assert puzzle_integrity.loose_faults(made(alter)) == []


def test_a_numerical_of_statements_is_filed_from_a_fill():
    """Listener 3407: "statements about the numbers 1 to 45 are also true of their respective lights". It has no hints, so the fill is all."""
    page = {"id": "listener-99999", "looseClues": True, "dimensions": {"cols": 2, "rows": 2},
            "preamble": "The following statements about the numbers 1 to 3 are also true of their respective lights. No number starts with zero.",
            "entries": [{"number": n, "direction": way, "position": {"x": x, "y": y}, "length": 2, "clue": {"lines": []}}
                        for n, way, x, y in ((1, "across", 0, 0), (1, "down", 0, 0), (2, "down", 1, 0), (3, "across", 0, 1))],
            "offGrid": [{"clue": {"text": "Only 1 is a perfect square."}}, {"clue": {"text": "2<3."}}]}
    assert source_rows.numbers_stated(page)     # so the writer files the flag itself
    page["numeric"] = True
    right = {"1-across": "16", "1-down": "12", "2-down": "64", "3-across": "24"}

    def said(numeric=True, **change):
        p, given = copy.deepcopy(page), {eid: {"answer": a, "line": [1, 2]} for eid, a in right.items()}
        p["numeric"] = numeric
        for eid, new in change.items():
            given[eid.replace("_", "-")].update(new)
        judged, why = apply_solution.loose_fill(p, given)
        fill, defs = apply_solution.split_fill(given)
        return str(why + apply_solution.fill_problems(judged, fill, defs)[2])
    assert said() == "[]", said()
    for why, change in (("crossing letters disagree", {"3_across": {"answer": "34"}}), ("is 1 letters, grid wants 2", {"3_across": {"answer": "2F"}}),
                        ("is 3 letters, grid wants 2", {"3_across": {"answer": "244"}}), ("clue line 3, but there are 2", {"3_across": {"line": [3]}}),
                        ("has no letters in it", {"numeric": False})):
        assert why in said(**change), (why, said(**change))


def test_a_numerical_may_count_its_sums():
    def numeric(p):
        p["numeric"] = True
        for e in p["entries"]:
            e.update(solution="".join(str(ord(c) % 10) for c in e["solution"]), clue={"lines": []})
        p["offGrid"] = [{"label": "1", "noAnswer": True, "clue": {"text": "(D, M, q')", "enumeration": "3"}}]
    assert refusal(numeric) == "", refusal(numeric)

    def unflagged(p):
        blank(p)
        for e in p["entries"]:
            e["clue"] = {"lines": []}
        p["offGrid"] = [{"noAnswer": True, "clue": {"text": f"a = {n} + b"}} for n in range(8)]
    assert "the clues are sums" in refusal(unflagged), refusal(unflagged)


def test_what_is_asked_counted_and_tagged():
    page = made(blank)
    assert puzzle_io.puzzle_is_solved(HELD) and not puzzle_io.puzzle_is_solved(page)
    assert [cid for cid, _ in puzzle_io.unannotated(HELD)] == ["1-across", "1-offgrid", "2-offgrid", "3-offgrid", "4-offgrid"]
    assert puzzle_io.clue_coverage(page) == {"present": 6, "total": 6}
    assert not puzzle_tags.is_jigsaw({**page, "preamble": "Enter answers wherever they will fit."})


def fill():
    given = {entry_id(e): {"answer": e["solution"], "definition": "x"} for e in HELD["entries"]}
    for e in HELD["entries"]:
        if "lines" in e["clue"]:
            given[entry_id(e)]["line"] = e["clue"]["lines"][0]
    given["3-down"]["line"] = [4]
    return given


def test_a_fill_names_each_lights_line():
    page, given = made(blank), fill()
    judged, why = apply_solution.loose_fill(page, given)
    # TITLE is 5 across and TRADE 3 down: another order is the fill's to say, as "4-offgrid"
    assert given["4-offgrid"]["answer"] == "TITLETRADE" and why == [], why
    assert [e["clue"] for e in page["entries"]] == [e["clue"] for e in HELD["entries"]]
    assert judged["entries"][OPERA]["clue"]["text"] == "Works set to music"
    assert judged["entries"][TITLE]["clue"] == {"lines": [4]}
    answers = apply_solution.split_fill(given)[0]
    assert apply_solution.check_fill(judged, answers)[2] == [] and apply_solution.check_off_grid(judged, answers) == []
    assert apply_solution.check_off_grid(judged, {**answers, "3-offgrid": None}) != []
    for change, want in (({"line": 9}, "there are 5"), ({"line": "3"}, "a number")):
        given = fill()
        given["2-down"].update(change)
        why = apply_solution.loose_fill(made(blank), given)[1]
        assert any(want in w for w in why), (want, why)
    # Two lights on a line one of them answers: too long for its count, and the other's line has no answer.
    given = fill()
    given["2-down"]["line"] = 1
    judged, _ = apply_solution.loose_fill(made(blank), given)
    said = apply_solution.check_off_grid(judged, apply_solution.split_fill(given)[0])
    assert [w.split(":")[0] for w in said] == ["1-offgrid", "3-offgrid"], said
    given = fill()
    given["1-across"]["line"] = 1
    assert "a clue of its own" in apply_solution.loose_fill(made(blank), given)[1][0]


def test_the_packet_lists_the_lines_and_the_open_lights():
    said = solve_packet.packet(annotation.view_puzzle(made(blank)))
    for want in ("  Fives\n  1. [a] Works set to music (5)", "goes home -- no answer of its own",
                 "no line named yet: 4-across, 5-across, 1-down, 2-down, 3-down",
                 "4-across  4A (5) [its clue is one of the lines above]"):
        assert want in said, want


def bridge(p):
    """A line whose answer the preamble keeps out of the grid."""
    p["preamble"] += " The first clue's answer is a bridge and not for entry."
    p["offGrid"].append({"notEntered": True, "clue": {"text": "A drain under the road"}, "solution": "CULVERT"})
    read_in_print(p)


def test_a_line_answered_but_not_entered():
    k = len(HELD["offGrid"]) + 1

    def bridged(change=None):
        p = made(bridge)
        if change:
            change(p)
        return "; ".join(puzzle_integrity.loose_faults(p))
    assert refusal(bridge) == ""
    assert "no light names this line" in bridged(lambda p: p["offGrid"][-1].pop("notEntered"))
    assert "the preamble prints no words" in bridged(lambda p: p.update(preamble=HELD["preamble"]))
    assert "notEntered, but" in bridged(lambda p: p["entries"][OPERA].update(clue={"lines": [k]}))
    assert "neither noAnswer nor answers" in bridged(lambda p: p["offGrid"][-1].update(answers=2))
    assert "has no looseClues" in bridged(lambda p: p.pop("looseClues"))
    unsolved = made(bridge)
    blank(unsolved)
    assert f'its answer is "{k}-offgrid"' in "\n".join(solve_packet.line_lines(unsolved))
    # a line that prints only its light's place has no answer of its own, and its light names it
    placed = made(bridge)
    placed["offGrid"].append({"label": "2", "noAnswer": True, "clue": {"text": "4."}})
    placed["entries"][OPERA]["clue"] = {"lines": [k + 1]}
    placed["offGrid"][0].update(notEntered=True)
    assert puzzle_integrity.loose_faults(placed) == []


def test_a_word_ladders_lines_are_marked_by_the_places_they_print():
    lines = [{"label": str(401 + n), "clue": {"text": t}} for n, t in enumerate(["1D: Square.", "Reel drunkenly.", "3.", "22 A."])]
    told = typed.ladder_lines(lines, "All other answers so clued are not for entry.")
    assert [(x.get("noAnswer"), x.get("notEntered")) for x in told] == [(None, None), (None, True), (True, None), (True, None)]
    assert typed.ladder_lines(lines, "Each answer is entered.") == lines
    assert typed.ladder_lines(lines[:2], "Bridges are not for entry.") == lines[:2]     # no line prints a bare place
    # Listener 3454: the clues are all for the shorter words, which no light holds.
    split = "The longer word appears as an unclued light while a clue is given to the shorter word."
    assert [bool(x.get("notEntered")) for x in typed.ladder_lines(lines[:2], split)] == [True, True]
    assert puzzle_integrity.NOT_ENTERED.search(split)
    # Listener 1583: the lights hold a synonym and an antonym of the word clued, which goes in neither.
    sense = "At the first of the two numbers a synonym, at the second an antonym, of the word must be entered in the diagram."
    assert [bool(x.get("notEntered")) for x in typed.ladder_lines(lines[:2], sense)] == [True, True]
    assert typed.ladder_lines(lines[:2], "Each clue is a synonym of the word, which must be entered.") == lines[:2]


def test_a_rung_ladder_places_every_light_once_and_keeps_the_other_rungs_out():
    said = ("Each rung has five of its six letters in common with the next. Of the two in the diagram, clues are given "
            "for the one which is only half-checked.")
    lines = typed.ladder_lines([{"clue": {"text": t}} for t in ["1d. Authorised trade.", "Asthmatic.", "26A."]], said)
    assert [(x.get("noAnswer"), x.get("notEntered")) for x in lines] == [(None, None), (None, True), (True, None)]
    assert loose_misfit(said, lines, [6, 6]) is None
    assert "5 letters" in loose_misfit(said, lines, [6, 5])
    assert "3 lights" in loose_misfit(said, lines, [6, 6, 6])
    assert "preamble says" in loose_misfit(said.replace("for the one", "for the two"), lines, [6, 6])
    assert "marked otherwise" in loose_misfit(said, [lines[0], {"clue": {"text": "Asthmatic."}}, lines[2]], [6, 6])
    twice = [lines[0], lines[2], {"clue": {"text": "1D."}, "noAnswer": True}]
    assert "names 2 in 3" in loose_misfit(said, twice, [6, 6])


def test_a_ladder_told_backwards_has_notes_that_are_no_rungs():
    said = "An adaptation of the ‘word-ladder’, each ‘rung’ having five letters in common with its predecessor."
    texts = ["MERELY.", "9a.", "23D or 25d.", "24a, still very French."]
    rungs = [{"label": str(k), "clue": {"text": t}} for k, t in enumerate(texts, 1)]
    rungs[0]["heading"] = "LADDER"
    notes = [{"label": "2", "clue": {"text": "The feast."}, "heading": "NOTES"}, {"label": "4", "clue": {"text": "Or present."}}]
    lights = {(9, "across"), (23, "down"), (25, "down"), (24, "across")}
    wrong = lambda lines, over=lights, sizes=(6, 6, 6, 6): (
        loose_misfit(said, typed.ladder_lines(lines, said), list(sizes))
        or unclued_counts.ladder_unplaced(said, typed.ladder_lines(lines, said), over))
    lines = typed.ladder_lines(rungs + notes, said)
    assert [(x.get("noAnswer"), x.get("notEntered")) for x in lines] == [
        (None, True), (True, None), (True, None), (None, None), (True, None), (True, None)]
    assert wrong(rungs + notes) is None
    assert "5 letters" in wrong(rungs + notes, sizes=(6, 6, 6, 5))
    assert "names 3" in wrong(rungs[:3] + notes[:1])                                    # a rung left out
    assert "not one light" in wrong(rungs + notes, lights - {(24, "across")} | {(24, "down")})
    assert "not one light" in wrong(rungs + notes, lights - {(25, "down")} | {(26, "down")})
    assert "cites no rung" in wrong(rungs + [notes[0], {**notes[1], "label": "5"}])
    assert "not in the order" in wrong(rungs + [notes[0], {**notes[1], "label": "1"}])
    assert "not numbered through" in wrong([*rungs[:3], {**rungs[3], "label": "5"}, *notes])
    assert "names 3 in 4" in wrong([rungs[0], rungs[1], {**rungs[2], "clue": {"text": "9a or 25d."}}, rungs[3]])


def test_a_ladder_series_places_only_its_odd_lines_and_its_first_word_once():
    said = ("Of the series of 5 clues, the even-numbered lead to answers that are not to be entered in the diagram, but "
            "the 2 answers that must be entered go at the places specified by the numbers following the odd "
            "serial-numbers. The first and last words in the series of 5 are the same. All the words are four-lettered.")
    lines = [{"label": str(k), "clue": {"text": t}} for k, t in enumerate(
        ["13: Once wild swans.", "Fishy.", "1A.", "Ewe.", "13: Said again."], 1)]
    marked = [{**line, **({"notEntered": True} if k % 2 == 0 else {"noAnswer": True} if k == 3 else {})}
              for k, line in enumerate(lines, 1)]
    lights = {(13, "down"), (1, "across"), (1, "down")} - {(1, "down")}
    assert loose_misfit(said, marked, [4, 4]) is None
    assert unclued_counts.ladder_unplaced(said, marked, lights) is None
    assert "not one light" in unclued_counts.ladder_unplaced(said, marked, lights | {(13, "across")})
    assert "differ" in unclued_counts.ladder_unplaced(said, marked, lights | {(2, "down")})
    assert "marked otherwise" in loose_misfit(said, lines, [4, 4])


def test_the_static_page_lists_the_lines_and_ties_none_to_a_light():
    view = annotation.view_puzzle(made())
    lines = "".join(page_puzzle.line_list(view, True))
    assert "<h3>Fives</h3>" in lines and "Works set to music" in lines and "goes home" in lines
    lights = "".join(page_puzzle.clue_list("Across", [e for e in view["entries"] if e["direction"] == "across"], view, True))
    assert "Works set to music" not in lights and "One of the clues below" in lights
    assert page_puzzle.line_list({**view, "looseClues": False}, True) == []


TYPED = "# Fives\n- [a] Works set to music (5)\n- Watchful, like a lookout\n= And so the last of them goes home\n"


def test_two_readers_type_the_loose_lines_alike(tmp_path):
    folders = {n: tmp_path / n for n in "abc"}
    for d in folders.values():
        d.mkdir()
    two = {n: folders[n] for n in "ab"}

    def read(a, b=None, look=None, **how):
        for n, text in zip("abc", (a, b, look), strict=True):
            (folders[n] / "p.loose").unlink(missing_ok=True)
            if text:
                (folders[n] / "p.loose").write_text(text, encoding="utf-8")
        return typed.loose_lines(two, {"c": folders["c"]}, "p", **how)
    want = [{"heading": "Fives", "label": "a", "clue": {"text": "Works set to music", "enumeration": "5"}},
            {"clue": {"text": "Watchful, like a lookout"}},
            {"noAnswer": True, "clue": {"text": "And so the last of them goes home"}}]
    assert read(None) == (None, None)
    assert read(TYPED, TYPED) == (want, None), read(TYPED, TYPED)
    other = TYPED.replace("music", "verse")
    assert "differ on the loose clues [1]" in read(TYPED, other)[1]
    assert read(TYPED, other, TYPED) == (want, None)
    assert "one reader" in read(TYPED)[1] and read(TYPED, one_reader=True) == (want, None)
    assert "no whole clue line" in read(TYPED + "CUT\n", TYPED)[1]
    assert "no whole clue line" in read("- a {?} (3)", TYPED)[1]
    assert "over no line" in read(TYPED + "# Sixes\n", TYPED)[1]


def test_the_filer_builds_the_page_on_the_typed_grid_or_the_solutions():
    import file_gale_listener as fgl
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    clues = {"1-across": ("Change a commercial fitting", "5")}
    assert typed.loose_grid(fgl, [], {}, {"a": rows, "b": rows}, clues) == (rows, None)
    assert "two typed alike" in typed.loose_grid(fgl, [], {}, {"a": rows}, clues)[1]
    assert "does not fit" in typed.loose_grid(fgl, [], {}, {"a": rows, "b": rows}, {"1-across": ("Words", "4")})[1]
    ours = [{"grid": {"rows": rows}, "fit": {"rows": rows, "printed": []}}]
    assert typed.loose_grid(fgl, ours, {"a": rows}, {}, clues) == (rows, None)
    reading = {"number": HELD["number"], "name": "n", "date": HELD["date"], "source": HELD["source"],
               "clues": {k: {"text": t, "enumeration": n} for k, (t, n) in clues.items()}}
    page = made(blank)
    puzzle = typed.loose_puzzle(fgl, reading, rows, page["offGrid"])
    assert puzzle["looseClues"] and puzzle["offGrid"] == page["offGrid"]
    assert [(entry_id(e), e["clue"]) for e in puzzle["entries"]] == [(entry_id(e), e["clue"]) for e in page["entries"]]


def test_a_settled_grid_outranks_our_readers_of_another_size():
    # Listener 3259: our reader found 11x12 where two readers typed 12x12
    rows, other = [".....", ".#.#.", ".....", ".#.#.", "....."], ["....", ".#..", "....", "..#.", "...."]
    ours = [{"grid": {"rows": other}, "fit": {"rows": other, "printed": []}}]
    typed_alike = {"a": rows, "b": rows}
    assert typed.loose_grid(fgl, ours, typed_alike, {}, {})[0] is None
    assert typed.loose_grid(fgl, ours, typed_alike, {}, {}, sourced=True) == (rows, None)


def test_what_the_preamble_says_of_every_line_is_on_each():
    lines = [{"label": "A", "clue": {"text": "one"}}, {"label": "B", "clue": {"text": "two"}}]
    pairs = "Each of the two clues below is two clues run together, one to an across light and a down light."
    assert as_said(pairs, lines) == [{**line, "answers": 2} for line in lines]  # Listener 3259
    assert as_said(pairs, lines[:1]) == lines[:1]  # another count of clues than the page has
    told = "The following statements about the numbers 1 to 50 are also true about their associated lights."
    assert as_said(told, lines) == [{**line, "noAnswer": True} for line in lines]  # Listener 3277
    assert as_said("Solve the clues.", lines) == lines
    paired = "The answers are clued in numerically successive pairs. Each clue comprises non-overlapping definitions of each word in the pair (either coming first)."
    assert as_said(paired, lines) == [{**line, "answers": 2} for line in lines]  # Listener 3575
    assert as_said(paired.replace("each word in the pair", "one word"), lines) == lines
    assert as_said(paired.replace("in numerically successive pairs", "in order"), lines) == lines


def test_a_lettered_down_list_is_loose_beside_numbered_acrosses():
    # Listener 3966: the acrosses are numbered, the downs lettered (a) to (m), their places left to the solver
    p = made(blank)
    downs = [e for e in p["entries"] if e["direction"] == "down"]
    acrosses = [e for e in p["entries"] if e["direction"] == "across"]
    for n, e in enumerate(acrosses):
        e["clue"] = {"text": f"An across clue {n}", "enumeration": str(e["length"])}
    for e in downs:
        e["clue"] = {"lines": []}
    p["offGrid"] = [{**({"heading": "Down"} if not n else {}), "label": f"({'abcdefghijklm'[n]})",
                     "clue": {"text": f"A down clue {n}", "enumeration": str(e["length"])}} for n, e in enumerate(downs)]
    assert refusal(base=p) == "", refusal(base=p)


def test_an_alphabetical_jigsaw_prints_its_letters_as_capitals():
    # Listener 3409: two clues to a vowel, typed "a" and "a-2"
    keys = [k for c in "abcdefghijklmnopqrstuvwxyz" for k in ([c, f"{c}-2"] if c in "aeiou" else [c])]
    lines, held = typed.clue_lines((), "", {k: (f"clue {k}", None) for k in keys})
    assert held is None and [line["label"] for line in lines[:4]] == ["A", "A", "B", "C"] and len(lines) == 31
    lines, _ = typed.clue_lines((), "", {"a": ("one", "4"), "b": ("two", "5")})
    assert [line["label"] for line in lines] == ["a", "b"]


def test_a_reader_shown_only_the_solution_types_a_grid(tmp_path):
    for name in "abc":
        (tmp_path / name).mkdir()
    (tmp_path / "a" / "listener-9.txt").write_text("", encoding="utf-8")
    for name in "bc":
        (tmp_path / name / "listener-9.solution.grid").write_text("r.\n..\n", encoding="utf-8")
    readers = {"a": tmp_path / "a"}
    assert typed.solution_typed(readers, tmp_path, "listener-9") == {"b": ["r.", ".."], "c": ["r.", ".."]}
    assert typed.solution_typed(readers, tmp_path, "listener-8") == {}


def test_a_solutions_bars_are_not_filed_where_the_solver_is_to_add_them():
    lost = "In the fracture both light numbers and bars have been lost, and one fragment is missing."
    assert "barsToAdd" in typed.bars_given_away({}, {"b": ["r."], "c": ["r."]}, lost)
    assert typed.bars_given_away({"a": ["r."]}, {"b": ["r."]}, lost) is None
    assert typed.bars_given_away({}, {"b": ["r."], "c": ["r."]}, "Clues are in alphabetical order.") is None


def test_lines_that_go_some_into_one_light_and_some_into_two():
    """ftcryptic-6655: "some into one space and some into two"."""
    from unclued_counts import loose_misfit
    said = "The answers are fitted in jigsaw-wise, wherever they will go, some into one space and some into two."

    def lines(*counts):
        return [{"clue": {"text": "Alliteration", **({"enumeration": c} if c else {})}} for c in counts]
    assert loose_misfit(said, lines("5,6", "8", "4,3"), [5, 6, 8, 7]) is None
    assert loose_misfit(said, lines("5,6", "8", "4,3"), [5, 6, 4, 4, 7]) is None
    assert "not the counts" in loose_misfit(said, lines("5,6", "8", "4,3"), [5, 6, 8, 6])
    assert "prints no count" in loose_misfit(said, lines("5,6", None, "4,3"), [5, 6, 8, 7])
    assert "3 lights" in loose_misfit(said, lines("5,6", "8", "4,3"), [11, 8, 7]), "none goes into two"
    assert loose_misfit("The answers go wherever they will.", lines("5,6", "8", "4,3"), [5, 6, 8, 7]), "only where the page says so"


def test_lines_that_name_some_of_the_lights():
    # Listener 3496: couplets headed "12ac 35dn:", a sonnet whose lights are to be found, and limericks whose blanks are lights
    assert typed.way_lights({"label": "12ac 35dn:"}) == ["12-across", "35-down"] and typed.way_lights({"label": "2dn"}) == ["2-down"]
    assert [typed.way_lights({"label": label}) for label in ("12", "4. 10ac", "ac", "b", None)] == [None] * 5
    said = "The unclued lights are the blanks in limericks 1, 2 and 3. Solvers have to determine the locations of their answers."
    verse = {"label": "1", "noAnswer": True, "clue": {"text": "In a pulpit one Sunday in _____ stood a maiden entirely _____"}}
    named = {"label": "1ac 2dn", "clue": {"text": "Two words", "enumeration": "5:4"}}
    lines = [verse, {**named, "answers": 2, "lights": [["1-across"], ["2-down"]]}, {"clue": {"text": "Rank fish rejected by bird"}}]
    assert unclued_counts.blanks_said(said, lines) == 2 and unclued_counts.blanks_said("Two lights are unclued.", lines) == 0
    assert loose_misfit(said, lines, [5, 4, 6, 7, 8]) is None
    assert loose_misfit(said, lines, [5, 4, 6, 7]) and "named" not in loose_misfit(said, lines, [5, 4, 6, 7])
    assert "name their lights" in loose_misfit(said, lines, [5, 5, 6, 7, 8])
    entry = lambda n, way, size: {"number": n, "direction": way, "length": size, "clue": {"lines": []}}
    page = {"entries": [entry(1, "across", 5), entry(2, "down", 4), entry(3, "down", 6)], "offGrid": [dict(named), {"clue": {"text": "Fish"}}]}
    assert typed.name_lines(page) is None
    assert page["offGrid"][0] == lines[1] and [e["clue"]["lines"] for e in page["entries"]] == [[1], [1], []]
    page = {"entries": [entry(1, "across", 5), entry(2, "down", 5)], "offGrid": [dict(named)]}
    assert "counts [5, 4] letters" in typed.name_lines(page)
    assert "names 9-down" in typed.name_lines({**page, "offGrid": [{**named, "label": "1ac 9dn"}]})
    # the blanks the page gives no number are lights too: as many as it has, and no page without such verses
    rows, at = ["...", "#.#", "..."], {(0, 0): 1, (0, 1): 2}
    blank = [{"label": "1", "noAnswer": True, "clue": {"text": "There was an old man of _____"}}]
    assert typed.loose_numbering(rows, [at, at], [], said, blank) == (({"1-across": "1-across", "2-down": "2-down"}, ["3-across"]), None)
    assert "1 lights have no number" in typed.loose_numbering(rows, [at, at], [], said)[1]
    assert "1 lights have no number" in typed.loose_numbering(rows, [at, at], [], "Solve.", blank)[1]
    page = {"id": "listener-0", "preamble": said, "offGrid": [verse, {"clue": {"text": "Rank fish rejected by bird"}}],
            "entries": [entry(1, "across", 5), entry(2, "down", 4)], "unclued": [{"cells": [{"x": x, "y": 0} for x in range(3)]}]}
    for e in page["entries"]:
        e["clue"] = {"lines": []}
    assert typed.loose_uncounted(page) is None and typed.loose_uncounted({**page, "unclued": []})


def test_a_line_that_is_a_clue_for_each_light_it_names():
    several, named, unclued = unclued_counts.several, unclued_counts.several_named, unclued_counts.said_unclued
    barred = ("All lights which follow directly on one another after a bar or bars are given a composite clue. "
              "The order of the clues is not necessarily that of the lights.")
    assert several(barred) == {"many": None, "ways": False, "either": True}
    assert several(barred.split(". ")[0] + ".")["either"] is False
    fours = ("The clues to each set of four corresponding lights are embedded, in their order, in one Proverb. "
             "The letters of the unclued lights 18 and 27A are to be found.")
    assert several(fours) == {"many": 4, "ways": False, "either": False}
    verses = ("Each verse contains both a definition and a subsidiary indication of three required words. But when he awoke to complete "
              "the Downs he found that Ximenes had solved the puzzle without them.")
    assert several(verses)["many"] == 3
    linked = several("To save space the across and down clues have been linked together.")
    assert linked == several("Clues are presented in pairs, 12A with 1D, and so on.") == {"many": 2, "ways": True, "either": False}
    assert several("Each clue is of two lights.") is None and several(None) is None
    assert named("11, 32.", several(barred)) == [(11, ""), (32, "")] and named("12 1", linked) == [(12, "a"), (1, "d")]
    assert named("10D, 1A, 46, 20D", several(fours)) == [(10, "D"), (1, "A"), (46, ""), (20, "D")]
    assert [named(label, several(fours)) for label in ("1, 2, 3", "1", "x, 2, 3, 4", None)] == [None] * 4
    assert unclued(fours, {"18-down", "27-across", "27-down", "8-down"}) == {"18-down", "27-across"}
    assert unclued(verses, {"1-across", "2-down"}) == {"2-down"} and unclued(barred, {"1-across"}) == set()
    assert typed.label_lights({"label": "12 1"}, several=linked) == [[(12, "a", None)], [(1, "d", None)]]
    assert typed.label_lights({"label": "12"}, several=linked) is None


def test_the_lights_of_a_counted_perimeter_need_no_clue():
    rows = ["...", ".#.", "..."]
    lights = {"1-across": [(0, 0), (0, 1), (0, 2)], "2-down": [(0, 2), (1, 2), (2, 2)], "3-down": [(0, 1), (1, 1)]}
    said = "Their names will appear in the {} letters of the perimeter."
    assert unclued_counts.round_the_edge(said.format(8), rows, lights) == {"1-across", "2-down"}
    assert unclued_counts.round_the_edge(said.format(9), rows, lights) == set()      # not the edge this grid has
    assert unclued_counts.round_the_edge("The perimeter is a quotation.", rows, lights) == set()
    assert unclued_counts.round_the_edge(None, rows, lights) == set()


def test_lights_named_in_the_words_of_a_line():
    """Listener 468's poem, whose names and letters are cut out and their lights printed in the gaps."""
    gaps = {"many": None, "ways": False, "either": False, "within": "gaps"}
    line = {"label": "26a-8a, 24a", "clue": {"text": "D51dTIN7dRTO"}}
    assert unclued_counts.named_within(line, gaps) == ([[(26, "A"), (8, "A")], [(24, "A")], [(51, "D")], [(7, "D")]], None)
    assert unclued_counts.named_within({"label": "The cat", "clue": {"text": ""}}, gaps) is None
    counts = {**gaps, "within": "counts"}
    line = {"clue": {"text": "As he was known to 30 52: 40", "enumeration": "3"}}
    assert unclued_counts.named_within(line, counts) == ([[(40, "")]], [3])
    assert unclued_counts.named_within({"clue": {"text": "No light here"}}, counts) is None


def test_ladder_rungs_to_be_entered_are_not_clued():
    said = "The rungs to be entered in the diagram are not clued but must be deduced from the other rungs which are."
    assert puzzle_integrity.NOT_ENTERED.search(said)
    assert not puzzle_integrity.NOT_ENTERED.search(said.replace("are not clued", "are clued"))


if __name__ == "__main__":
    _calls.run(globals())
