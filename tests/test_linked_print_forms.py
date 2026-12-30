"""The printed forms of links and counts that pages of the Independent hold: a pointer's close way, a count whose strokes part
its lights, a misnumbered label, a clue that runs on into the next, and words in italics on a page of one clue list."""
import _calls
import _path  # puts tools/ on sys.path
import file_held_copies as held
import file_typed_pages as typed


def test_a_pointer_may_print_its_way_close():
    cells = {"14-down": 7, "27-across": 6}
    entries = [{"number": 14, "direction": "down", "length": 7}, {"number": 27, "direction": "across", "length": 6}]
    clues = {"14-down": ("(14, 27A) Moving song (7,6)", "7,6"), "27-across": ("See 14Dn", None)}
    copy_, _ = held.label_links({"entries": entries}, clues)[::-1]
    assert next(e["group"] for e in copy_["entries"] if e["number"] == 14) == ["14-down", "27-across"]
    assert cells["14-down"] + cells["27-across"] == 13


def test_a_clue_that_runs_on_leaves_its_count_to_the_next():
    clues = {"16-down": ("Whole", "5"), "17-down": ("Accountant has something in soup-spoon ...", None),
             "19-down": ("... he usually has a second helping", "7")}
    assert held.runs_into_next(clues) == {"17-down"}
    # the next clue does not open on dots, prints no count, or stands in the other list
    assert not held.runs_into_next({**clues, "19-down": ("He usually has a second helping", "7")})
    assert not held.runs_into_next({**clues, "19-down": ("... he usually has a second helping", None)})
    assert not held.runs_into_next({"17-down": clues["17-down"], "19-across": clues["19-down"]})
    # another clue between them
    assert not held.runs_into_next({**clues, "18-down": ("Between", "4")})
    # a clue cut short with no dots
    assert not held.runs_into_next({**clues, "17-down": ("Accountant has something in", None)})


def test_a_slashed_count_parts_the_lights_of_its_label():
    cells = {"12-down": 7, "19-across": 6, "3-across": 7}
    text = "(12, 19A) Two words (7/6)"
    assert typed.slashed_counts({"12-down": (text, None)}, cells)["12-down"][1] == "7/6"
    assert typed.slashed_counts({"12-down": (", 19 across Two words (7+6)", None)}, cells)["12-down"][1] == "7+6"
    # the parts in another order than the lights, a light of another length, and no label at all
    for wrong in ("(12, 19A) Two words (6/7)", "(12, 19A) Two words (7/5)", "Two words (7/6)"):
        assert typed.slashed_counts({"12-down": (wrong, None)}, cells) == {"12-down": (wrong, None)}


def test_a_label_off_by_one_goes_to_the_lights_with_no_line():
    cells = {"20-across": 7, "21-across": 8, "22-across": 10}
    clues = {"20-across": ("Its own clue", "7"), "21-across": ("(20, 21) Song (8,8,2)", "8,8,2")}
    assert typed.relabelled_links(clues, cells)["21-across"][0] == "(21, 22) Song (8,8,2)"
    # 6 down, with no line either, is another label's
    linked = {**clues, "5-down": ("(5, 6) Play (3,4)", "3,4")}
    assert typed.relabelled_links(linked, {**cells, "5-down": 3, "6-down": 4})["21-across"][0] == "(21, 22) Song (8,8,2)"
    # 22 across has a line, 20 across has none, or no word ends where the first light does
    same = {**clues, "22-across": ("See 21", None)}
    assert typed.relabelled_links(same, cells) == same
    same = {"21-across": clues["21-across"]}
    assert typed.relabelled_links(same, cells) == same
    same = {**clues, "21-across": ("(20, 21) Song (9,9)", "9,9")}
    assert typed.relabelled_links(same, cells) == same


def test_a_linked_count_is_no_misnumbering():
    rows = ["...", "###", "..."]
    clues = {"1-across": ("(1, 2) Both (6)", "6"), "2-across": ("See 1", None)}
    assert not typed.misnumbered(rows, clues)
    assert typed.misnumbered(rows, {**clues, "1-across": ("(1, 2) Both (7)", "7")})


def test_only_words_in_italics_pass_a_page_of_one_clue_list():
    assert typed.italics_alone({"words": {}, ("italics", "26-across"): [(1, 2)]})
    assert not typed.italics_alone({"words": {}, ("name", "26-across"): "a"})
    assert not typed.italics_alone({"words": {}, "setting": "verse", ("italics", "26-across"): [(1, 2)]})
    assert not typed.italics_alone({"words": {}, ("italics", 3): [(1, 2)]})


if __name__ == "__main__":
    _calls.run(globals())
