"""The paper's own slips that two typings of a page prove: one count its light does not fill, and a linked head printed with
a space for its comma."""
import _path  # puts tools/ on sys.path
import _calls
import file_typed_pages as typed
import settled_grid

OPEN, CROSS = "." * 13, ".#" * 6 + "."
GRID = [OPEN, CROSS, ".....#.......", CROSS, OPEN, CROSS, OPEN, CROSS, OPEN, CROSS, ".......#.....", CROSS, OPEN]
SIZES = typed.lengths_of(GRID)     # 8 and 14 across (5) are twins, as are 10 and 12 across (13); 11 across is its own


def page(**counts):
    """A reader's clues of GRID, each with its light's count but those of `counts` (across_8="6")."""
    other = {"-".join(reversed(k.split("_"))): n for k, n in counts.items()}
    return {k: (f"Words of {k}", other.get(k, str(n))) for k, n in SIZES.items()}


def misprint(*lists, grids=(GRID, GRID)):
    return settled_grid.one_misprint(list(grids), list(lists), typed.further_lights)


def with_rows(**rows):
    return [rows.get(f"row{i}", row) for i, row in enumerate(GRID)]


def test_one_count_off_is_the_papers():
    assert misprint(page(across_8="6"), page(across_8="6")) == ("8-across", "6", 5)
    assert misprint(page(across_10="6,9"), page(across_10="6,9")) == ("10-across", "6,9", 13)
    assert misprint(page(down_2="2"), page(down_2="2")) == ("2-down", "2", 13)
    assert misprint(page(), page()) is None


def test_readers_who_differ_prove_nothing():
    off = page(across_8="6")
    assert misprint(off, page()) is None
    assert misprint(off, page(across_8="7")) is None
    assert misprint(off) is None
    assert misprint(off, off, grids=(GRID,)) is None
    assert misprint(off, off, grids=(GRID, with_rows(row12="." * 11 + "#."))) is None


def test_two_counts_off_are_held_though_they_offset():
    both = page(across_8="6", across_9="6")
    assert SIZES["8-across"] + SIZES["9-across"] == 12
    assert misprint(both, both) is None


def test_a_wrong_square_is_no_misprint():
    clues = page()
    lopsided = with_rows(row12="." * 11 + "#.")     # one light alone is short, and the block has no twin
    assert {k for k, n in typed.lengths_of(lopsided).items() if n != SIZES.get(k)} == {"15-across"}
    assert misprint(clues, clues, grids=(lopsided, lopsided)) is None
    turned = with_rows(row4="." * 11 + "#.", row8=".#" + "." * 11)     # with its twin, two lights are
    assert {k for k, n in typed.lengths_of(turned).items() if n != SIZES.get(k)} == {"10-across", "12-across"}
    assert misprint(clues, clues, grids=(turned, turned)) is None
    middle = with_rows(row6=".#" + "." * 9 + "#.")      # and across the centre both are in one light, by an even number
    assert {k: n for k, n in typed.lengths_of(middle).items() if n != SIZES.get(k)} == {"11-across": 9}
    assert misprint(clues, clues, grids=(middle, middle)) is None


def test_a_light_that_is_its_own_twin_needs_an_odd_difference():
    assert misprint(page(across_11="11"), page(across_11="11")) is None
    assert misprint(page(across_11="12"), page(across_11="12")) == ("11-across", "12", 13)


def test_a_count_over_by_a_whole_light_could_be_a_link():
    """Canberra Times of 9 April 1986: "4, 11, 4 Whistler's alleged reply ... (3, 4, 5, 3, 4)", its label left on the words."""
    assert misprint(page(across_8="5,4"), page(across_8="5,4")) == ("8-across", "5,4", 5)
    assert misprint(page(across_8="5,5"), page(across_8="5,5")) is None
    assert misprint(page(across_8="3,4,5,3,4"), page(across_8="3,4,5,3,4")) is None


def test_a_light_with_no_count_of_its_own_could_be_the_rest():
    off = page(across_8="7")
    for lost in ({**off, "14-across": ("See 8", None)}, {k: v for k, v in off.items() if k != "14-across"}):
        assert misprint(lost, lost) is None
    whole = {k: v for k, v in page(across_10="12").items() if k != "14-across"}
    whole["8-across"] = "(8, 14) Words", "5,5"
    assert misprint(whole, whole) == ("10-across", "12", 13)     # a link its count fills leaves no light over
    link = {**whole, "10-across": ("Words", "13"), "8-across": ("(8, 14) Words", "5,6")}
    assert misprint(link, link) is None     # a link's count is off by either light, or by a wrong number
    assert misprint(page(across_8="6 or 7"), page(across_8="6 or 7")) is None


def test_a_proven_links_count_may_be_the_papers_slip():
    """"1, 8 Set thy finger ... (3, 2, 3, 7, 3, 4, 3, 4)" over "8 See 1.": 29 for 28 squares (Canberra Times, 17 March 1991)."""
    def link(count, tail="See 8.", label="(8, 14) Words"):
        return {**page(), "8-across": (label, count), "14-across": (tail, None)}
    assert misprint(link("5,6"), link("5,6")) == ("8-across", "5,6", 10)
    for off in (link("5,7"),                          # by an even number: a misread pair of squares would do that
                link("5,6", "Words"), link("5,6", "See 9."), link("5,6", "See 8 and wait")):
        assert misprint(off, off) is None
    assert misprint(link("5,6"), link("5,6", "See 9.")) is None
    lone = {**page(), "8-across": ("(8, 10) Words", "5,14"), "10-across": ("See 8.", None)}     # no twin of itself
    assert misprint(lone, lone) is None


CELLS = {"23-across": 10, "24-across": 4, "25-across": 4, "24-down": 4}


def heads(text, count, **more):
    clues = {"23-across": (text, count), "25-across": ("Words", "4"), "24-down": ("Words", "4"),
             **{k.replace("_", "-"): v for k, v in more.items()}}
    return typed.odd_heads("canberra-0", [clues, clues], CELLS)


def test_a_space_for_a_comma_links_where_the_count_fills_both():
    for words in ("for angry monarch's attendants?", "8 17 for angry monarch's attendants?"):
        rows = heads(f"24 {words}", "5-5,4")
        row = rows["canberra-0", "23-across"]
        assert row[:2] == (f"23 24 {words} (5-5,4)", f"23, 24 {words} (5-5,4)")
        read = typed.number_slips("canberra-0", {"23-across": (f"24 {words}", "5-5,4")}, rows)
        assert read == {"23-across": (f"(23, 24) {words}", "5-5,4")}


def test_numbers_that_are_words_link_nothing():
    assert not heads("24 hours in a day", "10")                                     # the head's own light takes the count
    assert not heads("24 hours in a day", "5,4")                                    # nor does the count fill both
    assert not heads("24 hours in a day", "5-5,4", **{"24_across": ("Words", "4")})  # 24 has a clue of its own
    assert not heads("25 years in jail", "5-5,4")
    assert not heads("99 years in jail", "5-5,4")
    one = {"23-across": ("24 hours in a day", "5-5,4")}
    assert not typed.odd_heads("canberra-0", [one], CELLS)
    assert not typed.odd_heads("canberra-0", [one, {"23-across": ("hours in a day", "5-5,4")}], CELLS)
    assert not typed.odd_heads("canberra-0", [one, {**one, "24-across": ("Words", "4")}], CELLS)


def read_as(text, count, light="23-across", **more):
    """What number_slips makes of `light`'s typed line with the row odd_heads() proves for it, if any."""
    clues = {light: (text, count), **{k.replace("_", "-"): v for k, v in more.items()}}
    rows = typed.odd_heads("canberra-0", [clues, clues], CELLS)
    assert len(rows) < 2
    return rows and typed.number_slips("canberra-0", clues, rows)[light][0]


def test_an_odd_separator_links_where_the_count_fills_both():
    for head in ("24. ", ".24 ", ". 24 ", ", 24. ", "; 24 ", "/ 24 ", "- 24 ", "and 24. ", "& 24ac. ", "24 across. ", "24 across "):
        assert read_as(f"{head}Thinkers' diet", "10,4") == "(23, 24) Thinkers' diet", head
    assert read_as("24. 'Thinkers' diet", "10,4") == "(23, 24) 'Thinkers' diet"
    assert read_as("24 ... and so on", "10,4") == "(23, 24) ... and so on"


def test_a_head_runs_on_into_a_light_of_the_other_way_it_names():
    for head in ("and 24 ac. ", "24ac ", ", 24A "):
        assert read_as(f"{head}Vulgar dance", "8", light="24-down") == "(24, 24A) Vulgar dance", head
    assert not read_as("and 24. Vulgar dance", "8", light="24-down")    # its own number again, no way said


def test_a_bare_number_the_grid_has_the_other_way_alone_is_that_way():
    """"19 1 It's wrong ..." across over "1 See 19 . . ." down, where no light is 1 across (Canberra Times, 19 January 1990)."""
    down = {**CELLS, "1-down": 6}
    said = {"23-across": ("1 Diet of thinkers . . .", "10,6"), "1-down": ("See 23 . . .", None)}
    row = typed.odd_heads("canberra-0", [said, said], down)["canberra-0", "23-across"]
    assert row[:2] == ("23 1 Diet of thinkers . . . (10,6)", "23, 1D Diet of thinkers . . . (10,6)")
    both = {**said, "1-across": ("Words", "6")}
    assert not typed.odd_heads("canberra-0", [both, both], {**down, "1-across": 6})     # 1 across is a light too, with its own clue
    own = {**said, "1-down": ("Words", "6")}
    assert not typed.odd_heads("canberra-0", [own, own], down)


def test_a_further_light_may_only_point_back():
    for said in ("See 23", "See 23 across"):
        assert read_as("24. Thinkers' diet", "10,4", **{"24_across": (said, None)}) == "(23, 24) Thinkers' diet"
    for said in ("See 23 down", "See 25", "Words"):
        assert not read_as("24. Thinkers' diet", "10,4", **{"24_across": (said, None)}), said


def test_words_after_the_number_stay_words():
    assert not read_as("24. Thinkers' diet", "10")
    assert not read_as("24-hour diet", "10,4")
    assert not read_as("24.5 is a number", "10,4")
    assert not read_as("24 down the drain", "10,4", **{"24_across": ("Words", "4")})
    assert read_as("24 down the drain", "10,4") == "(23, 24) down the drain"
    assert not read_as("(23, 24) Words", "10,4")    # a label already read


if __name__ == "__main__":
    _calls.run(globals())
