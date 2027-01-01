#!/usr/bin/env python3
"""A hint for each clue of a light that holds two answers (`alsoClued`), and for each answer of a clue line whose whole
words lead to two (`alsoAnswers`): both kept, a missing one named as a blank, and every other puzzle as it was."""
import copy
import json
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import annotate_check
import annotation
import apply_annotations
import await_preamble
import groups
import json_merge
import page_puzzle
import puzzle_integrity
import puzzle_io
import puzzle_schema
import puzzle_write
import reopen_answers
import shims
import solve_packet
import validate_annotations

HELD = json.loads((Path(__file__).parent / "fixtures" / "second-hints.json").read_text())
validate_annotations.blind_misses = lambda pid: {}


def hinted(kind, *cids):
    """The puzzle `kind` with the hints of `cids` applied as a run's are, and what was refused."""
    puzzle, errors = copy.deepcopy(HELD[kind]), []
    hints = {cid: copy.deepcopy(HELD["hints"][cid]) for cid in cids}
    for e in puzzle["entries"]:
        eid = groups.entry_id(e)
        if eid in hints:
            e["annotation"] = apply_annotations.landed(hints[eid], e, puzzle["entries"], eid, errors, puzzle)
    apply_annotations.apply_also(puzzle, hints, errors)
    return puzzle_schema.order(puzzle), errors


def errors_of(puzzle):
    return validate_annotations.validate_puzzle(puzzle)[1]


def due(puzzle):
    """The clues owed a hint, less the lights whose clue is a line."""
    return [cid for cid, e in puzzle_io.unannotated(puzzle) if "lines" not in e["clue"]]


def test_the_puzzles_are_sound_before_any_hint():
    for kind in ("shared", "line"):
        assert puzzle_schema.validate(HELD[kind]) == [], puzzle_schema.validate(HELD[kind])
        assert puzzle_integrity.also_clued_faults(HELD[kind]) + puzzle_integrity.loose_faults(HELD[kind]) == []
        assert puzzle_schema.prune(HELD[kind]) == HELD[kind]


def test_a_light_of_two_clues_keeps_both_hints():
    assert due(HELD["shared"]) == ["1-across", "1-across/2"]
    puzzle, refused = hinted("shared", "1-across", "1-across/2")
    assert refused == [] and errors_of(puzzle) == [], (refused, errors_of(puzzle))
    assert puzzle_integrity.also_clued_faults(puzzle) == [] and due(puzzle) == []
    assert puzzle_integrity.also_clued_faults(annotation.view_puzzle(copy.deepcopy(puzzle))) == [], "the audit reads the view"
    light = puzzle["entries"][0]
    assert light["solution"] == "TOACCAT", "the squares hold what they held"
    assert [h["annotation"]["spelling"] for h in groups.clues_of(light)] == ["CAT", "COAT"]
    shown = shims.browser_puzzle(puzzle)
    assert shown["annotated"] and [h["annotation"]["answer"] for h in groups.clues_of(shown["entries"][0])] == ["CAT", "COAT"]


def test_a_line_of_two_answers_keeps_both_hints():
    lines = due(HELD["line"])
    assert lines == ["1-offgrid", "1-offgrid/2"]
    assert [groups.line_entry(HELD["line"], cid)["solution"] for cid in lines] == ["COAT", "COAX"]
    puzzle, refused = hinted("line", *lines)
    assert refused == [] and errors_of(puzzle) == [], (refused, errors_of(puzzle))
    line = shims.browser_puzzle(puzzle)["offGrid"][0]
    assert [h["annotation"]["answer"] for h in (line, *line["alsoAnswers"])] == ["COAT", "COAX"]


def four():
    """A line that is a pair of clues, each with two solutions (Listener 2534), and the four lights it fills."""
    words = ["LONG", "UIST", "ORRA", "RITT"]
    return {"id": "listener-2534", "looseClues": True, "solutions": {"origin": "model"}, "dimensions": {"cols": 4, "rows": 4},
            "preamble": "Each clue has two possible solutions, thus each pair of clues yields four answers.",
            "entries": [{"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 4, "clue": {"lines": [1]}, "solution": w}
                        for n, w in enumerate(words, 1)],
            "offGrid": [{"label": "6", "answers": 4, "clue": {"text": "Sort of suit/Do some scratching", "enumeration": "4"},
                         "solution": "".join(words), "alsoAnswers": [{}, {}, {}]}]}


def test_a_pair_of_clues_has_four_answers():
    page = four()
    assert puzzle_integrity.loose_faults(page) == []
    assert [(cid, groups.line_entry(page, cid)["solution"]) for cid, _ in groups.line_clues(page)] == [
        ("1-offgrid", "LONG"), ("1-offgrid/2", "UIST"), ("1-offgrid/3", "ORRA"), ("1-offgrid/4", "RITT")]


def test_a_wrong_fill_of_the_four_is_refused():
    wrong, few, unsaid, missing = four(), four(), four(), four()
    wrong["entries"][2]["solution"] = "ORRE"
    few["offGrid"][0]["alsoAnswers"].pop()
    unsaid["preamble"] = "Solvers must work out where these go."
    missing["entries"].pop()
    for page, why in ((wrong, "but its lights"), (few, "alsoAnswers with `answers` 4, not 3"),
                      (unsaid, "does not say a clue gives two answers"), (missing, "4 answers, but 3 lights name it")):
        found = puzzle_integrity.loose_faults(page)
        assert any(why in one for one in found), (why, found)


def test_a_missing_hint_is_a_blank():
    for kind, there, gone, tag in (("shared", "1-across", "1-across/2", "1A/2"), ("shared", "1-across/2", "1-across", "1A"),
                                   ("line", "1-offgrid", "1-offgrid/2", "1-offgrid/2"),
                                   ("line", "1-offgrid/2", "1-offgrid", "1-offgrid")):
        puzzle, _ = hinted(kind, there)
        blank = errors_of(puzzle)
        assert len(blank) == 1 and blank[0].startswith(f"{tag}: no annotation."), blank
        assert await_preamble.BLANK.match(blank[0]) and due(puzzle) == [gone]


def test_a_withheld_one_is_no_blank():
    puzzle, _ = hinted("shared", "1-across")
    apply_annotations.apply_also(puzzle, {"1-across/2": None}, [], {"1-across/2": {"why": "no word defines it"}})
    assert puzzle["entries"][0]["alsoClued"][0]["annotationWithheld"]["clue"] == "Farm animal has company with"
    assert due(puzzle) == [] and not [e for e in errors_of(puzzle_schema.order(puzzle)) if "no annotation" in e]


def test_each_hint_says_its_own_answer():
    for change, why in (({"answer": None}, "this clue's own as `answer`"), ({"answer": "GOAT"}, "not made of the letters")):
        errors = []
        apply_annotations.apply_also(copy.deepcopy(HELD["shared"]), {"1-across/2": {**HELD["hints"]["1-across/2"], **change}}, errors)
        assert len(errors) == 1 and why in errors[0], errors
    puzzle, _ = hinted("shared", "1-across", "1-across/2")
    puzzle["entries"][0]["solution"] = "TOACCATS"
    assert "leave S of" in puzzle_integrity.also_clued_faults(puzzle)[0]
    del puzzle["entries"][0]["annotation"]["spelling"]
    assert "says its own answer" in puzzle_integrity.also_clued_faults(puzzle)[0]


def test_a_figure_stands_for_its_word():
    light = {"number": 53, "direction": "across", "solution": "36HE", "length": 4, "clue": {"text": "a"}, "alsoClued": [{"text": "b"}]}
    for word in ("THEIR", "HEXES"):
        assert annotation.own_answer(light, {"spelling": word})["solution"] == word
    altered = {**light, "solution": "XXXX", "alteration": {"from": "THEIR HEXES", "steps": [{"op": "anagram"}]}}
    assert "alteration" not in annotation.own_answer(altered, {"spelling": "THEIR"})
    both = {**light, "annotation": {"spelling": "THEIR"}, "alsoClued": [{"text": "b", "annotation": {"spelling": "HEXES"}}]}
    assert puzzle_integrity.also_clued_faults({"preamble": "Two answers must be jumbled.", "entries": [both]}) == []


def test_an_answer_is_no_correction_of_the_light():
    model = {**copy.deepcopy(HELD["shared"]), "solutions": {"origin": "model"}}
    assert apply_annotations.model_corrections(model, {"1-across": {"answer": "TACCOAT"}}) == ({}, [])


def test_the_run_is_asked_for_both():
    asked = [annotate_check.view_line(e, {}) for e in groups.clue_entries(HELD["shared"]["entries"])]
    assert all("2 clues' answers together" in line for line in asked) and "Farm animal" in asked[1]
    assert "2 answers, each by the whole" in "\n".join(solve_packet.line_lines(HELD["line"]))


def test_a_refetch_and_a_reopen_keep_both():
    for kind, cids in (("shared", ["1-across", "1-across/2"]), ("line", ["1-offgrid", "1-offgrid/2"])):
        puzzle, _ = hinted(kind, *cids)
        fetched = copy.deepcopy(HELD[kind])
        puzzle_write.merge_annotations(fetched, puzzle)
        for out in (fetched, reopen_answers.with_runs_hints(HELD[kind], puzzle, [])):
            assert [cid for cid, h in reopen_answers.hint_holders(out) if h.get("annotation")] == cids
    changed, _ = hinted("shared", "1-across", "1-across/2")
    changed["entries"][0]["alsoClued"][0]["text"] = "Beast has firm with"
    kept = puzzle_write.drop_stale_annotations(changed)["entries"][0]
    assert "annotation" in kept and "annotation" not in kept["alsoClued"][0]


def test_a_merge_keeps_the_hint_each_side_wrote():
    for kind, one, two in (("shared", "1-across", "1-across/2"), ("line", "1-offgrid", "1-offgrid/2")):
        base, first, second = HELD[kind], hinted(kind, one)[0], hinted(kind, two)[0]
        for merged in (json_merge.merge_puzzle(base, first, second), json_merge.reapply(base, first, second)[0],
                       json_merge.reapply(base, second, first)[0]):
            assert due(merged) == [], (kind, due(merged))
    # A second hint alone is a hint the replayed side wrote, and one written for another answer goes.
    first, second = hinted("shared", "1-across")[0], hinted("shared", "1-across/2")[0]
    assert list(json_merge.new_annotations(HELD["shared"], second)) == [(1, "across/2")]
    solved = {**first, "entries": [{**first["entries"][0], "solution": "TOACCAR"}]}
    assert json_merge.annotated_for_clue({**solved["entries"][0], "alsoClued": second["entries"][0]["alsoClued"]},
                                         solved["entries"][0], second["entries"][0])["alsoClued"] == HELD["shared"]["entries"][0]["alsoClued"]


def test_the_static_page_has_each():
    for kind, cids, anchor, answers in (("shared", ("1-across", "1-across/2"), "1-across~2", ("CAT", "COAT")),
                                        ("line", ("1-offgrid", "1-offgrid/2"), "1~2-offgrid", ("COAT", "COAX"))):
        puzzle, _ = hinted(kind, *cids)
        page = page_puzzle.puzzle_page(annotation.view_puzzle(puzzle), None, None, None)
        assert f'<article id="{anchor}"' in page and all(f"<b>{word}</b>" in page for word in answers)


def test_the_line_says_how_many_answers():
    puzzle = copy.deepcopy(HELD["line"])
    puzzle["offGrid"][0]["answers"] = 3
    puzzle["preamble"] = "Solve."
    faults = puzzle_integrity.loose_faults(puzzle)
    assert any("`answers` 3" in f for f in faults) and any("does not say" in f for f in faults), faults


def test_a_clue_moved_to_a_line_is_not_lost():
    # Listener 3510, filed as one diagram first: its lights' clues are the lines of its two diagrams now
    words = {"text": "Farm animal", "enumeration": "4"}
    light = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4}
    old = {"id": "listener-1", "entries": [{**light, "clue": words}]}
    new = {"id": "listener-1", "looseClues": True, "entries": [{**light, "clue": {"lines": []}}]}
    for lines, lost in (([{"clue": words}], 0), ([{"clue": {**words, "text": "Farm"}}], 1)):
        flags = []
        puzzle_integrity.check_rewrite(old, {**new, "offGrid": lines}, flags)
        assert sum("blank one" in why for _, _, why in flags) == lost, flags


def test_any_other_light_or_line_is_as_it_was():
    light = {"number": 1, "direction": "across", "length": 3, "clue": {"text": "Pet"}, "solution": "CAT"}
    linked = {**light, "alsoLeads": [{"clue": {"text": "Two"}, "group": ["1-across", "2-down"]}]}
    line = {"clue": {"text": "Two clues", "enumeration": "3,3"}, "answers": 2, "solution": "CATDOG"}
    puzzle = {"id": "x-1", "entries": [light, linked], "offGrid": [line]}
    assert annotation.as_read(light, puzzle) is light and annotation.with_own_answers(puzzle) is puzzle
    assert groups.clues_of(light) == [light] and groups.item_entry(linked, 0)["group"] == ["1-across", "2-down"]
    assert groups.shared_answers(puzzle) == [] and groups.line_clues(puzzle) == groups.off_grid(puzzle)
    assert groups.line_entry(puzzle, "1-offgrid") == groups.as_entry(puzzle, "1-offgrid")


def test_a_line_answer_keeps_the_spelling_its_hint_left_out():
    held = {"solution": ("EVORA", "EVORARATNO"), "annotation": None}
    entry = {"solution": "EVORA", "clue": {"text": "A turncoat"}}
    new = {}
    apply_annotations.keep_line_spelling(new, entry, held, {**held, "annotation": {"spelling": "ÉVORA"}})
    assert new == {"spelling": "ÉVORA"}
    other = {}
    apply_annotations.keep_line_spelling(other, {**entry, "solution": "PLAIN"}, held,
                                         {"solution": ("OTHER",), "annotation": {"spelling": "ÉVORA"}})
    assert other == {}


if __name__ == "__main__":
    _calls.run(globals())
