"""The lights a Mephisto leaves unnumbered are told from a clue the readers lost."""
import types

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


# rows 1 and 3 across, row 2 across and the four columns cut under row 1: the usual numbers are 1 (r1), 2-6 (r2, r3)
ROWS = ["bbbb", "bbbb", "...."]
AT = {(0, 0): 1, (2, 0): 2}   # the page numbers rows 1 and 3, and not row 2
USUAL = {(0, 0): 1, (1, 0): 2, (2, 0): 3}
CLUED = {"1-across", "2-across"}


def test_the_lights_a_page_leaves_unnumbered():
    to_usual, blank, why = typed.unnumbered_solutions(ROWS, [AT, AT], CLUED, "One unclued solution is the theme.")
    assert why is None and to_usual == {"1-across": "1-across", "2-across": "3-across"} and blank == ["2-across"]


def test_a_lost_clue_is_never_an_unclued_light():
    held = lambda *a, **k: typed.unnumbered_solutions(ROWS, *a, **k)[2]
    text = "One unclued solution is the theme."
    assert "no row that the page prints none" in held([AT, AT], {"1-across"}, text)
    assert "not as many as the preamble counts" in held([AT, AT], {"1-across"}, text, {"2-across"})
    assert held([AT, AT], {"1-across"}, "Two unclued solutions are linked.", {"2-across"}) is None
    assert "do not see them alike" in held([AT, {**AT, (1, 0): 2}], CLUED, text)
    assert "do not see them alike" in held([AT], CLUED, text)
    assert "speaks of none unclued" in held([AT, AT], CLUED, "")


def test_a_preamble_that_names_the_unclued_lights():
    three = {"26-down", "7-down", "11-across"}
    text = "It starts on a diagonal and continues at 26 down, 7 down, and 11 across."
    assert typed.names_lights(text, three)
    assert not typed.names_lights(text, three | {"3-down"}) and not typed.names_lights(text, three - {"7-down"})
    assert typed.names_lights("The unclued answers at 23 and 26 across; he died 400 years ago.", {"23-across", "26-across"})
    assert typed.names_lights("For no 40 8, that 23 is 40 5 or a 8 30s.", {"40-across", "8-down", "23-down", "5-down", "30-across"})
    assert not typed.names_lights("For no 40 8.", {"40-across"}) and not typed.names_lights("", {"4-down"})
    grid = lambda said, clued: typed.unnumbered_solutions(ROWS, [USUAL, USUAL], clued, said, {"2-across"})[2]
    assert grid("The answer at 2 across is the theme.", {"1-across", "3-across"}) is None
    assert "does not count" in grid("The answer at 3 across is the theme.", {"1-across", "3-across"})


def test_a_clue_the_page_leaves_out():
    clues = {"1-across": ("One", "4"), "3-across": ("Three", "4")}
    asked, typed.mephisto_built = typed.mephisto_built, lambda gm, row, rows, *a: ("built", None)
    gm = types.SimpleNamespace(wanted_of=lambda laid: None)
    out = lambda clues, silent: typed.mephisto_puzzle(gm, {"number": 0}, clues, (), typed={"a": ROWS, "b": ROWS}, silent=silent,
                                                      preamble="", read_barred=lambda wanted: (None, None, "unread"))
    try:
        assert out(clues, {"2-across"}) == ("built", None)
        assert out(clues, set())[0] is None                                # no row: a clue the readers lost
        assert out({"1-across": clues["1-across"]}, {"2-across"})[0] is None  # and one row does not cover another light
        assert out(clues, {"3-across"})[0] is None and out(clues, {"2-across", "9-down"})[0] is None
    finally:
        typed.mephisto_built = asked


def test_a_mephisto_takes_the_italics_of_its_clues():
    slope, routes = {("italics", "18-down"): [(1, 2)]}, {"mephisto": 1, "timesjumbo": 1, "listener": 1}
    assert typed.lays_italics("mephisto", slope, routes) and typed.lays_italics("cryptic", slope, routes)
    assert typed.lays_italics("timesjumbo", slope, routes) and not typed.lays_italics("listener", slope, routes)
    assert not typed.lays_italics("mephisto", {**slope, "setting": "verse"}, routes)


def test_the_counts_of_a_preamble():
    said = lambda text: [typed.unclued_counts.number(next(filter(None, m.groups()))) for m in typed.UNCLUED_SOLUTIONS.finditer(text)]
    assert said("Four unclued solutions reveal a set; the other four remain") == [4]
    assert said("All eight are otherwise unclued.") == said("one of the eight otherwise unclued solutions") == [8]
    assert said("Its first word may precede four of the unclued solutions") == [4]
    assert said("Solutions that could have been unclued") == []


def test_an_unclued_light_told_by_its_place_behind_the_counted_ones():
    text = "Two unclued solutions define parts of 2 across (two words), which is defined by the third."
    assert typed.told_behind(text, 2, {"2-across"}) == 2           # the third, and 2 across that it defines
    assert typed.told_behind(text, 2, set()) == typed.told_behind(text, 2, {"3-across"}) == 1
    assert typed.told_behind(text.replace("third", "fourth"), 2, {"2-across"}) == 0  # no place next behind the two
    assert typed.told_behind("In the third row two unclued solutions meet 2 across.", 2, {"2-across"}) == 0
    grid = lambda said: typed.unnumbered_solutions(ROWS, [AT, AT], {"1-across"}, said, {"2-across"})[2]
    assert "not as many" in grid(text)                             # four told, two lights with no clue
    assert "not as many" in grid("One unclued solution defines 2 across, which is defined by the second.")
    assert grid("One unclued solution is a theme, which is defined by the second.") is None


def test_a_number_the_cut_edge_takes():
    assert typed.edge_numbers(ROWS, {(0, 1): 1}, {1}) == {(0, 1): 1}
    assert typed.edge_numbers(ROWS, {(2, 0): 3, (0, 0): 1}, {1, 2, 3}) == {(2, 0): 3, (0, 0): 1, (1, 0): 2}


def test_an_altered_count_on_a_page_with_unnumbered_lights():
    """Each light goes by the page's COUNTS_ALTERED row under its printed number: 2 across is the grid's own 3 across."""
    rules = {"across": {-1, 0}, "down": {0}, "changed": 1}
    gm = types.SimpleNamespace(wanted_of=lambda laid: None)
    built, renumbered = typed.mephisto_built, typed.numbered_as_printed
    typed.mephisto_built = lambda gm, row, rows, clues, alike, shortened=False, groups=None: ((clues, shortened), None)
    typed.numbered_as_printed = lambda *a: None
    try:
        def page(count, rules):
            return typed.mephisto_puzzle(gm, {"number": 0}, {"1-across": ("One", "4"), "2-across": ("Two", count)}, (),
                                         typed={"a": ROWS, "b": ROWS}, numbers=[AT, AT], shortened=rules,
                                         preamble="One unclued solution is the theme.",
                                         read_barred=lambda wanted: (None, None, "unread"))
        assert page("5", rules) == (({"1-across": ("One", "4"), "3-across": ("Two", "5")}, rules), None)
        assert "not off its light" in page("6", rules)[1]      # one square too many for the rule
        assert "not the 1 the page has" in page("4", rules)[1]  # the page alters one count, and none is
        assert page("5", False)[0] is None                     # no row: a count off its light holds the page
    finally:
        typed.mephisto_built, typed.numbered_as_printed = built, renumbered


def test_numbers_out_of_order_on_unclued_lights():
    """The page numbers its one unclued numbered light out of its place: 3 above 1 and 2. A clued light's number may not move."""
    rows, text = ["bbbb", "bbbb", "bbbb", "...."], "The unnumbered solution says how the other unclued solutions apply to a set of one."
    at = {(0, 0): 3, (1, 0): 1, (3, 0): 2}
    see = lambda clued, silent, text=text, at=at: typed.unnumbered_solutions(rows, [at, at], clued, text, silent)
    assert see({"1-across", "2-across"}, {"3-across"}) == (
        {"3-across": "1-across", "1-across": "2-across", "2-across": "4-across"}, ["3-across"], None)
    assert "they do not run" in see({"1-across", "3-across"}, {"2-across"})[2]
    assert "they do not run" in see({"1-across", "2-across"}, {"3-across"}, at={**at, (0, 0): 4})[2]
    assert "not as many" in see({"1-across", "2-across"}, {"3-across"}, text.replace("one.", "two."))[2]


def test_a_clued_light_that_turns_a_corner():
    """1 across fills row 1 to its bar, goes down one and fills row 2: no number stands at the turn."""
    rows, at = ["bbr+b", "rr..."], {(0, 0): 1}
    turned = lambda count, seen=(at, at), rows=rows: typed.cornered_lights(rows, list(seen), {"1-across": ("One", count)})
    whole = [(0, 0), (0, 1), (0, 2), (1, 2), (1, 3), (1, 4)]
    assert turned("6") == ({"1-across": whole}, {"1-across": "1-across"})
    assert typed.cornered_lights(rows, [at, at], {"1-across": ("One (6, two words)", None)})[0] == {"1-across": whole}
    assert turned("7") is turned("3") is turned("6", [at]) is turned("6", [at, {(1, 2): 1}]) is None
    assert turned("6", rows=["bbr.b", "rr..."]) is None  # a run with no number that the light does not take in


def test_an_outline_seen_twice_is_laid_on_the_typed_grid():
    rows, blank = ["#..", "...", "..#"], ["o..", "...", "..o"]
    asked, typed.lay_shapes = typed.lay_shapes, lambda puzzle, values: puzzle.update(values)
    try:
        puzzle = {}
        assert typed.lay_outline(puzzle, {"a": rows, "b": rows}, blank) is None and puzzle == {"blank": blank}
        for seen in (["...", "...", "..o"], ["o..", ".o.", "..o"], blank[:2], ["o.", "..", ".o"]):
            assert "not those of the typed grid" in typed.lay_outline({}, {"a": rows, "b": rows}, seen)
        assert typed.lay_outline({}, {"a": rows, "b": ["...", "...", "..#"]}, blank)   # one reader typed a corner as a square
    finally:
        typed.lay_shapes = asked


def test_only_a_clueless_lights_number_stands_out_of_order():
    import puzzle_integrity as pi
    at = {(0, 0): 3, (0, 2): 1, (0, 4): 2, (1, 0): 4}
    assert pi.scattered_numbers(at, {3})
    assert not pi.scattered_numbers(at, {4})
    assert not pi.scattered_numbers({**at, (1, 0): 5}, {3})


def test_a_page_the_archive_misdates_is_found_by_its_printed_date():
    import datetime, types
    import file_typed_pages as ftp
    right = {"A": datetime.date(2001, 1, 7), "B": datetime.date(2001, 1, 14)}
    gm = types.SimpleNamespace(printed_cite=lambda name, cited: (cited[0], right.get(name, cited[1])))
    ledger = [ftp.redated(gm, r) for r in ({"file": "A", "number": 2, "date": "2001-01-14"}, {"file": "B", "number": 1, "date": "2001-01-07"})]
    found = ftp.mephisto_dated(1, "2001-01-07", [r for r in ledger if r["number"] == 1], ledger)
    assert [r["file"] for r in found] == ["A"]


def test_a_number_on_no_lights_start_stands_where_two_models_typed_it_there():
    """Mephisto 1815 prints 22 and 23 in squares that start no light, with a clue for neither."""
    import copy
    import puzzle_integrity as pi
    clue = lambda text, n: {"text": text, "enumeration": str(n)}
    entry = lambda n, way, x, y, size: {"number": n, "direction": way, "position": {"x": x, "y": y}, "length": size,
                                        "clue": clue(f"Clue {n} {way}", size)}
    puzzle = {"id": "mephisto-1", "dimensions": {"cols": 3, "rows": 3}, "preamble": "",
              "squareLabels": [["1", "", "2"], ["", "", "3"], ["4", "", ""]],
              "entries": [entry(1, "across", 0, 0, 3), entry(1, "down", 0, 0, 3), entry(2, "down", 2, 0, 3),
                          entry(4, "across", 0, 2, 3)]}
    lost = "numbers on no light's start that the preamble does not name: ['3']"
    at = {(0, 0): 1, (0, 2): 2, (1, 2): 3, (2, 0): 4}

    def marked(typings, **changed):
        p = {**copy.deepcopy(puzzle), **changed}
        typed.idle_numbers_typed(p, typings)
        return p
    assert lost in pi.page_numbers_fault(puzzle)
    good = marked({"opus": at, "sonnet_b": at})
    assert good["idleNumbers"] == [{"number": 3, "x": 2, "y": 1}]
    assert pi.idle_fault(good) is None and pi.page_numbers_fault(good) is None
    elsewhere = {k: v for k, v in at.items() if v != 3}
    for typings in ({"opus": at}, {"opus": at, "opus_b": at}, {"opus": at, "sonnet": {**elsewhere, (1, 0): 3}},
                    {"opus": at, "sonnet": elsewhere}, {"opus": at, "sonnet": None}):
        p = marked(typings)
        assert "idleNumbers" not in p and lost in pi.page_numbers_fault(p)
    assert "idleNumbers" not in marked({"opus": at, "sonnet": at}, preamble="3 is a theme number.")
    # a wrong square, a light's own number, a number with an entry, and a light through the square whose count leaves room for a bar
    assert "starts no light" in pi.idle_fault({**good, "idleNumbers": [{"number": 3, "x": 0, "y": 1}]})
    assert "starts no light" in pi.idle_fault({**good, "idleNumbers": [{"number": 2, "x": 2, "y": 0}]})
    used = copy.deepcopy(good)
    used["entries"][3]["number"] = 3
    assert "an entry's number" in pi.idle_fault(used)
    for clue_ in ({"missing": True}, clue("Short", 2)):
        short = copy.deepcopy(good)
        short["entries"][2]["clue"] = clue_
        assert "no clue whose count fills it" in pi.idle_fault(short)
    worded = copy.deepcopy(good)
    worded["entries"][2]["clue"] = {"text": "Film (3, two words)"}
    assert pi.idle_fault(worded) is None
    assert pi.idle_fault({k: v for k, v in good.items() if k != "squareLabels"})


def test_one_clue_at_two_lights_of_a_mephisto_stands_where_two_models_typed_it_at_each():
    """Mephisto 1815 prints "Film (12, two words)" at 1 and at 36 across."""
    import source_rows
    film = lambda n: {"number": n, "direction": "across", "length": 12, "clue": {"text": "Film", "enumeration": "12"}}
    both = {"1-across": ("Film", "12"), "36-across": ("Film", "12")}

    def left(typings):
        puzzle = {"entries": [film(1), film(36)]}
        typed.printed_twice(puzzle, typings, one_reader=False)
        return source_rows.duplicated_clues(puzzle["entries"], one_list=True)
    assert left({"opus": both, "sonnet": both}) == []
    one = {"1-across": ("Film", "12")}
    for typings in ({"opus": both}, {"opus": both, "opus_b": both}, {"opus": both, "sonnet": one},
                    {"opus": {**both, "36-across": ("Film", "9")}},   # one reader alone, though the counts differ
                    {"opus": both, "sonnet": {**both, "36-across": ("Another", "12")}}):
        assert left(typings) == [["1-across", "36-across"]], typings


if __name__ == "__main__":
    _calls.run(globals())
