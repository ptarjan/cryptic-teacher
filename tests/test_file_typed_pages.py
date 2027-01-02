"""file_typed_pages: two readers' clues settled into one list, and what holds a typed Telegraph, Mephisto, Jumbo or Listener page."""
import copy
import datetime
import json
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _calls
import _path  # puts tools/ on sys.path
import boilerplate
import clue_text
import errata
import file_held_copies as held
import enumeration
import file_typed_pages as typed
import gale_preamble
import puzzle_io
import puzzle_write
import reconstruct_grid
import scan_queue
import settled_grid
import source_rows


LIST = {"1-across": ("Well-known café, it's shut", "5"), "2-down": ("A nice day", "4")}


def settled(*readings, **kw):
    return typed.settled({f"m{i}": r for i, r in enumerate(readings)}, **kw)


def test_two_like_readings_stand_and_a_stop_is_no_difference():
    other = {**LIST, "1-across": ("Well known cafe, it’s shut!", "5")}
    clues, by, alike, lines = settled(LIST, other)
    assert not lines and clues == LIST and by["1-across"] == ["m0", "m1"] and alike == {"2-down"}


def test_a_word_or_count_that_differs_is_held_unless_ours_is_one_of_them():
    for other in (("An ice day", "4"), ("A nice day", "5"), ("A n{?}ce day", "4"), ("A n[?]ce day", "4"), None):
        second = {k: v for k, v in {**LIST, "2-down": other}.items() if v}
        clues, _, _, lines = settled(LIST, second)
        assert "2-down" not in clues and len(lines) == 1 and "A nice day" in lines[0], other
        clues, by, _, lines = settled(LIST, second, own={"2-down": ("A nice day", "4")})
        assert not lines and clues["2-down"] == LIST["2-down"] and by["2-down"] == ["m0"], other
    assert settled(LIST, {**LIST, "2-down": ("An ice day", "4")}, own={"2-down": ("A nine day", "4")})[3]


def test_our_page_lines_settle_two_readings_letter_for_letter():
    page = [(10, 10, 200, 30, "2 Holding a mirror"), (10, 35, 200, 55, "up to nature (4)"), (300, 35, 500, 55, "9 Make up")]
    assert typed.printed_in(page, "Holding a mirror up to nature") and not typed.printed_in(page, "Holding a mirror up to mature")
    a, b = {"2-down": ("Holding a mirror up to nature", "4")}, {"2-down": ("Holding a mirror up to mature", "4")}
    assert settled(a, b, prints=lambda t: typed.printed_in(page, t))[0] == a
    assert settled(b, {"2-down": ("Holding a minor up to nature", "4")}, prints=lambda t: typed.printed_in(page, t))[3]


def test_a_line_end_hyphen_is_joined_where_the_other_typist_typed_the_word_whole():
    import ocr_clues
    broken = {"2-down": ("A vege-table pot-herb", "4")}
    whole = {"2-down": ("A vegetable pot-herb", "4")}
    was = ocr_clues.is_word, ocr_clues.compound
    ocr_clues.is_word, ocr_clues.compound = lambda w: True, lambda a, b: (0, 5)
    try:
        assert settled(broken, whole)[0] == whole
        # both left it broken, or the preamble says the print holds misprints: it stands as typed
        assert settled(broken, broken)[0] == broken
        assert settled(broken, whole, misprinted=True)[0] == broken
    finally:
        ocr_clues.is_word, ocr_clues.compound = was


def test_a_closer_look_settles_a_clue_on_the_reading_it_shares():
    second = {**LIST, "2-down": ("An ice day", "4")}
    clues, by, alike, lines = settled(LIST, second, looks={"look": {"2-down": ("An ice day", "4")}})
    assert not lines and clues["2-down"] == ("An ice day", "4") and by["2-down"] == ["m1", "look"] and "2-down" in alike
    for look in (("A nine day", "4"), ("A nice day", "5"), ("A n{?}ce day", "4")):
        clues, _, _, lines = settled(LIST, second, looks={"look": {"2-down": look}})
        assert "2-down" not in clues and len(lines) == 1, look
    # one look alone is no second reading; two alike are, and two that back different readers settle nothing
    bare = {"1-across": LIST["1-across"]}
    assert settled(bare, bare, looks={"look": {"2-down": LIST["2-down"]}})[3]
    assert not settled(bare, bare, looks={"look": {"2-down": LIST["2-down"]}, "eye": {"2-down": LIST["2-down"]}})[3]
    assert settled(LIST, second, looks={"look": {"2-down": LIST["2-down"]}, "eye": {"2-down": ("An ice day", "4")}})[3]


def test_a_look_settles_two_readings_our_lines_both_spell():
    second = {**LIST, "2-down": ("An ice day", "4")}
    both = lambda text: True
    assert settled(LIST, second, prints=both)[3]
    clues, by, _, lines = settled(LIST, second, prints=both, looks={"look": {"2-down": ("An ice day", "4")}})
    assert not lines and clues["2-down"] == ("An ice day", "4") and by["2-down"] == ["m1", "look"]
    assert settled(LIST, second, prints=both, looks={"look": {"2-down": ("A nine day", "4")}})[3]


def test_a_look_backs_a_reading_where_every_reader_labelled_the_clue():
    head, more = "(3, 16A) 22 across, 2 down?", "(3, 16A, 22A) down?"
    a, b = {"3-down": (head, "4")}, {"3-down": (more, "4")}
    clues, _, _, lines = settled(a, b, looks={"look": {"3-down": (head, "4")}})
    assert not lines and clues["3-down"] == (head, "4")
    # the look's label is part of what it read
    assert settled(a, b, looks={"look": {"3-down": ("(3, 16A, 2D) 22 across, 2 down?", "4")}})[3]


def test_a_look_settles_two_counts_that_ours_without_a_count_both_agrees_with():
    a, b = {"2-down": ("Holding a mirror up to nature", "97")}, {"2-down": ("Holding a mirror up to nature", "7")}
    own = {"2-down": ("Holding a mirror up to nature", None)}
    assert settled(a, b, own=own)[3]
    clues, _, _, lines = settled(a, b, own=own, looks={"look": b})
    assert not lines and clues == b


def test_a_look_settles_the_count_of_a_clue_both_readers_labelled():
    a = {"1-across": ("(1, 16) Titled enthusiast", "4,10'1,3")}
    b = {"1-across": ("(1, 16) Titled enthusiast", "4,10,1,3")}
    own = {"1-across": ("Titled enthusiast", None)}
    clues, _, _, lines = settled(a, b, own=own, looks={"look": a})
    assert not lines and clues == a


def test_a_second_bracket_naming_two_clues_is_marked_as_the_clue_s_own_words():
    said = {"enumeration": "3,4", "text": 'A quotation (26, 28)'}
    puzzle = {"entries": [{"number": 12, "direction": "across", "length": 7, "clue": said},
                          {"number": 26, "direction": "across", "length": 5, "clue": {}},
                          {"number": 28, "direction": "across", "length": 5, "clue": {}}]}
    typed.paired_brackets(puzzle, {"12-across": ["a", "b"]})
    assert said["pairedCount"] is True


def test_a_look_sets_a_linked_clues_label_under_its_head_or_its_tail():
    said = {"26-across": ("The serpent has joined the plants", None)}
    for at in ("26-across", "29-across"):
        clues, _, _, lines = settled(said, said, looks={"look": {at: ("(26, 29) The serpent has joined the plants", None)}})
        assert not lines and clues == {"26-across": ("(26, 29) The serpent has joined the plants", None)}, at
    assert settled(said, said, looks={"look": {"29-across": ("(26, 29) Another clue", None)}})[3]


def test_a_look_backs_a_reader_of_a_linked_clue_both_readers_labelled():
    a = {"5-across": ("(5, 28) Train in Rose and Iris", "6,5")}
    b = {"5-across": ("(5, 28) Train Rose and Iris", "6,5")}
    for look in ("(5, 28) Train Rose and Iris", "Train Rose and Iris"):
        clues, by, _, lines = settled(a, b, looks={"look": {"5-across": (look, "6,5")}})
        assert not lines and clues == b and by["5-across"] == ["m1", "look"], look
    assert settled(a, b, looks={"look": {"5-across": ("Train Rose or Iris", "6,5")}})[3]
    assert settled(a, b, looks={"look": {"5-across": ("Train Rose and Iris", "6,4")}})[3]
    # readers who name other lights stay apart whatever the look reads
    other = {"5-across": ("(5, 27) Train Rose and Iris", "6,5")}
    assert settled(other, b, looks={"look": {"5-across": ("Train Rose and Iris", "6,5")}})[3]


def test_a_label_beside_the_number_that_one_typing_leaves_off_is_no_difference():
    for light, label, words in (
            ("65-across", "& 45R. ", "Bird only half on top"),  # 1420
            ("32-down", "& 53A. ", "A small fortune to make forest dweller kind"),  # 1775
            ("1-down", "or 2. ", "Neck or nothing"),  # 924
            ("15-across", "rev. ", "Dart may come clean"),  # 699
            ("35-down", "-s. ", "Trou profond, de science c'est un homme très savant"),  # 723
            ("44-down", "(R) ", "Social formality? Get cracking")):  # 2311
        kept, left = {light: (label + words, "5")}, {light: (words, "5")}
        # one typing's word for a label is not enough; two that set it alike keep it, one that leaves it off or no
        clues, _, _, lines = settled(kept, left, own=left)
        assert not lines and clues[light][0] == words, (light, lines)
        clues, _, _, lines = settled(kept, left, looks={"tess": kept})
        assert not lines and clues[light][0] == label + words, (light, lines)
        assert settled(kept, {light: (words + " now", "5")})[3]
    # 1946: a lone "R." where the page sets it on other lights too
    others = {f"{n}-across": ("R. Wingless following", "3") for n in (18, 26, 35)}
    kept = {**others, "38-across": ("R. Order the child to sprout", "3")}
    left = {**others, "38-across": ("Order the child to sprout", "3")}
    assert settled(kept, left, own=left)[0]["38-across"][0] == "Order the child to sprout"
    assert settled(kept, left, looks={"tess": kept})[0]["38-across"][0] == "R. Order the child to sprout"
    # the same letters as words of the clue: an initial, a clergyman, "or so"
    for words, rest in (("R. Burns wrote it", "Burns wrote it"), ("Rev. Spooner said it", "Spooner said it"),
                        ("or so they say", "so they say"), ("and 2 more besides", "more besides")):
        assert settled({"1-down": (words, "5")}, {"1-down": (rest, "5")})[3], words


def test_a_label_set_with_a_dash_or_a_short_list_name_is_kept_and_no_look_rewrites_it():
    words = "Cry of the hurn?"
    others = {f"{n}-across": ("R. Wingless following", "3") for n in (18, 26, 35)}
    for label in ("\u20144Ac. ", "R\u201443R. ", "and 5dn R. ", "R. and 12 R. ", "-44D. ", "B-7D. "):
        bare = {**others, "10-across": (words, "5")}
        kept = {**others, "10-across": (label + words, "5")}
        looks = {"eye": {"10-across": (label + words, "5")}, "opus-look": {"10-across": ("(10, 43) " + words, "5")}}
        clues, _, _, lines = settled(bare, kept, looks=looks, own=bare)
        assert not lines and clues["10-across"][0] == label + words, (label, lines, clues.get("10-across"))
        # printed once only: left off, and a look's own bracketed rendering of it is no print
        looks = {"opus-look": looks["opus-look"]}
        assert settled(bare, kept, looks=looks, own=bare)[0]["10-across"][0] == words, label
    # two typings set one label, two another: looked at, not chosen
    a, b = {"10-across": ("-44D. " + words, "5")}, {"10-across": ("-41D. " + words, "5")}
    assert settled(a, b, looks={"x": a, "y": b})[3]


def test_a_light_number_a_clue_cites_stays_as_printed():
    reading = {"clues": {}, "number": 1}
    clues = {"40-across": ("See 38. Length about a bawbee", "5"), "38-across": ("Small coin", "4")}
    laid = typed.listener_reading(reading, clues, {"40-across"})["clues"]
    assert laid["40-across"]["asPrinted"] == ["38."]  # as printed: the write drops a token the text does not hold


def test_one_reader_is_held_unless_ours_bears_him_out_or_asked():
    assert len(settled(LIST)[3]) == 2
    assert not settled(LIST, own=LIST)[3] and not settled(LIST, one_reader=True)[3]


ROWS = ["." * 9 if r % 2 == 0 else ".#" * 4 + "." for r in range(9)]


def test_a_folder_with_a_barred_grid_alone_is_a_reading_of_the_grid(tmp_path):
    rows = [".r.", "b..", "..."]
    for name in ("opus", "grid1", "grid2"):
        (tmp_path / name).mkdir()
    for name in ("grid1", "grid2"):
        (tmp_path / name / "listener-1.grid").write_text("\n".join(rows))
    got = typed.bar_typings(tmp_path, {"opus": tmp_path / "opus"}, "listener-1")
    assert got == {"grid1": rows, "grid2": rows}


def test_a_barred_typing_counts_for_a_page_s_grid_as_a_blocked_one_does():
    rows, lengths = BARRED, typed.lengths_of(BARRED)
    clues = {k: (f"Clue {k}", str(n)) for k, n in lengths.items()}
    two, blank = {"a": rows, "b": rows}, ["." * len(rows[0])] * len(rows)
    assert typed.typed_grid(None, two, clues) == (rows, None)
    assert typed.typed_grid(blank, two, clues) == (rows, None)  # our reader missed the bars
    assert typed.typed_grid(rows, two) == (rows, None)
    for said, say in (({"a": rows}, clues), (two, None), (two, {**clues, "99-down": ("x", "3")})):
        assert typed.typed_grid(None, said, say)[0] is None, say
        assert typed.typed_grid(blank, said, say)[0] is None, say
    lit = reconstruct_grid.light_cells(rows)
    entries = [{"direction": way, "length": len(cells), "position": {"x": cells[0][1], "y": cells[0][0]}}
               for (_, way), cells in lit.items()]
    # a held copy's `bars` are its rows, the bars that end no light included (squares no light crosses)
    held_rows = typed.held_rows(None, {"bars": rows, "entries": entries, "dimensions": {"cols": len(rows[0]), "rows": len(rows)}})
    assert reconstruct_grid.light_cells(held_rows) == lit
    assert typed.typed_grid(held_rows, {"a": rows}) == (held_rows, None)


def test_a_typed_grid_is_ours_or_two_readers():
    off = ["#" + ROWS[0][1:], *ROWS[1:]]
    assert typed.typed_grid(ROWS, {"a": ROWS, "b": off}) == (ROWS, None) and typed.typed_grid(ROWS, {}) == (ROWS, None)
    assert "r1c1" in typed.typed_grid(ROWS, {"a": off, "b": off})[1]
    assert typed.typed_grid(None, {"a": ROWS, "b": ROWS}) == (ROWS, None)
    for grids in ({}, {"a": ROWS}, {"a": ROWS, "b": off}, {"a": off, "b": off}, {"a": ROWS[:8], "b": ROWS[:8]}):
        assert typed.typed_grid(None, grids)[0] is None, grids
    # the Sunday Times's of Christmas 1937 is 25x25, and 27x27 is one of our picture reader's own sizes (the Jumbos')
    for side, known in ((18, False), (24, False), (25, True), (27, True), (29, False)):
        lattice = ["".join("#" if r % 2 and c % 2 else "." for c in range(side)) for r in range(side)]
        assert (typed.typed_grid(None, {"a": lattice, "b": lattice}) == (lattice, None)) is known, side
        assert typed.typed_grid(None, {"a": lattice})[0] is None, side  # one reader never sets a size


def test_a_walled_grid_stands_on_two_typings_and_a_clue_and_count_for_every_light():
    walled = [r[:4] + "#" + r[5:] for r in ROWS]  # the middle column solid: two halves
    assert typed.typed_grid(None, {"a": walled, "b": walled}) == (walled, None)
    assert typed.typed_grid(None, {"a": walled})[0] is None and typed.typed_grid(None, {"a": walled, "b": ROWS})[0] is None
    flag = ["#...#...#", *walled[1:]]  # a mirror, left to right, and no half turn
    assert typed.typed_grid(None, {"a": flag, "b": flag}) == (flag, None)
    plain = ["#" + ROWS[0][1:-1] + "#", *ROWS[1:]]  # the same mirror in one patch stays held
    assert typed.typed_grid(None, {"a": plain, "b": plain})[0] is None
    entries = [{"number": n, "direction": "across", "length": 4} for n in (1, 3)]
    clues = {"1-across": ("Fish", "4"), "3-across": ("Fowl", "4")}
    assert typed.unclued_of_walled(walled, {"entries": entries}, clues) == []
    for short in ({"1-across": ("Fish", "4")}, {**clues, "3-across": ("Fowl", None)}):
        assert typed.unclued_of_walled(walled, {"entries": entries}, short) == ["3-across"], short
    # a light the page was seen to print no clue for (unprinted_clues.json) is not short: Times 1,792's unclued slogans
    assert typed.unclued_of_walled(walled, {"entries": entries}, {"1-across": ("Fish", "4")}, {"3-across"}) == []
    assert typed.unclued_of_walled(ROWS, {"entries": entries}, {}) == []


def test_a_head_clues_printed_label_links_a_tail_the_page_gives_no_line():
    copy_ = {"entries": [{"number": n, "direction": "across", "length": length} for n, length in ((1, 9), (9, 7), (10, 7))]}
    lengths = {"1-across": 9, "9-across": 7, "10-across": 7}
    clues = {"1-across": ("(1, 9) It's really a criminal display", "7,2,7"), "10-across": ("The painter", "7")}
    assert held.linked_tails(copy_, clues, lengths) == {"1-across": ["1-across", "9-across"]}
    for off in ({**clues, "1-across": (clues["1-across"][0], "7,2")}, {**clues, "9-across": ("A clue of its own", "7")},
                {**clues, "1-across": ("(1, 11) It's really a criminal display", "7,2,7")}):
        assert held.linked_tails(copy_, off, lengths) == {}, off


def test_two_heads_run_on_into_one_light_the_page_prints_no_line_for():
    cells = {"15-across": 4, "20-across": 7, "21-across": 4}
    clues = {"15-across": ("20 Out of work, out of the K", "4,1'6"), "21-across": ("20 Masterpiece in the K?", "4,1'6")}
    clues = {k: (f"{k[:2]}, {text}", count) for k, (text, count) in clues.items()}
    assert typed.label_groups(clues, cells)[1] == {}
    laid, groups = typed.label_groups(clues, cells, lineless={"20-across"})
    assert groups == {k: [k, "20-across"] for k in clues}
    assert laid["15-across"][0] == "Out of work, out of the K" and "20-across" not in laid


def test_two_heads_run_on_into_one_light_the_page_prints_no_line_for():
    cells = {"15-across": 4, "20-across": 7, "21-across": 4}
    clues = {"15-across": ("(15, 20) Out of work, out of the K", "4,1'6"), "21-across": ("(21, 20) Masterpiece in the K?", "4,1'6")}
    assert typed.label_groups(clues, cells)[1] == {}
    laid, groups = typed.label_groups(clues, cells, lineless={"20-across"})
    assert groups == {k: [k, "20-across"] for k in clues}
    assert laid["15-across"][0] == "Out of work, out of the K" and "20-across" not in laid


def test_a_tail_two_heads_run_on_into_points_at_one_of_them():
    cells = {"5-down": 7, "7-down": 5, "12-across": 4}
    clues = {"5-down": ("(5, 12A) For golf", "7,4"), "7-down": ("(7, 12A) Offshore", "5,4"), "12-across": ("See 7 down.", None)}
    copy_ = {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": v, "clue": {}} for k, v in cells.items()]}
    assert typed.link_groups(copy_, clues)[1] == {k: [k, "12-across"] for k in ("5-down", "7-down")}
    by_id = {f"{e['number']}-{e['direction']}": e for e in copy_["entries"]}
    assert [by_id[k].get("label") for k in cells] == ["5, 12A", "7, 12A", None]
    assert by_id["12-across"]["clue"] == {"text": "See 7 down"}
    # a head whose count its own lights do not fill runs on into nothing
    assert "7-down" not in typed.label_groups({**clues, "7-down": ("(7, 12A) Offshore", "5,9")}, cells)[1]


def test_the_days_crashed_or_gridless_verdict_is_checked_afresh():
    crashed = ("e", {"refused": "crashed: Fail", "cause": "crashed"}, "", {"number": 576})
    gridless = ("e", {"refused": "the ink under the title is 8x402, not a grid"}, "", {"number": 2801})
    judged = ("e", {"number": 1}, "", {"number": 1})
    assert typed.afresh({}) and typed.afresh({"e": crashed}) and typed.afresh({"e": gridless})
    assert not typed.afresh({"e": judged}) and not typed.afresh({"e": crashed, "f": judged})


def test_a_page_the_ledger_refuses_for_its_title_is_not_made():
    assert typed.clues_refused({"refused": "no reading parses"}) and typed.clues_refused({"pending": "no grid: none fits"})
    assert typed.clues_refused({"refused": "the clue list is the Quickie's", "cause": "quick-set"})
    assert not typed.clues_refused({"refused": "its number is out of order with its day"})
    assert typed.new_copy(None, {}, {})[2].startswith("gate: no ledger row")
    assert "two pages" in typed.new_copy(None, {"A/1": (), "A/2": ()}, {})[2]


def test_two_saved_pages_of_one_number_are_told_apart_by_the_typed_date():
    rows = [{"date": "1960-02-07", "file": "a"}, {"date": "1960-02-14", "file": "b"}]
    assert typed.of_date(rows, "1960-02-14") == rows[1:]
    for day in (None, "1960-02-21"):
        assert typed.of_date(rows, day) == rows
    assert typed.of_date(rows[:1], "1960-02-21") == rows[:1]


def test_a_jumbo_told_by_edition_and_leaf_is_that_picture_dated_by_the_edition(tmp_path):
    d = tmp_path / "NewsUK1998UKEnglish" / "1998-12-28_66395"
    d.mkdir(parents=True)
    fa = SimpleNamespace(edition_date=lambda folder: datetime.date.fromisoformat(folder.name[:10]))
    assert typed.edition_page(fa, d, 34)[2].endswith("no page picture here")
    for leaf in (15, 34):
        (d / f"leaf_{leaf:04d}.jpg").write_bytes(b"")
    assert typed.edition_page(fa, d, 34) == (d / "leaf_0034.jpg", datetime.date(1998, 12, 28), None)
    assert typed.edition_page(fa, d, 39)[2].endswith("no picture of leaf 39")
    assert typed.edition_page(fa, d, None)[2].endswith("which leaf holds the crossword is not known")
    (d / "leaf_0015.jpg").unlink()
    assert typed.edition_page(fa, d, None)[0] == d / "leaf_0034.jpg"
    undated = SimpleNamespace(edition_date=lambda folder: None)
    assert typed.edition_page(undated, d, 34)[2].endswith("the edition has no date")


def mephisto(clues, reads):
    built = []

    def build(name, n, day, rows, laid, printed):
        built.append((n, day.isoformat(), rows, printed))
        return {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t, "enumeration": c}}
                            for k, (t, c, _) in laid.items()]}
    gm = SimpleNamespace(built=build, wanted_of=lambda laid: "typed counts")
    row = {"file": "GALE_X.pdf", "number": 7, "date": "1960-02-07"}
    return typed.mephisto_puzzle(gm, row, clues, set(clues), lambda wanted: reads[wanted]), built


def lights(rows):
    import reconstruct_grid as rg
    return {f"{n}-{d}": len(c) for (n, d), c in rg.light_cells(rows).items()}


def test_a_mephisto_count_recorded_as_misprinted_builds_and_files_as_printed():
    barred = ["....", ".r..", "....", "...."]
    clues = {k: (f"Clue for {k}", str(n)) for k, n in lights(barred).items()}
    light, other = list(clues)[:2]
    odd = {**clues, light: (clues[light][0], "9")}
    with mock.patch.dict(source_rows.PRINTED_COUNT_WRONG, {("mephisto-7", light): ("9", clues[light][1], "why")}):
        (puzzle, why), _ = mephisto(odd, {None: (barred, {}, None)})
        assert not why, why
        filed = {f"{e['number']}-{e['direction']}": e["clue"]["enumeration"] for e in puzzle["entries"]}
        assert filed == {k: n for k, (_, n) in odd.items()}
        # a count with no row is checked as ever
        (puzzle, why), built = mephisto({**odd, other: (odd[other][0], "9")},
                                        {None: (barred, {}, None), "typed counts": (None, None, "")})
        assert puzzle is None and other in why and light not in why and not built


def test_a_mephisto_needs_every_light_and_count_and_may_take_its_bars_from_the_counts():
    barred = ["....", ".r..", "....", "...."]
    clues = {k: (f"Clue for {k}", str(n)) for k, n in lights(barred).items()}
    (puzzle, why), built = mephisto(clues, {None: (barred, {}, None)})
    assert not why and puzzle and built[0][:3] == (7, "1960-02-07", barred)
    # bars misread, or no grid read: the typed counts set them, as the lists' own would
    for first in ((["...."] * 4, {}, None), (None, None, "no 12x12 lattice")):
        (puzzle, why), _ = mephisto(clues, {None: first, "typed counts": (barred, {}, None)})
        assert puzzle and not why
    light = next(iter(clues))
    for bad in ({**clues, light: (clues[light][0], "3,9")}, {k: v for k, v in clues.items() if k != light}):
        (puzzle, why), built = mephisto(bad, {None: (barred, {}, None), "typed counts": (None, None, "")})
        assert puzzle is None and why.startswith("gate") and light in why and not built


class Fgl:
    """join() of a page whose grid has lights 1-across and 2-down, the clues laid as typed but for `change`."""
    def __init__(self, change=lambda clues: clues, **verdict):
        self.change, self.verdict = change, verdict
        self.fa = SimpleNamespace(complete=lambda p, unclued: True)

    order = staticmethod(str)

    def join(self, reading, grids, reports, read_letters, **kw):
        assert reports == []  # no answer is read
        clues = self.change(copy.deepcopy(reading["clues"]))
        return {"entries": [{"number": int(k[0]), "direction": k[2:], "clue": c} for k, c in clues.items()]}, self.verdict, None


def test_a_numbered_grid_s_counts_are_waived_where_the_preamble_says_they_differ():
    fgl = SimpleNamespace(order=str, unlit=lambda rows: [], stray_bar=lambda rows: None)
    rows, clues, to_usual = ["....."], {"7-across": ("Clue", "3")}, {"7-across": "1-across"}
    assert "count does not fit" in typed.numbered_fit(fgl, rows, clues, to_usual, "")
    said = "Some enumerations are wrong."
    assert source_rows.counts_waived({"preamble": said})
    assert typed.numbered_fit(fgl, rows, clues, to_usual, said) is None


def listener(fgl, readers=2, own=(), preambles=()):
    reading = typed.listener_reading({"number": 7, "preamble": "x", "alternatives": [1], "clues": {}}, LIST, set())
    assert "alternatives" not in reading and "preamble" not in reading
    return typed.listener_puzzle(fgl, reading, [], readers, own, preambles)


def lights_of(*ids):
    return {f"{n}-{'across' if d == 'a' else 'down'}" for n, d in ((i[:-1], i[-1]) for i in ids)}


def test_a_preamble_s_count_of_lights_takes_in_the_unnumbered_runs():
    grid = lights_of("1a", "1d", "5a", "5d", "6a", "9d", "10d", "14a")
    blank = lights_of("1a", "5d", "6a")
    for preamble in ("Seven lights are to be deduced.", "Seven unclued lights are related."):
        assert typed.accounts_for(preamble, blank, grid, ["across"] * 4), preamble
        assert not typed.accounts_for(preamble, blank, grid, ["across"] * 3), preamble
        assert not typed.accounts_for(preamble, blank, grid), preamble


def test_a_preamble_accounts_for_the_lights_it_names_or_counts():
    grid = lights_of("1a", "1d", "5d", "6a", "10a", "12d", "15a", "15d", "18a", "21a", "32a", "33d", "40a", "7a")
    for preamble, blank in (
            ("'1ac 21ac 32ac' (nine words)", lights_of("1a", "21a", "32a")),
            ("Lights of a kind at 6, 10 across and 12, 15 down are unclued.", lights_of("6a", "10a", "12d", "15d")),
            ("The chain: 18A-6A-40-1A-1D. The above word-chain begins with a noun.", lights_of("18a", "6a", "40a", "1a", "1d")),
            ("Fifteen lights are historically associated. Five clues each refer to three of these lights.",
             {f"{n}-across" for n in range(1, 16)}),
            ("Of the three unclued lights two belong to a group.", lights_of("1a", "5d", "33d"))):
        assert typed.accounts_for(preamble, blank, grid | blank), preamble
    six = lights_of("1a", "5d", "6a", "7a", "10a", "12d")
    for preamble, blank in (
            (None, lights_of("1a")),
            ("", six),
            ("Lights of a kind at 6, 10 across are unclued.", lights_of("6a", "10a", "12d")),  # one it does not name
            ("Lights of a kind at 6, 10 across and 12 down are unclued.", lights_of("6a", "10a")),  # one it names is clued
            ("Answers at 6, 10 across are to be entered backwards.", lights_of("6a", "10a")),  # not said to be unclued
            ("The chain: 15-6A.", lights_of("15a", "6a")),  # 15 is either of two lights
            ("Of the twelve unclued lights eleven belong to a group.", six),
            ("Six lights are clued without definitions.", six),
            ("Three lights are linked.", lights_of("1a", "5d", "6a")),  # too few for a count that says nothing of clues
            ("The other six lights are normal.", six),
            ("Prize for the first five correct solutions opened: Book token, value 12s. 6d. Closing date: First post on "
             "Thursday, September 1", lights_of("4a", "14a", "3d"))):  # No 1013: a false light of a misread grid
        assert not typed.accounts_for(preamble, blank, grid | blank), preamble


def test_a_quotation_made_of_lights_accounts_for_exactly_them():
    grid = lights_of("1a", "1d", "4d", "5a", "10a", "13d", "14d", "22a", "24a")
    said = "'The 22ac and 14dn 13dn 24ac, 10ac.'"
    five = lights_of("22a", "14d", "13d", "24a", "10a")
    assert typed.accounts_for(said, five, grid)
    for preamble, blank in (
            (said, five | lights_of("5a")),  # a light more than it names
            (said, five - lights_of("10a")),  # one it names has a clue
            (said.replace("10ac", "10"), five),  # 10 is not said to be across
            (said.replace("10ac", "10ac 22ac"), five),  # one named twice
            (said.strip("'"), five),  # no quotation
            (said + " Answers are of two lengths.", five),
            ("'The 22ac and 14dn'", lights_of("22a", "14d"))):  # two are too few
        assert not typed.accounts_for(preamble, blank, grid), preamble


def test_a_list_that_ends_the_preamble_and_the_clues_that_share_their_words_account_for_lights():
    grid = lights_of("1a", "1d", "9a", "21d", "24a", "27a", "27d", "28a", "39a")
    said = "Empire Builders famous in history are in the following clues: Across 1, 9. Down 1, 21."
    four = lights_of("1a", "9a", "1d", "21d")
    assert typed.accounts_for(said, four, grid)
    assert not typed.accounts_for(said, four | lights_of("39a"), grid)
    assert not typed.accounts_for(said, four - lights_of("9a"), grid)
    assert not typed.accounts_for(said + " They are entered backwards.", four, grid)
    bare = four | lights_of("27a", "39a")
    clues = {"24-across": "(With 27 across) 'A citizen of no mean city'.", "28-across": "With 39 this crushes ore not enemies."}
    assert typed.shared_with(clues, bare, grid) == lights_of("27a", "39a")
    for text in ("With 27 what builders did.",  # either of two lights
                 "With 39 and 1 this crushes ore.", "Crushes ore with 39.", "With 39 across and 9 down."):
        assert not typed.shared_with({"28-across": text}, bare, grid), text


def test_lights_named_before_other_clues_are_accounted_for():
    said = ("The following are for the building: 1 and 1D (25), 11(R) and 5(R) (14), 17(R) (5), 52 (13). "
            "Other clues are :\u2014")
    grid = lights_of("1a", "1d", "11d", "5d", "17a", "52a", "12a")
    blank = lights_of("1a", "1d", "11d", "5d", "17a", "52a")
    assert typed.accounts_for(said, blank, grid)
    assert not typed.accounts_for(said, blank - lights_of("5d"), grid)
    assert not typed.accounts_for(said.replace("Other clues are", "The clues are"), blank, grid)
    assert not typed.accounts_for(said, blank, grid | lights_of("5a"))  # 5 is either of two lights


def test_a_preamble_s_list_is_read_as_printed():
    grid = lights_of("1a", "1d", "5a", "5d", "6a", "9d", "10d", "14a", "19d", "21a", "25d", "29a", "46a")
    for preamble, blank in (
            ("The chain: 5D—6—1A—21—25D—5D. Each link is a synonymous clue to its successor.",
             lights_of("5d", "6a", "1a", "21a", "25d")),
            ("No clues are given to lights 1A (two words); 29A, 46A; 9D.", lights_of("1a", "29a", "46a", "9d")),
            ("The unclued lights are 6A, 14R, 9U and 29A.", lights_of("6a", "14a", "9d", "29a")),
            ("The unclued lights, listed below, have something in common: Across: 1, 5R, 14. Down: 9, 10, 19 + 46A, 25.",
             lights_of("1a", "5a", "14a", "9d", "10d", "19d", "46a", "25d"))):
        assert typed.accounts_for(preamble, blank, grid | blank), preamble
        assert not typed.accounts_for(preamble, blank - {min(blank)}, grid | blank), preamble


def test_one_see_clue_alone_links_the_light_to_a_count_it_does_not_fill():
    clues = {"33-down": ("(R). Where carboys would be of use", "6"), "2-down": ("See 33", None),
             "1-across": ("A long one", "22"), "3-down": ("See 1A", None), "8-down": ("See 30.", None),
             "30-down": ("How the road hog shows", "10"), "4-down": ("See 9U", None), "9-down": ("Nine", "7"),
             "5-down": ("See 7", None), "6-down": ("(R). See 7", "3"), "7-down": ("Seven", "8")}
    heads = {"33-down", "1-across", "30-down", "9-down", "7-down"}
    assert typed.pointed(clues, heads) == {"33-down": ["33-down", "2-down"], "1-across": ["1-across", "3-down"],
                                           "30-down": ["30-down", "8-down"], "9-down": ["9-down", "4-down"]}
    assert typed.pointed(clues, set()) == {}


def test_a_typed_label_lays_the_group_where_ours_names_none():
    laid = typed.listener_reading({"clues": {}}, {"16-across": ("(16, 18) Not to be confused", "10")}, set())["clues"]
    assert laid["16-across"] == {"text": "Not to be confused", "enumeration": "10", "group": ["16-across", "18-across"]}


def test_the_saved_windows_of_a_page_picture_are_its_own_lists_of_lines():
    import tempfile
    from types import SimpleNamespace
    with tempfile.TemporaryDirectory() as d:
        line = [0, 0, 90, 10, "Holding a mirror up to nature"]
        for name, saved in (("k1.page.a.json", [line]), ("k1.0-0-9-9.b.json", {"grids": []}), ("k2.page.a.json", [line, line])):
            (Path(d) / name).write_text(json.dumps(saved))
        (Path(d) / "k1.cut.json").write_text('[[0, 0,')
        lines = typed.saved_lines(SimpleNamespace(OCR_CACHE=Path(d)), "k1")
    assert lines == [[line]]
    assert typed.printed_in(lines[0], "a mirror up to nature") and not typed.printed_in(lines[0], "a minor up to nature")


def test_a_light_the_preamble_accounts_for_is_one_the_page_prints_no_clue_for():
    bare = lambda c: {**c, "3-down": {"text": "", "missing": True}}  # join() mends it "no clue read"
    said = ["The one unclued light is the theme."] * 2
    puzzle, _, why = listener(Fgl(bare), preambles=said)
    assert why is None and [e["clue"] for e in puzzle["entries"] if e["number"] == 3] == [{"missing": True}]
    for kw in ({"preambles": []}, {"preambles": said[:1]}, {"preambles": [said[0], "Another."]}, {"readers": 1, "preambles": said},
               {"own": {"3-down"}, "preambles": said}):
        assert "3-down" in listener(Fgl(bare), **kw)[2], kw
    # No 1022's 11 across, which both readers left out by mistake: no preamble says it has no clue
    assert "3-down" in listener(Fgl(bare), preambles=["", ""])[2]


def test_a_listener_light_printed_as_its_number_and_count_alone_keeps_the_count():
    """A light tools/data/unprinted_clues.json names, typed as the count alone, is filed with no clue and that count."""
    import file_gale_listener as fgl
    reading = {"number": 7, "name": "x", "date": "1960-01-07", "source": {"url": "u"}, "clues": {}}
    clues = {"1-across": ("Words", "4"), "1-down": ("", "4")}
    laid = typed.listener_reading(reading, clues, set(), alone={"1-down"})["clues"]
    assert laid["1-down"] == {"text": "", "enumeration": "4", "noCluePrinted": True}, laid
    assert "noCluePrinted" not in typed.listener_reading(reading, clues, set())["clues"]["1-down"]
    built = fgl.build({**reading, "clues": laid}, ["....", ".###", ".###", ".###"])
    assert [e["clue"] for e in built["entries"] if e["direction"] == "down"] == [{"enumeration": "4", "missing": True}], built
    bare = Fgl(lambda c: {**c, "3-down": {"enumeration": "4", "missing": True}})
    assert listener(bare)[2] is None, listener(bare)[2]
    assert "3-down" in listener(bare, 1)[2] and "3-down" in listener(bare, own={"3-down"})[2]



def test_a_stored_link_to_a_light_the_page_clues_by_itself_is_dropped():
    """Listener 470: "(26) Harrangedens." stood linked to 30 down, whose own clue is "(30) First of eleven past."."""
    reading = {"clues": {"26-down": {"text": "Harrangedens.", "group": ["26-down", "30-down"]}, "30-down": {"text": "x"}}}

    def group(head, tail):
        clues = {"26-down": (head, ""), **({"30-down": (tail, "")} if tail else {})}
        return typed.listener_reading(reading, clues, set())["clues"]["26-down"].get("group")
    assert group("Harrangedens.", "First of eleven past.") is None
    assert group("Harrangedens.", "See 26") == ["26-down", "30-down"]
    assert group("Harrangedens.", None) == ["26-down", "30-down"]
    assert not typed.clued_apart("26-down", ["26-down", "30-down"], {"26-down": ("(26, 30) Harrangedens.", ""), "30-down": ("First of eleven past.", "")})


def test_a_listener_page_our_reader_stored_no_reading_of_takes_the_index_and_ledger():
    """Listener pack 04: 91 of its pages had no stored reading ("no reading parses"), and each was held unread."""
    import gale_listener as gl
    idx = [{"number": 11, "title": "A Title", "setter": "Afrit", "date": datetime.date(1930, 6, 11)},
           {"number": 12, "title": "[No crossword]", "setter": None, "date": datetime.date(1930, 6, 18)}]
    saved = {"a": {"number": 11, "file": "GM2500000001.pdf", "why": "no clue list on the page"},
             "b": {"number": 11, "file": "GM2500000002.pdf", "why": "no reading parses"},
             "c": {"number": 12, "file": "GM2500000003.pdf", "why": "no reading parses"}}
    where = {e["file"]: Path(e["file"]) for e in saved.values()}
    got = typed.unread_reading(gl, 11, idx, saved, where)
    assert got["source"]["file"] == "GM2500000002.pdf" and "GM2500000002" in got["source"]["url"]
    assert (got["id"], got["date"], got["setter"], got["clues"]) == ("listener-11", "1930-06-11", "Afrit", {})
    assert got["name"] == "Listener crossword No 11: A Title" and "preamble" not in got
    saved["a"]["why"] = "no Listener clue lists found on the Times page"  # the same day's su doku page beside Listener 3861's
    assert typed.unread_reading(gl, 11, idx, saved, where)["source"]["file"] == "GM2500000002.pdf"
    saved["b"]["why"] = saved["a"]["why"]    # neither has a list: the one that is No 11 by its date alone may be another page of that day
    saved["a"]["how"], saved["b"]["how"] = "Times citation date", "file name number"
    assert typed.unread_reading(gl, 11, idx, saved, where)["source"]["file"] == "GM2500000002.pdf"
    assert typed.unread_reading(gl, 12, idx, saved, where) is None  # the index prints no puzzle
    assert typed.unread_reading(gl, 11, idx, saved, {}) is None  # no saved page


def test_a_page_of_two_numbered_puzzles_is_found_by_its_second_and_stays_its_firsts(tmp_path):
    """The Christmas page of 22-29 December 1983 heads 2,723 and 2,724; the ledger has it under 2723 alone."""
    import gale_listener as gl
    import shared_pages
    idx = [{"number": n, "title": f"Title {n}", "setter": "S", "date": datetime.date(1983, 12, 22)} for n in (2723, 2724)]
    saved = {"a": {"number": 2723, "file": "GALE_GM2500170901.pdf", "why": "no reading parses"}}
    where = {e["file"]: Path(e["file"]) for e in saved.values()}
    for number in (2723, 2724):
        got = typed.unread_reading(gl, number, idx, saved, where)
        assert got["id"] == f"listener-{number}" and got["source"]["file"] == "GALE_GM2500170901.pdf"
    moved = {"a": {**saved["a"], "number": 2722}}  # the ledger no longer has it under the first number the table names
    assert shared_pages.of_number(moved, 2724) == {} and list(shared_pages.of_number(moved, 2722)) == ["a"]
    table = tmp_path / "shared.tsv"
    for heading, good in (("2,724: A Party", True), ("Crossword 2724", True), ("2,723: A Party", False), ("12,724: A Party", False), ("2,7245", False)):
        table.write_text(f"file\tfirst\tsecond\theading\tlooked\na.pdf\t2723\t2724\t{heading}\tthe page enlarged\n")
        shared_pages.rows.cache_clear()
        if good:
            assert shared_pages.rows(table) == {"a.pdf": (2723, 2724)}
        else:
            try:
                shared_pages.rows(table)
            except ValueError as e:
                assert "not shown to print 2724" in str(e)
            else:
                raise AssertionError(f"{heading!r} was taken as printing 2724")


def test_a_listener_loses_no_typed_clue_and_leaves_no_light_unread():
    assert listener(Fgl())[2] is None
    assert "no clue for 3-down" in listener(Fgl(lacks="grid: no clue for 3-down"))[2]
    assert "3-down" in listener(Fgl(lambda c: {**c, "3-down": {"text": "", "missing": True}}))[2]
    unclued = Fgl(lambda c: {**c, "3-down": {"missing": True}})  # printed with no clue: two readers' word, not one's
    assert listener(unclued)[2] is None and "3-down" in listener(unclued, 1)[2]
    assert "3-down" in listener(unclued, own={"3-down"})[2]  # both readers left out a clue our reading has
    assert "2-down" in listener(Fgl(lambda c: {k: v for k, v in c.items() if k != "2-down"}))[2]


def test_a_listener_clue_is_never_filed_under_another_number_than_typed():
    shifted = Fgl(lambda c: {"1-down" if k == "2-down" else k: v for k, v in c.items()})
    assert "another number than typed: ['2-down']" in listener(shifted)[2]


#: A filed barred puzzle's "bars" rows (mephisto-3253), the form a .grid is typed in.
BARRED = [
    "b...b..+.b..",
    "....br...br.",
    "....b.r..b..",
    "rrr+rrrr+rr.",
    ".b.b.rb.b...",
    "...b.bb.+rr.",
    "rrrb.b..b.b.",
    "...b.r..b...",
    "rr+rrrr+rrr.",
    "..b.r..b....",
    "r.b.br.b...b",
    "...r........",
]


def test_a_typed_outline_that_is_no_rectangle_is_refused():
    assert typed.outline_unheld(["#...#", ".....", "..#..", ".....", "#...#"]) is None  # blocks, the corners among them
    tail = ["...##", "...##", "...##", "....."]
    assert typed.outline_unheld(tail).startswith("held: outline: most of the grid's right edge")
    assert typed.outline_unheld(tail, ["...oo", "...oo", "...oo", "....."]) is None  # seen white: filed as `blank`
    assert typed.outline_unheld(tail, ["...ss", "...ss", "...ss", "....."]) is None  # or white and ruled in squares


def test_a_page_two_readers_say_prints_no_number_has_none_to_try_its_grid_by(monkeypatch):
    """Listener 1317: our reader read no number there, as none is printed. One reader's word, or two that differ, does not say so."""
    rows = {"listener-1": {"noNumbers": [True, True], "drawn": [[]]}, "listener-2": {"noNumbers": [True]}, "listener-3": {"noNumbers": [True, False]}}
    monkeypatch.setattr(typed, "seen_shapes", lambda: rows)
    assert [typed.prints_no_number(f"listener-{n}") for n in range(1, 5)] == [True, False, False, False]
    page = {"preamble": "The lights have been clued by summation (where A=1, B=2, . . . Z=26).", "offGrid": [{"clue": {"text": "9"}}]}
    typed.sums_marked(page)
    assert page["sums"] == {"in": "total", "words": "lights have been clued by summation (where A=1, B=2, . . . Z=26"}
    worded = {**page, "offGrid": [{"clue": {"text": "Nine"}}]}
    del worded["sums"]
    typed.sums_marked(worded)
    assert "sums" not in worded


def test_the_heads_of_a_table_of_clues_are_not_the_end_of_the_preamble():
    """Listener 4088: both readers typed "P Q X Y Z" after the last sentence, and again over the clues."""
    def said(preamble, heading):
        puzzle = {"preamble": preamble, "offGrid": [{"heading": heading, "clue": {"text": "3Gn; f(M+s+z)"}}]}
        typed.heads_unsaid(puzzle)
        return puzzle["preamble"]
    assert said("Write the total in the box. P Q", "P; Q") == said("Write the total in the box. Clues P Q", "P; Q") == "Write the total in the box."
    assert said("Write the total under P Q", "P; Q") == "Write the total under P Q"
    assert said("Write the total. P", "P") == "Write the total. P"
    assert said("Ignore one accent. Clues", "KR") == said("Ignore one accent.\nCLUES", "KR") == "Ignore one accent."
    assert said("Ignore one accent in the Clues", "KR") == "Ignore one accent in the Clues"


def test_a_typed_barred_grid_is_one_our_reader_found_or_two_readers_that_fits():
    rows = BARRED
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "a.grid")
        path.write_text("\n".join(rows) + "\n")
        assert typed.barred_rows(path) == rows
        for bad in ("..r\n...\n...", "...\n...\nb..", "..\n...", "..x\n...\n..."):
            path.write_text(bad)
            assert typed.barred_rows(path) is None, bad
    lengths = typed.lengths_of(rows)
    clues = {k: (f"Clue {k}", str(n)) for k, n in lengths.items()}
    fgl = SimpleNamespace(order=str, unlit=lambda rows: set(), stray_bar=lambda rows: None)
    starts = [[y, x, n] for (n, _), cells in __import__("reconstruct_grid").light_cells(rows).items() for y, x in cells[:1]]
    other = ["." * len(rows[0])] * len(rows)
    ours = [{"grid": {"rows": other}, "fit": {"rows": other, "printed": starts}}]
    two = {"a": rows, "b": rows}
    assert typed.typed_listener_grids(fgl, ours, {}, clues) == (ours, None)
    found = [{"grid": {"rows": other}, "fit": {"rows": rows, "printed": starts}}]
    assert typed.typed_listener_grids(fgl, ours + found, {"a": rows}, clues) == (found, None)
    got, why = typed.typed_listener_grids(fgl, ours, two, clues)
    assert why is None and got[0]["fit"]["rows"] == rows
    light = next(iter(clues))
    for grids, said, say in ((ours, {"a": rows}, clues), (ours, {"a": rows, "b": ["r" + other[0][1:], *other[1:]]}, clues), ([], two, clues),
                             (ours, two, {**clues, light: ("x", "30")}), (ours, two, {**clues, "99-down": ("x", "3")}),
                             ([{"grid": {"rows": other}, "fit": {"printed": [[0, 0, 7]]}}], two, clues)):
        assert typed.typed_listener_grids(fgl, grids, said, say)[0] is None, say
    assert typed.typed_bars(two, clues) == (rows, None)
    for said, say in (({"a": rows}, clues), (two, {k: v for k, v in clues.items() if k != light})):
        assert typed.typed_bars(said, say)[0] is None


def test_a_typed_bar_grid_takes_a_light_seen_to_be_printed_with_no_count():
    import reconstruct_grid as rg
    rows = BARRED
    clues = {f"{n}-{d}": ("x", str(len(cells))) for (n, d), cells in rg.light_cells(rows).items()}
    light = next(iter(clues))
    two, bare = {"a": rows, "b": rows}, {**clues, light: ("x", "")}
    assert "does not fit" in typed.typed_bars(two, bare)[1]
    assert typed.typed_bars(two, bare, {light}) == (rows, None)


def test_a_typed_bar_grid_takes_a_light_the_page_prints_no_clue_for():
    import reconstruct_grid as rg
    rows = BARRED
    clues = {f"{n}-{d}": ("x", str(len(cells))) for (n, d), cells in rg.light_cells(rows).items()}
    light, other = list(clues)[:2]
    two, left = {"a": rows, "b": rows}, {k: v for k, v in clues.items() if k != light}
    assert light in typed.typed_bars(two, left)[1]
    assert typed.typed_bars(two, left, silent={light}) == (rows, None)
    # a row at a light with a clue or at no light holds the page, and a second clue gone is still missed
    assert typed.typed_bars(two, clues, silent={light})[0] is None
    assert typed.typed_bars(two, left, silent={light, "99-down"})[0] is None
    assert other in typed.typed_bars(two, {k: v for k, v in left.items() if k != other}, silent={light})[1]


def test_rows_the_grids_line_settled_stand_where_every_clue_is_counted_and_no_others():
    """Beelzebub 100: bars no half turn maps onto themselves, unclued lights with no number, and counts "(6, two words)"."""
    rows = ["r" + BARRED[0][1:], *BARRED[1:]]
    grids, clues = {"a": rows, "b": rows}, {"1-across": ("x", "4"), "3-across": ("x (6, two words)", None), "9-down": ("See 1 across", None)}
    assert not typed.half_turn_printed("beelzebub-9", rows)
    facts = typed.bar_facts("beelzebub-9", clues, settled=rows)
    assert typed.typed_grid(None, grids, clues, facts) == (rows, None)
    assert typed.typed_grid(None, grids, clues)[0] is None
    assert typed.typed_grid(None, {**grids, "b": BARRED}, clues, facts)[0] is None
    bare = {**clues, "9-down": ("No count", None)}
    assert "no count" in typed.typed_grid(None, grids, bare, typed.bar_facts("beelzebub-9", bare, settled=rows))[1]


def test_a_light_only_linked_clues_of_one_head_run_on_into_has_no_line_of_its_own():
    """Beelzebub 568: "1 (and 10D) ..." and "1 (and 28D) ...", counted over both lights, and no line at 10 or 28 down."""
    import reconstruct_grid as rg
    rows = BARRED
    size = {f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}
    head = next(k for k in size if k.endswith("across"))
    one, two = [k for k in size if k.endswith("down") and k.split("-")[0] != head.split("-")[0]][:2]

    def linked(tail):
        return f"({head.split('-')[0]} and {tail.split('-')[0]}D) Some words", str(size[head] + size[tail])
    clues = {k: ("x", str(n)) for k, n in size.items() if k not in (head, one, two)} | {head: linked(one)}
    facts = typed.bar_facts("beelzebub-9", clues, [{head: linked(two)}])
    assert typed.typed_grid(None, {"a": rows, "b": rows}, clues, facts) == (rows, None)
    assert two in typed.typed_grid(None, {"a": rows, "b": rows}, clues, typed.bar_facts("beelzebub-9", clues))[1]


def test_a_pointer_beside_two_linked_clues_names_their_further_lights_and_is_no_clue():
    lines = ["A 1 (and 10D) Child wants it (9,4)", "A 1 (and 28D) Unusually drastic (9,4)"]
    see = "A 1 See 10 down or 28 down"
    assert typed.pointer_to_shared("1-across", see, [*lines, see])
    assert not typed.pointer_to_shared("1-across", lines[0], [*lines, see])
    assert not typed.pointer_to_shared("1-across", "A 1 See 10 down or 29 down", [*lines, "A 1 See 10 down or 29 down"])
    assert not typed.pointer_to_shared("1-across", see, [lines[0], see])
    assert typed.bracketed_label("1-across", "(and 10D) Child wants it") == "(1 and 10D) Child wants it"


def test_the_counts_settle_the_grid_and_hold_a_picture_that_passes_with_another():
    import reconstruct_grid as rg
    rows = BARRED
    lights = rg.light_cells(rows)
    clues = {f"{n}-{d}": {"enumeration": str(len(cells))} for (n, d), cells in lights.items()}
    # a linked clue's one count is its lights' total
    head, tail = list(clues)[:2]
    clues[head] = {"enumeration": str(sum(int(clues[k]["enumeration"]) for k in (head, tail))), "group": [head, tail]}
    clues[tail] = {}
    fgl = SimpleNamespace(order=str, blocked=lambda grid: False)
    wrong = ["." * len(rows[0])] * len(rows)
    printed = [[*cells[0], n] for (n, _), cells in lights.items()]
    picture = {"grid": typed.bar_grid(rows), "fit": {"rows": wrong, "printed": printed}}
    counted, _ = typed.counted_grid(fgl, [picture], clues)
    assert counted["fit"]["rows"] == list(rows) and counted["grid"] is picture["grid"]
    assert typed.counted_grid(fgl, [picture], {k: v for k, v in clues.items() if k != list(clues)[-1]})[0] is None

    def judge(passes):
        def judged(grids):
            got = grids[0]["fit"]["rows"]
            entries = [{"number": n, "direction": d, "position": {"y": c[0][0], "x": c[0][1]}, "length": len(c)}
                       for (n, d), c in rg.light_cells(got).items()]
            return {"entries": entries}, {}, None if list(got) in passes else "gate: no"
        return judged
    true, short = list(rows), ["r" + wrong[0][1:], *wrong[1:]]
    ours = [{"grid": picture["grid"], "fit": {"rows": short}}]
    # the picture's grid fails a check: the settled one is judged, and files only if it passes
    puzzle, verdict, why = typed.judged_by_counts(fgl, ours, counted, judge([true]))
    assert why is None and verdict["counted"] and len(puzzle["entries"]) == len(lights)
    assert typed.judged_by_counts(fgl, ours, counted, judge([]))[2] == "gate: no"
    # the picture's passes with other lights than the settled grid's: held; with the same, or none settled, it stands
    assert typed.judged_by_counts(fgl, ours, counted, judge([short, true]))[2].startswith("held: the counts settle")
    assert typed.judged_by_counts(fgl, [counted], counted, judge([true]))[1:] == ({}, None)
    assert typed.judged_by_counts(fgl, ours, None, judge([short]))[1:] == ({}, None)


def test_a_clue_that_is_only_figures_is_its_words():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "listener-7.txt")
        path.write_text("A 1 (6,3,1,5) (5,6,4,2)\nA 8 (1,2,4,3)\nD 9 Some right? (4)\nD 10 (5)\n")
        assert typed.figure_clues(path) == {"1-across": ("(6,3,1,5) (5,6,4,2)", None), "8-across": ("(1,2,4,3)", None)}
    assert not typed.FIGURES_ONLY.match("A1 (1" + ",1" * 25000 + "x")  # hangs if a line splits two ways


def test_a_line_that_is_one_figure_is_the_clue_only_of_a_light_it_does_not_count():
    lengths = {"18-down": 8, "5-across": 5, "7-down": 6}
    said = lambda: {"18-down": ("", "18"), "5-across": ("", "5"), "7-down": ("", "4"), "9-down": ("", "18"), "1-across": ("Odd", "3")}
    got = {"m0": said()}
    typed.figures_not_counts(got, lengths, alone={"7-down"})
    assert got["m0"] == {**said(), "18-down": ("(18)", None)}, "its own count, a printed count alone and no light stay"
    heard, read = [], {"18-down": ("(18)", None)}
    typed.settled({"a": read, "b": read}, looks={"c": read}, witness=lambda *a: heard.append(a))
    assert heard == [("18-down", "(18)")] and typed.needs_look("(18)")
    typed.settled({"a": read, "b": read}, witness=lambda *a: heard.append(a))
    assert len(heard) == 1, "two readers with no closer look vouch for nothing"
    where = "nation-test", "18-down"
    assert not source_rows.figure_clue(*where, "(18)", {8}), "seen printed by nobody"
    source_rows.see_print(*where, "(18)", "test")
    try:
        assert source_rows.figure_clue(*where, "(18)", {8})
        assert not source_rows.figure_clue(*where, "(18)", {8, 18}), "the count of its linked lights"
        assert not source_rows.figure_clue("nation-test", "17-down", "(18)", {8}), "another light's row"
        assert held.misfit({"18-down": 8}, read) and held.misfit({"18-down": 8}, read, uncounted={"18-down"}) is None
    finally:
        del source_rows.PRINTED_LETTERS[where]
        source_rows._seen_texts.cache_clear()


def test_a_label_or_a_split_word_is_no_difference():
    said = "Words printed in the score."
    clues, _, _, lines = settled({"1-across": (said, None)}, {"1-across": ("(1 & 8) " + said, None)})
    assert not lines and clues["1-across"] == (said, None)
    whole = "Pot of this belonged to him."
    for a, b in ((whole, whole.replace("belonged", "be longed")), (whole.replace("belonged", "be longed"), whole)):
        clues, _, _, lines = settled({"23-down": (a, None)}, {"23-down": (b, None)})
        assert not lines and clues["23-down"] == (whole, None)
    assert settled({"23-down": (whole, None)}, {"23-down": (whole.replace("belonged", "be lodged"), None)})[3]


def test_a_labelled_linked_clue_lays_our_tail_and_ours_is_no_typed_clue():
    own = {"20-across": {"text": "Or if, at times", "group": ["20-across", "27-across"]}, "27-across": {"text": "See 20"}}
    laid = typed.listener_reading({"clues": own}, {"20-across": ("(20, 27) Or if, at times", None)}, set())["clues"]
    assert laid["20-across"]["text"] == "Or if, at times" and laid["20-across"]["group"] == ["20-across", "27-across"]
    assert laid["27-across"] == {"text": "See 20", "ours": True}
    other = typed.listener_reading({"clues": own}, {"20-across": ("(20, 29) Or if, at times", None)}, set())["clues"]
    assert other["20-across"]["text"].startswith("(20, 29)") and "27-across" not in other


def test_a_linked_clue_keeps_the_group_our_reading_names():
    own = {"9-across": {"text": "Two lights", "group": ["9-across", "12-across"]}, "12-across": {"text": "See 9"}}
    got = typed.listener_reading({"clues": own}, {"9-across": ("Two lights.", None)}, set())["clues"]
    assert got["9-across"]["group"] == ["9-across", "12-across"] and got["12-across"] == {"text": "See 9", "ours": True}
    assert "group" not in typed.listener_reading({"clues": own}, {"9-across": ("Too late", None)}, set())["clues"]["9-across"]


def test_notes_and_the_preamble_two_readings_agree_on():
    with tempfile.TemporaryDirectory() as tmp:
        note = Path(tmp, "listener-7.note.txt")
        note.write_text("Title: Holiday Task\nSetter: Altair\nPreamble: Each across light is\nthe name of a river.\n")
        assert typed.note_of(note) == {"title": "Holiday Task", "setter": "Altair",
                                       "preamble": "Each across light is the name of a river."}
        note.write_text("title: X\npreamble: none\n")
        assert typed.note_of(note) == {"title": "X"} and typed.note_of(Path(tmp, "no")) == {}
    text = "Each across light is the name of a river."
    assert typed.preamble_of(None, {"a": text, "b": text}) == (text, None)
    assert typed.preamble_of(text, {"a": text}) == (text, None)
    box = [{"kind": "box", "rows": [["WRITER:", "", "(2,7)"]]}]
    assert typed.without_box_print({"a": f"{text} WRITER: (2,7)", "b": text}, box) == {"a": text, "b": text}
    assert typed.without_box_print({"a": f"{text} WRITER: (2,7)"}, box) == {"a": f"{text} WRITER: (2,7)"}
    curly = "Every word is in Chambers\u2019s Dictionary."
    assert typed.preamble_of(None, {"a": curly, "b": curly.replace("\u2019", "'")}) == (curly, None)
    for notes in ({"a": text}, {"a": text, "b": "Every down light is the name of some lake or sea."}):
        got, remark = typed.preamble_of(None, notes)
        assert got is None and remark
    prize = "Closing date first post Thursday. " + text
    assert typed.preamble_of(None, {"a": prize, "b": prize})[0] is None
    # Listener 20: the sentence in which a preamble says its own prize is no loose notice, though it has the notice's words
    for award in ("The solver whose entry the Editor opens first will receive a copy of 'Poems'.",
                  "The senders of the first six correct solutions will each receive a book token."):
        whole = f"{text} {award}"
        assert typed.preamble_of(None, {"a": whole, "b": whole}) == (whole, None), whole
        assert typed.unfiled_preamble(whole, {"a": whole, "b": whole}) is None
        assert typed.cut_preamble(whole, boilerplate.strip(whole)) is None
        # ahead of the instructions, or with none, it is the notice's
        for loose in (f"{award} {text}", award):
            if gale_preamble.NOT_PREAMBLE.search(loose):
                assert typed.preamble_of(None, {"a": loose, "b": loose})[0] is None, loose
    for notice in ("The Editor's decision is final.", "Envelopes must be marked 'Crossword' in the corner.",
                   "Three winners will receive book tokens. Closing date Thursday.",
                   "Closing date Thursday, when a book token will be awarded."):
        loose = f"{text} {notice}"
        assert typed.preamble_of(None, {"a": loose, "b": loose})[0] is None, loose


def test_a_list_heading_or_the_next_puzzles_notice_run_into_a_preamble_is_layout():
    text = "Empire Builders famous in history are in the following clues: Across 1, 9, 26. Down 1, 21."
    notice = "The next Crossword will be a Miscellaneous Greek one."
    for more in (f"{text} OTHER CLUES", f"{text} CLUES", f"{text} {notice}", f"{text} {notice} CLUES", f"CLUES {text}",
                 f"{text} SIX-DIGIT ANSWERS"):
        assert typed.preamble_of(None, {"a": text, "b": more}) == (text, None), more
        assert typed.preamble_of(None, {"a": more, "b": text}) == (text, None), more
    # words of a sentence are no heading, and a reading that differs besides is another reading
    for other in (f"{text} CLUES in capitals lack a letter.", f"{text} All CLUES", f"{text} ANSWERS", f"{text} Six-digit answers", f"{text} The next clue will be longer.",
                  f"{text.replace('26', '28')} OTHER CLUES", f"{text.replace('21', '22')} {notice}"):
        got, remark = typed.preamble_of(None, {"a": text, "b": other})
        assert got is None and remark, other
    both = f"{text} {notice}"
    assert typed.without_layout({"a": both, "b": both}) == {"a": both, "b": both}


def test_a_preamble_cut_through_is_not_filed_and_a_look_is_one_reading_more():
    cut = "{?} surname of a literary figure."
    got, remark = typed.preamble_of(None, {"a": cut, "b": cut})
    assert got is None and remark
    assert typed.preamble_of(cut, {})[0] is None
    a, b = "Each across light is the name of a river.", "Each across light is the name of a liver."
    assert typed.preamble_of(None, {"a": a, "b": b})[0] is None
    assert typed.preamble_of(None, {"a": a, "b": b}, {"eye": a}) == (a, None)


def test_the_row_names_its_readers():
    filed = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "Typed words", "enumeration": "5"}}]}
    copy_ = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "Machine"}}]}
    row = held.scan_rows("telegraph-1", copy_, filed, {"1-across": ["opus", "sonnet"]})["telegraph-1/1-across"]
    assert row == ["Machine", "Typed words", "Scan reads: Typed words (5); typed off the page by opus and sonnet"]


def test_a_count_the_light_gave_is_not_said_to_be_read():
    filed = {"entries": [{"number": 1, "direction": "down", "clue": {"text": "Typed words", "enumeration": "6", "countFrom": "grid"}}]}
    copy_ = {"entries": [{"number": 1, "direction": "down", "clue": {"text": ""}}]}
    row = held.scan_rows("telegraph-1", copy_, filed, {"1-down": ["opus", "the printed solution"]})["telegraph-1/1-down"]
    assert row[2] == "Scan reads: Typed words; typed off the page by opus; its count is not read off the page: (6) is its light's"


def test_a_pointer_no_reader_typed_is_not_said_to_be_read():
    def light(n, text, **more):
        return {"number": n, "direction": "down", "clue": {"text": text}, **more}
    filed = {"entries": [light(1, "Typed words", alsoLeads=[{"group": ["1-down", "3-down"], "clue": {"text": "Other"}}]),
                         light(2, "Words", group=["2-down", "4-down"]), light(3, "See 1"), light(4, "See 2D."), light(5, "See 2")]}
    copy_ = {"entries": [light(n, "") for n in range(1, 6)]}
    by = {f"{n}-down": ["opus", "sonnet"] for n in (1, 2, 5)}
    rows = {k.split("/")[1]: why for k, (_, _, why) in held.scan_rows("telegraph-1", copy_, filed, by).items()}
    assert rows["3-down"] == "Supplied: no reader typed a line for this light, and the clue at 1-down runs on into it"
    assert rows["4-down"] == "Supplied: no reader typed a line for this light, and the clue at 2-down runs on into it"
    assert rows["5-down"] == "Scan reads: See 2; typed off the page by opus and sonnet"
    # With no readers named there is nothing to tell a read pointer from a supplied one.
    assert held.scan_rows("telegraph-1", copy_, filed)["telegraph-1/4-down"][2] == "Scan reads: See 2D."


def test_a_typed_count_lays_its_word_breaks():
    fa = SimpleNamespace(concise_gale=lambda *a, **k: False, GALE_TELEGRAPH=None)
    copy_ = {"entries": [{"number": 1, "direction": "across", "length": 9, "clue": {"text": "", "missing": True}}]}
    puzzle, why = held.typed_copy(fa, copy_, {"1-across": ("Two words", "4,5")})
    assert not why and puzzle["entries"][0]["clue"] == {"text": "Two words", "enumeration": "4,5",
                                                        "separators": [{"at": 4, "mark": ","}]}


def test_a_line_end_hyphen_is_joined_only_where_the_compound_has_no_hyphen_of_its_own():
    words, counts = {"cupboard", "sometimes", "snowdrop"}, {("some", "times"): (1, 300), ("snow", "drop"): (3, 4)}

    def joined(text):
        return clue_text.line_end_hyphens(text, words.__contains__, lambda a, b: counts.get((a, b), (0, 0)))
    assert joined("A cup-board, some-times") == "A cupboard, sometimes"
    for text in ("A snow-drop", "A blue-bottle", "Cup-board-like", "See 3-down", "A cup - board"):
        assert joined(text) == text, text


def test_a_filed_page_takes_only_the_clues_typed_otherwise():
    def entry(n, text, **more):
        return {"number": n, "direction": "across", "clue": {"text": text, "enumeration": "4"}, "solution": "ABCD", **more}
    filed = {"entries": [entry(1, "A tea-pot, say"), entry(2, "Cut shor", annotationWithheld={}), entry(3, "A sun-dial")]}
    new = copy.deepcopy(filed)
    for e, text in zip(new["entries"], ("A teapot, say", "Cut short", "A sundial")):
        e["clue"] = {"text": text, "enumeration": "4"}
    out, changed = typed.replaced(filed, new, lambda a, b: (2, 0) if a == "tea" else (0, 0))
    assert changed == ["2-across", "3-across"]
    assert [e["clue"]["text"] for e in out["entries"]] == ["A tea-pot, say", "Cut short", "A sundial"]
    assert out["entries"][1] == entry(2, "Cut short")


def test_readers_are_the_folders():
    with tempfile.TemporaryDirectory() as tmp:
        for model in ("opus", "sonnet"):
            Path(tmp, model).mkdir()
            Path(tmp, model, "listener-7.txt").write_text("A 1 x (1)")
        Path(tmp, "opus", "listener-7.note.txt").write_text("title: x")
        assert {k: sorted(v) for k, v in typed.readers_of(Path(tmp)).items()} == {"listener-7": ["opus", "sonnet"]}


def test_a_count_printed_wrong_is_read_by_its_row_and_filed_as_printed():
    import file_gale_listener as fgl
    row, grid = ("listener-0", "1-across"), ["....", "####"]
    clues = {"1-across": {"text": "Misprinted", "enumeration": "3"}}
    typed.source_rows.PRINTED_COUNT_WRONG[row] = ("3", "4", "made up for the test")
    try:
        read, printed = typed.meant_counts("listener-0", clues)
        assert read["1-across"]["enumeration"] == "4" and fgl.lights_fit(grid, read) is None
        puzzle = {"entries": [{"number": 1, "direction": "across", "clue": dict(read["1-across"])}]}
        typed.printed_back(puzzle, printed)
        assert puzzle["entries"][0]["clue"] == clues["1-across"]
    finally:
        del typed.source_rows.PRINTED_COUNT_WRONG[row]


def test_a_count_with_no_misprint_row_is_refused_as_ever():
    import file_gale_listener as fgl
    clues = {"1-across": {"text": "Misprinted", "enumeration": "3"}}
    read, printed = typed.meant_counts("listener-0", clues)
    assert read == clues and not printed
    assert fgl.lights_fit(["....", "####"], read) == "count disagrees for 1-across"


def test_a_light_the_counts_are_waived_for_takes_its_told_squares():
    clues = {"1-across": {"text": "x", "enumeration": "3"}, "3-down": {"text": "y", "enumeration": "4"}}
    read, printed = typed.meant_counts("listener-0", clues, {"1-across": 5, "3-down": 4})
    assert read["1-across"]["enumeration"] == "5" and read["3-down"] == clues["3-down"] and printed == {"1-across": "3"}


def test_a_second_bracket_two_readers_typed_beside_a_fitting_count_is_the_prints():
    def puzzle():
        return {"entries": [{"number": 21, "direction": "across", "length": 8, "clue": {"text": "x", "enumeration": "8"}},
                            {"number": 34, "direction": "across", "length": 3,
                             "clue": {"text": "' This hidden tide of tears ' (21)", "enumeration": "3"}}]}
    for readers, marked in ((["a", "b"], True), (["a"], None)):
        got = puzzle()
        typed.paired_brackets(got, {"34-across": readers})
        assert got["entries"][1]["clue"].get("pairedCount") is marked and "pairedCount" not in got["entries"][0]["clue"]
    for text, count in (("a misread count (37)", "3"), ("a count that does not fill (21)", "4")):
        got = puzzle()
        got["entries"][1]["clue"] = {"text": text, "enumeration": count}
        typed.paired_brackets(got, {"34-across": ["a", "b"]})
        assert "pairedCount" not in got["entries"][1]["clue"]


def test_a_clue_the_typing_prints_on_two_lights_is_marked_and_no_lost_clue():
    def puzzle():
        return {"entries": [{"number": n, "direction": "down", "length": k, "clue": {"text": "China", "enumeration": str(k)}}
                            for n, k in ((32, 8), (49, 5))]}
    both = {"32-down": ("China", "8"), "49-down": ("China", "5")}
    got = puzzle()
    # counts that each fill their light are no lost clue even unmarked; one that does not is, until the typing is seen
    assert source_rows.duplicated_clues(got["entries"], one_list=True) == []
    assert source_rows.duplicated_clues(got["entries"], one_list=True, counts=False) == [["32-down", "49-down"]]
    short = puzzle()
    short["entries"][1]["length"] = 6
    assert source_rows.duplicated_clues(short["entries"], one_list=True) == [["32-down", "49-down"]]
    typed.printed_twice(short, {"a": both})
    assert source_rows.duplicated_clues(short["entries"], one_list=True) == []
    typed.printed_twice(got, {"a": both, "b": {}})
    assert [e["clue"].get("printedTwice") for e in got["entries"]] == [True, True]
    assert source_rows.duplicated_clues(got["entries"], one_list=True) == []
    assert "printedTwice" in puzzle_io.CLUE_KEYS
    schema = json.loads((Path(typed.__file__).parent / "data" / "puzzle.schema.json").read_text(encoding="utf-8"))
    assert '"printedTwice": {' in json.dumps(schema)
    # one reader a light, a line copied with its count, a light typed in other words, or no count
    for typings in ({"a": {"32-down": both["32-down"]}, "b": {"49-down": both["49-down"]}},
                    {"a": {**both, "49-down": ("China", "8")}}, {"a": {**both, "49-down": ("Ceylon", "5")}},
                    {"a": {**both, "49-down": ("China", None)}}):
        got = puzzle()
        typed.printed_twice(got, typings)
        assert not any("printedTwice" in e["clue"] for e in got["entries"]), typings


def test_a_clue_that_sends_to_a_preamble_is_held_where_none_is_filed():
    def puzzle(text, **kw):
        return {"number": 999999, "date": "2999-01-01", **kw, "entries": [
            {"number": 21, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "clue": {"text": text}}]}
    for text in ("See preamble", "See introduction.", "See the Instructions (12, three words)", "See above (5)",
                 "Thematic (see preamble)", "See above"):
        assert "21-across" in typed.unintroduced(puzzle(text)), text
        assert typed.unintroduced(puzzle(text, preamble="Twenty-one is the theme.")) is None, text
    for text in ("See the introduction of spring", "Clouds you see above the hills", "See above the clouds",
                 "Introduction to see in the dark", "See 5 down"):
        assert typed.unintroduced(puzzle(text)) is None, text
    import puzzle_write
    rowed = next(k for k, row in puzzle_write.PREAMBLE_ROWS.items() if row.get("preamble"))
    assert typed.unintroduced({**puzzle("See preamble"), "id": rowed}) is None
    result, wrote = typed.write_checked("test", "listener", puzzle("See preamble"), False, {})
    assert result.startswith("held: a clue sends the solver to a preamble") and wrote is None


def test_a_count_in_words_is_held_to_its_light():
    def puzzle(*lights):
        return {"id": "listener-0", "entries": [{"number": n, "direction": "across", "length": length, "clue": {"text": text}}
                                                for n, length, text in lights]}
    assert typed.worded_misfit(puzzle((5, 9, "x (9, two words)"))) is None
    assert typed.worded_misfit(puzzle((5, 9, "x (9, hyphen)"))) is None
    assert typed.worded_misfit(puzzle((5, 6, "x (13, four words)"), (13, 7, "See 5."))) is None
    for text in ("x (8, two words)", "x (10, hyphen)", "x (12, three words, one hyphen)"):
        assert "does not fill" in typed.worded_misfit(puzzle((5, 9, text))), text
    # on a page whose counts are of whole words, several letters to a square, a count may be over its light and not under it
    whole = {"preambleGrants": [{"grants": ["fullSquares"], "why": "counts", "lights": {"1-across": 12, "2-down": 11}}]}
    assert typed.worded_misfit({**puzzle((34, 9, "x (15, hyphen)")), **whole}) is None
    assert "does not fill" in typed.worded_misfit({**puzzle((34, 9, "x (8, hyphen)")), **whole})


def test_two_readers_labels_link_lights_of_a_list_with_no_counts():
    """nation-22 opens "1 & 4 English version of Cavalleria Rusticana", in a list that prints no counts."""
    text = "English version of Cavalleria Rusticana"
    assert typed.bracketed_label("1-across", "& 4 " + text) == "(1 & 4) " + text
    for plain in (text, "&c. at 4", "4 men"):
        assert typed.bracketed_label("1-across", plain) == plain
    lengths = {"1-across": 6, "4-across": 8, "1-down": 5}
    one, two = {"1-across": ("(1 & 4) " + text, None)}, {"1-across": ("(1, 4) " + text, None)}
    assert typed.labels_named({"a": one, "b": two}, lengths) == {"1-across": ["1-across", "4-across"]}
    for readings, cells in (({"a": one}, lengths), ({"a": one, "b": {"1-across": (text, None)}}, lengths),
                            ({"a": one, "b": {**two, "4-across": ("Words", None)}}, lengths),
                            ({"a": one, "b": two}, {**lengths, "4-down": 5}), ({"a": one, "b": two}, {"1-across": 6})):
        assert typed.labels_named(readings, cells) == {}
    import file_archive_org_puzzles as fa
    own = {"enumeration": "5", "countFrom": "grid"}
    copy_ = {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": n, "clue": {"text": "Od", **own}}
                         for k, n in lengths.items()]}
    clues = {"1-across": (text, None), "1-down": ("Kept", None)}
    assert "missing ['4-across']" in held.typed_copy(fa, copy_, clues)[1]
    puzzle, why = held.typed_copy(fa, copy_, {**clues, "4-across": ("See 1A.", None)},
                                 groups={"1-across": ["1-across", "4-across"]})
    first, tail, _ = puzzle["entries"]
    assert why is None and first["group"] == ["1-across", "4-across"] and tail["clue"] == {"text": "See 1A."}
    assert first["clue"] == {"text": text, "enumeration": "14", "countFrom": "grid"}


def test_a_link_label_may_letter_its_numbers():
    text = "(9U, 57A) Not to be confused"
    assert typed.unlabelled("9-down", text) == ("Not to be confused", [9, 57])
    assert typed.labelled("9-down", text) == ["9-down", "57-across"]
    assert typed.unlabelled("9-across", text) == (text, [])  # the head's letter says the other list
    laid = typed.listener_reading({"clues": {}}, {"9-down": (text, "10")}, set())["clues"]
    assert laid["9-down"] == {"text": text, "enumeration": "10", "group": ["9-down", "57-across"]}  # the U is print


def test_lights_a_preamble_only_calls_unclued_need_both_readers_and_a_row_of_the_page():
    said = "The unclued lights are all of a kind."
    lines = set(LIST)
    good = {"preamble": said, "preambles": [said, said], "seen": {"3-down": (2, None)}, "own": set(),
            "readers": {"a": (lines, True), "b": (lines, {"3-down"})}}
    assert typed.unclued_listed(good) == ({"3-down"}, None)
    other = "Some lights are all of a kind."
    for kw in ({"preamble": None}, {"preambles": [said, other]}, {"preambles": [other, other], "preamble": other},
               {"preamble": "The two unclued lights.", "preambles": ["The two unclued lights."] * 2},
               {"preamble": "One unclued across light.", "preambles": ["One unclued across light."] * 2},
               {"seen": {}}, {"seen": {"3-down": (1, None)}}, {"seen": {"3-down": (2, 5)}},
               {"readers": {"a": (lines, True), "b": (lines, None)}}, {"readers": {"a": (lines, True), "b": (lines, set())}},
               {"readers": {"a": (lines, True), "b": (lines - {"2-down"}, {"2-down", "3-down"})}},
               {"readers": {"a": (lines, True), "b": (lines | {"3-down"}, {"3-down"})}},
               {"readers": {"a": (lines, True)}}, {"own": {"3-down"}}):
        left, why = typed.unclued_listed({**good, **kw})
        assert left is None and why, kw


def test_unclued_lights_are_laid_before_the_join_and_a_lenient_join_is_still_held():
    class Sized(Fgl):
        def join(self, reading, *a, **kw):
            assert reading["clues"]["3-down"] == {"text": "", "noCluePrinted": True}
            puzzle, verdict, x = super().join(reading, *a, **kw)
            for k, e in enumerate(puzzle["entries"]):
                e["length"], e["position"] = int(e["clue"].get("enumeration") or 6), {"x": 20 * k, "y": 20 * k}
            for e in puzzle["entries"]:
                e["length"] = int(e["clue"].get("enumeration") or 6)
                e["position"] = {"x": 0, "y": 0}  # a joined light has a place: here all cross at one square
                if e["clue"].get("noCluePrinted"):
                    e["clue"] = {"missing": True}
            return puzzle, verdict, x

    def run(fgl, left=("3-down",), laid=True):
        reading = typed.listener_reading({"number": 7, "clues": {}}, LIST, set())
        if laid:
            reading["clues"]["3-down"] = {"text": "", "noCluePrinted": True}
        return typed.listener_puzzle(fgl, reading, [], 2, (), (), set(left))

    puzzle, verdict, why = run(Sized())
    assert why is None and verdict["uncluedSeen"] == ["3-down"]
    assert [e["clue"] for e in puzzle["entries"] if e["number"] == 3] == [{"missing": True}]
    assert "did not fit as read" in run(Sized(lenient=True))[2]
    assert "without a row" in run(Sized(lambda c: {**c, "4-down": {"missing": True}}))[2]
    short = lambda c: {**c, "2-down": {**c["2-down"], "enumeration": None}}
    assert "no count that fills" in run(Sized(short))[2]


def test_a_count_with_words_in_its_bracket_must_fill_its_light_beside_unclued_ones():
    def why(text, length=3):
        entries = [{"number": 1, "direction": "across", "length": 4, "clue": {"text": "Cloud", "enumeration": "4"}},
                   {"number": 2, "direction": "down", "length": length, "clue": {"text": text}},
                   {"number": 3, "direction": "down", "length": 5, "clue": {"missing": True}}]
        return typed.unclued_joined({"entries": entries}, {}, ["3-down"])

    assert why("Starts on a high note (3, hyphenated)") is None
    assert why("Starts on a high note (9, two words)", 9) is None
    for text, length in (("Starts on a high note (3, hyphenated)", 4), ("Starts on a high note (hyphenated)", 3),
                         ("Starts on a high note", 3), ("Starts on a high note (3, hyphenated)", None)):
        assert "no count that fills" in why(text, length), (text, length)


def test_a_direction_with_no_typed_clue_holds_unless_the_page_says_all_of_it_is_unclued():
    class Silent(Fgl):
        def join(self, *a, **kw):
            entries = [{"number": n, "direction": "across", "length": 5, "clue": {"missing": True}} for n in (1, 4)]
            entries.append({"number": 2, "direction": "down", "length": 3, "clue": {"text": "Words.", "enumeration": "3"}})
            return {"entries": entries}, {}, None

    def run(*preambles):
        reading = {"number": 7, "clues": {"2-down": {"text": "Words.", "enumeration": "3"}}}
        return typed.listener_puzzle(Silent(), reading, [], 2, (), preambles)

    some = "Six thematic five-letter across lights are unclued."
    for preambles in ((some, some), ("Two of the across lights are unclued.",) * 2,
                      ("All the across lights are unclued.", some)):
        assert "no across light has a typed clue" in run(*preambles)[2], preambles
    for said in ("All the across lights are unclued.", "Clues are normal. Across answers have no clues.",
                 "The two unclued lights are a pair."):
        assert run(said, said)[2] is None, said
    # No 3639: a second list printed with no numbers, its answers placed by the solver, and missing from the typing.
    fit = "The two unclued lights are a pair. The thematic answers must be entered where they will fit."
    for preambles in ((fit, fit), ("The two unclued lights are a pair.", fit)):
        assert "a list of clues may be untyped" in run(*preambles)[2], preambles


def test_the_rows_seen_and_what_a_reader_looked_for():
    with tempfile.TemporaryDirectory() as tmp:
        rows = Path(tmp, "rows.tsv")
        rows.write_text("page\tlight\tbefore\tafter\tlooked\nlistener-7\t1A\t-\t5\tme\nlistener-7\t3D\t2\t-\t\n")
        assert typed.seen_rows(rows) == {"listener-7": {"1-across": (None, 5)}}
        # No 4268: our reading has the times2 crossword's words on a light the Listener leaves unclued.
        rows.write_text("page\tlight\tbefore\tafter\tlooked\telsewhere\nlistener-7\t1A\t-\t5\tme\tDesign and build\n"
                        "listener-7\t6A\t5\t7\tme\n")
        assert typed.seen_rows(rows)["listener-7"] == {"1-across": (None, 5), "6-across": (5, 7)}
        ours = {"1-across": ("Design and build", "6"), "6-across": ("Dogwood", "6"), "2-down": (" ", "")}
        assert typed.own_lights("listener-7", ours, rows) == {"6-across"}
        assert typed.own_lights("listener-8", ours, rows) == {"1-across", "6-across"}
        assert typed.own_lights("listener-7", {"1-across": ("Design a building", "6")}, rows) == {"1-across"}
        blank = Path(tmp, "a.blank")
        assert typed.blanks_of(blank) is None
        blank.write_text("whole\n")
        assert typed.blanks_of(blank) is True
        blank.write_text("1A 3D\n")
        assert typed.blanks_of(blank) == {"1-across", "3-down"}


def test_a_lone_x_before_a_figure_passes_only_as_two_readers_typed_it():
    import ocr_clues
    assert held.odd_alike("x 8?") == ["x"] and ocr_clues.suspect("x 8?", printed=["x"]) == []
    assert ocr_clues.suspect("x 8?") and held.odd_alike("Round x the heart") == []
    _, _, alike, lines = typed.settled({"opus": {"1-down": ("x 8?", "7")}}, {"1-down": ("x 8?", "7")})
    assert not lines and not alike


def test_a_lone_o_between_words_passes_only_as_two_readers_typed_it():
    import ocr_clues
    clue = "A camp defended by a ring o waggons."
    assert held.odd_alike(clue) == ["o"] and ocr_clues.suspect(clue, printed=["o"]) == []
    assert ocr_clues.suspect(clue) and held.odd_alike("Waggons in a ring o") == []


def test_a_letter_standing_alone_is_the_prints_only_in_words_seen_on_the_scan():
    import ocr_clues
    import source_rows
    clue = "Elegant way of expressing d \u2260 y"
    assert source_rows.seen_print(clue) and not source_rows.seen_print(clue + " t")
    typed_, filed = source_rows.PRINTED_LETTERS["listener-1189", "31-down"][:2]   # seen as typed, and as the file has it
    assert typed_ != filed and source_rows.seen_print(typed_) and source_rows.seen_print(filed)
    assert held.odd_alike(clue) == ["\u2260", "d", "y"] and ocr_clues.suspect(clue, printed=["\u2260", "d", "y"]) == []
    assert ocr_clues.suspect(clue)  # not without asPrinted
    assert held.odd_alike("Elegant way of saying d \u2260 y") == ["\u2260"]  # the letters are not taken
    _, _, alike, lines = typed.settled({"opus": {"26-across": (clue, "6")}}, {"26-across": ("ours", "6")}, one_reader=True)
    assert not lines and alike == {"26-across"}


def test_a_light_the_page_prints_no_clue_for_is_one_named_that_no_reader_typed():
    copy_ = {"entries": [{"number": 13, "direction": "across", "clue": {"text": "Out of order"}},
                         {"number": 16, "direction": "across", "clue": {"missing": True}}]}
    table = {"sundaytimes-1": {"16-across": "the list prints 13 then 19", "13-across": "not so"}}
    assert typed.unprinted_of("sundaytimes-1", copy_, {}, table) == {"16-across"}
    assert not typed.unprinted_of("sundaytimes-1", copy_, {"16-across": ("A clue", "8")}, table)
    assert not typed.unprinted_of("sundaytimes-2", copy_, {}, table)


def test_a_light_seen_printed_with_no_clue_is_one_where_our_words_there_are_printed_elsewhere():
    table = {"times-1": {"1-across": "the Across list starts at 9"}}

    def named(ours, clues):
        copy_ = {"entries": [{"number": 1, "direction": "across", "clue": {"text": ours}}]}
        return typed.unprinted_of("times-1", copy_, clues, table)
    down = {"1-down": ("Sailor\u2019s hat-hiding device", "5")}
    assert named("Sailor's hat-hiding device", down) == {"1-across"}
    assert named("hat-hiding device", down) == {"1-across"}
    assert not named("Sailor's cat-hiding device", down)  # no typed line's words: a clue may be there
    assert not named("device", down)  # too short to say whose
    with mock.patch.dict(typed.puzzle_write.PREAMBLE_ROWS, {"times-1": {"preamble": "1 ac. wrote 11 ac., which produces 26 dn."}}):
        assert named("11 ac, which produces 26 dn.", down) == {"1-across"}


def test_a_chain_label_lays_the_light_it_runs_on_into():
    reading = {"clues": {"32-across": {"text": "junk of ours"}}}
    laid = typed.listener_reading(reading, {"33-across": ("(33-32 rev.) The Fascist musical direction.", None)}, set())
    assert laid["clues"]["33-across"]["group"] == ["33-across", "32-across"]
    assert laid["clues"]["32-across"] == {"text": "See 33", "ours": True}
    assert typed.chained("33-across", "(32-33) Words") is None
    laid = typed.listener_reading({"clues": {}}, {"40-across": ("(40-42) Ave atque vale.", None)}, set())
    assert laid["clues"]["40-across"]["text"] == "Ave atque vale."


def test_a_label_s_tails_are_accounted_for_where_each_is_a_light_and_the_count_is_theirs():
    cells = {"20-down": 2, "44-down": 2, "27-down": 2}
    clues = {"20-down": ("(20, 44, 27) On a helter-skelter", "6")}
    laid = typed.listener_reading({"clues": {"27-down": {"text": ""}}}, clues, set(), cells)["clues"]
    assert laid["20-down"]["group"] == ["20-down", "44-down", "27-down"]
    assert laid["44-down"] == laid["27-down"] == {"text": "See 20D.", "ours": True}
    # a count that is not the group's cells: the tails are left
    assert set(typed.listener_reading({"clues": {}}, {"20-down": (clues["20-down"][0], "8")}, set(), cells)["clues"]) == {"20-down"}
    # no count to contradict the label, and no line for either further light: the print's link stands (listener-97)
    laid = typed.listener_reading({"clues": {}}, {"20-down": (clues["20-down"][0], None)}, set(), cells)["clues"]
    assert laid["20-down"]["group"] == ["20-down", "44-down", "27-down"] and laid["44-down"] == {"text": "See 20D.", "ours": True}
    lacks = {k: v for k, v in cells.items() if k != "27-down"}  # a number that is no light
    assert set(typed.listener_reading({"clues": {}}, clues, set(), lacks)["clues"]) == {"20-down"}


def test_a_label_s_bare_number_with_a_light_each_way_is_the_one_with_no_clue():
    cells = {"16-across": 6, "18-across": 4, "18-down": 4}
    clues = {"16-across": ("(16, 18) Not to be confused", "10"), "18-down": ("Its own", "4")}
    assert typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]["18-across"] == {"text": "See 16A.", "ours": True}
    del clues["18-down"]  # either could be meant
    assert set(typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]) == {"16-across"}


def test_a_linked_tail_without_text_points_at_its_head():
    cells = {"9-across": 3, "12-down": 4}
    own = {"9-across": {"text": "Two lights", "group": ["9-across", "12-down"]}, "12-down": {"text": ""}}
    got = typed.listener_reading({"clues": own}, {"9-across": ("Two lights.", None)}, set(), cells)["clues"]
    assert got["12-down"] == {"text": "See 9A.", "ours": True}
    # our pointer stands as read; other words of ours on the tail are no pointer's to write over
    clues = {"9-across": ("(9, 12) Two lights", "7")}
    for mine, want in (("See 9", "See 9"), ("Two lights", "See 9A."), ("Two lights and the next clue (6)", "See 9A."), ("Another clue", None)):
        laid = typed.listener_reading({"clues": {"12-down": {"text": mine}}}, clues, set(), cells)["clues"]
        assert (laid.get("12-down") or {}).get("text") == want


def test_with_no_count_a_label_stands_where_each_tail_is_typed_pointing_back():
    cells = {"35-down": 4, "43-across": 3}
    clues = {"35-down": ("(35-43) Dangerous corner", None), "43-across": ("See 35.", None)}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["35-down"] == {"text": "Dangerous corner", "enumeration": None, "group": ["35-down", "43-across"]}
    for said in ("See 34.", "See 35 and the rest of it"):  # not a pointer back at the head
        laid = typed.listener_reading({"clues": {}}, {**clues, "43-across": (said, None)}, set(), cells)["clues"]
        assert "group" not in laid["35-down"] and laid["35-down"]["text"] == clues["35-down"][0]


def test_a_hyphened_label_may_letter_its_numbers():
    cells = {"22-across": 4, "27-down": 3}
    clues = {"22-across": ("(22-27D) Peace to the whose thought", None), "27-down": ("See 22A.", None)}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["22-across"]["group"] == ["22-across", "27-down"] and laid["22-across"]["text"] == "Peace to the whose thought"


def test_a_told_group_s_silent_tail_points_at_its_head():
    clues = {"14-across": {"text": "Expensive address"}, "15-across": {"text": "See 6"}, "6-across": {"text": "Like a boy"}}
    typed.lay_told_groups(clues, [["14-across", "32-down"], ["6-across", "15-across"], ["9-down", "1-down"]])
    assert clues["14-across"]["group"] == ["14-across", "32-down"] and clues["32-down"] == {"text": "See 14A.", "ours": True}
    assert clues["15-across"] == {"text": "See 6"} and set(clues) == {"14-across", "32-down", "15-across", "6-across"}
    # the label that says the told group goes from its words; one that says another, or which way a light runs, stays
    for label, left in (("(13, 36) ", ""), ("(13, 37) ", "(13, 37) "), ("(13, 36B) ", "(13, 36B) ")):
        clues = {"13-across": {"text": f"{label}To entrap"}}
        typed.lay_told_groups(clues, [["13-across", "36-across"]])
        assert clues["13-across"] == {"text": f"{left}To entrap", "group": ["13-across", "36-across"]}, label


def test_a_partner_the_page_has_no_line_for_is_filed_with_no_pointer():
    clues = {"14-across": {"text": "Expensive address", "enumeration": "9"}, "15-across": {"text": "See 14A.", "ours": True}}
    typed.lay_told_groups(clues, [["14-across", "15-across"]], ["15-across"])
    assert clues["15-across"] == {"text": "", "noCluePrinted": True} and clues["14-across"]["group"] == ["14-across", "15-across"]
    # two chains may share it; without the word that nothing is printed for it, or beside a line typed for it, no
    chains = [["1-across", "4-down", "28-down"], ["19-down", "28-down", "4-down"]]
    shared, heads = ["4-down", "28-down"], {"1-across", "19-down"}
    assert typed.silent_partners(chains, shared, heads) is None
    assert "in two told groups" in typed.silent_partners(chains, [], heads)
    assert "typed one for ['4-down']" in typed.silent_partners(chains, shared, {*heads, "4-down"})
    assert "no told group" in typed.silent_partners(chains, ["5-down"], heads)
    assert "one head" in typed.silent_partners([chains[0], ["1-across", "2-down"]], [], heads)
    laid = {k: {"text": "Words"} for k in heads}
    typed.lay_told_groups(laid, chains, shared)
    assert [laid[k]["group"] for k in ("1-across", "19-down")] == chains
    groups = {g[0]: g for g in chains}
    assert typed.overlinked(groups, {}) == ["28-down", "4-down"] and typed.overlinked(groups, {}, shared) == []


def test_a_count_that_fills_its_light_and_the_one_pointing_back_links_them():
    cells = {"10-across": 7, "34-across": 3, "34-down": 3}
    clues = {"10-across": ("with twisted 34. Festival", "10"), "34-across": ("See 10 ac.", None)}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["10-across"]["group"] == ["10-across", "34-across"] and laid["34-across"]["text"] == "See 10 ac."
    for more in ({"10-across": ("Festival", "11")}, {"34-down": ("See 10", None)}, {"34-across": ("See 10 down", None)}):
        laid = typed.listener_reading({"clues": {}}, {**clues, **more}, set(), cells)["clues"]
        assert "group" not in laid["10-across"], more


def test_a_label_left_on_a_clue_that_links_nothing_is_a_lost_link():
    entry = {"number": 8, "direction": "down", "clue": {"text": "(8, 21D, 45D) Punic huts."}}
    typings = {r: {"8-down": ("(8, 21D, 45D) Punic huts.", None)} for r in ("a", "b")}
    assert "labels that link no light: ['8-down']" in typed.lost_print({"entries": [entry]}, typings, None)
    linked = {**entry, "group": ["8-down", "21-down", "45-down"]}
    assert "link no light" not in (typed.lost_print({"entries": [linked]}, typings, None) or "")
    for words in ("(8) Punic huts.", "(21, 45) Punic huts."):   # its own number, or other lights cited in the clue
        assert typed.lost_print({"entries": [{**entry, "clue": {"text": words}}]}, {r: {"8-down": (words, None)} for r in "ab"}, None) is None


def test_a_label_left_on_the_words_links_where_the_count_is_theirs():
    cells = {"40-across": 2, "36-across": 2, "34-down": 3, "25-down": 2}
    clues = {"40-across": ("(R) and 36 (R). He had a musical afternoon", "4"), "34-down": ("(34, 25 (R)) One of them", "5")}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    # an "(R)" the group cannot say keeps its label in the words (lost_print holds a puzzle that drops one)
    assert laid["40-across"]["group"] == ["40-across", "36-across"] and laid["40-across"]["text"] == clues["40-across"][0]
    assert laid["34-down"]["group"] == ["34-down", "25-down"] and laid["34-down"]["text"] == clues["34-down"][0]


def test_a_run_on_label_may_say_its_lights_direction():
    cells = {"1-across": 5, "21-across": 4, "21-down": 3, "13-down": 4, "6-down": 3, "6-across": 5}
    clues = {"1-across": ("& 21 across. Words of it", "9"), "13-down": ("& 6 down. More of it", "7")}
    assert typed.resolved_tails("1-across", clues, cells) == ["21-across"]
    assert typed.resolved_tails("13-down", clues, cells) == ["6-down"]
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["1-across"]["text"] == "Words of it" and laid["13-down"]["group"] == ["13-down", "6-down"]


def test_a_light_two_links_take_names_both_their_leaders():
    groups = {"8-down": ["8-down", "26-across"], "43-across": ["43-across", "26-across"]}
    assert puzzle_io.leaders_named("See 8D and 43A.") == 2 and puzzle_io.leaders_named("See 8D.") == 1
    assert puzzle_io.leaders_named("See 8 and a half") == 0
    assert typed.overlinked(groups, {"26-across": ("See 8D and 43A.", None)}) == []
    # Listener 3796 prints "or", each with its direction
    assert typed.overlinked(groups, {"26-across": ("See 8 down or 43 across", None)}) == []
    assert typed.overlinked(groups, {"26-across": ("See 8 down or 42 across", None)}) == ["26-across"]
    for said in ("See 8D.", "See 8D and 44A.", "See 8D or 43A.", ""):  # the line does not name both leaders
        assert typed.overlinked(groups, {"26-across": (said, None)}) == ["26-across"], said
    # a light heading its own link ends no other
    assert typed.overlinked({**groups, "26-across": ["26-across", "2-down"]},
                            {"26-across": ("See 8D and 43A.", None)}) == ["26-across"]


def test_two_typed_labels_may_end_on_one_light():
    # Listener 2852: "3, 7" and "12, 7", and 7 down points at both
    clues = {"3-across": ("(3, 7) First", "3,5"), "12-across": ("(12, 7) Second", "4,5"), "7-down": ("See 3 and 12.", None)}
    laid = typed.listener_reading({"clues": {}}, clues, set(), {"3-across": 3, "12-across": 4, "7-down": 5})["clues"]
    groups = {k: c["group"] for k, c in laid.items() if c.get("group")}
    assert groups == {"3-across": ["3-across", "7-down"], "12-across": ["12-across", "7-down"]}
    assert laid["3-across"]["text"] == "First" and laid["7-down"]["text"] == "See 3 and 12."
    assert typed.overlinked(groups, clues) == []
    del clues["7-down"]     # a page that prints no line for 7 says so under --told's "silent"
    assert typed.overlinked(groups, clues) == ["7-down"] and typed.overlinked(groups, clues, ["7-down"]) == []


def test_lights_past_the_last_printed_number_take_the_numbers_a_label_names():
    # Listener 348's shape: the last two lights across print no number (a bar under each row, so no light down)
    rows = ["bbb", "bbb", "..."]
    printed = {(0, 0): 1}
    clues = {"1-across": ("(1, 2, 3) Fish and fleas (8 words).", "")}
    on = typed.numbered_on([printed, printed], [rows, rows], clues)
    assert on == [{(0, 0): 1, (1, 0): 2, (2, 0): 3}] * 2
    cells = typed.typed_cells([rows, rows], on)
    assert typed.label_groups(clues, cells)[1] == {"1-across": ["1-across", "2-across", "3-across"]}
    # a label misread (a number skipped, or one light too few), and readers who differ, number nothing
    for text in ("(1, 2, 4) Fish.", "(1, 2) Fish.", "Fish."):
        assert typed.numbered_on([printed] * 2, [rows, rows], {"1-across": (text, "")}) == [printed] * 2, text
    assert typed.numbered_on([printed, {(1, 0): 1}], [rows, rows], clues) == [printed, {(1, 0): 1}]
    past = {(1, 0): 1}  # a light before the last printed number has none: a number was missed
    assert typed.numbered_on([past] * 2, [rows, rows], clues) == [past] * 2
    # the two rows with no bar between them, as under one square of 348's: runs of two with no number and no clue
    open_rows = ["bbb", "...", "..."]
    assert typed.numbered_on([printed] * 2, [open_rows, open_rows], clues) == on


def test_our_reading_may_set_a_labels_clue_at_its_further_light_too():
    # Listener 348: the label "(49), (54), (55)", our reading's clue at 49 and at 54 and "See 54" at 55
    clue = "Fish and fleas (8 words)."
    typed_as, cells = {"1-across": (f"(1, 2, 3) {clue}", None)}, {"1-across": 3, "2-across": 3, "3-across": 3}

    def laid(second, third):
        own = {"1-across": {"text": clue, "group": ["1-across", "2-across"]},
               "2-across": {"text": second, "group": ["2-across", "3-across"]}, "3-across": {"text": third}}
        return typed.listener_reading({"clues": own}, typed_as, set(), cells)["clues"]
    got = laid(clue, "See 2")
    assert got["1-across"]["text"] == clue and got["1-across"]["group"] == ["1-across", "2-across", "3-across"]
    assert [got[k]["text"] for k in ("2-across", "3-across")] == ["See 1A.", "See 1A."]
    # words of a further light's own are another reading of the page: no link
    for other in (("Cheese.", "See 2"), (clue, "Cheese."), (clue, "See 9")):
        assert not laid(*other)["1-across"].get("group"), other


def test_a_pointer_may_bracket_the_number_it_cites():
    clues = {"1-across": ("(1, 16, 30) A further grief (4 words).", ""), "16-down": ("See (1) across.", ""),
             "30-across": ("See (1) across.", "")}
    cells = dict.fromkeys(clues, 5)
    assert typed.label_groups(clues, cells)[1] == {"1-across": ["1-across", "16-down", "30-across"]}
    clues["16-down"] = ("See (2) across.", "")
    assert not typed.label_groups(clues, cells)[1]


def test_a_preamble_writing_the_perimeter_leaves_its_lights_unclued():
    rows = ["...", "...", "..."]
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
    says = "A quotation runs round the perimeter."
    to_usual, blank, why = typed.printed_lights(rows, numbers, ["4-across", "2-down"], says, [says, says])
    assert why is None and sorted(blank) == ["1-across", "1-down", "3-down", "5-across"], (blank, why)
    runs = "An apt perimeter quotation runs from cell 3 to cell 1."  # No 3899's words
    round_it = "The code-square forms the next ten words (in perimeter reading clockwise from square 1) of a quotation."
    for text in (runs, round_it):
        assert sorted(typed.printed_lights(rows, numbers, ["4-across", "2-down"], text, [text, text])[1]) == sorted(blank)
    for preamble, keys in (("The perimeter is shaded.", ["4-across", "2-down"]),
                           ("Highlight the perimeter quotation.", ["4-across", "2-down"]),
                           (says, ["1-across", "4-across", "2-down"])):  # a perimeter light is clued: not all are unsaid
        assert typed.printed_lights(rows, numbers, keys, preamble, [preamble, preamble])[2], (preamble, keys)


def test_only_alternate_entries_clued_accounts_for_every_other_light():
    rows = ["...", "...", "..."]
    says = "Only alternate grid entries are clued. One unclued entry is a thematic word."
    numbers, clued = {(0, 0): 1, (0, 2): 2, (2, 0): 3}, ["1-across", "3-across", "1-down", "2-down"]
    _, blank, why = typed.printed_lights(rows, numbers, clued, says, [says, says])
    assert why is None and sorted(blank) == ["2-down", "4-across"], (blank, why)
    without = "One unclued entry is a thematic word."
    second = {(0, 0): 1, (0, 2): 2, (1, 0): 3}  # the second row clued and the third not: not every other light
    for nums, said in ((numbers, [without, without, without]), (numbers, [says, says, without]), (second, [says] * 3)):
        assert "the preamble counts" in str(typed.printed_lights(rows, nums, clued, said[2], said[:2])[2]), (nums, said)


def test_numbers_inside_their_lights_only_where_answers_start_in_the_numbered_cell():
    import puzzle_integrity
    rows = ["...", "...", "..."]
    numbers = {(0, 0): 1, (0, 1): 2, (1, 1): 3, (1, 2): 4, (2, 0): 5}
    clued = ["1-across", "3-across", "5-across", "1-down", "2-down", "4-down"]
    says = "Two answers are jumbled before entry, starting in the numbered cell."
    to_usual, blank, why = typed.printed_lights(rows, numbers, clued, says, [says, says])
    assert why is None and blank == [] and to_usual["3-across"] == "4-across" and to_usual["4-down"] == "3-down", why
    assert "does not start" in typed.printed_lights(rows, numbers, clued, "Solve.", [says, says])[2]
    both = {**numbers, (1, 0): 3, (1, 1): 4, (1, 2): 5, (2, 0): 6}  # 3 and 4 across in one row
    assert "does not start" in typed.printed_lights(
        rows, both, ["1-across", "3-across", "4-across", "1-down", "2-down", "5-down"], says, [says, says])[2]
    puzzle = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3}, "bars": rows, "preamble": says, "entries": [
        {"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": 3, "position": {"x": x, "y": y},
         "clue": {"text": k}, "solution": None}
        for k, (y, x) in (("1-across", (0, 0)), ("4-across", (1, 0)), ("5-across", (2, 0)),
                          ("1-down", (0, 0)), ("2-down", (0, 1)), ("3-down", (0, 2)))]}
    typed.numbered_as_printed(puzzle, rows, to_usual, blank, numbers)
    assert puzzle["numbersInside"] is True and puzzle["squareLabels"] == [["1", "2", ""], ["", "3", "4"], ["5", "", ""]]

    def faults(p):
        flags = []
        puzzle_integrity.check_numbering(p, flags)
        puzzle_integrity.check_paths(p, flags)
        return flags
    assert not faults(puzzle), faults(puzzle)
    swapped = copy.deepcopy(puzzle)
    for e in swapped["entries"]:
        if e["direction"] == "across" and e["number"] in (3, 5):
            e["number"] = 8 - e["number"]
    plain = {k: v for k, v in puzzle.items() if k != "numbersInside"}
    for wrong in (swapped, plain, {**puzzle, "preamble": "Solve."},
                  {k: v for k, v in puzzle.items() if k != "squareLabels"}):
        assert faults(wrong), wrong


def test_a_diagonals_number_in_a_square_that_starts_no_light():
    """A printed number no light starts at is taken only where the preamble names a diagonal by it, and the puzzle then
    files every printed number in its square."""
    import puzzle_integrity
    rows = ["...", "...", "..."]
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (1, 1): 5, (2, 0): 6}
    clued = ["1-across", "4-across", "6-across", "1-down", "2-down", "3-down"]
    says = "The diagonals 1-5 and 3-6 form a phrase."
    to_usual, blank, why = typed.printed_lights(rows, numbers, clued, says, [says, says])
    assert why is None and blank == [], why
    # named with no diagonal, in no chain, in another sentence, beside a number the page does not print, or not at all
    for preamble in ("", "Solve 1-5.", "The diagonals are a phrase. Lights 1-5 are odd.", "Diagonal 5 is a word.",
                     "The diagonals 5-9 form a phrase.", "The diagonals 1-3 form a phrase (5-4)."):
        assert "no clue starts at: [5]" in str(typed.printed_lights(rows, numbers, clued, preamble, [preamble] * 2)[2]), preamble
    entries = [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": 3,
                "position": {"x": x, "y": y}, "clue": {"text": k}, "solution": None}
               for k, (y, x) in (("1-across", (0, 0)), ("4-across", (1, 0)), ("5-across", (2, 0)),
                                 ("1-down", (0, 0)), ("2-down", (0, 1)), ("3-down", (0, 2)))]
    puzzle = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3}, "bars": rows, "entries": entries,
              "preamble": says}
    typed.numbered_as_printed(puzzle, rows, to_usual, blank, numbers)
    assert puzzle["squareLabels"] == [["1", "2", "3"], ["4", "5", ""], ["6", "", ""]]
    assert [e["number"] for e in puzzle["entries"]] == [1, 4, 6, 1, 2, 3]
    for check in (puzzle_integrity.check_numbering, puzzle_integrity.check_paths):
        flags = []
        check(puzzle, flags)
        assert not flags, flags
    for wrong in ({**puzzle, "preamble": "Solve."}, {**puzzle, "squareLabels": [["1", "2", "3"], ["4", "7", ""], ["6", "", ""]]}):
        flags = []
        puzzle_integrity.check_paths(wrong, flags)
        assert flags, wrong
    flags = []
    puzzle_integrity.check_numbering({**puzzle, "squareLabels": [["1", "2", "3"], ["7", "5", ""], ["6", "", ""]]}, flags)
    assert flags


def test_a_run_of_two_with_no_number_and_no_clue_is_a_light_only_where_counted():
    # the second row is two squares and one: no number is printed at them, and both are crossed by clued lights
    grid = ["...", ".r.", "..."]
    at = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (2, 0): 4}
    keys = ["1-across", "4-across", "1-down", "2-down", "3-down"]
    run = [("across", ((1, 0), (1, 1)))]
    assert typed.idle_twos(grid, at, keys, ["Solve."]) == run
    for preambles in ([], [""], ["Solve.", "Two lights are unclued."], ["Some lights have no clues."],
                      ["The other lights are not numbered."], ["The four unnumbered lights are a set."]):
        assert typed.idle_twos(grid, at, keys, preambles) == [], preambles
    # both readers noted that the page prints no preamble: there are no words to allow a bare light
    assert typed.idle_twos(grid, at, keys, [""], none=True) == run
    # beside a light the page numbers and gives no clue it is still none (No 112: the runs filed were then written over)
    unclued = [k for k in keys if k != "2-down"]
    assert typed.idle_twos(grid, at, unclued, ["Solve."]) == run
    # a square of it in no clued or numbered light, or a number printed at it: it stays a light
    assert typed.idle_twos(grid, {c: n for c, n in at.items() if n != 2}, unclued, ["Solve."]) == []
    assert typed.idle_twos(grid, {**at, (1, 0): 4, (2, 0): 5}, ["1-across", "5-across", *keys[2:]], ["Solve."]) == []
    says = "Some lights are unclued."
    # kept as a light, it is one with no clue: the numbers run without a gap, so none can be printed for it
    assert typed.printed_lights(grid, at, keys, says, [says, says])[1:] == (["4-across"], None)
    counted = "The one unclued light is a word."
    assert typed.printed_lights(grid, at, keys, counted, [counted, counted])[2] is None


def test_a_run_of_two_a_person_saw_with_no_clue_is_a_light():
    # two runs of two with no clue, one numbered (5 across) and one not; 5 has its row of what was seen
    grid = ["...", ".r.", "...", ".r.", "..."]
    at = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (2, 0): 4, (3, 0): 5, (4, 0): 6}
    keys = ["1-across", "4-across", "6-across", "1-down", "2-down", "3-down"]
    unnumbered, numbered = ("across", ((1, 0), (1, 1))), ("across", ((3, 0), (3, 1)))
    assert typed.idle_twos(grid, at, keys, ["Solve."]) == [unnumbered, numbered]
    assert typed.idle_twos(grid, at, keys, ["Solve."], rowed={"5-across": (4, 6)}) == [unnumbered]


def test_a_numbered_run_of_two_that_another_clue_cites_is_a_light():
    # the grid of the test above: 5's run of two has no clue, and No 184 prints "With 14, reaping-month" of such a one
    grid = ["...", ".r.", "...", ".r.", "..."]
    at = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (2, 0): 4, (3, 0): 5, (4, 0): 6}
    keys = ["1-across", "4-across", "6-across", "1-down", "2-down", "3-down"]
    unnumbered, numbered = ("across", ((1, 0), (1, 1))), ("across", ((3, 0), (3, 1)))
    cites = {"6-across": "With 5, reaping-month."}
    assert typed.idle_twos(grid, at, keys, ["Solve."], texts=[cites, cites]) == [unnumbered]
    readers = {"readers": {n: (set(keys), {}) for n in "ab"}, "texts": [cites, cites]}
    shut = __import__("reconstruct_grid").shut(grid, {unnumbered})
    to_usual, blank, why = typed.printed_lights(shut, at, keys, "Solve.", ["Solve."] * 2, readers)
    assert why is None and to_usual["5-across"] in blank
    # cited by one reader's clue, by none, or said to have a clue of its own ("See 5"): refused, as a clue may be lost
    for texts in ([cites], [cites, {"6-across": "With S, reaping-month."}], [{}, {}], [{**cites, "3-down": "See 5."}] * 2):
        assert typed.idle_twos(grid, at, keys, ["Solve."], texts=texts) == [unnumbered, numbered], texts
    # where a clue is typed at the number, "5" may be that light: here 5 down
    barred = ["...", ".r.", "b..", ".r.", "..."]
    both = [*keys, "5-down"]
    assert typed.idle_twos(barred, at, both, ["Solve."], texts=[cites, cites]) == [unnumbered, numbered]
    # but not where every reading's clue says which it means (No 118's "Mixed with 19 Down", where 19 across has a clue)
    told = {"6-across": "Mixed with 5 Across, similar to 3."}
    assert typed.idle_twos(barred, at, both, ["Solve."], texts=[told, told]) == [unnumbered]
    shut = __import__("reconstruct_grid").shut(barred, {unnumbered})
    readers = {"readers": {n: (set(both), {}) for n in "ab"}, "texts": [told, told]}
    to_usual, blank, why = typed.printed_lights(shut, at, both, "Solve.", ["Solve."] * 2, readers)
    assert why is None and to_usual["5-across"] in blank
    # a longer light so named beside a clued one is a clue both readers lost, for all the page says: 1 across here
    lost = [k for k in [*both, "5-across"] if k != "1-across"]
    told_1 = {"6-across": "Mixed with 1 Across, similar to 3."}
    readers = {"readers": {n: (set(lost), {}) for n in "ab"}, "texts": [told_1, told_1]}
    assert typed.printed_lights(shut, at, lost, "Solve.", ["Solve."] * 2, readers)[2]
    for other in ("Mixed with 5 Down, similar to 3.", "Mixed with 5 a month."):
        said = {"6-across": other}
        assert typed.idle_twos(barred, at, both, ["Solve."], texts=[said, said]) == [unnumbered, numbered], other
    assert typed.idle_twos(barred, at, both, ["Solve."], texts=[told, cites]) == [unnumbered, numbered]


def test_lights_a_preamble_names_one_by_one_in_its_prose_have_no_clue():
    grid = ["....", "....", "....", "...."]
    at = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (1, 0): 5, (2, 0): 6, (3, 0): 7}
    keys = ["1-across", "1-down", "2-down", "6-across", "7-across"]     # 3 down, 4 down and 5 across are left

    def why(said, clued=keys, readers=None):
        return typed.printed_lights(grid, at, clued, said, readers or [said, said])[2]

    for said in ("4 wrote a letter to 3 about 5. The Chambers Dictionary (2011) is the primary reference.",
                 "PROEM. The 3D and the 5, the 4U.", "The unclued lights form a chain: 3, 5, 4."):
        assert why(said) is None, said
    for said in ("4 wrote a letter to 3.",                                  # 5 across is not named: its clue may be lost
                 "4 wrote a letter to 3 about 5 and 6.",                    # 6 has a clue: lights are not named for having none
                 "4 wrote a letter to 3 about 5A, 3 and 9.",                # no light of the grid
                 "4 wrote a letter to 3 about 5 down.",                     # not the light that is left
                 "The clues to 3, 4 and 5 are printed apart.",
                 "The chain runs 3, A, 5, B, 4, C. Clues (A-C) are given for the words between.",   # typed by nobody: lost
                 "4, 3 and 5 are all of a kind. Each clue to these contains a misprint.",
                 "Solvers should look for 3, then 4; some lights are unclued. 5 is a clue to them."):
        assert "no clue starts at" in why(said), said
    told = "4 wrote a letter to 3 about 5."
    assert why(told, readers=[told, "4 wrote a letter to 3 about S."])      # every reading names them
    assert why(told, readers=[told])
    assert why("4 wrote a letter to 3.", [*keys, "5-across"])               # two are too few
    assert typed.told_in_prose("The 1 and the 2 and 3.", {"1-across", "1-down", "2-down", "3-down"}) == set()  # which 1?


def test_a_number_the_settled_grid_calls_lone_starts_no_light():
    grid = ["...", ".r.", "..."]
    at = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 2): 4, (2, 0): 5}  # 4 stands in a square where no light starts
    keys = ["1-across", "5-across", "1-down", "2-down", "3-down"]
    says = "Some lights are unclued."
    assert "no clue starts at: [4]" in typed.printed_lights(grid, at, keys, says, [says, says])[2]
    assert typed.printed_lights(grid, at, keys, says, [says, says], {"lone": {4}, "seen": {}, "readers": {},
                                "own": set(), "preambles": [says, says], "preamble": says})[2] is None


def test_a_preamble_that_says_the_count_is_not_the_lights_waives_it():
    import source_rows
    said = ["The required number of letters, as indicated in brackets after each clue, exceeds the number of squares.",
            "The number after each clue represents the number of letters in the light before omission of the letters.",
            "The clue leads to an intermediate word having the number of letters shown in brackets.",
            "Each clue leads to two words, say A and B, of the number of letters shown.",
            "Figures in brackets after the clues give the alphabetical sum (A = 1) of the rejected term.",
            "Three consecutive letters, always the same three letters, are omitted from every light."]
    assert all(source_rows.counts_waived({"preamble": p}) for p in said)
    assert not source_rows.counts_waived({"preamble": "The number of letters shown is that of the light."})
    assert not source_rows.counts_waived({"preamble": "Punctuation is omitted from some clues."})


def test_lights_that_are_not_clued_are_said_unclued():
    assert typed.SAYS_UNCLUED.search("Ten lights are the names of nine of a kind, and are not clued but can be seen.")
    assert typed.SAYS_UNCLUED.search("One light is not clued.")
    assert not typed.SAYS_UNCLUED.search("The definition is not always clued first.")


def test_our_reader_s_grid_less_a_narrower_foot_tries_the_typed_one():
    body, foot = [".b..", "...r", "...."], ["#..#", "#..#"]
    def ours(rows):
        return [{"grid": {"rows": rows}, "fit": {"printed": [[0, 0, 1], [1, 1, 3]]}}]
    at = {(0, 0): 1, (1, 1): 3}
    assert typed.unlike_ours(ours(body), [*body, *foot], at) == ([[0, 0, 1], [1, 1, 3]], None)
    head = {(y + 2, x): n for (y, x), n in at.items()}
    assert typed.unlike_ours(ours(body), [*foot, *body], head) == ([[2, 0, 1], [3, 1, 3]], None)
    assert "does not number" in typed.unlike_ours(ours(body), [*body, *foot], {**at, (1, 1): 4})[1]
    for wrong in ([".b..", "....", "...."], body[:2]):     # another bar, a row of the full width missed
        assert "our reader's grid is" in typed.unlike_ours(ours(wrong), [*body, *foot], at)[1]
    assert "our reader's grid is" in typed.unlike_ours(ours(body), [*body, "#..."], at)[1]


def test_examples_in_capitals_are_no_prize_notice():
    """Listener 3083: EDITOR is one of four words with letters in common."""
    said = "Each rung is a word with five letters in common with its neighbours (e.g. DISTIL, LISTED, STRIDE, EDITOR, etc). All clues are normal."
    assert not typed.loose_notice(said)
    for notice in (said + " Send entries to the Editor by the closing date.", "Solutions to THE EDITOR, THE TIMES, LONDON. All clues are normal.",
                   said.replace("(e.g. DISTIL, LISTED, STRIDE, EDITOR, etc)", "(e.g. by post to the EDITOR)")):
        assert typed.loose_notice(notice), notice


def test_a_slash_the_preamble_explains_is_no_paragraph_mark():
    """Listener 3619: '; / means "divided by"'."""
    sign = 'The sign ^ means "to the power of"; / means "divided by".'
    assert not typed.PARAGRAPH_MARK.search(sign)
    assert typed.PARAGRAPH_MARK.sub(" ", "Clues are normal. / Solvers must shade it.") == "Clues are normal. Solvers must shade it."


#: Listener 3203's words.
BRACKETS_COUNT = ("Across clues by row I-X consist of clues to one or more answers (in entry order, run together but not "
                  "overlapping) as indicated by the bracketed numbers.")


def test_a_bracketed_number_the_preamble_calls_a_count_of_answers_is_no_length():
    lines = [{"label": "I", "clue": {"text": "Wine turned heavy", "enumeration": "3"}}, {"label": "II", "clue": {"text": "Bare"}}]
    for said in (BRACKETS_COUNT, "The number in brackets is the number of answers.", "Bracketed figures show how many words each clue gives."):
        assert [line["clue"] for line in typed.counting_answers(lines, said)] == [{"text": "Wine turned heavy (3)"}, {"text": "Bare"}], said
    for said in ("", "Bracketed numbers are the lengths of the answers.", "Each clue leads to one or more answers. Lengths are shown."):
        assert typed.counting_answers(lines, said) is lines, said
    assert lines[0]["clue"]["enumeration"] == "3"


def test_lines_labelled_as_the_rows_are_each_go_to_the_one_light_of_their_row():
    def page(names=("I", "II"), at=(0, 2)):
        return {"entries": [{"number": n, "direction": "across", "position": {"x": 0, "y": y}, "clue": {"lines": []}} for n, y in enumerate(at, 1)],
                "offGrid": [{"label": name, "clue": {"text": "A clue"}} for name in names]}
    edges = {"left": {"labels": ["I", "", "II"]}}
    good = page()
    assert typed.lines_by_edge(good, edges) is None and [line["among"] for line in good["offGrid"]] == [["1-across"], ["2-across"]]
    for plain in (page(names=("a", "b")), page(names=("", ""))):     # not the page's row labels: which light is not said
        assert typed.lines_by_edge(plain, edges) is None and not any("among" in line for line in plain["offGrid"])
    assert typed.lines_by_edge(page(), {}) is None
    for wrong in (page(names=("I", "I")), page(names=("I", "III")), page(at=(0, 1)), page(at=(0, 0)), page(at=(0, 2, 2)), page(names=("I",))):
        assert typed.lines_by_edge(wrong, edges), wrong
    assert "both" in typed.lines_by_edge(page(), {**edges, "top": {"labels": ["I", "II"]}})


def test_a_told_barred_grid_leaves_its_unnumbered_runs_of_two():
    import file_gale_listener as fgl
    rows = ["....", ".r..", "....", "...."]
    # the print numbers neither run of two of the second row, so the third row's light is 5
    ours = [{"grid": {"rows": rows}, "fit": {"rows": rows, "printed": [[2, 0, 5], [3, 0, 6]]}}]
    assert "does not number" in typed.told_grids(fgl, ours, {"rows": rows})[2]
    runs = [{"x": 0, "y": 1, "direction": "across"}, {"x": 2, "y": 1, "direction": "across"}]
    found, lit, why = typed.told_grids(fgl, ours, {"rows": rows, "unnumbered": runs})
    assert not why and lit == ["....", "rrr.", "....", "...."] and found[0]["fit"]["rows"] == lit
    page, shut, why = fgl.page_bars(found[0]["grid"], lit)
    assert not why and page == rows and sorted(cells[0] for _, cells in shut) == [(1, 0), (1, 2)]
    # one run left numbered does not fit the numbers read, and what is no run of two is not taken for one
    assert "does not number" in typed.told_grids(fgl, ours, {"rows": rows, "unnumbered": runs[:1]})[2]
    four = {"x": 0, "y": 0, "direction": "across"}
    assert "no whole run" in typed.told_grids(fgl, ours, {"rows": rows, "unnumbered": [*runs, four]})[2]


def test_a_number_the_diagram_misplaces_goes_by_its_two_rows(monkeypatch):
    import file_gale_listener as fgl
    rows = ["....", "....", "...."]  # 1 to 4 along the top, 5 and 6 at the left: the print has 5 one square to the right
    ours, meant = [[0, 0, 1], [1, 1, 5], [2, 0, 6]], [[0, 0, 1], [1, 0, 5], [2, 0, 6]]
    left, moved = {("listener-1", "r2c1"): (None, 5, "seen")}, {("listener-1", "r2c2"): (5, None, "seen")}

    def told(printed, table, pid="listener-1"):
        monkeypatch.setattr(source_rows, "DIAGRAM_NUMBER_WRONG", table)
        return typed.told_grids(fgl, [{"grid": {"rows": rows}, "fit": {"rows": rows, "printed": printed}}], {"rows": rows}, pid=pid)
    found, lit, why = told(ours, {**left, **moved})
    assert not why and lit == rows and found, why
    assert not told(meant, {})[2]
    # no row, a row of another puzzle, or the number still standing where no light starts
    assert "does not number" in told(ours, {})[2]
    assert "does not number" in told(ours, {**left, **moved}, "listener-2")[2]
    assert "does not number" in told(ours, left)[2]
    # a row that is not what our reader read there, or not what the bars number, and another number out of its place
    assert "diagram_number_wrong" in told(meant, {**left, **moved})[2]
    assert "diagram_number_wrong" in told(ours, {**moved, ("listener-1", "r2c1"): (None, 7, "seen")})[2]
    assert "does not number" in told([*ours[:2], [2, 1, 6]], {**left, **moved})[2]


def test_a_table_beside_the_preamble_reads_its_dashes_alike():
    def table(cell):
        return {"after": "is recommended.", "rows": [["C", cell], ["S", "Shark-fin"]]}
    em, en = table("Ducktailburger \u2014 hmm!"), table("Ducktailburger \u2013 hmm!")
    values, why = typed.shape_values({"preambleTable": [em, en]})
    assert why is None and values == typed.shape_values({"preambleTable": [en, en]})[0], (values, why)
    for other in (table("Ducktailburger-hmm!"), table("Ducktailburger hmm!"), table("Ducktailburgers \u2014 hmm!")):
        assert typed.shape_values({"preambleTable": [em, other]})[1].startswith("held"), other
    assert typed.shape_values({"preambleTable": [em]})[1].startswith("held")


def test_a_told_grids_longer_unnumbered_run_is_a_light_left_unclued():
    import file_gale_listener as fgl
    rows = ["....", "....", "....", "...."]
    # the second row has no number at its first square, so the third row's light is 5
    ours = [{"grid": {"rows": rows}, "fit": {"rows": rows, "printed": [[2, 0, 5], [3, 0, 6]]}}]
    run = {"x": 0, "y": 1, "direction": "across", "length": 4}
    assert "does not number" in typed.told_grids(fgl, ours, {"rows": rows})[2]
    for key in ("unnumbered", "unnumberedRuns"):
        found, lit, why = typed.told_grids(fgl, ours, {"rows": rows, key: [run]})
        assert not why and lit == ["....", "rrr.", "....", "...."] and found[0]["fit"]["rows"] == lit, (key, why)
        assert found[0]["grid"]["unnumbered"] == [("across", ((1, 0), (1, 1), (1, 2), (1, 3)))]
    for wrong in ({**run, "length": 3}, {**run, "length": 5}, {k: v for k, v in run.items() if k != "length"}):
        for key in ("unnumbered", "unnumberedRuns") if "length" in wrong else ("unnumbered",):
            assert "no whole run" in typed.told_grids(fgl, ours, {"rows": rows, key: [wrong]})[2], (key, wrong)
    # a light starts at its first square: the first row's 1 across, and the number there the down light's
    top = {**run, "y": 0}
    assert "numbered cell" in typed.told_grids(fgl, [{"grid": {"rows": rows}, "fit": {
        "rows": rows, "printed": [[2, 0, 6]]}}], {"rows": rows, "unnumbered": [top]})[2]
    # a number our reader read there: no light left unnumbered starts where it is
    read = [{"grid": {"rows": rows}, "fit": {"rows": rows, "printed": [[1, 0, 5], [2, 0, 6]]}}]
    assert "does not number" in typed.told_grids(fgl, read, {"rows": rows, "unnumbered": [run]})[2]


def test_the_preambles_count_of_unclued_lights_takes_in_the_unnumbered_runs():
    assert typed.miscounted("The two unclued lights are a pair.", ["across", "down"]) is None
    assert typed.miscounted("The three unclued lights are a set.", ["across", "down"])
    assert typed.miscounted("Two unclued across lights.", ["across", "down"])
    assert typed.miscounted("Some lights are unclued.", ["across"]) is None
    said = "The two unclued lights are a pair."
    lines = set(LIST)
    page = {"preamble": said, "preambles": [said, said], "seen": {"3-down": (2, None)}, "own": set(), "runs": ["across"],
            "readers": {"a": (lines, True), "b": (lines, {"3-down"})}}
    assert typed.unclued_listed(page) == ({"3-down"}, None)
    assert "counts" in typed.unclued_listed({**page, "runs": []})[1]


def test_with_no_count_a_label_stands_where_our_group_names_the_same_lights():
    cells = {"6-down": 3, "30-down": 2, "4-down": 2, "32-down": 3}
    own = {"6-down": {"text": "Tne pains", "group": ["6-down", "30-down"]}, "30-down": {"text": "See 6"},
           "4-down": {"text": "Homon", "group": ["4-down", "32-down"]}, "32-down": {"text": ""}}
    clues = {"6-down": ("(6, 30) The pains and plagues", None), "4-down": ("(4-32-s) Homonym of a physicist", None)}
    laid = typed.listener_reading({"clues": own}, clues, set(), cells)["clues"]
    assert laid["6-down"] == {"text": "The pains and plagues", "enumeration": None, "group": ["6-down", "30-down"]}
    assert laid["30-down"] == {"text": "See 6", "ours": True}
    # a hyphened label names its lights and stays in the text
    assert laid["4-down"]["text"] == clues["4-down"][0] and laid["4-down"]["group"] == ["4-down", "32-down"]
    assert laid["32-down"] == {"text": "See 4D.", "ours": True}
    # ours names other lights of the grid
    other = typed.listener_reading({"clues": {"6-down": {"text": "Tne", "group": ["6-down", "30-down", "4-down"]}}},
                                   clues, set(), cells)["clues"]
    assert "30-down" not in other and "group" not in other["6-down"]
    # a link of ours naming a light the grid does not have is misread: the page's typing stands for it
    misread = typed.listener_reading({"clues": {"6-down": {"text": "Tne", "group": ["6-down", "31-down"]}}},
                                     clues, set(), cells)["clues"]
    assert misread["6-down"]["group"] == ["6-down", "30-down"] and "31-down" not in misread
    # ours links nothing (its reader lost the head): the label both typings set says it (listener-97)
    lost = typed.listener_reading({"clues": {"6-down": {"text": "Tne"}}}, clues, set(), cells)["clues"]
    assert lost["6-down"]["group"] == ["6-down", "30-down"] and lost["30-down"] == {"text": "See 6D.", "ours": True}


def test_a_count_printed_with_stops_or_spaces_is_read_as_printed():
    (path := Path(tempfile.mkdtemp()) / "t.txt").write_text("A 1 Crayon. (6. 5)\nA 5 Thirdly? (5 2,6)\nD 2 Seen. (4, hyphen, 4)\n", encoding="utf-8")
    clues, why = held.typed_clues([path])
    assert why is None
    assert clues["1-across"] == ("Crayon.", "6.5")
    assert clues["5-across"] == ("Thirdly?", "5 2,6")
    assert held.worded_total(clues["2-down"][0]) == 8


def test_a_page_refused_for_no_grid_is_checked_afresh():
    was = {"refused": "the ink under the title is 34x16, not a grid"}
    assert typed.unjudged("e", was, "", {"leaf": 1})
    assert not typed.unjudged("e", {"refused": "No 5 is already filed"}, "", {"leaf": 1})


def test_linked_form_sets_a_bracketed_label_as_the_canberra_filer_reads_it():
    assert typed.linked_form("2-down", "(2, 3) Be scrupulous") == ", 3 Be scrupulous"
    assert typed.linked_form("7-across", "(7, 8, 4D) Be") == ", 8, 4 down Be"
    # no label of its own: the words stay
    assert typed.linked_form("5-across", "(2, 3) Be") == "(2, 3) Be"
    # what the build then drops from the head's words
    assert typed.LINKED_NUMBERS.sub("", ", 8, 4 down Be") == "Be"


def misprinted(rows):
    """The clues of a told grid with one count printed wrong, and the grid with its proof."""
    import reconstruct_grid as rg
    lit = rg.light_cells(rows)
    clues = {f"{n}-{d}": {"text": f"clue {n} {d}", "enumeration": str(len(c))} for (n, d), c in lit.items()}
    clues["1-across"]["enumeration"] = "5"
    return clues, {"rows": rows, "misprint": {
        "light": "1-across", "printed": "5", "counts": ["5", "5"], "typed": rows, "measured": rows, "answer": "ABCD",
        "crossings": {"1-down": "AXYZ"[:len(lit[1, "down"])], "3-down": "CXYZ"[:len(lit[3, "down"])]},
        "numbers": {str(n): list(c[0]) for (n, _), c in lit.items()}, "looked": "a test"}}


def test_a_misprinted_count_stands_on_its_whole_proof_and_nothing_less():
    clues, told = misprinted(["....", ".b..", "....", "...."])
    assert not settled_grid.half_turned(told["rows"])
    assert typed.misprint_proven(told, clues) == ({"1-across": 4}, None)
    light, (printed, cells, why) = typed.misprint_row(told, {"1-across": 4}, clues)
    assert (light, printed, cells) == ("1-across", "5", "4") and "which ABCD fills" in why
    read, was = typed.meant_counts("listener-0", clues, None, {"1-across": 4})
    assert read["1-across"]["enumeration"] == "4" and was == {"1-across": "5"}

    def proof(**kw):
        return typed.misprint_proven({**told, "misprint": {**told["misprint"], **kw}}, clues)[0]
    for key in typed.MISPRINT_PROOF:
        less = {k: v for k, v in told["misprint"].items() if k != key}
        assert typed.misprint_proven({**told, "misprint": less}, clues)[0] is None, key
    for key, bad in (("typed", ["...."] * 4), ("measured", ["...."] * 4), ("counts", ["5"]), ("counts", ["5", "4"]),
                     ("looked", " "), ("numbers", {"1": [0, 0]}), ("answer", ""), ("answer", "ABCDE"), ("answer", "ABXD"),
                     ("crossings", {}), ("crossings", {"1-down": "AXYZ"}), ("crossings", {"1-down": "AXYZ", "3-down": "BXYZ"}),
                     ("crossings", {"1-down": "AXYZ", "1-across": "ABCD"})):
        assert proof(**{key: bad}) is None, key
    assert "not the one count" in typed.misprint_proven(told, {**clues, "3-down": {"text": "x", "enumeration": "9"}})[1]
    assert "no count for" in typed.misprint_proven(told, {**clues, "3-down": {"text": "x"}})[1]


def test_a_count_that_leaves_open_how_many_words_is_read_as_its_total():
    for text in ("Sing it? (8, one word or two)", "Sing it? (8, one or two words)", "Sing it? (8, two words or one)",
                 "Sing it? (8, one word)"):
        assert held.worded_total(text) == 8, text
    assert held.worded_total("Sing it? (8, one way or another)") is None
    clues, told = misprinted(["....", ".b..", "....", "...."])
    said = clues["3-down"]["enumeration"]
    worded = {**clues, "3-down": {"text": f"x ({said}, one word or two)"}}
    assert typed.misprint_proven(told, worded) == ({"1-across": 4}, None)


def test_a_half_turned_grid_may_leave_an_unclued_light_uncounted():
    assert settled_grid.half_turned(["..b.", ".b..", "...."]) and not settled_grid.half_turned(["..b.", "....", "...."])
    assert settled_grid.half_turned(["#...", "....", "...#"]) and not settled_grid.half_turned(["#...", "....", "...."])
    clues, told = misprinted(["....", "....", "...."])
    assert "no count for" in typed.misprint_proven(told, {**clues, "2-down": {"text": "x"}})[1]
    del clues["2-down"]
    assert typed.misprint_proven(told, clues) == ({"1-across": 4}, None)
    clues, told = misprinted(["....", "bbbb", "...."])
    assert typed.misprint_proven(told, clues) == ({"1-across": 4}, None)
    del clues["2-down"]
    assert "with no clue" in typed.misprint_proven(told, clues)[1]


def solved(rows, **faults):
    """The clues of a told grid whose counts all fit, and the grid with the proof its printed solution gives."""
    import reconstruct_grid as rg
    lit = rg.light_cells(rows)
    clues = {f"{n}-{d}": {"text": f"clue {n} {d}", "enumeration": str(len(c))} for (n, d), c in lit.items()}
    return clues, {"rows": rows, **faults, "solution": {
        "page": "No 3's page", "rows": rows, "letters": ["ABCD"] * len(rows), "typed": rows, "measured": rows,
        "numbers": {str(n): list(c[0]) for (n, _), c in lit.items()}, "looked": "a test"}}


def test_a_fault_of_the_page_files_on_its_printed_solution_alone():
    said = "Some letters are omitted. Numbers in brackets refer to the full answers."
    rows = ["....", ".b..", "....", "...."]
    clues, told = solved(rows, answerCounts={"words": "numbers in brackets refer to the full answers", "lights": ["1-across"]})
    clues["1-across"]["enumeration"] = "5"

    def proven(preamble=said, told=told, clues=clues, **kw):
        return typed.solution_proven({**told, "solution": {**told["solution"], **kw}}, clues, preamble)[0]
    bent = ["r...", *rows[1:]]
    assert proven() == {"1-across": 4} and proven(typed=bent) == {"1-across": 4} and proven(measured=bent) == {"1-across": 4}
    for less in ({"typed": bent, "measured": bent}, {"rows": bent}, {"letters": ["ABC?"] * 4}, {"letters": ["ABC"] * 4},
                 {"looked": ""}, {"page": ""}, {"numbers": {"1": [0, 0]}}, {"preamble": "All clues are normal."}, {"preamble": None}):
        assert proven(**less) is None, less
    assert proven(told={**told, "rows": bent}, rows=bent) is None  # neither first reading is the told grid
    assert proven(clues={**clues, "3-down": {"text": "x", "enumeration": "9"}}) is None
    for key in typed.SOLUTION_PROOF:
        part = {k: v for k, v in told["solution"].items() if k != key}
        assert typed.solution_proven({**told, "solution": part}, clues, said)[0] is None, key
    assert typed.solution_proven({k: v for k, v in told.items() if k != "answerCounts"}, clues, said)[0] is None


def test_a_clue_under_a_wrong_number_and_a_bar_left_out_keep_their_rows():
    rows = ["....", ".b..", "....", "...."]
    clues, told = solved(rows, clueNumber={"printed": "9-down", "light": "2-down"})
    held = {"9-down" if k == "2-down" else k: v for k, v in clues.items()}
    assert typed.solution_proven(told, held, None)[0] is None
    assert typed.renumbered(told, held) == clues and typed.solution_proven(told, clues, None) == ({}, None)
    (table, key, (was, belongs, _)), = typed.solution_rows("listener-0", told, clues)
    assert (table, key, was, belongs) == ("clue_number_wrong", "listener-0/2-down", "9 clue 2 down (2)", "2 clue 2 down (2)")
    long = {**clues, "2-down": {"text": "x", "enumeration": "4"}}
    assert typed.solution_proven(told, long, None)[0] is None

    clues, told = solved(rows, missingBar=[1, 1, "b"])
    bare = typed.bars_flipped(rows, [[1, 1, "b"]])
    assert bare == ["...."] * 4 and typed.bars_flipped(bare, [[1, 1, "b"], [1, 1, "r"]])[1] == ".+.."
    assert typed.solution_proven(told, clues, None)[0] is None  # a first reading with the bar is not of a page without it
    told["solution"].update(typed=bare, measured=bare)
    assert typed.solution_proven(told, clues, None)[1] is None
    (table, key, (was, belongs, _)), = typed.solution_rows("listener-0", told, clues)
    assert (table, key, was, belongs) == ("diagram_bar_wrong", "listener-0/r2c2", ".", "b")


def test_a_clue_with_no_count_or_under_anothers_number_files_on_its_answer():
    rows = ["....", ".b..", "....", "...."]
    wrong = {"printed": "9-down", "light": "2-down", "answer": "BB"}
    clues, told = solved(rows, clueNumber=[wrong])
    bare = {k: {**v, "enumeration": None} for k, v in clues.items()}
    assert typed.solution_proven(told, bare, None) == ({}, None)
    assert "solution fills with BB" in typed.solution_rows("listener-0", told, bare)[0][2][2]
    assert typed.solution_proven({**told, "clueNumber": [{**wrong, "answer": "BC"}]}, bare, None)[0] is None
    assert typed.solution_proven({**told, "clueNumber": [{k: v for k, v in wrong.items() if k != "answer"}]}, bare, None)[0] is None
    assert typed.solution_proven(told, {k: v for k, v in bare.items() if k != "3-down"}, None)[0] is None  # a second light with no clue

    twice = {"printed": "3-down", "light": "2-down", "answer": "BB", "readings": [["clue 2 down", "2"], ["clue 2 down", "2"]]}
    told["clueNumber"] = twice
    read = {"one": {"3-down": ("clue 3 down", "4")}, "two": {"3-down": ("clue 3 down", "4")}}
    typed.renumbered_twice(told, read)
    assert read["one"] == read["two"] == {"3-down": ("clue 3 down", "4"), "2-down": ("clue 2 down", "2")}
    assert typed.renumbered(told, read["one"]) == read["one"]
    assert typed.solution_proven(told, clues, None) == ({}, None)
    assert typed.solution_rows("listener-0", told, clues)[0][2][:2] == ["3 clue 2 down (2)", "2 clue 2 down (2)"]
    for less in ({"readings": twice["readings"][:1]}, {"answer": "XX"}, {"printed": "9-down"}):
        assert typed.solution_proven({**told, "clueNumber": {**twice, **less}}, clues, None)[0] is None, less


def test_a_misprinted_count_files_on_the_answer_its_solution_prints():
    rows = ["....", ".b..", "....", "...."]
    clues, told = solved(rows, printedCounts={"1-across": {"printed": "5", "counts": ["5", "5"], "answer": "ABCD"}})
    clues["1-across"]["enumeration"] = "5"
    said, bent = told["printedCounts"]["1-across"], ["r...", *rows[1:]]

    def proven(told=told, clues=clues, **kw):
        return typed.solution_proven({**told, "solution": {**told["solution"], **kw}}, clues, None)[0]
    assert proven() == {"1-across": 4}
    (table, key, (was, belongs, _)), = typed.solution_rows("listener-0", told, clues)
    assert (table, key, was, belongs) == ("printed_count_wrong", "listener-0/1-across", "5", "4")
    assert proven(typed=bent) is None and proven(measured=bent) is None and proven(rows=bent) is None
    for less in ({"counts": ["5"]}, {"counts": ["5", "4"]}, {"printed": "6"}, {"answer": ""}, {"answer": "ABCE"}):
        assert proven({**told, "printedCounts": {"1-across": {**said, **less}}}) is None, less
    assert proven(clues={**clues, "1-down": {"text": "x", "enumeration": "3"}}) is None
    assert proven({k: v for k, v in told.items() if k != "printedCounts"}) is None
    clues["1-across"]["enumeration"] = "4"
    assert proven({**told, "printedCounts": {}}) is None and proven({**told, "wrongBars": []}, measured=bent) is None  # told empty is no fault


def test_a_square_printed_without_its_number_and_a_third_reading_of_the_picture():
    rows = ["....", ".b..", "....", "...."]
    clues, told = solved(rows, numberLeftOut=1)
    assert typed.solution_proven(told, clues, None)[0] is None  # the number is printed
    left = {n: at for n, at in told["solution"]["numbers"].items() if n != "1"}
    told["solution"]["numbers"] = left
    assert typed.solution_proven(told, clues, None) == ({}, None)
    (table, key, row), = typed.solution_rows("listener-0", told, clues)
    assert (table, key, row[:2]) == ("diagram_number_wrong", "listener-0/r1c1", [None, 1])
    assert typed.solution_proven({**told, "numberLeftOut": 2}, clues, None)[0] is None
    assert typed.solution_proven(told, {k: v for k, v in clues.items() if k not in ("1-across", "1-down")}, None)[0] is None

    clues, told = solved(rows, printedCounts={"1-across": {"printed": "5", "counts": ["5", "5"], "answer": "ABCD"}})
    clues["1-across"]["enumeration"] = "5"
    told["solution"]["measured"] = ["r...", *rows[1:]]
    assert typed.solution_proven(told, clues, None)[0] is None
    told["solution"]["typedAgain"] = rows
    assert typed.solution_proven(told, clues, None)[0] == {"1-across": 4}


def test_bars_the_diagram_left_out_are_added_on_a_poor_solution_print_only_when_all_holds():
    rows, edge = ["....", ".b..", "....", "...."], [1, 1, "b"]
    clues, told = solved(rows, barsLeftOut=[edge])
    drawn = typed.bars_flipped(rows, [edge])
    poor = ["r...", *rows[1:]]  # the solution's print has a bar of its own, which is not adopted
    told["solution"].update(typed=drawn, measured=drawn, rows=poor, rowsAgain=rows, lettersAgain=told["solution"]["letters"])
    assert typed.solution_proven(told, clues, None) == ({}, None)
    assert typed.bars_left_out(told) == {"added": [edge], "notAdopted": [[0, 0, "r"]]}
    (table, key, (was, belongs, _)), = typed.solution_rows("listener-0", told, clues)
    assert (table, key, was, belongs) == ("diagram_bar_wrong", "listener-0/r2c2", ".", "b")

    def why(told=told, **proof):
        return typed.solution_proven({**told, "solution": {**told["solution"], **proof}}, clues, None)[1]
    assert "does not show every added bar" in why(rowsAgain=drawn) and "does not show every added bar" in why(rows=drawn)
    assert "do not agree" in why(lettersAgain=["ABCE"] * 4)
    assert "every square" in why(letters=["ABC?"] * 4, lettersAgain=["ABC?"] * 4)
    assert "not where the bars start" in why(numbers=solved(drawn)[1]["solution"]["numbers"])
    assert "two readings of the puzzle's own picture" in why(typed=rows)
    assert "only bars" in why({**told, "barsLeftOut": [edge, [0, 0, "r"]]})

    # a bar no number asks for: the numbers fit without it
    rows, edge = ["....", "....", "b...", "...."], [2, 0, "b"]
    clues, told = solved(rows, barsLeftOut=[edge])
    drawn = typed.bars_flipped(rows, [edge])
    told["solution"].update(typed=drawn, measured=drawn, rowsAgain=rows, lettersAgain=told["solution"]["letters"])
    assert "fit without the added bars" in typed.solution_proven(told, clues, None)[1]


def test_bars_drawn_out_of_place_are_each_asked_for():
    rows = ["....", ".b..", "....", "...."]
    clues, told = solved(rows, wrongBars=[[1, 1, "b"], [2, 1, "b"]])
    drawn = typed.bars_flipped(rows, told["wrongBars"])
    assert drawn == ["....", "....", ".b..", "...."] and typed.solution_proven(told, clues, None)[0] is None
    told["solution"].update(typed=drawn, measured=drawn)
    assert typed.solution_proven(told, clues, None) == ({}, None)
    assert [(k, row[:2]) for _, k, row in typed.solution_rows("listener-0", told, clues)] == [
        ("listener-0/r2c2", [".", "b"]), ("listener-0/r3c2", ["b", "."])]
    one = {**told, "solution": {**told["solution"], "typed": rows}}
    assert typed.solution_proven(one, clues, None)[0] is None  # the two readings of the picture must agree
    idle = {**told, "wrongBars": [[1, 1, "b"]]}
    idle["solution"] = {**told["solution"], "typed": typed.bars_flipped(rows, [[1, 1, "b"]]), "measured": typed.bars_flipped(rows, [[1, 1, "b"]])}
    loose = {k: {**v, "enumeration": None} for k, v in clues.items()}
    assert typed.solution_proven({**idle, "missingBar": [1, 1, "b"]}, clues, None)[0] is None
    assert typed.solution_proven(idle, loose, None)[0] == {}  # no count, but the clue of 2 down below the bar has no light without it


def test_a_told_grids_open_runs_number_no_light():
    import file_gale_listener as fgl
    told = {"rows": ["....", "bbbb", "...."], "unnumberedRuns": [{"x": 0, "y": 0, "direction": "down"}]}
    assert typed.told_lights(told) == ["b...", "bbbb", "...."]
    got = fgl.page_bars(typed.bar_grid(told["rows"]), typed.told_lights(told))
    assert got == (told["rows"], [("down", [(0, 0), (1, 0)])], None)


def test_a_number_two_readers_typed_alike_is_the_clues_own_not_another_clue_run_in():
    import file_trove_puzzles as ftp
    text = "Pays attention to 51 British guns"
    assert ftp.ocr_clues.fault(text, "7", 7) and ftp.typed_printed(text) == ["51"]
    assert ftp.ocr_clues.fault(text, "7", 7, ftp.typed_printed(text)) is None


def test_a_stop_printed_inside_the_count_bracket_is_no_part_of_the_count():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "canberra-850405.txt"
        path.write_text("A 10 Gives precedence to Cuban overture (7.)\n", encoding="utf-8")
        assert held.typed_clues([path]) == ({"10-across": ("Gives precedence to Cuban overture", "7")}, None)
        path.write_text("D 14 Making dingo perform (5,)\nD 15 Not one (5,,)\n", encoding="utf-8")  # Telegraph 21756
        assert held.typed_clues([path]) == ({"14-down": ("Making dingo perform", "5"), "15-down": ("Not one (5,,)", None)}, None)


def test_counts_a_preamble_leaves_part_of_the_answer_out_of_are_waived():
    waived = typed.source_rows.counts_waived
    assert waived({"preamble": "The figures in brackets indicate in each case the number of letters in the light, "
                               "excluding the significant word or syllable: the number of words is not indicated."})
    assert not waived({"preamble": "The figures in brackets are the numbers of letters in the lights."})


def altered(row, readings, said, texts=(), **groups):
    """typed.altered_counts of the clues `said` ({light: its printed count}) under a counts_altered `row`."""
    clues = {k: {"text": dict(texts).get(k, "Words"), "enumeration": n, "group": groups.get(k.replace("-", "_"))}
             for k, n in said.items()}
    return typed.altered_counts("listener-7", {"changed": None, "words": "", **row}, clues, readings)


def rules(across, down, changed=None):
    return {"across": typed.source_rows._altered_rule(across), "down": typed.source_rows._altered_rule(down), "changed": changed}


FOURS = ["....", "....", "....", "...."]  # each light four squares: 1 to 4 down, 1 and 5 to 7 across
FOUR_LIGHTS = [f"{n}-across" for n in (1, 5, 6, 7)] + [f"{n}-down" for n in (1, 2, 3, 4)]


def test_counts_the_preamble_alters_one_way_are_met_by_one_grid():
    every = lambda n: dict.fromkeys(FOUR_LIGHTS, n)
    one = [("our reader", FOURS)]
    fits = lambda row, said, readings=one, **kw: altered(row, readings, said, **kw)[0] == FOURS
    assert altered(rules("-3", "-3"), one, every("7")) == (FOURS, dict.fromkeys(FOUR_LIGHTS, 4))
    by_way = {k: "5" if k.endswith("across") else "4" for k in FOUR_LIGHTS}
    assert fits(rules("-1", "0"), by_way)
    assert not fits(rules("-1", "0"), {**by_way, "2-down": "5"})  # a down the row leaves alone
    assert fits(rules("*2/3", "*2/3"), every("6")) and not fits(rules("*2/3", "*2/3"), every("7"))
    assert fits(rules("middle", "middle"), every("3,4,2")) and not fits(rules("middle", "middle"), every("4,2"))
    assert not fits(rules("middle", "middle"), {**every("3,4,2"), "2-down": "3,5,2"})
    assert fits(rules("-1", "-1"), {**every("5"), "2-down": None}, texts={"2-down": "Words (two words, five letters)"}.items()) \
        == bool(typed.held_copies.worded_total("Words (two words, five letters)"))
    # a linked clue's one count is for its lights together, and is off by the one amount
    linked = {**every("5"), "1-across": "9", "5-across": None}
    assert fits(rules("-1", "-1"), linked, **{"1_across": ["5-across"]})
    assert not fits(rules("-1", "-1"), {**linked, "1-across": "10"}, **{"1_across": ["5-across"]})
    # `changed` is how many lights are off, and one light off another way is no such page
    assert fits(rules("-1", "0", 4), by_way) and not fits(rules("-1", "0", 5), by_way)
    assert not fits(rules("1", "1"), {**every("3"), "7-across": "5"})
    # a grid that lacks a clue's light, or has one too many
    assert not fits(rules("-1", "-1"), {**every("5"), "8-across": "5"})
    assert not fits(rules("-1", "-1"), {k: "5" for k in FOUR_LIGHTS[1:]})


def test_counts_that_show_no_lights_end_want_two_equal_readings_of_the_bars():
    said = {k: "5" if i % 2 else "3" for i, k in enumerate(FOUR_LIGHTS)}
    alike, barred = [("our reader", FOURS), ("typed", list(FOURS))], ["....", ".r..", "....", "...."]
    for row in (rules("-1,+1", "-1,+1"), rules("any", "any"), rules("any", "any", 8)):
        assert altered(row, alike, said)[0] == FOURS
        for one in ([("typed", FOURS)], [("typed", FOURS), ("typed", FOURS)], [("our reader", FOURS), ("typed", barred)]):
            got, why = altered(row, one, said)
            assert got is None and "second reading of the bars" in why or "two grids" in why, why
    # two readings do not make a length the row does not have, nor another number of changed lights
    assert altered(rules("-1,+1", "-1,+1"), alike, {**said, "1-across": "7"})[0] is None
    assert altered(rules("any", "any", 30), alike, said)[0] is None
    # a light the row changes whose clue has no count: nothing shows its end
    less = {**dict.fromkeys(FOUR_LIGHTS, "5"), "2-down": None}
    assert altered(rules("-1", "-1"), alike[:1], less)[0] is None and altered(rules("-1", "-1"), alike, less)[0] == FOURS
    assert altered(rules("-1", "0"), alike[:1], {k: None if k == "2-down" else "5" if "across" in k else "4"
                                                 for k in FOUR_LIGHTS})[0] == FOURS
    assert altered(rules("-1", "-1"), [], said) == (None, "held: counts the preamble alters: no grid read whole")


def test_two_grids_that_both_meet_the_altered_counts_are_refused():
    # the uncounted light alone differs, so the row's one length suits both grids
    a, b = ["....", "####", "...r"], ["....", "####", "..r."]
    numbers = {k: "5" for k in ("1-across",)}
    lit = [set(typed.lengths_of(g)) for g in (a, b)]
    said = {**dict.fromkeys(lit[0] | lit[1]), **numbers}
    got, why = altered(rules("-1", "-1"), [("our reader", a), ("typed", b)], said)
    assert got is None and (lit[0] != lit[1] or "two grids" in why), why


def test_a_misprinted_count_on_an_altered_page_goes_by_its_evidence_row():
    said, was = {**dict.fromkeys(FOUR_LIGHTS, "5"), "2-down": "6"}, typed.source_rows.printed_count_wrong
    assert altered(rules("-1", "-1"), [("our reader", FOURS)], said)[0] is None
    typed.source_rows.printed_count_wrong = lambda pid, light, count: "5" if (light, count) == ("2-down", "6") else None
    try:
        assert altered(rules("-1", "-1"), [("our reader", FOURS)], said)[0] == FOURS
    finally:
        typed.source_rows.printed_count_wrong = was


def test_the_printed_solution_proves_a_misprint_only_on_a_page_that_alters_its_answers():
    was, typed.source_rows.printed_count_wrong = typed.source_rows.printed_count_wrong, lambda pid, light, count: "7"
    clues, row = {"3-down": {"text": "Words", "enumeration": "6"}}, rules("0", "-1")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            def go(answer, entry, altered=row, looked="me", lights=("3-down",), page="listener-7"):
                path = Path(tmp) / "t.tsv"
                path.write_text("page\tlight\tanswer\tentry\tsolution\tlooked\n"
                                f"{page}\t3-down\t{answer}\t{entry}\tprinted with No 9\t{looked}\n", encoding="utf-8")
                return typed.rows_solved("listener-7", list(lights), clues, altered, path)
            assert go("CENSURE", "ENSURE") == ({"3-down": 6}, None) and go("CENSURE", "ENSURE", lights=()) == ({}, None)
            # an ordinary page, no one who looked, another page's row: a "misprint" proof in --told is still asked for
            for bad in ({"altered": None}, {"looked": ""}, {"page": "listener-8"}):
                assert "no \"misprint\" proof" in go("CENSURE", "ENSURE", **bad)[1]
            # an entry off its answer another way than the row's, and an answer not of the row's count
            assert "does not prove" in go("CENSURE", "CENSURE")[1] and "does not prove" in go("CENSUR", "ENSURE")[1]
    finally:
        typed.source_rows.printed_count_wrong = was


def test_a_proven_misprint_fills_the_light_its_page_s_rule_makes_of_it():
    """The count meant (6) is the answer's: a page that drops a letter has a light of five squares for it, and no other. The
    count printed (5) may be the light's own."""
    import file_archive_org_puzzles as fa
    sr = typed.source_rows
    was = sr.printed_count_wrong, sr.counts_altered
    try:
        sr.printed_count_wrong = lambda pid, light, count: "6" if count == "5" else None
        def refused(length):
            puzzle = {"id": "listener-7", "preamble": "Words.", "entries": [
                {"number": 3, "direction": "down", "length": length, "clue": {"text": "A small dog", "enumeration": "5"}}]}
            return ["does not fill" in str(why) for why in (typed.unwhole(fa, puzzle), fa.faults(puzzle))]
        sr.counts_altered = lambda pid, preamble: rules("0", "-1")
        assert refused(5) == [False, False] and refused(4) == [True, True]
        sr.counts_altered = lambda pid, preamble: None
        assert refused(5) == [True, True] and refused(6) == [False, False]
    finally:
        sr.printed_count_wrong, sr.counts_altered = was


def test_an_altered_page_goes_by_grids_read_exact_and_told_bars_are_no_second_reading():
    said = {k: {"text": "Words", "enumeration": "5"} for k in FOUR_LIGHTS}
    fgl = SimpleNamespace(blocked=lambda rows: False)
    ours = lambda **fit: [{"grid": "ours", "fit": {"exact": True, "rows": FOURS, "printed": [], "disagree": [], **fit}}]
    fixed, free = rules("-1", "-1"), rules("any", "any")
    was, typed.told_grids = typed.told_grids, lambda fgl, ours, told, *_, **__: ([{"grid": "told"}], told.get("rows") or FOURS, None)
    try:
        go = lambda row, ours, typed_={}, told=None: typed.altered_grid(fgl, "listener-7", row, said, ours, typed_, told)
        grids, rows, cells, why = go(fixed, ours())
        assert (grids[0]["grid"], rows, cells, why) == ("ours", FOURS, dict.fromkeys(FOUR_LIGHTS, 4), None)
        for bad in ({"exact": False}, {"moved": [1]}, {"disagree": [1]}):
            assert go(fixed, ours(**bad))[3]
        assert go(free, ours(), {"a": FOURS})[1] == FOURS and go(free, ours())[3]
        assert go(free, ours(), told={"rows": FOURS})[1] == FOURS  # bars settled off the picture
        assert go(free, ours(), told={"add": []})[3]  # our own bars and some more
        assert go(free, [], {"a": FOURS}, {"rows": FOURS})[3]  # the typed grid itself, told
        # a light printed with no clue and not laid: the hold says why it was not
        held = typed.altered_grid(fgl, "listener-7", fixed, {k: v for k, v in said.items() if k != "1-across"}, ours(), {},
                                  refused="a did not look")[3]
        assert "the grid's lights are not the clues'" in held and held.endswith("unclued rule: a did not look"), held
    finally:
        typed.told_grids = was


def test_a_bar_our_reader_misread_gives_way_to_the_printed_solution_alone():
    """No 2543: our reader takes a bold number's ink for a bar over it, and counts the preamble alters fit both grids."""
    rows, edge, other = ["....", ".b..", "....", "...."], (2, 3, "b"), (2, 0, "b")  # neither bar moves a number
    misread = typed.bars_flipped(rows, [edge])
    clues, told = solved(rows, misreadBars=[[*edge]])
    told["solution"].update(measured=misread, typedAgain=rows)
    clues["1-across"]["enumeration"] = "9"  # the words actually clued: altered_counts judges it
    row = rules("any", "any")

    def proven(altered=row, told=told, **kw):
        return typed.solution_proven({**told, "solution": {**told["solution"], **kw}}, clues, "", None, altered)[0]
    assert proven() == {}
    assert proven(altered=None) is None  # counts that are the lights' tell the two apart
    for less in ({"rows": misread}, {"measured": rows}, {"typed": misread}, {"typedAgain": misread}, {"looked": ""}, {"page": ""},
                 {"letters": ["ABC?"] * 4}, {"numbers": {"1": [3, 3]}}):
        assert proven(**less) is None, less
    assert proven(told={**told, "wrongBars": [[*edge]]}) is None  # told alone

    fgl = SimpleNamespace(blocked=lambda rows: False)
    said = {k: {"text": "Words", "enumeration": "5"} for k in clues}
    two = {"a": rows, "b": rows}

    def go(told=told, typed_=two, width=1.6, rows_=misread):
        ours = [{"grid": {"sides": {edge: width}, "thin": 1.0}, "fit": {"exact": True, "rows": rows_, "printed": [], "disagree": []}}]
        return typed.altered_grid(fgl, "listener-7", row, said, ours, typed_, told)
    was, typed.told_grids = typed.told_grids, lambda fgl, ours, told, *_, **__: ([{"grid": "told"}], told["rows"], None)
    try:
        assert go()[1] == rows and go()[3] is None
        held = "two grids fit them"
        assert held in go(told={"rows": rows})[3]  # a settled grid is one reading more, and ours still stands against it
        assert held in go(told={k: v for k, v in told.items() if k != "solution"})[3]
        assert held in go(width=3.0)[3]  # a bar whatever else is said (UNSURE)
        assert held in go(rows_=typed.bars_flipped(misread, [other]))[3]  # another bar differs too
        assert held in go(typed_={"a": rows})[3]  # one reader
        assert held in go(typed_={"a": rows, "b": misread})[3]  # the readers differ
    finally:
        typed.told_grids = was


def test_a_settled_grid_stands_where_our_reader_read_no_number_on_the_page():
    import reconstruct_grid as rg
    fgl = SimpleNamespace(blocked=lambda rows: False)
    ours = lambda printed: [{"grid": {"rows": FOURS}, "fit": {"rows": None, "printed": printed}}]
    grids, rows, why = typed.told_grids(fgl, ours([]), {"rows": FOURS}, True)
    assert (rows, why) == (FOURS, None)
    assert {(y, x, n) for y, x, n in grids[0]["fit"]["printed"]} == {(*c[0], n) for (n, _), c in rg.light_cells(FOURS).items()}
    # with no evidence run it is refused as ever
    assert typed.told_grids(fgl, ours([]), {"rows": FOURS})[2].startswith("held: the told grid is not tried")


def test_what_the_paper_said_later_explains_the_counts_of_a_page_that_does_not():
    was = typed.source_rows.counts_altered
    typed.source_rows.counts_altered = lambda pid, said: rules("-2", "-2") if "ends come off" in (said or "") else None
    try:
        note = "[listener-9] The ends come off."
        go = lambda *notes, preamble="Clues are normal.": typed.later_note(
            {str(i): {"solution note": n} if n else {} for i, n in enumerate(notes)}, "listener-7", preamble)
        assert go(note, note) == ({"page": "listener-9", "text": "The ends come off."}, None) and go(None, None) == (None, None)
        # one reader, two who differ, no page named, words no row quotes, and a preamble that says it itself
        for notes, kw in (((note, None), {}), ((note, note + " Now"), {}), ((note[13:],) * 2, {}),
                          (("[listener-9] Well done.",) * 2, {}), ((note, note), {"preamble": "The ends come off."})):
            assert go(*notes, **kw)[0] is None and go(*notes, **kw)[1].startswith("held: "), notes
    finally:
        typed.source_rows.counts_altered = was


def test_every_row_of_the_altered_counts_table_parses_and_quotes_its_preamble():
    table = typed.source_rows._altered_rows(typed.source_rows.COUNTS_ALTERED)
    assert table and all(len(row["words"].split()) > 3 for row in table.values())
    rule = typed.source_rows._altered_rule
    assert rule("-1,+1") == {-1, 1}
    # "common": a light takes letters that two words have in common, never more than the shorter has (Listener 1615)
    assert typed.source_rows.altered_lengths(rule("common"), [8, 6]) == {1, 2, 3, 4, 5, 6}
    assert typed.source_rows.altered_lengths(rule("common"), [12]) == set()
    pairs = {"changed": None, "most": None, "across": rule("common"), "down": rule("common")}
    assert typed.source_rows.misaltered(pairs, {"1-across": ([8, 6], 4), "1-down": ([4, 4], 4)}) is None
    assert "1-across" in typed.source_rows.misaltered(pairs, {"1-across": ([8, 6], 7)})  # longer than the shorter word
    for bad in ("", "some", "*2", "-1;+1"):
        try:
            rule(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad!r} is read as a rule")
    head = "page\tacross\tdown\tchanged\twords\tlooked\n"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.tsv"
        path.write_text(head + "listener-7\t-1\t0\t-\tEach answer loses a letter\tme\n"
                        "listener-8\t-1\t0\t-\tEach answer loses a letter\t\n", encoding="utf-8")
        at = lambda pid, said: typed.source_rows.counts_altered(pid, said, path)
        assert at("listener-7", "Before entry, each answer loses\na letter.")["changed"] is None
        (most := Path(tmp) / "most.tsv").write_text(head + "listener-7\t-1,0\t0\t<=1\tOne answer is altered\tme\n", encoding="utf-8")
        row = typed.source_rows.counts_altered("listener-7", "One answer is altered.", most)
        assert typed.source_rows.misaltered(row, {"1-across": (5, 4), "3-across": (6, 6)}) is None
        assert typed.source_rows.misaltered(row, {"1-across": (5, 5)}) is None
        assert "more than the 1" in typed.source_rows.misaltered(row, {"1-across": (5, 4), "3-across": (6, 5)})
        assert not at("listener-7", "Each answer loses its head.") and not at("listener-8", "Each answer loses a letter.")
        (path := Path(tmp) / "twice.tsv").write_text(head + "listener-9\t-1\t0\t-\tEach answer loses a letter\tme\n" * 2, encoding="utf-8")
        try:
            typed.source_rows.counts_altered("listener-9", "Each answer loses a letter.", path)
        except ValueError:
            return
        raise AssertionError("a page in the table twice is taken")


def test_a_typed_link_label_names_the_tail():
    copy_ = {"entries": [{"number": n, "direction": d, "length": k} for n, d, k in
                         ((1, "across", 6), (4, "across", 8), (4, "down", 5), (6, "down", 4))]}
    with tempfile.TemporaryDirectory() as d:
        (path := Path(d) / "a.txt").write_text("A 1 & 4 Blow it! (3,3,6,2)\nD 4 Its own clue (5)\n")
        clues, _ = held.typed_clues([path])
    assert clues["1-across"] == ("(1, 4) Blow it!", "3,3,6,2")  # typed_clues reads the printed label as the bracketed one
    laid, grouped = held.label_links(copy_, clues)
    assert laid["1-across"] == ("Blow it!", "3,3,6,2") and laid["4-across"] == ("See 1", None)
    assert held.linked_tails(grouped, laid, {"1-across": 6, "4-across": 8}) == {"1-across": ["1-across", "4-across"]}
    laid, grouped = held.label_links(copy_, {"1-across": (", 4 & 6 Words", "18"), "6-down": ("See 1", None)})
    assert held.linked_tails(grouped, laid, {"1-across": 6, "4-across": 8, "6-down": 4}) == {
        "1-across": ["1-across", "4-across", "6-down"]}
    laid, _ = held.label_links(copy_, {"1-across": (",4 Infant's query", "6,8"), "4-across": ("See 1", None)})
    assert laid["1-across"] == ("Infant's query", "6,8")
    for text in ("& 9 Words", ", 9 Words", ", 4 & 9 Words", "& 4 & 6 Words", "Words & 4 more"):
        assert held.label_links(copy_, {**clues, "1-across": (text, "14")})[0]["1-across"] == (text, "14")


def test_a_square_of_thin_grey_lines_is_boxed():
    from PIL import Image, ImageDraw
    img = Image.new("L", (1000, 1000), 255)
    draw = ImageDraw.Draw(img)
    for i in range(16):
        draw.line((100 + 20 * i, 500, 100 + 20 * i, 800), fill=180)
        draw.line((100, 500 + 20 * i, 400, 500 + 20 * i), fill=180)
    draw.rectangle((500, 100, 900, 200), outline=0)  # a ruled advertisement, no square
    (box,) = typed.ruled_squares(img)
    assert max(abs(a - b) for a, b in zip(box, (100, 500, 401, 801))) <= 3


def test_a_labelled_across_chain_leaves_the_down_leader_of_its_number_its_own_tail():
    copy_ = {"entries": [{"number": n, "direction": d} for n, d in ((1, "across"), (4, "across"), (1, "down"), (21, "down"))]}
    clues, grouped = held.label_links(copy_, {"1-across": ("& 4 Words", "14"), "1-down": ("More", "8,6"),
                                              "21-down": ("See 1 down", None)})
    assert held.linked_tails(grouped, clues, {"1-across": 6, "4-across": 8, "1-down": 8, "21-down": 6}) == {
        "1-across": ["1-across", "4-across"], "1-down": ["1-down", "21-down"]}


def test_a_page_refused_for_the_ink_under_its_title_keeps_its_number():
    for why in ("the ink under the title is 596x448, not a grid", "no ink under the title"):
        assert typed.clues_refused({"refused": why, "cause": "not-a-grid"}), why
    assert not typed.clues_refused({"refused": "its number is out of order with its day", "cause": "number-date-mismatch"})


def test_a_grid_refused_as_another_series_leaves_the_page_its_number_and_takes_the_other_block():
    why = "the grid is the Polymath's, its title heads it, not this series' puzzle"
    assert typed.clues_refused({"refused": why, "cause": "not-a-grid"})
    own, other = [".#", "#."], ["#.", ".#"]
    seen, heads = [], [(0, 0, 9, 9)]
    was = typed.block_grids, typed.other_headed_blocks
    typed.block_grids = lambda fa, d, leaf, without=(): seen.append(without) or iter([own])
    typed.other_headed_blocks = lambda fa, d, leaf: heads
    try:
        assert typed.own_grid(None, None, 1, {"r": own}) == own and seen == [heads]
        # the other series' grid typed as this puzzle's is still refused, and so is any grid where no block is told to be its
        assert typed.own_grid(None, None, 1, {"r": other}) is None
        heads = []
        assert typed.own_grid(None, None, 1, {"r": own}) is None
    finally:
        typed.block_grids, typed.other_headed_blocks = was


def test_a_link_that_says_its_direction_may_name_a_light_with_a_clue_of_its_own():
    entries = [{"number": 8, "direction": "down", "length": 5}, {"number": 22, "direction": "across", "length": 4},
               {"number": 23, "direction": "across", "length": 5}]
    clues = {"8-down": ("& 22 across Take the by-pass", "5,4"), "22-across": ("& 23 Static", "4,5")}
    out, copy_ = typed.held_copies.label_links({"entries": entries}, clues)
    assert [e.get("group") for e in copy_["entries"]] == [["8-down", "22-across"], ["22-across", "23-across"], None]
    assert copy_["entries"][0]["selfClued"] == ["22-across"]
    tails = typed.held_copies.linked_tails(copy_, out, {"8-down": 5, "22-across": 4, "23-across": 5})
    assert tails == {"8-down": ["8-down", "22-across"], "22-across": ["22-across", "23-across"]}
    # with no direction said, a number two lights have stays as typed, and so does a light heading a link of its own
    unsaid = {**clues, "8-down": ("& 22 Take the by-pass", "5,4")}
    two = entries + [{"number": 22, "direction": "down", "length": 6}]
    both = {**unsaid, "22-down": ("Still", "6")}
    assert typed.held_copies.label_links({"entries": two}, both)[0]["8-down"] == unsaid["8-down"]
    assert typed.held_copies.label_links({"entries": entries}, unsaid)[0]["8-down"] == unsaid["8-down"]
    # one light's number links where the count fills the two and its own clue heads no link
    plain = {**unsaid, "22-across": ("Static", "4")}
    assert typed.held_copies.label_links({"entries": entries}, plain)[0]["8-down"] == ("Take the by-pass", "5,4")


def test_a_grid_of_grey_rules_is_cut_between_the_ink_split_and_the_paper():
    import numpy as np
    import pale_grid
    gray = np.full((100, 100), 250, dtype=np.uint8)
    gray[:40] = 10  # blocks
    gray[60:63] = 190  # a thin grey rule
    low, high = pale_grid.between_cuts(gray)
    assert 190 < low < high < 250, (low, high)
    assert pale_grid.pale_whys("the white cells span 7 rows and 8 columns")


def test_a_count_printed_wrong_with_its_row_is_no_fault():
    import file_archive_org_puzzles as fa
    import source_rows
    puzzle = {"id": "telegraph-0", "entries": [{"number": 6, "direction": "down", "length": 6,
                                                "clue": {"text": "Social distinction", "enumeration": "7"}}]}
    assert list(fa.faults(puzzle)) == ["6-down"]
    source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "6-down")] = ["7", "6", ""]
    try:
        assert not fa.faults(puzzle)
    finally:
        del source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "6-down")]


def test_white_cells_a_cell_apart_span_their_grid_and_a_lost_line_is_squared_back():
    cells = [(100 + 50 * c, 100 + 50 * r, 46, 46) for r in range(9) for c in range(8) if (r + c) % 5]
    far = [(900, 100 + 50 * r, 46, 46) for r in range(3)]
    assert typed.lattice_boxes(cells + far, 30) == [(96, 96, 500, 550)]
    assert typed.lattice_boxes(far, 30) == []
    assert typed.squared((96, 96, 500, 550)) == [(96, 96, 500, 550), (46, 96, 500, 550), (96, 96, 550, 550)]
    assert typed.squared((0, 0, 10, 10)) == [(0, 0, 10, 10)]


def test_a_misprinting_preamble_keeps_the_print():
    assert typed.holds_misprints([None, "Down clues have one letter misprinted in each."])
    assert not typed.holds_misprints([None, "Each across solution is one of a duo."])
    own, reader = {"1-down": ("Puntee", "7")}, {"1-down": ("Puttee", "7")}
    assert settled(reader, own=own, one_reader=True)[0] == reader
    clues, _, _, lines = settled(reader, own=own, one_reader=True, misprinted=True)
    assert not clues and len(lines) == 1
    assert settled({"1-down": ("Puntee", "7")}, own=own, one_reader=True, misprinted=True)[0] == own
    assert settled(reader, own=own, one_reader=True, misprinted=True, looks={"l": reader})[0] == reader


def test_a_linked_pair_typed_without_its_label_takes_the_one_light_with_no_line():
    copy_ = {"entries": [{"number": n, "direction": "across", "length": size} for n, size in ((1, 7), (5, 7), (9, 4))]}
    clues = {"1-across": ("Ancestral homes", "7,7"), "9-across": ("Talk", "4")}
    assert held.unlabelled_links(copy_, clues, {}) == [("1-across", "5-across")]
    assert held.unlabelled_links(copy_, {**clues, "1-across": ("Ancestral homes", "3,11")}, {}) == []  # no break at 7
    assert held.unlabelled_links(copy_, {"1-across": clues["1-across"]}, {}) == []  # two lights with no line


def test_a_count_of_a_linked_pair_joined_by_an_ampersand():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "telegraph-1.txt"
        path.write_text("D 28 The violets blow (5 & 5)\n", encoding="utf-8")
        assert held.typed_clues([path]) == ({"28-down": ("The violets blow", "5,5")}, None)


def test_a_square_two_typings_and_the_numbering_bear_out_outvotes_our_reading():
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    ours = [".....", ".#.#.", "..#..", ".#.#.", "....."]
    clues = {k: ("x", str(n)) for k, n in typed.lengths_of(rows).items()}
    import trove_grid
    size = trove_grid.SIZES
    trove_grid.SIZES = (*size, 5)
    try:
        assert typed.typed_grid(ours, {"a": rows, "b": rows}, clues) == (rows, None)
        assert typed.typed_grid(ours, {"a": rows}, clues)[0] is None  # one typing is not enough
        assert typed.typed_grid(rows, {"a": ours, "b": ours}, clues)[0] is None  # the numbering bears ours out
    finally:
        trove_grid.SIZES = size


def test_the_french_a_grave_is_no_stray_letter():
    import ocr_clues
    assert ocr_clues.suspect("Dobbin \xe0 la carte?") == []
    assert ocr_clues.suspect("Dobbin q la carte?")


def test_a_typed_hyphen_is_not_joined_away():
    of = lambda text: {"entries": [{"number": 6, "direction": "down", "clue": {"text": text}}]}
    puzzle = of("What an anticlimax.")
    held.keep_hyphens(puzzle, of("What an anti-climax."), True)
    assert puzzle == of("What an anti-climax.")


def test_a_labelled_links_tail_is_clued_on_a_walled_grid():
    rows = ["...", "###", "..."]
    copy_ = {"entries": [{"number": n, "direction": "across", "length": 3} for n in (1, 2)]}
    assert typed.unclued_of_walled(rows, copy_, {"1-across": ("(1, 2) Words", "3,3")}) == []


def test_a_copy_held_under_an_id_that_moved_series_is_not_the_pages():
    renamed = {"indysunday-9": "beelzebub-9", "independent-9": "independent-10"}
    assert typed.moved_out("indysunday-9", renamed)
    assert not typed.moved_out("independent-9", renamed) and not typed.moved_out("indysunday-10", renamed)


def test_a_printed_row_typed_with_a_curly_apostrophe_is_the_straight_text_too():
    import source_rows
    was = source_rows._seen_texts
    source_rows.PRINTED_LETTERS[("t-1", "1-across")] = ("It\u2019s a nything", "It\u2019s a nything", "x")
    was.cache_clear()
    try:
        assert source_rows.seen_print("It's a nything") and source_rows.seen_print("It\u2019s a nything")
        assert not source_rows.seen_print("Its a nything")
    finally:
        del source_rows.PRINTED_LETTERS[("t-1", "1-across")]
        was.cache_clear()


def test_two_typings_outvote_another_puzzles_grid():
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    quick = ["...", ".#.", "..."]  # the Quick's, a smaller one
    clues = {k: ("x", str(n)) for k, n in typed.lengths_of(rows).items()}
    import trove_grid
    size = trove_grid.SIZES
    trove_grid.SIZES = (*size, 5)
    try:
        assert typed.typed_grid(quick, {"a": rows, "b": rows}, clues) == (rows, None)
        assert typed.typed_grid(quick, {"a": rows}, clues)[0] is None
    finally:
        trove_grid.SIZES = size
def test_a_page_of_a_day_filed_under_another_number_is_not_this_numbers():
    known = {"a/1969-06-28": 1, "a/1969-07-04": 2}
    assert typed.not_elsewhere(known, 13553, {"1969-07-04": 13558}, lambda e: e[2:]) == {"a/1969-06-28": 1}
    assert typed.unjudged("e", {"cause": "number-date-mismatch", "refused": "x"}, "", {"number": 1})


def test_the_issues_held_leave_out_the_days_with_no_edition():
    import datetime
    import file_archive_org_puzzles as fa
    with tempfile.TemporaryDirectory() as d:
        for day in ("1955-03-25", "1955-04-21", "1955-04-22"):
            (Path(d) / "GaleTelegraph1955UKEnglish" / day).mkdir(parents=True)
        assert fa.editions_held("GaleTelegraph", datetime.date(1955, 3, 25), datetime.date(1955, 4, 22), Path(d)) == 2


def test_a_typed_count_printed_wrong_is_fitted_by_its_row_and_filed_as_typed():
    import source_rows
    source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "6-down")] = ("7", "6", "test")
    try:
        meant, printed = typed.meant_typed("telegraph-0", {"6-down": ("A clue", "7"), "1-across": ("B", None)})
        assert meant == {"6-down": ("A clue", "6"), "1-across": ("B", None)} and printed == {"6-down": "7"}
    finally:
        del source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "6-down")]


def test_a_link_whose_printed_count_is_one_light_s_is_read_by_its_row():
    import source_rows
    clues = {"29-across": ("(29, 30) The gifted crowd.", "7"), "6-down": ("A clue", "7")}
    assert typed.meant_links("telegraph-0", clues) == (clues, {})
    source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "29-across")] = ("7", "7,7", "test")
    source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "6-down")] = ("7", "6", "test")
    try:
        meant, printed = typed.meant_links("telegraph-0", clues)
        assert meant == {**clues, "29-across": (clues["29-across"][0], "7,7")} and printed == {"29-across": "7"}
    finally:
        del source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "29-across")]
        del source_rows.PRINTED_COUNT_WRONG[("telegraph-0", "6-down")]


def test_a_jumbo_takes_the_cryptic_clues_and_none_of_the_concise_s():
    import gale_jumbo_read as gjr
    grid = ["." * 23 if r % 2 == 0 else ".#" * 11 + "." for r in range(23)]
    path = Path("GALE_IF0501200334.pdf")
    lights = [e for e in gjr.built(path, 99, datetime.date(1997, 3, 29), grid, {})["entries"]]
    def typed_as(words):
        return {held.light_of(e): (words.format(n=chr(96 + e["number"]), way=e["direction"]), str(e["length"])) for e in lights}
    def made(clues, theirs=()):
        # the page's cryptic list prints another clue for each light of `theirs`: the typed one is the Concise's
        lists = [[(int(k.split("-")[0]), "Blunder made by placing a black queen beside her own king in the opening move of a game", "3") for k in theirs]], [[(int(k.split("-")[0]), *clues[k]) for k in theirs]]
        reader = SimpleNamespace(**{**vars(gjr), "page_lists": lambda ws, lh: lists, "page_foreign": lambda laid, lists: {k: "theirs" for k in theirs}})
        return typed.jumbo_puzzle(reader, path, 99, datetime.date(1997, 3, 29), grid, clues, set(clues), [], 20)
    cryptic = typed_as("Stone broken {way} by the old sailor in letter {n} of the set")
    puzzle, why = made(cryptic)
    assert not why and puzzle["id"] == "timesjumbo-99" and puzzle["date"] == "1997-03-29", why
    first = next(iter(cryptic))
    assert made({**cryptic, first: (cryptic[first][0], "2")})[0] is None
    assert made(typed_as("Plain thing"))[0] is None  # a whole set of them
    assert first in made(cryptic, theirs=[first])[1]


def test_a_page_s_across_heading_opens_another_list():
    import gale_jumbo_read as gjr
    long = "one of the longer clues that the cryptic list of this page prints"
    column = [*((n, long) for n in (20, 21, 22, 23, 24)), "Down", (1, long), (2, long), "Across", *((n, "Short one (5)") for n in (1, 6, 14, 15, 16, 17))]
    words = []
    for row, line in enumerate(column):
        y = 100 + 30 * row
        if isinstance(line, str):
            words.append((100, y, 180, y + 20, line))
            continue
        number, text = line
        words.append((100, y, 120, y + 20, str(number)))
        words += [(130 + 40 * i, y, 165 + 40 * i, y + 20, w) for i, w in enumerate(text.split())]
    cryptic, concise = gjr.page_lists(words, 20)
    assert [[n for n, _, _ in run] for run in concise] == [[1, 6, 14, 15, 16, 17]], concise
    assert [[n for n, _, _ in run] for run in cryptic] == [[20, 21, 22, 23, 24], [1, 2]], cryptic


def test_a_jumbo_clue_printed_under_another_light_s_number_goes_to_its_own():
    import gale_jumbo_read as gjr
    import source_rows
    grid = ["." * 23 if r % 2 == 0 else ".#" * 11 + "." for r in range(23)]
    path = Path("GALE_IF0501200334.pdf")
    day = datetime.date(1997, 3, 29)
    lights = gjr.built(path, 99, day, grid, {})["entries"]
    clues = {held.light_of(e): (f"Stone broken {e['direction']} by the old sailor in letter {chr(96 + e['number'])} of the set",
                                str(e["length"])) for e in lights}
    text, count = clues.pop("13-across")
    clues["12-across"] = text, count  # the grid opens no across light at 12
    def made():
        reader = SimpleNamespace(**{**vars(gjr), "page_lists": lambda ws, lh: ([], [])})
        return typed.jumbo_puzzle(reader, path, 99, day, grid, clues, set(clues), [], 20)
    assert made()[0] is None
    key = ("timesjumbo-99", "13-across")
    source_rows.CLUE_NUMBER_WRONG[key] = (f"12 {text} ({count})", f"13 {text} ({count})", "test")
    try:
        puzzle, why = made()
        assert not why, why
        assert {held.light_of(e): e["clue"]["text"] for e in puzzle["entries"]}["13-across"] == text
    finally:
        del source_rows.CLUE_NUMBER_WRONG[key]


def test_a_page_known_to_print_another_s_number_is_read_as_its_own():
    import gale_jumbo_read as gjr
    name = "GALE_IF0501300272.pdf"  # 1999-04-24, under the header of 04-17's No 221
    assert gjr.number_of(None, None, (221, datetime.date(1999, 4, 24)), [], name=name) == (222, "looked")
    assert gjr.number_of(None, None, (221, datetime.date(1999, 4, 17)), [], name="other.pdf") == (221, "citation")
    # a look that saw 221 printed there does not give it back
    assert typed.looked_number(222, "looked", 221, 221, True) == (222, "looked")


def test_a_jumbo_looked_at_keeps_the_number_it_prints_over_a_dated_count():
    assert typed.looked_number(219, "dated count", 220, 220, True) == (220, "prize text")
    for printed, looked in ((220, False), (219, True), (None, True)):
        assert typed.looked_number(219, "dated count", 220, printed, looked) == (219, "dated count")


def filed_jumbo(number):
    """(made(grid, clues), its grid, its clues as typed) of a Jumbo we filed off its picture, with no grid typed."""
    import file_archive_org_puzzles as fa
    import gale_jumbo_read as gjr
    from fetch_puzzle import puzzle_path
    filed = json.loads(puzzle_path("timesjumbo", number).read_text())
    grid = fa.trove_solution_ocr.puzzle_grid(filed)
    clues = {held.light_of(e): (e["clue"]["text"], e["clue"].get("enumeration")) for e in filed["entries"]}
    path = Path(f"GALE_{filed['source']['url'].split('/doc/')[1].split('/')[0]}.pdf")

    def made(rows, typed_clues):
        assert typed.typed_grid(rows, {}) == (rows, None)  # our reader's grid stands with none typed
        puzzle, why = typed.jumbo_puzzle(gjr, path, number, datetime.date.fromisoformat(filed["date"]), rows,
                                         typed_clues, set(typed_clues), [], 20)
        return puzzle, why or typed.unwhole(fa, puzzle)
    return made, grid, clues


def moved(grid, *cells):
    """`grid` with each (row, column, character) set, and the same at its half-turn partner."""
    rows, last = [list(r) for r in grid], len(grid) - 1
    for r, c, ch in cells:
        rows[r][c] = rows[last - r][last - c] = ch
    return ["".join(r) for r in rows]


def test_a_jumbo_with_no_typed_grid_is_held_by_the_light_or_clue_that_disagrees():
    made, grid, clues = filed_jumbo(570)
    puzzle, why = made(grid, clues)
    assert not why and len(puzzle["entries"]) == len(clues), why
    r, c, to = next((r, c, c + 1) for r in range(len(grid)) for c in range(len(grid) - 1)
                    if grid[r][c] == "#" and grid[r][c + 1] == ".")
    wrong_grid = moved(grid, (r, c, "."), (r, to, "#"))
    why = made(wrong_grid, clues)[1]
    assert why.startswith("gate: ") and ("-across" in why or "-down" in why), why
    light = next(k for k, (_, n) in clues.items() if n and n.isdigit())
    longer = {**clues, light: (clues[light][0], str(int(clues[light][1]) + 1))}
    assert made(grid, longer)[1] == f"gate: the count does not fit the light in ['{light}']"
    assert made(grid, {k: v for k, v in clues.items() if k != light})[1] == (
        f"gate: numbers differ from the grid's: missing ['{light}'], extra []")
    assert made(grid, {**clues, "999-down": ("A clue with no light", "4")})[1] == (
        "gate: numbers differ from the grid's: missing [], extra ['999-down']")


def test_a_jumbo_s_misprinted_count_passes_only_with_its_row_and_is_filed_as_printed():
    import source_rows
    made, grid, clues = filed_jumbo(570)
    light = next(k for k, (_, n) in clues.items() if n and n.isdigit())
    wrong = str(int(clues[light][1]) + 3)
    misprinted = {**clues, light: (clues[light][0], wrong)}
    assert made(grid, misprinted)[1] == f"gate: the count does not fit the light in ['{light}']"
    key = ("timesjumbo-570", light)
    source_rows.PRINTED_COUNT_WRONG[key] = [wrong, clues[light][1], "a test's row"]
    try:
        puzzle, why = made(grid, misprinted)
    finally:
        del source_rows.PRINTED_COUNT_WRONG[key]
    assert not why and next(e for e in puzzle["entries"] if held.light_of(e) == light)["clue"]["enumeration"] == wrong, why


def test_a_jumbo_s_linked_clue_fills_both_its_lights_in_the_order_printed():
    # No 900: "See 10" at 16 across. The filed file lacks the leader's count, so it is supplied here
    made, grid, clues = filed_jumbo(900)
    words = clues["10-across"][0]
    puzzle, why = made(grid, {**clues, "10-across": (words, "5,7")})
    lead = next(e for e in puzzle["entries"] if held.light_of(e) == "10-across")
    assert not why and lead["group"] == ["10-across", "16-across"], why
    labelled = {k: v for k, v in clues.items() if k != "16-across"}
    puzzle, why = made(grid, {**labelled, "10-across": (f"& 16 {words}", "5,7")})
    assert not why and next(e for e in puzzle["entries"] if held.light_of(e) == "10-across")["clue"]["text"] == words, why
    # a print's comma alone, "10, 16"
    puzzle, why = made(grid, {**clues, "10-across": (f", 16 {words}", "5,7")})
    assert not why and next(e for e in puzzle["entries"] if held.light_of(e) == "10-across")["clue"]["text"] == words, why
    assert made(grid, {**clues, "10-across": (f", 99 {words}", "5,7")})[1] == (
        "held: a linked clue's label is still on the words of ['10-across']")
    assert "10-across" in made(grid, {**clues, "10-across": (words, "5,8")})[1]
    # no label and no "See 10" typed: the one light with no line is the tail where the count breaks between the two
    puzzle, why = made(grid, {**labelled, "10-across": (words, "5,7")})
    assert not why and next(e for e in puzzle["entries"] if held.light_of(e) == "10-across")["group"] == ["10-across", "16-across"], why
    assert "16-across" in made(grid, {**labelled, "10-across": (words, "12")})[1]


def test_a_light_one_reading_types_twice_is_a_clue_left_over():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "c.txt"
        path.write_text("A 1 Another list's clue (4)\nA 1 The first clue (5)\nD 2 Said twice (4)\nD 2 Said twice (4)\n")
        assert held.typed_twice(path) == ["1-across"]


def test_a_typed_clue_that_would_land_nowhere_holds_the_page():
    """Listener 1110: a clue numbered "18A" must not vanish because its reader's other lines, or another reader, file."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "c.txt"
        for line in ("A 18A Pull by the ears (5)", "A 18A-19B Pull by the ears (5)", "18 Pull by the ears (5)"):
            path.write_text(f"A 18 Scotland (6)\n{line}\n")
            assert "lands on no light" in held.vanishing(path), line
        path.write_text("A 18 Scotland (6)\nA 18 Pull by the ears (5)\n")
        assert held.vanishing(path) == "a reading has two clues for ['18-across']"
        moved = {("18-across", held.words("Pull by the ears")): "19-across"}
        assert held.vanishing(path, moved) is None
        for text in ("A 18 Scotland (6)\n\nD 1 & 4 Russia (5)\nD 2 Twice (4)\nD 2 Twice (4)\n", "CUT: no foot\nA 18A Lost (5)\n"):
            path.write_text(text)
            assert held.vanishing(path) is None, text


def test_a_page_with_no_reading_of_ours_is_noted_once_and_gets_no_rows():
    wrote = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "Typed words", "enumeration": "5"}}]}
    by = {"1-across": ["sonnet", "opus"]}
    with tempfile.TemporaryDirectory() as tmp:
        table = Path(tmp) / "typed.tsv"
        assert typed.typed_record("timesjumbo-99", {}, wrote, by, table) == {}
        assert table.read_text() == "timesjumbo-99\topus, sonnet\n"
        rows = typed.typed_record("times-1", {"1-across": ("Misread words", "5")}, wrote, by, table)
        assert list(rows) == ["times-1/1-across"] and table.read_text().count("\n") == 1


def test_a_page_named_by_number_and_day_keeps_both_and_an_odd_name_is_held():
    ids, held_ = typed.identified(["indysunday-948_2008-04-27", "indysunday-9x", "indysunday-7"], {}, {}, None)
    assert ids == {"indysunday-948": ("indysunday-948_2008-04-27", "2008-04-27"), "indysunday-7": ("indysunday-7", "")}
    assert list(held_) == ["indysunday-9x"]


def test_a_renamed_puzzle_keeps_the_leaf_told_for_its_file():
    stem = "sundaytimes-1947-09-28"
    ids, _ = typed.identified([stem], {stem: "1187"}, {}, None)
    stem_of = {pid: given for pid, (given, _) in ids.items()}
    told = typed.keyed_by_id({stem: 1, ("sundaytimes", "1947-09-28"): 0}, stem_of)
    assert told["sundaytimes-1187"] == 1 and told[stem] == 1 and told[("sundaytimes", "1947-09-28")] == 0


def test_a_linked_label_typed_bare_after_the_lines_number_is_read_as_one():
    said = typed.bracketed_label("12-across", "15, 17 and 26 Is able to have something")
    assert said == "(12, 15, 17 and 26) Is able to have something" and typed.labelled("12-across", said)
    for words in ("15, 17 and 26 are all at sea", "2 and 3 Make five"):
        assert typed.bracketed_label("12-across", words) == words


def test_a_blank_margin_typed_round_a_grid_is_dropped():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "a.grid")
        path.write_text("#####\n#r.r#\n#b+.#\n#####\n")
        assert typed.barred_rows(path) == ["r..", ".r."]  # the bars left on the new border go too
        path.write_text("....#\n.##.#\n....#\n#####\n")
        assert typed.grid_rows(path) == ["....", ".##.", "...."]


def test_a_grid_with_a_blank_row_or_column_is_not_filed():
    def puzzle(cols):
        return {"dimensions": {"rows": 3, "cols": cols},
                "entries": [{"direction": "across", "position": {"x": 0, "y": y}, "length": 3} for y in (0, 2)]}
    assert typed.unwhole(None, puzzle(3)) == "held: no white cell in row 2 of the grid"
    full = puzzle(3)
    full["entries"].append({"direction": "down", "position": {"x": 0, "y": 0}, "length": 3})
    assert typed.blank_line(full) is None
    assert typed.blank_line({**full, "dimensions": {"rows": 3, "cols": 4}}) == "held: no white cell in column 4 of the grid"


def test_a_solid_line_stands_only_on_its_row_a_wall_and_two_typings_alike():
    wall = [r[:4] + "#" + r[5:] for r in ROWS]  # the middle column solid: two halves
    row, two = {"telegraph-0": {"column 5": "seen"}}, {"opus": wall, "sonnet": wall}
    assert typed.solid_lines("telegraph-0", two, row) == {"column 5"}
    assert typed.solid_lines("telegraph-1", two, row) == set()  # another page's row
    assert typed.solid_lines("telegraph-0", two, {"telegraph-0": {"column 4": "seen"}}) == set()  # another line's
    assert typed.solid_lines("telegraph-0", two, {}) == set()
    for grids in ({"opus": wall}, {"opus": wall, "opus-2": wall}, {"opus": wall, "sonnet": ROWS}, {"opus": ROWS, "sonnet": ROWS}):
        assert typed.solid_lines("telegraph-0", grids, row) == set(), sorted(grids)
    puzzle = {"dimensions": {"rows": 1, "cols": 9},
              "entries": [{"direction": "across", "position": {"x": x, "y": 0}, "length": 4} for x in (0, 5)]}
    assert typed.blank_line(puzzle) == "held: no white cell in column 5 of the grid"
    assert typed.blank_line(puzzle, {"column 4"}) == "held: no white cell in column 5 of the grid"
    assert typed.blank_line(puzzle, {"column 5"}) is None


def test_a_square_printed_with_two_letters_lengthens_its_lights_where_two_readers_typed_it(tmp_path):
    """Independent 6,809: OF is printed in the centre square, and the counts fit only with both letters."""
    fa = SimpleNamespace(concise_gale=lambda *a, **k: False, GALE_TELEGRAPH=None)
    clues = {"1-across": ("A first one", "5"), "1-down": ("A second one", "4")}

    def read(**typed_by):
        folder = Path(tempfile.mkdtemp(dir=tmp_path))
        for name in ("opus", "sonnet"):
            (folder / name).mkdir()
            (folder / name / "independent-0.txt").write_text("A 1 A first one (5)\n")
        for name, line in typed_by.items():
            (folder / name.replace("_", "-")).mkdir(exist_ok=True)
            (folder / name.replace("_", "-") / "independent-0.printed").write_text(line)
        copy_ = {"id": "independent-0", "entries": [
            {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "clue": {}},
            {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 4, "clue": {}}]}
        return copy_, typed.printed_squares(copy_, folder, "independent-0")
    copy_, why = read(opus="row 1, column 3: OF\n", sonnet="1 3 OF")
    assert why is None
    assert (copy_["printed"], copy_["fullSquares"]) == ([{"x": 2, "y": 0, "letter": "OF"}], [{"x": 2, "y": 0, "holds": "OF"}])
    assert typed.held_copies.typed_copy(fa, copy_, clues)[1] is None
    assert "1-down" in typed.held_copies.typed_copy(fa, copy_, {**clues, "1-down": ("A second one", "5")})[1]
    bare, why = read()
    assert why is None and "printed" not in bare and "fullSquares" not in bare
    assert "1-across" in typed.held_copies.typed_copy(fa, bare, clues)[1]
    for said, files in (("two readers alike", {"opus": "1 3 OF"}), ("two readers alike", {"opus": "1 3 OF", "opus_2": "1 3 OF"}),
                        ("two readers alike", {"opus": "1 3 OF", "sonnet": "1 3 ON"}), ("two readers alike", {"opus": "1 3 OF", "sonnet": "1 2 OF"}),
                        ("is not lines", {"opus": "1 3 O", "sonnet": "1 3 O"}), ("is not lines", {"opus": "", "sonnet": ""}),
                        ("a black square", {"opus": "2 2 OF", "sonnet": "2 2 OF"}),
                        ("one twice", {"opus": "1 3 OF\n1 3 ON", "sonnet": "1 3 OF\n1 3 ON"})):
        copy_, why = read(**files)
        assert why and said in why and "printed" not in copy_, (files, why)


def test_a_folder_holding_a_grid_alone_is_a_reading_of_the_grid():
    with tempfile.TemporaryDirectory() as d:
        for name, ext in (("sonnet", "txt"), ("sonnet", "grid"), ("solution", "grid")):
            (Path(d) / name).mkdir(exist_ok=True)
            (Path(d) / name / f"telegraph-0.{ext}").write_text(".#\n..\n")
        assert typed.typed_grids(Path(d), "telegraph-0") == {n: [".#", ".."] for n in ("solution", "sonnet")}
        assert list(typed.readers_of(Path(d))["telegraph-0"]) == ["sonnet"]
        # so a closer look holding a grid alone is the second typed grid of a page
        assert typed.typed_grid(None, typed.typed_grids(Path(d), "telegraph-0"))[1] != "held: no grid of ours, and not two typed"


def test_a_blank_margin_takes_the_paper_s_tone():
    import numpy as np
    page = np.full((4, 8), 255, dtype=np.uint8)
    page[:, :4] = [180, 10, 180, 180]
    toned = typed.margin_toned(page)
    assert (toned[:, 4:] == 180).all() and (toned[:, :4] == page[:, :4]).all()
    assert typed.margin_toned(page[:, :4]) is None and typed.margin_toned(page[:, 4:]) is None


def test_a_list_counting_only_its_answers_of_several_words_is_a_countless_one():
    some = {"1-across": ("A", None), "2-down": ("B", "3,2"), "3-down": ("C", None)}
    assert held.mostly_countless(some)
    assert not held.mostly_countless({**some, "4-down": ("D", "5"), "5-down": ("E", "4")})


def test_a_label_the_grid_bears_out_becomes_the_link():
    def entry(number, direction, length):
        return {"number": number, "direction": direction, "length": length, "clue": {}}
    copy_ = {"entries": [entry(3, "down", 7), entry(21, "across", 8)]}
    clues = {"3-down": ("(3, 21) What Caesar granted?", "7,8")}
    assert typed.link_labels(copy_, clues) == {"3-down": ("What Caesar granted?", "7,8")}
    assert copy_["entries"][0]["group"] == ["3-down", "21-across"]
    assert copy_["entries"][1]["clue"] == {"text": "See 3 down"}
    short = {"3-down": ("(3, 21) What Caesar granted?", "7")}
    assert typed.link_labels({"entries": [entry(3, "down", 7), entry(21, "across", 8)]}, short) == short
    held_copy = {"entries": [{**entry(3, "down", 7), "group": ["3-down", "21-across"]}, entry(21, "across", 8)]}
    assert typed.link_labels(held_copy, clues)["3-down"] == ("What Caesar granted?", "7,8")


def test_a_refusal_for_date_order_is_judged_afresh():
    row = {"refused": "No 13554 on 1969-06-30 is out of date order with No 13553 on 1969-07-04"}
    assert typed.unjudged("e", row, "", {"number": 13554})
    assert not typed.unjudged("e", {"refused": "No 1 is already filed for 1930-01-01, not 1930-01-02"}, "", {"number": 1})


def test_a_misprinted_clue_number_comes_off_the_words():
    table = {("beelzebub-985", "31-across"): ("313 Inexperienced characters (10, 2 words)",
                                             "31 Inexperienced characters (10, 2 words)", "crop")}
    clues = {"31-across": ("3 Inexperienced characters (10, 2 words)", None), "1-down": ("3 other words", "4")}
    assert typed.number_slips("beelzebub-985", clues, table) == {
        "31-across": ("Inexperienced characters (10, 2 words)", None), "1-down": ("3 other words", "4")}


def test_a_square_bracket_stands_only_where_a_crop_printed_it():
    import ocr_clues
    import source_rows
    seen = source_rows.PRINTED_LETTERS["beelzebub-431", "11-across"][0]
    assert ocr_clues.bled(seen) is None
    assert ocr_clues.bled(seen.replace("Littoral", "Coastal"))


def test_a_count_with_its_words_after_a_dash_is_the_lights_count():
    assert typed.dash_counts({"13-across": ("Cut outside venue (9 \u2013 2 words)", None), "1-down": ("Plain (2 words)", "4")}) == {
        "13-across": ("Cut outside venue (2 words)", "9"), "1-down": ("Plain (2 words)", "4")}


def test_a_count_keeps_its_apostrophe_and_loses_the_dots_of_omission():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "canberra-880206.txt"
        path.write_text("D 5 I must get on with my work! (1'2,3,2,3,2,2)\nD 9 Red Letter days (4, 3, 6 ...)\n",
                        encoding="utf-8")
        assert held.typed_clues([path]) == ({"5-down": ("I must get on with my work!", "1'2,3,2,3,2,2"),
                                             "9-down": ("Red Letter days", "4,3,6")}, None)


def test_a_typed_clue_whose_printed_number_the_grid_lacks_is_compared_where_it_was_laid():
    puzzle = {"entries": [{"number": 9, "direction": "across", "clue": {"text": "Lane MS involving a saint"}},
                          {"number": 1, "direction": "across", "clue": {"text": "Footballer"}}]}
    words = {"6-across": "Lane MS involving a saint", "1-across": "Footballer"}
    assert typed.reworded(puzzle, typed.relaid_numbers(puzzle, words)) == []
    assert typed.reworded(puzzle, typed.relaid_numbers(puzzle, {**words, "6-across": "Other words"})) == ["6-across"]


def test_a_refuted_held_copy_whose_page_is_another_numbers_is_refused_not_a_crash():
    known = {"e": ("e", {"number": 13553}, "", {"number": 13553})}
    assert typed.stale_pages(known, "e") == known
    kept = typed.not_elsewhere(known, 13553, {"1969-07-04": 13558}, lambda edition: "1969-07-04")
    assert typed.stale_pages(kept, "e") == {}
    assert "no ledger row" in typed.new_copy(None, typed.stale_pages(kept, "e"), {})[2]


def test_a_light_two_linked_answers_share_points_at_both():
    lights = ((7, "across", 7), (8, "across", 6), (11, "across", 8), (18, "down", 4), (23, "across", 5), (14, "down", 6))
    copy_ = {"entries": [{"number": n, "direction": d, "length": k} for n, d, k in lights]}
    clues = {"7-across": ("(7, 11) Payment", "15"), "8-across": ("(8, 11, 18D) Good", "18"),
             "11-across": ("See 7 and 8", None), "18-down": ("See 8 and 23", None),
             "23-across": ("(23, 18D) Arrangement", "9"), "14-down": ("Words", "6")}
    laid, grouped = held.label_links(copy_, clues)
    assert held.linked_tails(grouped, laid, {e: k for n, d, k in lights for e in [f"{n}-{d}"]}) == {
        "7-across": ["7-across", "11-across"], "8-across": ["8-across", "11-across", "18-down"],
        "23-across": ["23-across", "18-down"]}
    assert laid["11-across"] == ("See 7 and 8", None)
    # A shared light the list prints no line for points at each answer that takes it, too
    bare = {k: v for k, v in clues.items() if k != "18-down"}
    laid, grouped = held.label_links(copy_, bare)
    assert laid["18-down"] == ("See 8 and 23", None) and "selfClued" not in grouped["entries"][4]
    assert [e["group"] for e in grouped["entries"] if e["number"] == 23] == [["23-across", "18-down"]]
    assert held.points_at("See 11 and 16", 16, "down") and not held.points_at("See 11 and 16", 1, "down")
    assert not held.points_at("See 1 down", 1, "across") and not held.points_at("See 7 and 8 words", 7, "across")


def test_two_counts_joined_by_and_are_read_as_the_count():
    with tempfile.TemporaryDirectory() as d:
        (path := Path(d) / "a.txt").write_text("A 7 It comes from tobacco (8 and 6)\n")
        assert held.typed_clues([path])[0] == {"7-across": ("It comes from tobacco", "8 and 6")}


def test_a_terse_down_list_that_fits_its_grid_is_no_quicks():
    import file_archive_org_puzzles as fa
    long = [{"text": "one two three four five"}] * 10
    terse = [{"text": "Boy king?"}] * 10
    paper = fa.GALE_TELEGRAPH
    assert fa.concise_gale(paper, {"across": long, "down": terse})
    assert not fa.concise_gale(paper, {"across": long, "down": terse}, fitted=True)
    assert fa.concise_gale(paper, {"across": terse, "down": terse}, fitted=True)


def test_a_clue_read_alike_keeps_the_light_number_it_cites():
    import file_held_copies as held
    assert "13" in held.odd_alike("One of 13 Mack nearly went up to watch", {13, 15})
    assert "13" not in held.odd_alike("One of 13 Mack nearly went up to watch", {15})


def test_the_leaf_is_the_one_the_typed_picture_was_cut_from():
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        leaves = [t / "leaf_0000.jpg", t / "leaf_0001.jpg"]
        for leaf, body in zip(leaves, (b"sport", b"crossword")):
            leaf.write_bytes(body)
        (t / "held.jpg").write_bytes(b"crossword")
        (t / "manifest.jsonl").write_text(
            json.dumps({"page": "a", "source": str(t / "held.jpg")}) + "\n"
            + json.dumps({"page": "b", "source": str(leaves[0])}) + "\n"
            + json.dumps({"page": "b", "source": str(leaves[1])}) + "\n")
        cuts = typed.cut_scans([t / "manifest.jsonl"])
        assert typed.cut_leaf(leaves, cuts["a"]) == leaves[1]
        assert "b" not in cuts  # two scans told: no leaf
        assert typed.cut_leaf(leaves, t / "gone.jpg") is None


def test_a_daily_story_wants_two_readers_who_type_it_alike():
    copy_ = {"id": "telegraph-9999999", "entries": [{"number": 1, "direction": "across", "length": 5, "clue": {"text": "misread"}},
                                                    {"number": 2, "direction": "down", "length": 3, "clue": {"text": ""}}]}
    with tempfile.TemporaryDirectory() as t:
        folders = {name: Path(t) / name for name in ("opus", "sonnet")}

        def told(*texts):
            for folder, text in zip(folders.values(), texts, strict=True):
                folder.mkdir(exist_ok=True)
                (folder / "p.loose").write_text(text and f"= {text}\n")
            return typed.daily_story(copy_, folders, "p")
        said = "We 1 across (5) the 2 down (3)."
        puzzle, why = told(said, said)
        assert why is None and puzzle["runningClues"] and puzzle["offGrid"] == [{"noAnswer": True, "clue": {"text": said}}]
        assert all(e["clue"] == {"lines": []} for e in puzzle["entries"])
        assert "differ" in told(said, said.replace("We", "He"))[1]
        assert "two readers" in told(said, "")[1]
        assert "no cite of 2-down" in told("We 1 across (5).", "We 1 across (5).")[1]
        assert told("A list line", "A list line") is None


def test_a_count_inside_a_clue_the_page_ends_on_none_is_its_own_words():
    import interleaved

    def marked(pid, text, count=None):
        counted = [{"number": n, "direction": "across", "length": 5, "clue": {"text": t, "enumeration": "5"}}
                   for n, t in enumerate(("Fruit", "Beast", "River", "Poet", "Dance", "Tree"), 1)]  # the list prints counts
        p = {"id": pid, "entries": [
            *counted, {"number": 15, "direction": "down", "length": 3, "clue": {"text": "Vehicle (3) which,"}},
            {"number": 16, "direction": "down", "length": 3, "clue": {"text": text, **({"enumeration": count} if count else {})}}]}
        typed.printed_repeats(p, {}, {"opus": None, "sonnet": None})
        return p["entries"][-1]["clue"].get("printedReference")
    own = "if this colour (3), is found in Yorkshire"
    assert interleaved.interleaved_clues({"16-down": own})
    assert marked("telegraph-4286", own)
    assert not marked("telegraph-4285", own)  # no row
    assert not marked("telegraph-4286", own, "4")  # a count at the line's end, and not this light's
    assert not marked("telegraph-4286", "if this colour (3) Found in Yorkshire")  # a second clue run in


def test_a_lights_number_inside_a_clue_stands_where_every_reader_and_the_look_saw_it():
    def marked(text, names):
        p = {"id": "indysunday-1", "entries": [
            {"number": 20, "direction": "across", "length": 3, "clue": {"text": "Vehicle", "enumeration": "3"}},
            {"number": 14, "direction": "down", "length": 3, "clue": {"text": text, "enumeration": "3"}}]}
        typed.printed_repeats(p, {"14-down": names}, {"opus": None, "sonnet": None})
        return p["entries"][1]["clue"].get("printedReference")
    every = ["opus", "sonnet", "look"]
    assert marked("Hymn for struggling 20A writer", every)
    assert not marked("Hymn for struggling 20A writer", ["opus", "sonnet"])  # no look at the page
    assert not marked("Hymn for struggling 20A writer", ["sonnet", "look"])  # one reader has it otherwise
    assert not marked("Hymn for struggling 21A writer", every)  # no such light: a neighbour's number leaked in
    assert not marked("Hymn for struggling 20 Vehicle", every)  # a neighbour's clue run in, its number bare


def test_a_count_opening_on_two_word_in_the_singular_is_read(tmp_path):
    def read(line):
        (tmp_path / "a.txt").write_text(f"A 20 {line}\n", encoding="utf-8")
        return typed.typed_clues([tmp_path / "a.txt"])[0]["20-across"]
    assert read("Colour of value now-a-days (two word\u20143, 4)") == ("Colour of value now-a-days (two word)", "3,4")
    assert not read("Colour of value now-a-days (three word\u20143, 4)")[1]  # the figures are not three words


def test_a_sentence_after_a_clues_own_count_stands_where_its_row_quotes_the_whole_line():
    import interleaved

    def marked(pid, text):
        p = {"id": pid, "entries": [{"number": 17, "direction": "across", "length": 3, "clue": {"text": text}}]}
        typed.printed_repeats(p, {}, {"opus": None, "sonnet": None})
        return p["entries"][0]["clue"].get("printedReference")
    line = "Vessel (3) A girl and her parents make a fine view round the square"
    assert not interleaved.figures_stand("17-across", {"17-across": line})
    assert marked("telegraph-3735", line)
    assert not marked("telegraph-3734", line)  # no row
    assert not marked("telegraph-3735", "Vessel (3) A girl and her parents")  # not the line the row quotes


#: A light whose clue no one typed: the list is not whole, so no clue is known for a line of its own (typed.standing).
UNTYPED = {"number": 40, "direction": "down", "length": 3, "clue": {"text": ""}}


def test_a_repeat_in_a_list_that_is_not_whole_stands_only_on_two_readers_and_a_look_at_the_picture():
    import interleaved
    import source_rows

    def puzzle(*more):
        clues = {(16, "across"): "Something to eat in the revolution", (18, "across"): "Something to eat in the lounge",
                 (1, "down"): "The food of love, say?", (9, "down"): "The food of love, say?"}
        return {"entries": [*({"number": n, "direction": d, "clue": {"text": t}} for (n, d), t in clues.items()), *copy.deepcopy(more)]}

    def refused(p):
        texts = {typed.held_copies.light_of(e): e["clue"]["text"] for e in p["entries"]}
        return (source_rows.duplicated_clues(p["entries"], one_list=True),
                sorted(interleaved.interleaved_clues(texts, None, interleaved.printed_repeats(p["entries"]))))
    lights = ("16-across", "18-across", "1-down", "9-down")
    readers = {"opus": None, "sonnet": None}
    for names in (["opus", "sonnet"], ["opus", "eye"], ["opus"]):  # no look, or one reading alone
        p = puzzle(UNTYPED)
        typed.printed_repeats(p, {k: names for k in lights}, readers)
        assert refused(p) == ([["1-down", "9-down"]], ["16-across", "18-across"]), names
        p = puzzle()  # a whole list has each clue on its own line: the repeat is the page's
        typed.printed_repeats(p, {k: names for k in lights}, readers)
        assert refused(p) == ([], []), names
    p = puzzle(UNTYPED)
    typed.printed_repeats(p, {k: ["opus", "sonnet", "eye"] for k in lights}, readers)
    assert refused(p) == ([], []) and all(e["clue"]["printedRepeat"] for e in p["entries"][:4])
    p = puzzle(UNTYPED)  # one of a pair unseen: the pair is still refused
    typed.printed_repeats(p, {**{k: ["opus", "sonnet", "eye"] for k in lights}, "9-down": ["opus", "sonnet"]}, readers)
    assert refused(p) == ([["1-down", "9-down"]], [])


def test_a_clue_the_page_prints_again_with_a_word_more_is_not_read_twice_once_both_were_looked_at():
    import fa_clues

    def puzzle():
        clues = {16: "Mixed in 31 across", 18: "Also mixed in 31 across"}
        return {"entries": [*({"number": n, "direction": "down", "length": 3, "clue": {"text": t, "enumeration": "3"}}
                              for n, t in clues.items()), copy.deepcopy(UNTYPED)]}

    both = [("16-down", "18-down")]
    p = puzzle()  # no look: still one clue on two lights
    typed.printed_repeats(p, {"16-down": ["sonnet"], "18-down": ["sonnet"]}, {"sonnet": None})
    assert fa_clues.read_twice(p) == both
    typed.printed_repeats(p, {"16-down": ["sonnet", "eye"], "18-down": ["sonnet"]}, {"sonnet": None})
    assert fa_clues.read_twice(p) == both
    typed.printed_repeats(p, {"16-down": ["sonnet", "eye"], "18-down": ["sonnet", "eye"]}, {"sonnet": None})
    assert fa_clues.read_twice(p) == []


def test_on_a_page_with_one_reader_a_look_at_each_of_two_alike_clues_is_their_second_reading():
    import interleaved
    import source_rows
    # sundaytimes-316 and -324 as typed: a clue that ends on the whole of another, and one clue printed on two lights
    words = {(10, "across"): "Musical instrument.", (31, "across"): "This pipe is a musical instrument.",
             (7, "down"): "English river.", (18, "down"): "English river."}
    lights = [f"{n}-{d}" for n, d in words]

    def refused(by):
        p = {"entries": [*({"number": n, "direction": d, "clue": {"text": t}} for (n, d), t in words.items()), copy.deepcopy(UNTYPED)]}
        typed.printed_repeats(p, by, {"sonnet": None})
        texts = {typed.held_copies.light_of(e): e["clue"]["text"] for e in p["entries"]}
        return (source_rows.duplicated_clues(p["entries"]),
                sorted(interleaved.interleaved_clues(texts, None, interleaved.printed_repeats(p["entries"]))))
    held = ([["7-down", "18-down"]], ["31-across"])
    assert refused({k: ["sonnet"] for k in lights}) == held  # no look
    assert refused({k: ["l1"] for k in lights}) == held  # a look and no reading of the page
    assert refused({k: ["sonnet", "l1"] for k in lights}) == ([], [])
    one_look = {"31-across": ["sonnet", "l1"], "7-down": ["sonnet", "l1"]}  # each pair with one clue unseen
    assert refused({k: one_look.get(k, ["sonnet"]) for k in lights}) == held


def test_a_number_with_its_stop_that_two_readers_typed_alike_stands():
    import file_trove_puzzles as ftp
    text = "Point to 58. It's a trick!"
    odd = ftp.typed_printed(text)
    assert odd == ["58."] and ftp.ocr_clues.fault(text, "7", 7) and ftp.ocr_clues.fault(text, "7", 7, odd) is None


def test_a_further_light_two_answers_share_names_both_heads_and_one_clued_for_itself_is_self_clued():
    import file_trove_puzzles as ftp
    import repair_fetched
    entries = [{"number": n, "direction": d, "length": length, "clue": {"text": t, "enumeration": enum}, **g}
               for n, d, length, t, enum, g in (
                   (8, "across", 8, "The alternative is a matter of degrees", "8,6", {"group": ["8-across", "9-across"]}),
                   (9, "across", 6, "Swift's egg-breaker in a scrambled version", "6,6", {"group": ["9-across", "22-down"]}),
                   (22, "down", 6, "See 9 across", "", {}))]
    puzzle = {"entries": entries}
    assert repair_fetched.self_clue_tails(puzzle) == [("8-across", "9-across")]
    assert entries[0]["selfClued"] == ["9-across"]


def test_a_further_light_two_answers_share_points_at_both_heads():
    import file_trove_puzzles as ftp
    grid = ["...", ".#.", "..."]
    laid = {"1-across": ("Red rose", "3,3", ["1-across", "3-across"]),
            "1-down": ("Green leaf", "3,3", ["1-down", "3-across"]), "2-down": ("Old oak", "3", None)}
    got, why = ftp.typed_vote(laid, grid, set())
    assert why is None and got["3-across"][0] == "See 1 and 1 down"


def test_a_count_the_print_left_unclosed_is_taken_only_where_it_fills_the_light():
    import file_trove_puzzles as ftp
    said = {"one": {"14-down": ("Cure for snake-bite (6-4", None), "1-across": ("(1, 2) Red rose (3, 3", None),
                    "3-down": ("Green leaf (7-4", None), "4-down": ("Old oak (10", "3")}}
    typed.closed_counts(said, {"14-down": 10, "1-across": 3, "2-across": 3, "3-down": 10, "4-down": 10})
    assert said["one"] == {"14-down": ("Cure for snake-bite", "6-4"), "1-across": ("(1, 2) Red rose", "3,3"),
                           "3-down": ("Green leaf (7-4", None), "4-down": ("Old oak (10", "3")}
    grid = ["...", ".#.", "..."]
    laid = {"1-across": ("Red rose (3", None, None), "1-down": ("Green leaf", "3", None),
            "2-down": ("Old oak", "3", None), "3-across": ("Tall elm", "3", None)}
    got, why = ftp.typed_vote(dict(laid), grid, set(laid))
    assert why is None and got["1-across"] == ("Red rose", "3", None)
    got, why = ftp.typed_vote({**laid, "1-across": ("Red rose (4", None, None)}, grid, set(laid) - {"1-across"})
    assert why is not None and got["1-across"] == ("Red rose (4", None, None)


def test_a_typed_light_the_page_prints_no_clue_for_is_laid_blank_only_when_named():
    import file_trove_puzzles as ftp
    grid = ["...", ".#.", "..."]
    laid = {"1-across": ("Red rose", "3", None), "1-down": ("Green leaf", "3", None), "2-down": ("Old oak", "3", None)}
    assert ftp.typed_vote(dict(laid), grid, set())[1][0] == "lights-without-clue"
    got, why = ftp.typed_vote(dict(laid), grid, set(), {"3-across"})
    assert why is None and got["3-across"] == ("", None, None)


def test_a_misnumbered_clue_frees_its_printed_light_of_our_reading():
    row = {("canberra-0", "2-down"): ["1 Old oak (3)", "2 Old oak (3)", ""]}
    own = {"1-down": ("Old oak", "3")}
    with mock.patch.dict(source_rows.CLUE_NUMBER_WRONG, row):
        assert typed.own_left("canberra-0", {"2-down": ("Old oak", "3")}, own) == {}
        assert typed.own_left("canberra-0", {"2-down": ("Old oak", "3"), "1-down": ("Elm", "3")}, own) == own


def test_a_linked_lights_own_printed_count_is_taken_for_it():
    import file_trove_puzzles as ftp
    typed_ = {"11-across": ("See 8 Across", "6")}
    puzzle = {"entries": [{"number": 11, "direction": "across", "length": 6, "clue": {"text": "See 8 Across"}}]}
    assert ftp.counts_changed(ftp.pointer_counts(puzzle, typed_), typed_) is None
    assert puzzle["entries"][0]["clue"]["enumeration"] == "6"
    short = {"entries": [{"number": 11, "direction": "across", "length": 7, "clue": {"text": "See 8 Across"}}]}
    assert ftp.counts_changed(ftp.pointer_counts(short, typed_), typed_)


def test_two_linked_answers_over_the_same_lights_each_keep_their_own():
    import groups
    import repair_fetched
    puzzle = {"id": "canberra-0", "entries": [
        {"number": n, "direction": "across", "length": 4, "group": [f"{n}-across", f"{m}-across"],
         "clue": {"text": "Old oak", "enumeration": "8"}} for n, m in ((13, 18), (18, 13))]}
    repair_fetched.self_clue_tails(puzzle)
    assert [groups.self_clued(e) for e in puzzle["entries"]] == [{"18-across"}, {"13-across"}]


def test_one_clue_two_readers_typed_under_two_numbers_is_compared_once():
    puzzle = {"entries": [{"number": 19, "direction": "down", "clue": {"text": "Loose Greek character"}}]}
    words = {"10-down": "Loose Greek character", "19-down": "Loose Greek character"}
    assert typed.reworded(puzzle, typed.relaid_numbers(puzzle, words)) == []
    assert typed.reworded(puzzle, typed.relaid_numbers(puzzle, {**words, "10-down": "Other words"})) == ["10-down"]


def test_a_printed_bracket_inside_a_clue_or_naming_one_is_not_its_count():
    import file_trove_puzzles as ftp
    typed_ = {"8-down": ("Union basher (18) you know", "5,3"), "1-across": ("Red rose", "3")}
    got, why = ftp.typed_lists(typed_)
    assert why is None and got["down"][0]["text"] == "Union basher (18) you know"
    assert ftp.refers("It has gone to one's bed (15).", "7,2,4", 13, "9-down", {9, 15})
    assert not ftp.refers("It has gone to one's bed (13)", "7,2,4", 13, "9-down", {9, 13})
    assert not ftp.refers("It has gone to one's bed (15)", "7,2", 13, "9-down", {9, 15})


def test_a_lone_p_passes_before_a_page_or_per_as_two_readers_typed_it():
    import file_trove_puzzles as ftp
    import ocr_clues
    for clue in ("Read p. 1 account of leak", "A crazy ten p. per gall. now", "Heroine of the Nights x 2?"):
        assert ocr_clues.suspect(clue, printed=ftp.typed_printed(clue)) == [] and ocr_clues.suspect(clue)
    assert ocr_clues.suspect("Read p. the account", printed=ftp.typed_printed("Read p. the account"))


def test_a_clue_the_page_prints_last_under_a_number_no_light_has_is_read_where_printed():
    import file_trove_puzzles as ftp
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]  # 1, 4 and 5 across; 1, 2 and 3 down
    words = ("Red rose", "Wet elm", "Old oak", "Big ash", "Tall fir", "Low yew")
    lines = dict(zip(("1-across", "4-across", "2-across", "1-down", "2-down", "3-down"), ((w, "5") for w in words)))
    parsed, why = ftp.typed_lists(lines)
    assert why is None and [c.get("printedLast", False) for c in parsed["across"]] == [False, True, False]
    laid, why = ftp.match(parsed, rows)
    assert why is None and laid["5-across"][0] == "Old oak" and laid["4-across"][0] == "Wet elm"
    # a list in order is marked nowhere
    parsed, _ = ftp.typed_lists(dict(zip(("1-across", "4-across", "5-across", "1-down", "2-down", "3-down"),
                                         ((w, "5") for w in words))))
    assert not any("printedLast" in c for c in parsed["across"] + parsed["down"])


def test_a_count_two_readers_typed_is_never_rewritten_to_fit_its_light():
    import file_trove_puzzles as ftp

    def puzzle(count):
        return {"entries": [{"number": 21, "direction": "down", "length": 7,
                             "clue": {"text": "Almost replete toff is radiant", **({"enumeration": count} if count else {})}}]}
    typed_ = {"21-down": ("Almost replete toff is radiant", "6")}
    assert "21-down: the page prints (6), (7)" in ftp.counts_changed(puzzle("7"), typed_)
    assert "no count" in ftp.counts_changed(puzzle(None), typed_)
    assert ftp.counts_changed(ftp.as_printed_counts(puzzle("7"), {"21-down": "6"}), typed_) is None
    assert ftp.counts_changed(puzzle("5,2"), {"21-down": ("", "5.2")}) is None
    assert ftp.counts_changed(puzzle("7"), {"21-down": ("Almost replete toff is radiant", None)}) is None


def test_a_line_the_page_prints_with_no_count_stands_only_where_it_is_named():
    table = {"beelzebub-48": {"8-across": "Themeword", "1-down": "Themeword"}}
    clues = {"8-across": ("Themeword", None), "1-down": ("Themeword", "6"), "10-across": ("Lost its count", None)}
    uncounted = typed.uncounted_of("beelzebub-48", clues, table)
    assert uncounted == {"8-across"}  # one typed with a count is held to it
    lengths = {"8-across": 5, "1-down": 6, "10-across": 4}
    assert "['10-across']" in held.misfit(lengths, clues, uncounted=uncounted)
    assert held.misfit(lengths, {**clues, "10-across": ("Kept its count", "4")}, uncounted=uncounted) is None


def test_a_tls_page_takes_number_and_date_from_its_citation_and_a_stand_in_is_never_opened():
    rows, opened, built = ["...", ".#.", "..."], [], []

    def images(path):
        opened.append(path.name)
        return [("img", "cite")]

    def build(number, day, grid, *args, **kw):
        built.append((number, day, grid, kw))
        return {"date": day.isoformat()}
    cited = [(120, datetime.date(1994, 1, 14))]
    gts = SimpleNamespace(gi=SimpleNamespace(images=images), cite_of=lambda cite: cited[0],
                          page_grid=lambda img, gpath: ((0, 0, 1, 1), None, "grid unread"),
                          jr=SimpleNamespace(DOC_ID=re.compile(r"EX\d+")))
    fa = SimpleNamespace(build=build, held_dates=lambda series: {})
    with tempfile.TemporaryDirectory() as tmp:
        stand_in = Path(tmp) / "GALE_EX2.pdf"
        stand_in.symlink_to(Path(tmp) / ".not-copied")
        (Path(tmp) / ".not-copied").write_text("")
        copy_, why = typed.tls_copy(gts, fa, stand_in, 120, "", {"a": rows})
        assert copy_ is None and "not copied" in why and not opened
        pdf = Path(tmp) / "GALE_EX1.pdf"
        for number, day in ((121, ""), (120, "1994-01-21")):
            copy_, why = typed.tls_copy(gts, fa, pdf, number, day, {"a": rows})
            assert copy_ is None and why.startswith("gate: number and date disagree"), why
        # with no grid of our own, one typing is not enough
        copy_, why = typed.tls_copy(gts, fa, pdf, 120, "1994-01-14", {"a": rows})
        assert copy_ is None and "not two typed" in why and "grid unread" in why
        cited[0] = (None, cited[0][1])
        assert "citation" in typed.tls_copy(gts, fa, pdf, 120, "", {"a": rows})[1]
        cited[0] = (120, datetime.date(1994, 1, 14))
        gts.page_grid = lambda img, gpath: ((0, 0, 1, 1), rows, None)
        copy_, why = typed.tls_copy(gts, fa, pdf, 120, "1994-01-14", {"a": rows})
        assert not why and copy_["date"] == "1994-01-14" and built[0][:3] == (120, datetime.date(1994, 1, 14), rows)
        assert built[0][3]["url"] == "https://link.gale.com/apps/doc/EX1/TLSH?sid=bookmark-TLSH"


def test_a_pointer_set_oddly_and_a_theme_number_before_a_stop_are_read():
    import file_trove_puzzles as ftp
    got = ftp.typed_pointers({"15-across": ("(15, 19) Beat an invitation", "8"), "19-across": ("See", "15"),
                              "23-down": ("See 16 down).", ""), "2-down": ("See", "2")})
    assert got["19-across"] == ("See 15", "") and got["23-down"] == ("See 16 down", "")
    assert got["2-down"] == ("See", "2")
    assert ftp.refers("Eloper in 17 22 (19)?", "4", 4, "15-across", {15, 19})
    assert not ftp.refers("Eloper in 17 22 (19)?", "4", 5, "15-across", {15, 19})


def test_a_count_with_its_bracket_typed_as_a_9_and_a_count_of_two_cuttings_are_read():
    import file_trove_puzzles as ftp
    got = ftp.typed_pointers({"3-down": ("Rules the singer breaks 96)", ""), "5-down": ("Low (in the 19) 95)", ""),
                              "6-down": ("Born (1896)", ""), "7-down": ("Room 9 (see 93)", "")})
    assert got["3-down"] == ("Rules the singer breaks", "6") and got["5-down"] == ("Low (in the 19)", "5")
    assert got["6-down"] == ("Born (1896)", "") and got["7-down"] == ("Room 9 (see 93)", "")
    either = {"1-down": ("Dress for dinner (3, 3 or 6)", None), "2-down": ("Stupid. (4/2, 2).", None),
              "3-down": ("One part (5/5)", None), "4-down": ("Odd (3 or 4)", None), "5-down": ("Plain (6)", "6")}
    laid, printed = typed.alternative_counts(either)
    assert laid["1-down"] == ("Dress for dinner", "6") and laid["2-down"] == ("Stupid.", "4")
    assert printed == {"1-down": "Dress for dinner (3, 3 or 6)", "2-down": "Stupid. (4/2, 2)"}
    assert [laid[k] for k in ("3-down", "4-down", "5-down")] == [either[k] for k in ("3-down", "4-down", "5-down")]
    puzzle = {"entries": [{"number": 1, "direction": "down", "clue": {"text": "Dress for dinner", "enumeration": "6"}}]}
    typed.keep_alternatives(puzzle, printed)
    assert puzzle["entries"][0]["clue"] == {"text": "Dress for dinner (3, 3 or 6)", "pairedCount": True}


def test_a_kept_either_or_count_passes_the_write_check():
    for line in ("Stupid (4/2, 2)", "Stupid. (4/2, 2).", "Dress for dinner (2, 2 or 4)"):
        assert not enumeration.unsplit({"text": line, "pairedCount": True}, {4})
        assert not enumeration.disagrees({"text": line, "pairedCount": True}, {4})
    # unmarked, of another length, or one count with a stroke between its words: still a count left on the words
    assert enumeration.unsplit({"text": "Stupid (4/2, 2)"}, {4})
    assert enumeration.unsplit({"text": "Stupid (4/2, 2)", "pairedCount": True}, {9})
    assert enumeration.unsplit({"text": "Yes (3/5)", "pairedCount": True}, {8})


def test_a_look_decides_between_two_readings_our_page_spells_and_labels_a_bare_tail():
    a, b = {"17-down": ("Thou shoulds't be", "6")}, {"17-down": ("Thou shouldst be", "6")}
    clues, _, _, lines = settled(a, b, prints=lambda text: True, looks={"c": a})
    assert not lines and clues["17-down"] == ("Thou shoulds't be", "6")
    bare, held_ = {"19-across": ("7 Comments on Byron", "9")}, {"19-across": ("(19, 7D) Comments on Byron", "9")}
    clues, _, _, lines = settled(held_, bare, prints=lambda text: text.startswith("7"), looks={"c": held_})
    assert clues["19-across"] == ("(19, 7D) Comments on Byron", "9")
    one, i = {"5-down": ("(5, 1D) This evil-1 young", "9")}, {"5-down": ("(5, 1D) This evil-I young", "9")}
    clues, _, _, lines = settled(i, one, looks={"c": one})
    assert not lines and clues == one
    assert typed.untailed("1 down. Musical", [18, 1]) == "Musical"
    assert typed.untailed("12 Musical", [18, 1]) == "12 Musical"


def test_which_second_reading_shows_a_clue_with_no_count():
    text, light = "Surpasses lost causes, possibly.", "1-across"

    def shown(own=("", None), windows=(), by=("one",)):
        return typed.shows_uncounted(light, text, {light: own}, windows, by)

    def page(*lines):  # one window: a line a row, or (x, row, words)
        return [[(x, 20 * y, x + 300, 20 * y + 16, words) for x, y, words in lines]]
    two = ((0, 0, "1 Surpasses lost causes,"), (0, 1, "possibly."))
    assert not shown()  # the typing alone
    assert shown(windows=page(*two, (0, 2, "5 The next clue (4)")))
    assert shown(own=(text, None))
    assert shown(by=("one", "two"))  # a second typing
    assert not shown(own=("Other words.", None))
    assert not shown(own=(text, "4"), windows=page(*two))
    for counted in (page((0, 0, "1 Surpasses lost causes, possibly. (5)")),  # the count on its line,
                    page(*two, (0, 2, "(5)")),  # wrapped under it,
                    page(two[0], two[1], (320, 1, "(5)"))):  # or a box of its own beside it
        assert not shown(windows=counted)
        assert not shown(windows=[*page(*two), *counted], by=("one", "two"))


def test_a_row_s_words_are_no_second_reading_of_ours():
    """A "Scan reads: " row fills the empty clue of a copy made afresh with the words a reader typed."""
    entry = {"number": 1, "direction": "across", "clue": {"text": "Typed words."}}
    grid = {"number": 2, "direction": "down", "clue": {"text": "Ours.", "enumeration": "4", "countFrom": "grid"}}
    kept = typed.source_rows.corrected_clue
    typed.source_rows.corrected_clue = lambda pid, light: "Typed words." if light == "1-across" else None
    try:
        assert typed.our_reading("nation-1", {"entries": [entry, grid]}) == {"2-down": ("Ours.", None)}
    finally:
        typed.source_rows.corrected_clue = kept


def test_a_listener_light_the_table_names_is_laid_with_no_clue_and_keeps_a_count_typed_alone():
    class Sized(Fgl):
        def join(self, reading, *a, **kw):
            puzzle, verdict, x = super().join(reading, *a, **kw)
            for k, e in enumerate(puzzle["entries"]):
                e["length"], e["position"] = int(e["clue"].get("enumeration") or 6), {"x": 20 * k, "y": 20 * k}
                if e["clue"].get("noCluePrinted"):
                    e["clue"] = {"missing": True}
            return puzzle, verdict, x

    table = {"listener-7": {"3-down": "the list prints (5) alone", "4-down": "no line", "2-down": "ours has words"}}
    clues = {**LIST, "3-down": ("", "5")}
    reading = typed.listener_reading({"number": 7, "clues": {}}, clues, set())
    laid = typed.lay_unprinted("listener-7", reading, clues, {"2-down"}, table)
    assert laid["clues"]["3-down"] == {"text": "", "enumeration": "5", "noCluePrinted": True}
    assert laid["clues"]["4-down"] == {"text": "", "noCluePrinted": True}
    assert laid["clues"]["2-down"] == reading["clues"]["2-down"]
    assert typed.lay_unprinted("listener-8", reading, clues, set(), table) == reading

    puzzle, _, why = typed.listener_puzzle(Sized(), laid, [], 2)
    assert why is None
    assert {e["number"]: e["clue"] for e in puzzle["entries"] if e["number"] in (3, 4)} \
        == {3: {"enumeration": "5", "missing": True}, 4: {"missing": True}}
    assert "no clue typed for" in typed.listener_puzzle(Sized(), laid, [], 1)[2]
    ours = typed.lay_unprinted("listener-7", reading, clues, {"3-down"}, table)  # our words there are a misread
    assert typed.listener_puzzle(Sized(), ours, [], 2, {"3-down"})[2] is None
    wrong = {**laid, "clues": {**laid["clues"], "3-down": {**laid["clues"]["3-down"], "enumeration": "4"}}}

    class Six(Sized):
        def join(self, *a, **kw):
            puzzle, verdict, x = super().join(*a, **kw)
            for e in puzzle["entries"]:
                e["length"] = 6
            return puzzle, verdict, x

    assert "does not fill 3-down" in typed.listener_puzzle(Six(), wrong, [], 2)[2]


def test_a_told_group_drops_the_see_our_misread_one_laid():
    clues = {"9-down": {"text": "These are vocal", "group": ["9-down", "1-down"]}, "1-down": {"text": "See 9", "ours": True}}
    typed.lay_told_groups(clues, [["9-down", "11-down"]])
    assert clues == {"9-down": {"text": "These are vocal", "group": ["9-down", "11-down"]},
                     "11-down": {"text": "See 9D.", "ours": True}}


def test_a_number_the_page_prints_twice_sends_the_second_clue_to_its_own_light(tmp_path=None):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x.txt"
        f.write_text("A 27 Leave for moistening (6)\nA 27 Violent passion close to risk (8)\n", encoding="utf-8")
        row = {("listener-976", "37-across"): ("27 Violent passion close to risk (8)", "37-across", "printed 27")}
        with mock.patch.object(typed.source_rows, "CLUE_NUMBER_WRONG", row):
            got, why = held.typed_clues([f], typed.moved_lines("listener-976"))
    assert not why and got["27-across"] == ("Leave for moistening", "6"), got
    assert got["37-across"] == ("Violent passion close to risk", "8"), got


def test_a_mephisto_whose_bars_misread_takes_the_grid_the_numbers_and_counts_settle():
    bars = [".b.r.b..b...", ".b...b..+rr.", ".b...b..b...", "rrr+rr+rb..b", "...b.r..b...", "...+b..b+rr.",
            "rrrb...rb...", "b..b.+..b...", "...+rr+rrr+.", "...b..b...b.", "rrrb..b...b.", ".......r...."]
    clues = {k: (f"Clue for {k}", str(n)) for k, n in lights(bars).items()}
    sides = {(r, c, side): 20 if ch in (side, "+") else 4 for r, row in enumerate(bars) for c, ch in enumerate(row)
             for side in "rb" if (c < 11 if side == "r" else r < 11)}
    # two sides read wrong: a bar lost and a rule read thick
    sides[0, 3, "r"], sides[0, 0, "r"] = 4, 20
    found = {"sides": sides, "thin": 4.0}
    misread = ["r" + bars[0][1:3] + "." + bars[0][4:], *bars[1:]]
    assert typed.counted_bars(clues, [found]) == bars
    (puzzle, why), built = mephisto(clues, {None: (misread, found, None), "typed counts": (None, found, "unfit")})
    assert puzzle and not why and built[0][2] == bars
    # a count typed wrong: no grid prints the list, and the page is held as before
    light = next(iter(clues))
    wrong = {**clues, light: (clues[light][0], "12")}
    assert typed.counted_bars(wrong, [found]) is None


def test_a_mephisto_clue_printed_under_the_wrong_number_does_not_move_the_bars():
    # No 632 prints its first across clue as 1; the light starts in square 2, after a bar
    bars = ["r.b.bb..b...", "..b.brr.b...", "..+rb...+rr.", "..b.bb..b...", "rr..+r..b...", ".br+b..b+r+.",
            "rrrb...+r...", "...b.r+b.+r.", "...b...b.b..", "rrrb...+rb..", "...brrbb.b..", "..........r."]
    fitted = ["..b.bb..b.r.", *bars[1:-1], "r..........."]
    clues = {k: (f"Clue for {k}", str(n)) for k, n in lights(bars).items()}
    clues["1-across"] = clues.pop("2-across")
    reads = {None: (bars, None, None), "typed counts": (fitted, None, None)}
    assert not held.misfit(lights(fitted), clues)
    built = []

    def build(name, n, day, rows, laid, printed):
        built.append((rows, laid))
        return {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t}}
                            for k, (t, _, _) in laid.items()]}

    def run(grids, **kw):
        built.clear()
        gm = SimpleNamespace(built=build, wanted_of=lambda laid: "typed counts")
        row = {"file": "GALE_X.pdf", "number": 632, "date": "1971-05-09"}
        return typed.mephisto_puzzle(gm, row, clues, set(clues), lambda wanted: reads[wanted], grids, **kw)[1]

    # with no typed grid nothing tells a misprint from a misread bar: held, and the counts move no bar
    why = run({})
    assert why and why.startswith("held") and not built, (why, built)
    slips = []
    why = run({"opus": bars, "sonnet": bars}, slips=slips)
    assert not why and built[0][0] == bars and slips == [("1-across", "2-across")], (why, built)
    assert built[0][1]["2-across"][0] == "Clue for 2-across" and "1-across" not in built[0][1]
    # a second light that does not fit is no misprinted number
    assert typed.one_number_off(lights(bars), clues) == ("1-across", "2-across")
    assert typed.one_number_off(lights(bars), {**clues, "9-across": (clues["9-across"][0], "4")}) is None


def test_label_with_no_count_links_a_partner_the_list_prints_no_line_for():
    clues = {"20-across": ("(20, 24) rev. Charade.", None)}
    cells = {"20-across": 4, "24-across": 4, "24-down": 5}
    laid = {"20-across": {"text": clues["20-across"][0], "enumeration": None}}
    typed.label_tails(laid, {"24-across": {"text": ""}}, clues, cells)
    assert laid["20-across"]["group"] == ["20-across", "24-across"]
    assert laid["20-across"]["text"].startswith("rev. Charade")
    assert laid["24-across"]["text"] == "See 20A."


def test_grouped_label_with_a_side_letter_stays_in_the_words():
    for clues, cells in (({"6-down": ("(6U-30). How the river flows.", None), "30-down": ("See 6.", None)},
                          {"6-down": 4, "30-down": 4}),
                         ({"42-down": ("(42, 13U) Limits.", "8")}, {"42-down": 4, "13-down": 4})):
        head = next(iter(clues))
        laid = {k: {"text": t, "enumeration": c} for k, (t, c) in clues.items()}
        typed.label_tails(laid, {}, clues, cells)
        assert laid[head]["group"][0] == head and len(laid[head]["group"]) == 2
        assert laid[head]["text"] == clues[head][0]


def test_a_tail_line_that_repeats_its_label_is_no_second_head():
    """nation-1142: "(17, 3D, 2D)" over 17 across, and 2 down's own line "(2, 3) See 17 across"."""
    cells = {"17-across": 4, "3-down": 4, "2-down": 4}
    clues = {"17-across": ("(17, 3D, 2D) Fables.", "12"), "2-down": ("(2, 3) See 17 across", None)}
    laid, groups = typed.label_groups(clues, cells)
    assert groups == {"17-across": ["17-across", "3-down", "2-down"]}
    assert laid["2-down"] == ("See 17 across", None)


def test_a_column_in_the_gutters_shadow_is_brought_to_the_papers_tone():
    import numpy as np
    page = np.full((100, 100), 200.0)
    page[:, :10] = 90  # the shadow
    page[40:60, :] *= .2  # ink across both
    out = typed.evened(page)
    assert out[0, 0] == out[0, 50] == 200 and out[50, 0] == out[50, 50] == 40


def test_a_typed_preamble_is_never_dropped():
    note = "Note. Clue for 3 down is in italics."
    assert typed.unfiled_preamble(note, {"a": note, "b": note.upper()}) is None
    assert "not filed" in typed.unfiled_preamble(None, {"a": note})
    assert "not filed" in typed.unfiled_preamble(note, {"a": note, "b": note + " * A footnote too."})
    assert typed.unfiled_preamble(note, {"a": note, "b": note + " * A footnote too."}, [note]) is None
    verse = "ACROSS (1) One line. (7) Two line. (9) Three line. (11) Four line."
    assert "clue lines" in typed.unfiled_preamble(verse, {"a": verse, "b": verse})
    rules = "Five kinds: 1. Sixes. Text. 2. Tour. Text. 3. Heads. Text. 4. Print. Text."
    assert typed.unfiled_preamble(rules, {"a": rules, "b": rules}) is None
    sums = "The square of 2 less 3 is 61. The square of 0 is 1. The sum is 2. The rest make 13. No entry begins with 0."
    assert typed.unfiled_preamble(sums, {"a": sums, "b": sums}) is None
    # a look settles a reader who ran on into the clues, but not a preamble that carries them itself (Listener 423)
    assert "clue lines" in typed.unfiled_preamble(note, {"a": note, "b": f"{note} {verse}"})
    assert typed.unfiled_preamble(note, {"a": note, "b": f"{note} {verse}"}, [note]) is None
    assert "clue lines" in typed.unfiled_preamble(verse, {"a": verse, "b": note}, [verse])
    both = "ACROSS 1. Text. 5. Text. 9. Text. 10. Text. DOWN 1. Text. 2. Text. 3. Text."
    assert "clue lines" in typed.unfiled_preamble(both, {"a": both, "b": both})


def test_lost_print_names_marks_lines_and_linked_partners():
    puzzle = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "Head of it"}},
                          {"number": 5, "direction": "down", "clue": {"text": ""}}]}
    assert typed.lost_print(puzzle, {"a": {"1-across": ("Head of it", "4")}}, None) is None
    assert "marks" in typed.lost_print(puzzle, {"a": {"1-across": ("Head of it*", "4")}}, None)
    assert "nowhere" in typed.lost_print(puzzle, {"a": {"9-down": ("Another clue", "4")}}, None)
    assert "partners" in typed.lost_print(puzzle, {"a": {"1-across": ("(1, 5D) Head of it", "4")}}, None)
    # a 5 across with its clue does not stand for the blank 5 down, unless the label prints it is the 5 across
    puzzle["entries"].append({"number": 5, "direction": "across", "clue": {"text": "See 1"}})
    for label, lost in (("(1, 5D)", True), ("(1, 5)", True), ("(1, 5A)", False)):
        why = typed.lost_print(puzzle, {"a": {"1-across": (f"{label} Head of it", "4")}}, None)
        assert bool(why and "partners" in why) is lost, label
    # No 3640's "26,12a,8d": a tail told as having no line of its own is carried by the head's group, and lost without it
    linked = {"entries": [{"number": 26, "direction": "down", "clue": {"text": "Start to dig"}, "group": ["26-down", "8-down"]},
                          {"number": 8, "direction": "down", "clue": {"missing": True}}]}
    said = {"a": {"26-down": ("(26, 8D) Start to dig", "4,8")}}
    assert "partners" in typed.lost_print(linked, said, None)
    assert typed.lost_print(linked, said, None, ["8-down"]) is None
    del linked["entries"][0]["group"]
    assert "partners" in typed.lost_print(linked, said, None, ["8-down"])


def test_a_note_keeps_the_star_that_keys_a_footnote():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "a.note.txt"
        for line, said in [("preamble: * A word is wanted.", "* A word is wanted."),
                           ("preamble: *Letter missing. **Two missing.", "*Letter missing. **Two missing."),
                           ("**Preamble:** Solve it.", "Solve it."), ("**Preamble**: Solve it.", "Solve it."),
                           ("**Preamble:** * A footnote.", "* A footnote.")]:
            path.write_text(line, encoding="utf-8")
            assert typed.note_of(path) == {"preamble": said}


def test_a_label_marking_a_light_reversed_stays_in_the_words():
    for text, cells in (("(32R & 10R) About fifty.", {"32-down": 4, "10-down": 4}),
                        ("(32 & 4 (R)) Might make one go dead asleep.", {"32-down": 4, "4-down": 4})):
        clues = {"32-down": (text, "8")}
        laid = {"32-down": {"text": text, "enumeration": "8"}}
        typed.label_tails(laid, {}, clues, cells)
        assert laid["32-down"]["text"] == text


def test_a_partner_neither_the_list_nor_our_reading_clues_is_linked():
    clues = {"20-across": ("(20, 24) rev. Charade.", None)}
    cells = {"20-across": 4, "24-across": 4}
    for own in ({}, {"24-across": {"text": None}}):
        laid = {"20-across": {"text": clues["20-across"][0], "enumeration": None}}
        typed.label_tails(laid, own, clues, cells)
        assert laid["20-across"]["group"] == ["20-across", "24-across"]
    laid = {"20-across": {"text": clues["20-across"][0], "enumeration": None}}
    typed.label_tails(laid, {"24-across": {"text": "A clue of its own"}}, clues, cells)
    assert "group" not in laid["20-across"]


def test_a_replace_carries_a_preamble_sentence_the_filed_one_dropped():
    lost = "All but six of the clues are normal. Solutions are to be entered as they stand."
    whole = lost.replace("normal. ", "normal. With one exception, the definitions are offered with complements (sic). ")
    said = {"opus": whole, "sonnet": whole}
    assert typed.replaced_preamble(lost, said, {}) == (whole, None)
    assert typed.replaced_preamble(whole, said, {}) == (whole, None)
    # the typings differ: the filed one stays and the page is held
    preamble, why = typed.replaced_preamble(lost, {"opus": whole, "sonnet": whole.replace("sic", "sick")}, {})
    assert preamble == lost and why.startswith("held: the preamble typed by")


def test_a_replace_copies_a_leading_apostrophe_the_filed_clue_dropped():
    was = {"entries": [{"number": 45, "direction": "down", "clue": {"text": "Taint up to missing the Trophy."}}]}
    new = {"entries": [{"number": 45, "direction": "down", "clue": {"text": "'Taint up to missing the Trophy."}}]}
    out, changed = typed.replaced(was, new, lambda a, b: (0, 0))
    assert out["entries"][0]["clue"]["text"] == "'Taint up to missing the Trophy." and len(changed) == 1


def test_a_reversed_marker_opening_a_clue_is_no_bled_bracket():
    import ocr_clues
    assert ocr_clues.bled("[R] The lowest variety of birds.", ["[R]"]) is None
    assert ocr_clues.bled("[R] The lowest variety of birds.")
    assert ocr_clues.bled("The lowest [R] variety of birds.", ["[R]"])


def test_a_page_is_made_under_the_typed_puzzles_series():
    """An Independent on Sunday page numbers its Quixote and its Beelzebub alike: built as the paper files by default,
    the typed Quixote was beelzebub-958 and was written over it."""
    import file_archive_org_puzzles as fa
    edition = "GaleIndependentSunday2008UKEnglish/2008-06-22"
    grid = ["." * 15 if r % 2 == 0 else ".#" * 7 + "." for r in range(15)]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / edition).mkdir(parents=True)
        (Path(tmp) / edition / "pages.json").write_text("{}")
        (Path(tmp) / edition / "leaf_0000.jpg").write_bytes(b"a page")
        stub = SimpleNamespace(CACHE=Path(tmp), CROPS=Path(tmp), PAGE_URL=fa.PAGE_URL, paper_of=fa.paper_of,
                               edition_date=fa.edition_date, filing_series=fa.filing_series, build=fa.build)
        pages = {edition: (edition, {"number": 958, "leaf": 0}, "", {"number": 958, "leaf": 0})}
        for series, pid in (("indysunday", "indysunday-958"), ("beelzebub", "beelzebub-958"), (None, "beelzebub-958")):
            copy_, _, why = typed.new_copy(stub, pages, {}, told=grid, series=series)
            assert why is None and copy_["id"] == pid, (series, why, copy_ and copy_["id"])
        assert "file no times puzzle" in typed.new_copy(stub, pages, {}, told=grid, series="times")[2]


def test_a_prize_folders_page_files_as_a_beelzebub_only_under_that_heading():
    """beelzebub-218 stands on a page of the Prize Crossword's folders, and both puzzles are No 218 of 3 April 1994."""
    import file_archive_org_puzzles as fa
    edition = "GaleIndependentSundayPrize1994UKEnglish/1994-04-03"
    blocks = ["." * 15 if r % 2 == 0 else ".#" * 7 + "." for r in range(15)]
    barred = [".....brr.b..", ".....b...b..", "rrrrrb...b..", "b..b.b.r.b..", "b...+rrb.b..", "....b..+rrr.",
              "rr+rb..b...b", "..b.rr+.b..b", "..br..b.....", "..b...+rrrr.", "..b...b.....", "...rr......."]
    beelzebub, prize = "BEELZEBUB PRIZE Crossword No 218", "The Prize Crossword No 218"
    entry = "Mark entries Beelzebub 218 and send to"

    def page(*lines):
        return [(100, 100 + 100 * i, 900, 140 + 100 * i, text) for i, text in enumerate(lines)]

    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / edition).mkdir(parents=True)
        (Path(tmp) / edition / "pages.json").write_text("{}")
        (Path(tmp) / edition / "leaf_0000.jpg").write_bytes(b"a page")

        def made(reads, grid, series):
            stub = SimpleNamespace(**{k: getattr(fa, k) for k in (
                "PAGE_URL", "paper_of", "edition_date", "filing_series", "build", "printed_lines", "beelzebub_page", "IOS_ENTRIES",
                "IOS_ENTRIES_SEND", "IOS_HEAD_BEELZEBUB", "IOS_BEELZEBUB_TITLE")},
                CACHE=Path(tmp), CROPS=Path(tmp), gale_page_reads=lambda d, leaf: reads)
            pages = {edition: (edition, {"number": 218, "leaf": 0}, "", {"number": 218, "leaf": 0})}
            copy_, _, why = typed.new_copy(stub, pages, {}, told=grid, series=series)
            return copy_ and copy_["id"], why

        for reads in ([page(beelzebub), page("BEEIZEBUBPRIZECrosswordNO218")],
                      [page("Beelzebub Prize Crossword No 2I8", "Another column"), page(beelzebub)],
                      [page("Beelzebub Prize Crossword No 213", entry), page(beelzebub)]):
            assert made(reads, barred, "beelzebub") == ("beelzebub-218", None), reads
        for reads in ([page(prize), page(prize)], [],                                  # an ordinary prize page, an unread one
                      [page(prize, "Winners of Beelzebub Prize Crossword No 218: A Solver")] * 2,
                      [page(beelzebub), page(prize)],                                   # one reader's word alone
                      [page(beelzebub.replace("218", "219"))] * 2,
                      [page(beelzebub, entry.replace("218", "219"))] * 2):
            got, why = made(reads, barred, "beelzebub")
            assert got is None and "file no beelzebub puzzle" in why, (reads, got, why)
        got, why = made([page(beelzebub)] * 2, blocks, "beelzebub")
        assert got is None and "has no bars" in why, why
        assert made([page(prize)] * 2, blocks, "indysunday") == ("indysunday-218", None)
        assert "file no times puzzle" in made([page(beelzebub)] * 2, barred, "times")[1]


def test_a_filed_puzzle_of_another_series_or_with_other_clues_is_not_replaced():
    def puzzle(pid, text):
        return {"id": pid, "number": 958, "date": "2008-06-22",
                "entries": [{"number": 1, "direction": "across", "clue": {"text": text}}]}
    with tempfile.TemporaryDirectory() as tmp:
        kept = Path(tmp) / "filed.json"
        kept.write_text(json.dumps(puzzle("indysunday-958", "Filed words")))
        filed = {"indysunday-958": kept}
        with mock.patch("puzzle_paths.find", filed.get), \
                mock.patch.object(held, "judge", side_effect=AssertionError("no write may be tried")):
            for built, why in ((puzzle("beelzebub-958", "New words"), "is beelzebub-958: not written"),
                               (puzzle("indysunday-958", "New words"), "holds other clues")):
                got = [held.dated_judge(None, None, None, "indysunday-958", built, ("E", {}, "", None), {}, {}, {},
                                        file, {})["result"] for file in (False, True)]
                assert got[0] == got[1] and why in got[0], got
            assert held.refused_write("indysunday-958", puzzle("indysunday-958", "Filed words")) is None
            assert held.refused_write("indysunday-960", puzzle("indysunday-960", "New words")) is None


def test_label_lines_reads_only_labels_that_name_a_light():
    text = "1-across\tEncountered following (6,7)\n\n26-down\tT\u2019 wangling instrument? (6)\n"
    assert typed.label_lines(text) == ("A 1 Encountered following (6,7)\nD 26 T\u2019 wangling instrument? (6)\n", None)
    for bad in ("A\tLettered (4)", "7\tBare number (4)", "unnumbered-1\tNo label (4)", "iv\tRoman (4)",
                "26-down-2\tSecond under one label (6)", "1-across Missing tab (4)",
                "1-across\tOne (3)\n1-across\tTwo (3)"):
        lines, why = typed.label_lines("2-down\tFine (4)\n" + bad)
        assert lines is None and why, bad


def lettered(text, heads):
    """What from_labels makes of two readers' label file `text` beside their .heads files: (refused, the loose lines)."""
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "in", Path(tmp) / "out"
        for reader, said in zip(("opus", "sonnet"), heads, strict=True):
            (src / reader).mkdir(parents=True)
            (src / reader / "listener-1.txt").write_text(text)
            if said is not None:
                (src / reader / "listener-1.heads").write_text(said)
        refused = typed.from_labels([src], out).get("listener-1")
        if refused:
            assert not out.exists() or not list(out.rglob("*"))
            return refused, None
        assert (out / "opus" / "listener-1.txt").read_text() == ""
        return None, typed.loose_lines({r: out / r for r in ("opus", "sonnet")}, {}, "listener-1")


def test_lettered_clues_are_loose_lines_under_the_page_s_titles():
    page = "grid: unnumbered\nlabels: printed\n1\tCLUES\u2014ACROSS\n3\tDOWN\n"
    text = "a-across\tA tree (3)\nb-across\tA fish (4)\na-down\tA bird (4)\n"
    refused, (lines, why) = lettered(text, [page, page])
    assert (refused, why) == (None, None)
    assert [(x.get("heading"), x["label"], x["clue"]["enumeration"]) for x in lines] == [
        ("CLUES \u2014 ACROSS", "a", "3"), (None, "b", "4"), ("DOWN", "a", "4")]
    # a capital and a small letter are two labels, and no label typed is no label filed
    _, (lines, _) = lettered("A\tOne\na\tTwo\njq\tThree\n", [page.replace("\u2014ACROSS", "").replace("DOWN", "MORE")] * 2)
    assert [x["label"] for x in lines] == ["A", "a", "jq"]
    _, (lines, _) = lettered("unnumbered-1\tOne\nunnumbered-2\tTwo\n", ["grid: unnumbered\nlabels: none\n"] * 2)
    assert [x["clue"]["text"] for x in lines] == ["One", "Two"] and "label" not in lines[0]
    # one list with labels, times of day among them, and one that prints none
    _, (lines, _) = lettered("00:01-across\tOne\nunnumbered-2\tTwo\n",
                             ["grid: unnumbered\nlabels: some\n1\tACROSS\n2\tDEPOTS\n"] * 2)
    assert [(x["heading"], x.get("label")) for x in lines] == [("ACROSS", "00:01"), ("DEPOTS", None)]
    # titles the readers read differently hold the page
    _, (lines, why) = lettered(text, [page, page.replace("DOWN", "UP AND DOWN")])
    assert lines is None and "differ" in why, why


def test_lettered_clues_need_the_page_to_print_no_numbers_and_every_label_to_be_its_own():
    page = "grid: unnumbered\nlabels: printed\n1\tCLUES\u2014ACROSS\n3\tDOWN\n"
    text = "a-across\tA tree (3)\nb-across\tA fish (4)\na-down\tA bird (4)\n"
    for typing, heads, said in (
            (text, [page, None], "names no light"),  # one reader's word is not enough
            (text, [page, page.replace("unnumbered", "numbered")], "may name lights"),
            (text, [page, page.replace("grid: unnumbered\n", "")], "may name lights"),
            (text, [page, page.replace("printed", "none")], "labels are said to be none"),
            (text, [page.replace("printed", "some")] * 2, "every clue has one or none has"),
            (text, [page.replace("3\tDOWN\n", "")] * 2, "under no down title"),
            (text, [page + "9\tMORE\n"] * 2, "a title over no clue"),
            (text.replace("b-", "a-"), [page] * 2, "two clues under a-across"),
            (text.replace("b-across", "1-across"), [page] * 2, "neither a letter nor"),
            (text.replace("b-across", "unnumbered-2"), [page] * 2, "labels are said to be printed"),
            ("unnumbered-1\tOne\nunnumbered-3\tTwo\n", ["grid: unnumbered\nlabels: none\n"] * 2, "clue 2 is typed as"),
            (text.replace("A fish", "[x] fish"), [page] * 2, "opens with a bracket")):
        refused, _ = lettered(typing, heads)
        assert refused and said in refused, (said, refused)


def test_lettered_pages_lose_only_the_typed_titles_and_the_standing_rules_of_a_preamble():
    titles = {1: "Group A", 5: "Group B"}
    assert typed.untitled("Lights go across or down. Group A: 1-4. Group B: 5-9.", titles, 9) == "Lights go across or down."
    assert typed.untitled("Lights of Group A go across.", titles, 9) == "Lights of Group A go across."
    said = f"They are not required. {STANDING}"
    assert typed.STANDING_RULES.sub("", said) == "They are not required."
    # what the page prints after them is the puzzle's own
    assert typed.STANDING_RULES.sub("", f"{said} * Last letter missing.") == "They are not required. * Last letter missing."


STANDING = ("CROSSWORD RULES.\u2014(1) Entries should be on the diagram. (2) Clues are not normally given for words of two "
            "letters. There are no capricious traps. (7) In all matters connected with the crosswords the Editor\u2019s "
            "decision is final.")


def test_the_standing_rules_alone_make_an_unnumbered_run_of_two_no_light():
    # Listener 466: the page's own rule 2 says words of two letters normally get no clue. Its numbers run without a gap, and the
    # two-square lights it does clue (34 and 36 down) are numbered. So a run of two with no number and no clue is none it asks for
    with tempfile.TemporaryDirectory() as d:
        note = Path(d) / "listener-466.note.txt"
        note.write_text(f"title: Analysis\nsetter: Proton\npreamble: {STANDING}\n", encoding="utf-8")
        assert typed.note_of(note) == {"title": "Analysis", "setter": "Proton"}
        note.write_text(f"title: Analysis\npreamble: Two lights are unclued. {STANDING}\n", encoding="utf-8")
        assert typed.note_of(note)["preamble"] == "Two lights are unclued."
    grid, at = ["...", ".r.", "..."], {(0, 0): 1, (0, 1): 2, (0, 2): 3, (2, 0): 4}
    keys = ["1-across", "4-across", "1-down", "2-down", "3-down"]
    assert typed.idle_twos(grid, at, keys, [""], none=True) == [("across", ((1, 0), (1, 1)))]
    assert typed.idle_twos(grid, at, keys, ["Two lights are unclued."]) == []


def test_the_standing_rules_and_pointers_to_other_pages_are_no_preamble():
    own = "Unclued lights are rivers."
    with tempfile.TemporaryDirectory() as tmp:
        note = Path(tmp) / "listener-1.note.txt"
        for text, kept in ((STANDING, None), (f"{own} {STANDING}", own), (STANDING.split(") ", 2)[2], STANDING.split(") ", 2)[2]),
                           ("(2) Clues are not normally given for words of two letters. There are no capricious traps.", None)):
            note.write_text(f"title: X\npreamble: {text}\n")
            assert typed.note_of(note).get("preamble") == kept, text
    # a pointer goes only where another reader left it off
    for line in ("(For Rules see August 31 issue)", "Report on Crossword No. 147 on page 95.",
                 "Next week: General Crossword by 'Afrit'.", "(Next week: Greek Crossword, by Janus)"):
        assert typed.without_pointers({"a": line, "b": None}) == {"a": "", "b": ""}, line
        assert typed.without_pointers({"a": line, "b": line}) == {"a": line, "b": line}, line
    line = f"{own} (For Rules see August 31 issue)"
    assert typed.unfiled_preamble(own, {"a": line, "b": own}) is None
    assert "not filed" in typed.unfiled_preamble(own, {"a": f"{own} See page 95.", "b": own})


def test_the_lines_under_a_title_whose_answers_stay_out_of_the_diagram_are_not_entered():
    lines = [{"heading": "CLUES", "label": "A", "clue": {"text": "A tree."}}, {"label": "b", "clue": {"text": "A fish."}},
             {"heading": "H.C.F. CLUES", "label": "Ab", "clue": {"text": "A bird."}}]
    marked = typed.ladder_lines(lines, "Clues are lettered. The H.C.F. clues are merely to assist, and are not required in the "
                                       "diagram.")
    assert [bool(line.get("notEntered")) for line in marked] == [False, False, True]
    assert typed.ladder_lines(lines, "The H.C.F. clues are merely to assist.") == lines


def test_loose_lines_differ_in_words_not_in_the_space_before_a_stop():
    def key(text):
        return typed.unspaced_quotes({"clue": {"text": text}})
    assert key("Lamb's given up ; try a wing") == key("Lamb's given up; try a wing")
    assert key("Lamb's given up, try a wing") != key("Lamb's given up; try a wing")


def test_loose_pages_file_only_the_lights_their_lines_make():
    def page(lengths, counts):
        return {"id": "listener-1", "preamble": "Solvers must place the lights.",
                "entries": [{"length": n, "clue": {"lines": []}} for n in lengths],
                "offGrid": [{"clue": {"text": "A tree", "enumeration": str(n)}} for n in counts]}
    assert typed.loose_uncounted(page([4, 5, 6], [6, 5, 4])) is None
    for lengths, counts in (([4, 5, 6], [4, 5]), ([4, 5, 6], [4, 5, 5]), ([2, 4, 5], [4, 6]), ([2, 2, 4], [2, 4])):
        assert "loose clues" in typed.loose_uncounted(page(lengths, counts)), (lengths, counts)
    short = page([2, 4, 5], [5, 4])  # the page prints no clue for a word of two letters
    assert typed.loose_uncounted(short) is None
    assert [e["clue"] for e in short["entries"]] == [{"missing": True}, {"lines": []}, {"lines": []}]


def test_from_labels_refuses_an_id_whole_and_keeps_the_note():
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "in", Path(tmp) / "out"
        for reader, second in (("opus", "a\tLettered (4)\n"), ("sonnet", "2-down\tFine (4)\n")):
            (src / reader).mkdir(parents=True)
            (src / reader / "listener-1.txt").write_text(second)
            (src / reader / "listener-2.txt").write_text("1-across\tWord (4)\n")
            (src / reader / "listener-2.note.txt").write_text("preamble: As printed.\n")
        refused = typed.from_labels([src], out)
        assert list(refused) == ["listener-1"] and "names no light" in refused["listener-1"]
        assert not list(out.glob("*/listener-1.txt"))
        assert (out / "sonnet" / "listener-2.txt").read_text() == "A 1 Word (4)\n"
        assert typed.note_of(out / "opus" / "listener-2.note.txt")["preamble"] == "As printed."


def test_a_number_the_page_prints_twice_in_one_square():
    """A number line written twice counts once where the .squares file beside it puts the number in two places of the square
    (Listener 3320); without that it is refused, as are two different numbers for one square."""
    with tempfile.TemporaryDirectory() as tmp:
        path, squares = Path(tmp, "a.numbers"), Path(tmp, "a.squares")
        path.write_text("1 0 0\n1 0 0\n10 1 1\n")
        assert typed.numbers_of(path) is None    # no .squares
        squares.write_text("0 0 1 top left\n0 0 1 top right\n1 1 10 top left\n")
        assert typed.numbers_of(path) == {(0, 0): 1, (1, 1): 10}
        for bad in ("0 0 1 top left\n",                              # prints it once
                    "0 0 1 top left\n0 0 1 top left\n",             # one place written twice
                    "0 0 1 top left\n0 1 1 top right\n",            # the second is another square's
                    "0 0 1 top left\n0 0 1 top right\n0 0 1 bottom left\n"):    # prints it oftener than typed
            squares.write_text(bad)
            assert typed.numbers_of(path) is None, bad
        squares.write_text("0 0 1 top left\n0 0 1 top right\n0 0 2 bottom left\n")
        for bad in ("1 0 0\n2 0 0\n", "1 0 0\n1 0 0\n2 0 0\n", "2 0 0\n1 0 0\n1 0 0\n"):
            path.write_text(bad)
            assert typed.numbers_of(path) is None, bad


def test_printed_numbers_grid():
    """A typed grid carrying its printed numbers, its unclued lights unnumbered: the clues are carried to light_cells'
    numbers for the join and back, and the numbering gate takes the lights listed whole in "unclued", nothing else."""
    import puzzle_integrity
    rows = ["...", "...", "..."]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "a.numbers")
        assert typed.numbers_of(path) is None
        path.write_text("1 0 1\n2 0 2\n3 1 0\n4 2 0\n")
        numbers = typed.numbers_of(path)
        assert numbers == {(0, 1): 1, (0, 2): 2, (1, 0): 3, (2, 0): 4}
        for bad in ("1 0\n", "1 0 1\n2 0 1\n", "xy 0 1\n"):
            path.write_text(bad)
            assert typed.numbers_of(path) is None, bad
    clued = ["3-across", "4-across", "1-down", "2-down"]
    says = "The two unclued lights are a pair."
    to_usual, blank, why = typed.printed_lights(rows, numbers, clued, says, [says, says])
    assert why is None and to_usual == {"1-down": "2-down", "2-down": "3-down", "3-across": "4-across", "4-across": "5-across"}
    assert blank == ["1-across", "1-down"], blank
    for nums, keys, preamble, said in (
            (numbers, clued, "The three unclued lights are a set.", [says, says]),
            (numbers, clued[1:], says, [says, says]), (numbers, clued + ["9-down"], says, [says, says]),
            ({**numbers, (2, 0): 5}, clued, says, [says, says]),
            ({(0, 1): 2, (0, 2): 1, (1, 0): 3, (2, 0): 4}, clued, says, [says, says])):
        assert typed.printed_lights(rows, nums, keys, preamble, said)[2], (nums, keys, preamble)
    # the numbers run without a gap, so a light at no number has no clue, whatever the preamble says
    assert typed.printed_lights(rows, numbers, clued, "Solve.", ["Solve.", "Solve."]) == (to_usual, blank, None)
    entries = [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": 3,
                "position": {"x": x, "y": y}, "clue": {"text": k}, "solution": None}
               for k, (y, x) in (("1-across", (0, 0)), ("4-across", (1, 0)), ("5-across", (2, 0)),
                                 ("1-down", (0, 0)), ("2-down", (0, 1)), ("3-down", (0, 2)))]
    puzzle = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3}, "bars": rows, "entries": entries}
    typed.numbered_as_printed(puzzle, rows, to_usual, blank)
    assert [(e["number"], e["direction"], e["clue"]["text"]) for e in puzzle["entries"]] == [
        (3, "across", "4-across"), (4, "across", "5-across"), (1, "down", "2-down"), (2, "down", "3-down")]
    assert [len(u["cells"]) for u in puzzle["unclued"]] == [3, 3]
    flags = []
    puzzle_integrity.check_numbering(puzzle, flags)
    assert not flags, flags
    for broken in ({**puzzle, "unclued": puzzle["unclued"][:1]}, {k: v for k, v in puzzle.items() if k != "unclued"},
                   {**puzzle, "entries": [{**puzzle["entries"][0], "number": 9}, *puzzle["entries"][1:]]}):
        flags = []
        puzzle_integrity.check_numbering(broken, flags)
        assert flags, broken
    # an entry crossing unclued lights alone crosses something; with them unlisted it does not
    import apply_solution
    lone = {**puzzle, "entries": puzzle["entries"][2:3]}
    assert not any("crossing nothing" in f for f in apply_solution.check_geometry(lone))
    assert any("crossing nothing" in f for f in apply_solution.check_geometry({**lone, "unclued": []}))
    walled = {**lone, "unclued": [], "entries": [{**e, "uncrossed": True, "clue": {"missing": True}} for e in lone["entries"]]}
    assert not any("uncrossed" in f or "crossing nothing" in f for f in apply_solution.check_geometry(walled))
    crossed = {**puzzle, "entries": [{**e, "uncrossed": True} for e in puzzle["entries"]]}
    assert any("`uncrossed`" in f for f in apply_solution.check_geometry(crossed))


def test_a_light_sharing_a_clued_number_still_needs_a_row_or_a_word():
    """Listener 4018: 1 down is clued and 1 across is not, and a light at no number stands beside them."""
    rows, numbers = ["...", "...", "..."], {(0, 0): 1, (0, 1): 2, (1, 0): 3, (2, 0): 4}
    clued = ["3-across", "4-across", "1-down", "2-down"]
    page = {"readers": {"opus": (set(clued), {}), "sonnet": (set(clued), {})}}
    said = ["Solve.", "Solve."]
    assert "do not all say unclued" in typed.printed_lights(rows, numbers, clued, "Solve.", said, page)[2]
    to_usual, blank, why = typed.printed_lights(rows, numbers, clued, "Solve.", said, {**page, "seen": {"1-across": (None, 3)}})
    assert why is None and sorted(blank) == ["1-across", "3-down"] and to_usual["1-across"] == "1-across", (to_usual, blank, why)


def test_a_boxed_square_seen_on_the_page():
    with tempfile.TemporaryDirectory() as d:
        table = Path(d) / "t.tsv"
        table.write_text("page\trow\tcolumn\tlooked\nlistener-1\t2\t3\tx\n", encoding="utf-8")
        import file_gale_listener as fgl
        assert fgl.boxed_seen("listener-1", table) == {(1, 2)} and fgl.boxed_seen("listener-2", table) == set()

    class Grid:
        order = staticmethod(str)
        unlit = staticmethod(lambda rows: [(1, 2)])
        stray_bar = staticmethod(lambda rows: None)
    rows = ["..."] * 3
    assert typed.typed_fit(Grid, rows, {}, "", {(1, 2)}) is None
    assert typed.typed_fit(Grid, rows, {}, "", {(0, 0), (1, 2)}) and typed.typed_fit(Grid, rows, {}, "")


def test_two_boxed_squares_that_adjoin():
    """Listener 3952: a run of two in no entry beside a lone boxed square, filed as unclued lights."""
    import file_gale_listener as fgl
    rows = ["...r.", "...rb", "...r."]  # the last column: a run of two over a lone square
    boxed = {(0, 4), (1, 4), (2, 4)}
    assert fgl.unlit(rows) == {(2, 4)}
    assert typed.typed_fit(fgl, rows, {}, "", boxed) is None
    down = next(f"{n}-{d}" for (n, d), c in __import__("reconstruct_grid").light_cells(rows).items() if c[0] == (0, 4))
    assert "a clue's light" in typed.typed_fit(fgl, rows, {down: ("x", "2")}, "", boxed)
    assert "seen boxed in" in typed.typed_fit(fgl, rows, {}, "", {(2, 4), (0, 4)})


def test_two_typed_alike_with_boxed_squares():
    """Listener 4046: the open cells of a grid typed with no .numbers are the squares the page boxes in."""
    import file_gale_listener as fgl
    rows = ["...r.", "...rb", "...r."]
    two = {"a": rows, "b": rows}
    ours = [{"grid": {"rows": ["....."] * 3}, "fit": {"rows": None, "printed": [[0, 0, 1]]}}]  # our reader: the numbers only
    got, why = typed.typed_listener_grids(fgl, ours, two, {}, {(0, 4), (1, 4), (2, 4)})
    assert why is None and got[0]["fit"]["rows"] == rows
    got, why = typed.typed_listener_grids(fgl, ours, two, {}, {(0, 4), (1, 4)})
    assert got is None and "seen boxed in" in why


def test_unclued_lights_counted_a_part_at_a_time():
    says = ("Each of six unclued entries is part of a phrase. Three other unclued entries are synonyms. Solvers must "
            "highlight the remaining two unclued entries. One unclued entry has lost its article.")
    blank = [f"{n}-across" for n in range(1, 12)]
    assert typed.counted_in_parts(says) == 11 and typed.miscounted_lights(says, blank, "have no clue") is None
    assert typed.accounts_for(says, set(blank), set(blank)) and typed.miscounted_lights(says, blank[1:], "have no clue")
    assert typed.counted_in_parts("The six unclued entries are a set; two unclued entries are cities.") is None


def test_an_unnumbered_run_of_two_is_no_light():
    """Listener 4038: two open squares with no number are filed as a run, not as an unclued light."""
    import puzzle_integrity
    rows = ["b..", "...", "..."]
    puzzle = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3}, "bars": rows, "entries": [
        {"number": n, "direction": d, "length": 3, "position": {"x": x, "y": y}, "clue": {"text": "c"}, "solution": None}
        for n, d, x, y in ((1, "across", 0, 0), (2, "down", 1, 0), (3, "down", 2, 0), (4, "across", 0, 1), (5, "across", 0, 2))]}
    usual = {"1-across": "1-across", "2-down": "2-down", "3-down": "3-down", "4-across": "4-across", "5-across": "5-across"}
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
    del numbers[(1, 0)], usual["4-across"]
    numbers[(2, 0)] = 4
    to_usual, blank, why = typed.printed_lights(rows, numbers, ["1-across", "2-down", "3-down", "4-across"], "Solve.", [])
    assert why is None and sorted(blank) == ["4-across", "4-down"], (blank, why)
    typed.numbered_as_printed(puzzle, rows, to_usual, blank)
    assert puzzle["unnumberedRuns"] == [
        {"x": 0, "y": 1, "direction": "across", "length": 3}, {"x": 0, "y": 1, "direction": "down"}], puzzle
    assert len(puzzle["unclued"]) == 1
    flags = []
    puzzle_integrity.check_numbering(puzzle, flags)
    assert not flags, flags


def test_a_count_a_preamble_says_differs_from_its_light():
    """Listener 3983: every down answer loses a letter before entry; the row's words must stand in the preamble."""
    rows = typed.source_rows
    says = "It suggests the entry methods for answers to across and down clues."
    row = rows.counts_altered("listener-3983", says)
    page, other = {"id": "listener-3983", "preamble": says}, {"id": "listener-3984", "preamble": says}
    assert row and not rows.counts_waived(page) and not rows.counts_altered("listener-3983", "Solve.")
    # each light is let off as its rule says and no other way: an across not at all, a down by one square
    assert rows.count_waived(page, "1-down", [6], 5) and not rows.count_waived(page, "1-down", [7], 5)
    assert not rows.count_waived(page, "1-across", [6], 5) and not rows.count_waived(other, "1-down", [6], 5)
    assert rows.count_waived(page, "2-down", [4, 5], 4, 8)  # a linked clue's count, over its lights together
    stated = {"id": "listener-3984", "preamble": "Some enumerations are wrong."}
    assert rows.count_waived(stated, "1-across", [9], 5) and not rows.count_altered(stated, "1-across", [9], 5)
    row = {"across": {0}, "down": {-1, 0}, "changed": 2}
    assert rows.misaltered(row, {"1-across": (5, 5), "1-down": (6, 5), "2-down": (4, 3), "3-down": (4, 4)}) is None
    assert rows.misaltered(row, {"1-across": (5, 4), "1-down": (6, 5)})  # an across light may not differ
    assert rows.misaltered(row, {"1-down": (6, 4), "2-down": (4, 3)})  # by one square, not two
    assert rows.misaltered(row, {"1-down": (6, 5), "2-down": (4, 4)})  # and two lights, not one


def test_a_count_giving_an_answer_and_its_light_is_the_lesser_of_the_two():
    """Listener 3357's "(7;5)": two letters of the answer stand before the clue, and the light holds the other five."""
    lengths = typed.source_rows.altered_lengths
    assert lengths({"lesser"}, [7, 5]) == lengths({"lesser"}, [5, 7]) == {5}
    assert lengths({"lesser"}, [6]) == lengths({"lesser"}, [7, 5, 2]) == set()


def test_a_filed_page_that_alters_its_answers_still_refuses_a_count_its_rule_does_not_explain():
    import puzzle_integrity

    def flags(**said):
        entries = [{"number": n, "direction": d, "length": 5, "clue": {"text": "Words", "enumeration": said[f"{d}{n}"]},
                    **({"solution": "ABCDE"} if n == 1 else {})} for n, d in ((1, "across"), (1, "down"), (2, "across"), (2, "down"))]
        puzzle, out = {"id": "listener-3983", "series": "listener", "entries": entries,
                       "preamble": "It suggests the entry methods for answers to across and down clues."}, []
        puzzle_integrity.check_length(puzzle, [e for e in entries if e.get("solution")], out)
        puzzle_integrity.check_unsolved_counts(puzzle, out)
        return [f[2].split(":")[0] for f in out]
    fits = {"across1": "5", "down1": "6", "across2": "5", "down2": "6"}
    assert flags(**fits) == []
    # solved (1) and unsolved (2): an across the rule leaves alone, a down off by two
    assert flags(**{**fits, "across1": "6"}) == ["1-across"] and flags(**{**fits, "down1": "7"}) == ["1-down"]
    assert flags(**{**fits, "across2": "6"}) == ["2-across"] and flags(**{**fits, "down2": "7"}) == ["2-down"]


def test_a_square_in_no_light_is_let_stand_only_where_the_preamble_says_so():
    import file_gale_listener as fgl
    rows = ["+..", "...", "..."]
    clues = {k: ("c", None) for k in typed.lengths_of(rows)}
    boxed = {c for c in fgl.unlit(rows)}
    assert boxed == {(0, 0)}, boxed
    assert "in no light" in typed.typed_fit(fgl, rows, clues, "Solve.")
    assert typed.typed_fit(fgl, rows, clues, "The initial goes in one of the isolated cells.") is None
    # one square left to the solver is carried as one, and never as two
    said = "Solvers may complete the diagram by putting in the unchecked square the square root of (G - N)."
    assert typed.typed_fit(fgl, rows, clues, said) is None
    two = ["+..", "..b", ".r."]
    assert set(fgl.unlit(two)) == {(0, 0), (2, 2)}
    assert "in no light" in typed.typed_fit(fgl, two, {}, said)
    assert "in no light" in typed.typed_fit(fgl, rows, clues, "Each unchecked square holds a prime.")


def test_a_numbered_light_with_no_clue_needs_a_row_or_a_preamble_that_counts_it():
    """Listener 3231: a printed number no clue starts at is an unclued light; a clue both readers lost is not."""
    rows = ["...", "...", "..."]
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
    every = ["1-across", "4-across", "5-across", "1-down", "2-down", "3-down"]
    clued = [k for k in every if k != "4-across"]

    def lay(keys=clued, preamble="Solve.", seen=None, own=(), heard=None):
        page = {"readers": {"opus": (set(keys), {}), "sonnet": (set(heard or keys), {})}, "seen": seen or {}, "own": own}
        return typed.printed_lights(rows, numbers, keys, preamble, [preamble, preamble], page)

    to_usual, blank, why = lay(seen={"4-across": (1, 5)})
    assert why is None and blank == ["4-across"] and to_usual["4-across"] == "4-across", (to_usual, blank, why)
    assert lay(preamble="The one unclued light is the theme.")[2] is None
    # a clue both readers lost: no row, and a preamble that neither names nor counts it
    for preamble in (None, "Solve.", "Some lights are unclued.", "The two unclued lights are a pair."):
        assert lay(preamble=preamble)[2], preamble
    for lost in every:
        keys = [k for k in clued if k != lost]
        if lost != "4-across":
            assert lay(keys, seen={"4-across": lay_around(keys)})[2], lost
    # one reader, or our reading, has the clue the settled list lacks
    assert "has a clue" in lay(seen={"4-across": (1, 5)}, heard=every)[2]
    assert "has a clue" in lay(seen={"4-across": (1, 5)}, own={"4-across"})[2]
    # rows that are not the page's, and a count that is not theirs
    assert lay(seen={"4-across": (1, None)})[2] and lay(seen={"5-across": (1, None)})[2]
    assert lay(seen={"4-across": (1, 5), "5-across": (4, None)})[2]
    assert "counts" in lay(preamble="The two unclued lights are a pair.", seen={"4-across": (1, 5)})[2]
    puzzle = {"entries": [{"number": 4, "direction": "across", "clue": {"missing": True}, "position": {"x": 0, "y": 1}, "length": 3}]}
    typed.numbered_as_printed(puzzle, rows, to_usual, blank)
    assert puzzle["entries"][0]["number"] == 4 and "unclued" not in puzzle, puzzle


def lay_around(keys):
    return typed.listed_between(set(keys), "4-across")[0]


def test_a_number_typed_with_no_words_stands_only_beside_printed_numbers():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "c.txt"
        path.write_text("A 1 The first clue (5)\nA 4\n")
        assert "lands on no light" in held.vanishing(path)
        assert held.typed_clues([path])[1]
        path.with_suffix(".numbers").write_text("1 0 0\n")
        assert held.vanishing(path) is None
        got, why = held.typed_clues([path])
        assert not why and list(got) == ["1-across"], (got, why)


def test_a_setter_a_look_notes_counts_as_a_readers_does():
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp, n) for n in ("a", "claude")}
        for d in dirs.values():
            d.mkdir()
        (dirs["claude"] / "x.note.txt").write_text("setter: By COLIN PARSONS\n", encoding="utf-8")
        looks, readers = {"claude": dirs["claude"]}, {"a": dirs["a"]}
        puzzle = {}
        assert typed.typed_heading(puzzle, readers, "x", looks) is None and puzzle["setter"] == "COLIN PARSONS"
        assert "setter look claude typed is not filed" in typed.typed_heading({"setter": "Other"}, readers, "x", looks)


def test_rows_printed_in_a_preamble_are_never_filed_run_on():
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp, n) for n in ("a", "b", "look")}
        for d in dirs.values():
            d.mkdir()

        def heading(a, b, look, filed="Thus: K E Y W A B C D Letters correspond."):
            for n, text in (("a", a), ("b", b), ("look", look)):
                (dirs[n] / "x.note.txt").write_text(f"preamble: {text}\n", encoding="utf-8")
            return typed.typed_heading({"preamble": filed}, {n: dirs[n] for n in "ab"}, "x", {"c": dirs["look"]})

        plain, slashed = "Thus: K E Y W A B C D Letters correspond.", "Thus: K E Y W / A B C D Letters correspond."
        assert heading(plain, plain, plain) is None
        assert "a typed line ends in the preamble" in heading(slashed, plain, plain)
        assert "look c typed line ends in the preamble" in heading(plain, plain, "Thus: K E Y W\nA B C D\nLetters correspond.")
        # the table on its own, its cells out of the notes; lines of prose, a slash of the page's own and verse kept whole
        assert heading("Thus: Letters correspond.", "Thus: Letters correspond.", "Thus:\nLetters\ncorrespond.", "Thus: Letters correspond.") is None
        verse = "Happy the man / With juice; and/or a / is a stop."
        assert heading(verse, verse, verse, verse) is None
        assert heading(verse, verse, verse, verse.replace(" man /", " man")) is not None


def test_a_printed_title_two_readings_type_alike_is_filed():  # Times 1762, 1798, 1822
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp, n) for n in ("a", "look")}
        for d in dirs.values():
            d.mkdir()

        def title(a, look, puzzle=None, stem="times-1822"):
            puzzle = puzzle or {}
            for n, text in (("a", a), ("look", look)):
                (dirs[n] / f"{stem}.note.txt").write_text(f"title: {text}\nsetter: \n", encoding="utf-8")
            assert typed.typed_heading(puzzle, {"a": dirs["a"]}, stem, {"eye": dirs["look"]}) is None
            return puzzle.get("title")

        assert title("SPARE PARTS", "Spare Parts") == "Spare Parts"
        assert title("A POET\u2019S EPITAPH", "A POET'S EPITAPH") == "A POET'S EPITAPH"
        assert title("SPARE PARTS", "") is None and title("SPARE PARTS", "SPARE PART") is None
        assert title("SPARE PARTS", "SPARE PARTS", {"title": "Other"}) == "Other"
        # the heading all of a paper's puzzles stand under names none of them
        for heading in ("THE TIMES CROSSWORD PUZZLE No. 1,822", "PRIZE CROSSWORD", "To-day's Puzzle", "PRIZE COMPETITION"):
            assert title(heading, heading) is None, heading
        heading = "Daily Telegraph and Morning Post Crossword Puzzle No. 4,325"
        assert title(heading, heading, stem="telegraph-4325") is None
        assert title(heading, "SPARE PARTS", stem="telegraph-4325") is None


def test_a_typed_setter_is_filed_and_no_typed_heading_line_is_skipped():
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp, n) for n in "ab"}
        for d in dirs.values():
            d.mkdir()

        def heading(puzzle, a, b=""):
            for n, text in (("a", a), ("b", b)):
                (dirs[n] / "x.note.txt").write_text(text, encoding="utf-8")
            return typed.typed_heading(puzzle, dirs, "x")

        both = "setter: Set by Cinephile\npreamble: Seven lights are\nof a kind.\n"
        puzzle = {"preamble": "Seven lights are of a kind."}
        assert heading(puzzle, both, both) is None and puzzle["setter"] == "Cinephile"
        assert heading({}, "") is None and heading({}, "setter: none\n") is None
        assert "preamble" in heading({}, both)
        prize = "£10 book tokens to the first five correct solutions opened."
        assert heading({}, "preamble: ", f"preamble: {prize}") is None  # a prize line and no more is no preamble
        for more in (f"{prize} One answer is a book.", f"Asterisks mark names. {prize}", "Book tokens to the first five clues."):
            assert "preamble" in heading({}, "preamble: ", f"preamble: {more}"), more
        assert "no heading" in heading({}, "Set by Cinephile\n")
        assert "setter" in heading({}, "setter: Cinephile", "setter: Araucaria")
        assert "setter" in heading({"setter": "Araucaria"}, "setter: Cinephile")

        # thanks printed after the name are kept apart from it (Listener 3148), and never dropped or filed on one typing
        for thanks in ("(with acknowledgements to the shade of W. McNaught)", "(after Ximenes, with apologies)"):
            puzzle = {}
            assert heading(puzzle, f"setter: Leon {thanks}", f"setter: by Leon {thanks}") is None
            assert puzzle == {"setter": "Leon", "setterNote": thanks}
            assert "alike by two" in heading({}, f"setter: Leon {thanks}", "setter: Leon")
            assert "alike by two" in heading({}, f"setter: Leon {thanks}", "setter: Leon (with thanks to Ploy)")
            assert "is not filed" in heading({}, f"setter: Leon {thanks}", f"setter: Lion {thanks}")
        for name in ("Leon (and Ploy)", "Leon (with Ploy)"):  # a bracket that thanks nobody stays in the byline
            puzzle = {}
            assert heading(puzzle, f"setter: {name}", f"setter: {name}") is None and puzzle == {"setter": name}


def test_a_side_mark_is_compared_by_what_it_says_not_how_it_is_bracketed():
    def filed(text):
        return {"entries": [{"number": 1, "direction": "across", "clue": {"text": text}}]}
    for kept, read in (("R. Bearing?", "[R] Bearing?"), ("[R] Bearing?", "R. Bearing?"), ("B. Problem", "[B] Problem"),
                       ("(5U, 4) Whist", "[U-4] Whist"), ("[U-4] Whist", "(5U, 4) Whist")):
        assert typed.lost_print(filed(kept), {"opus": {"1-across": (read, None)}}, None) is None, (kept, read)
    for kept, read in (("Bearing?", "[R] Bearing?"), ("Bearing?", "R. Bearing?"), ("B. Problem", "[R] Problem"),
                       ("Whist", "[U-4] Whist"), ("Whist *", "[B] Whist *")):
        assert "marks or labels" in typed.lost_print(filed(kept), {"opus": {"1-across": (read, None)}}, None), (kept, read)


def test_clues_printed_apart_with_no_number_take_the_lights_no_numbered_clue_has():
    # Telegraph 16590: twelve numbered clues, "All other clues are normal, but are not numbered"
    def page(lengths):
        return {"id": "telegraph-1", "entries": [
            {"number": n, "direction": "across", "length": size,
             "clue": {"text": "Numbered", "enumeration": str(size)} if n == 1 else {"missing": True}}
            for n, size in enumerate(lengths, 1)]}
    lines = [{"clue": {"text": "Tramp has to hitch", "enumeration": "4"}},
             {"clue": {"text": "Posters can make an impression", "enumeration": "8-7"}}]
    laid = page([5, 15, 4])
    assert typed.lay_loose(laid, lines, {"2-across", "3-across"}) is None
    assert laid["looseClues"] is True and laid["offGrid"] == lines
    assert [e["clue"].get("lines") for e in laid["entries"]] == [None, [], []]
    assert "loose clues" in typed.lay_loose(page([5, 15, 6]), lines, {"2-across", "3-across"})  # a count no light has
    assert "loose clues" in typed.lay_loose(page([5, 15, 4, 4]), lines, {"2-across", "3-across", "4-across"})
    assert "every light" in typed.lay_loose(page([5]), lines, set())
    assert [e["clue"].get("missing") for e in typed.unlined(laid)["entries"]] == [None, True, True]
    known = SimpleNamespace(suspect=lambda text, printed=(): "hitcb" if "hitcb" in text else None)
    assert typed.loose_suspect(known, laid) is None
    assert "hitcb" in typed.loose_suspect(known, {"offGrid": [{"clue": {"text": "Tramp has to hitcb"}}]})


def test_loose_lines_take_quote_spacing_as_one_reading():
    tmp_path = Path(tempfile.mkdtemp())
    def read(a, b):
        for who, line in (("a", a), ("b", b)):
            (tmp_path / who).mkdir(exist_ok=True)
            (tmp_path / who / "x.loose").write_text(f"- [402] {line}\n")
        return typed.loose_lines({"a": tmp_path / "a", "b": tmp_path / "b"}, {}, "x")

    for wrong, right in (("There was one that' no fowl knoweth'.", "There was one that 'no fowl knoweth'."),
                         ("' Trying the mortar '.", "'Trying the mortar'."),
                         ("' Feeds among the \u2014\u2014 '.", "'Feeds among the \u2014\u2014'."),
                         ("Fish (see 41D (2) ). On it", "Fish (see 41D (2)). On it")):
        for a, b in ((wrong, right), (right, wrong)):
            assert read(a, b)[0][0]["clue"]["text"] == right
    assert read("A 'one' two", "A one 'two'")[0] is None


def test_a_sum_is_one_sum_however_its_signs_are_spaced():
    tmp_path = Path(tempfile.mkdtemp())
    def read(a, b, mark="="):
        for who, line in (("a", a), ("b", b)):
            (tmp_path / who).mkdir(exist_ok=True)
            (tmp_path / who / "x.loose").write_text(f"{mark} [2] {line}\n")
        return typed.loose_lines({"a": tmp_path / "a", "b": tmp_path / "b"}, {}, "x")[0]

    for a, b in (("D / (D-a), 2r + 1", "D/(D-a), 2r+1"), ("D/(D-a), 2r+1", "D / (D-a), 2r + 1")):
        assert read(a, b)[0]["clue"]["text"] == "D/(D-a), 2r+1"
    assert read("A B = 2", "AB = 2") is None and read("a - b", "a + b") is None
    assert read("Way in / out", "Way in/out", "-") is None      # words, whose spaces say something


def test_a_stroke_read_as_one_or_as_a_letter_is_what_the_page_s_count_of_unclued_lights_makes_it():
    """Listener 1552 prints "k + l + i = C", which most readers typed with the figure one."""
    def read(*sums, count="One light is unclued.", names="C i k l J"):
        with tempfile.TemporaryDirectory() as tmp:
            for who, line in enumerate(sums):
                (folder := Path(tmp) / str(who)).mkdir()
                (folder / "x.loose").write_text("".join(f"= {one}\n" for one in line.split("; ")))
                (folder / "x.numbers").write_text("".join(f"{name} 0 {at}\n" for at, name in enumerate(names.split())))
                (folder / "x.note.txt").write_text(f"preamble: The lights are words. {count}\n")
            lines, why = typed.loose_lines({str(n): Path(tmp) / str(n) for n in range(len(sums))}, {}, "x")
            return lines[0]["clue"]["text"] if lines else why

    one, el = "k + 1 + i = C", "k + l + i = C"
    assert read(one, one, el) == read(el, one) == el                          # J alone is left
    assert read(one, one, el, count="Two lights are unclued.") == one         # J and l are
    assert "0 of their readings" in read(one, one, el, count="Three lights are unclued.")
    assert "2 of their readings" in read(f"{one}; k = 2l", f"{el}; k = 2l")   # l is named elsewhere: the count says nothing
    assert "differ" in read(one, el, count="Some lights are unclued.")        # no count: a tie as ever
    assert "differ" in read(one, "k + j + i = C")                             # no stroke
    assert "differ" in read(one, el, names="1 2 3 4 5")                       # lights the page numbers


def test_a_label_with_or_without_the_mark_printed_after_it_is_one_label():
    """Listener 3179 prints "b)" and "1.": one reader typed the mark and one did not."""
    def read(a, b):
        with tempfile.TemporaryDirectory() as tmp:
            for who, line in (("a", a), ("b", b)):
                (Path(tmp) / who).mkdir()
                (Path(tmp) / who / "x.loose").write_text(f"- {line}\n")
            return typed.loose_lines({who: Path(tmp) / who for who in "ab"}, {}, "x")[0]

    for one, other, label in (("[b)]", "[b]", "b"), ("[1]", "[1.]", "1"), ("[25.]", "[25)]", "25"), ("[1.]", "[1.]", "1.")):
        assert [line["label"] for line in read(f"{one} Black neat crate (3)", f"{other} Black neat crate (3)")] == [label]
    for one, other in (("[b)] Crate", "[d] Crate"), ("[1.] Crate", "[1*] Crate"), ("[b)] Crate", "Crate"), ("[b)] Crates", "[b] Crate"),
                       ("[1..] Crate", "[1] Crate")):
        assert read(one, other) is None, (one, other)


def test_a_diagrams_own_title_joins_the_heading_under_it():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "x.loose"
        path.write_text("# _CLUES I_\n# Across\n- [b] Crate\n# Down\n- [d] Sieve\n# CLUES II\n- [1] Flower\n")
        assert [line["heading"] for line in typed.loose_of(path)[0]] == ["CLUES I: Across", "Down", "CLUES II"]


def test_a_line_printed_under_a_numbered_clue_says_which():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "x.loose"
        path.write_text("- <4-across> Vessel found in a fen (5)\n- <10-down> [b] Another\n- [c] <third> of it\n")
        assert typed.loose_of(path) == ([
            {"after": "4-across", "clue": {"text": "Vessel found in a fen", "enumeration": "5"}},
            {"after": "10-down", "label": "b", "clue": {"text": "Another"}},
            {"label": "c", "clue": {"text": "<third> of it"}}], None)


def test_a_loose_clue_keeps_its_words_in_italics():
    """The --lists route files what both readers typed between underscores (Listener 2361)."""
    def read(line):
        (path := Path(tmp) / "x.loose").write_text(line + "\n", encoding="utf-8")
        return typed.loose_of(path)[0]

    with tempfile.TemporaryDirectory() as tmp:
        fly = read("- Real airworthy craft _fly_\u2014the reason is seen")
        # a clue's dash is spaced as the house writes it, and the italics are counted in the words as filed
        assert fly == [{"clue": {"text": "Real airworthy craft fly \u2014 the reason is seen", "italics": [{"at": 21, "length": 3}]}}]
        assert read("- The reason\u2014_fly_ now")[0]["clue"] == {"text": "The reason \u2014 fly now", "italics": [{"at": 13, "length": 3}]}
        counted = read("- [b] They\u2019ve _two words_, _here_ (3,4)")
        assert counted == [{"label": "b", "clue": {"text": "They've two words, here", "enumeration": "3,4", "italics": [
            {"at": 8, "length": 9}, {"at": 19, "length": 4}]}}]
        plain = read("- Real airworthy craft fly\u2014the reason is seen")
        assert plain == [{"clue": {"text": "Real airworthy craft fly \u2014 the reason is seen"}}]
        assert typed.clue_lines([fly, fly], None, {}) == (fly, None)
        assert "differ" in typed.clue_lines([fly, plain], None, {})[1]  # one reader saw no italics
        # An underscore that closes nothing is no pair: it stays in the words, for the check on unread characters to hold
        assert "italics" not in read("- Real airworthy craft _fly \u2014the reason is seen")[0]["clue"]


def test_a_typed_line_or_preamble_in_no_field_holds_the_page():
    puzzle = {"id": "p", "title": "Numerics", "entries": [{"clue": {"text": "Some words here"}}]}
    preamble = "Six answers are clued by definition only."
    with tempfile.TemporaryDirectory() as tmp:
        folders = {name: Path(tmp) / name for name in ("a", "b")}
        for folder in folders.values():
            folder.mkdir()
            (folder / "p.txt").write_text("ACROSS\nA 1 Some words here (4)\n")
            (folder / "p.note.txt").write_text(f"preamble: {preamble}\n")
        assert typed.typed_preamble(puzzle, folders, {}, "p") is None
        assert puzzle["preamble"] == preamble
        assert typed.unfiled_lines(puzzle, folders, "p") is None
        # a lettered clue: its reader's whole file is set aside, and no light takes the line
        (folders["a"] / "p.txt").write_text("A 1 Some words here (4)\na Lettered clue left over (5)\n")
        assert "Lettered clue" in typed.unfiled_lines(puzzle, folders, "p")
        (folders["a"] / "p.txt").unlink()
        (folders["b"] / "p.loose").write_text("- [a] Tied to no light (5)\n")
        assert "loose" in typed.unfiled_lines(puzzle, folders, "p")
        (folders["b"] / "p.loose").unlink()
        (folders["b"] / "p.note.txt").write_text("The lettered clues are left out\n")
        assert "left out" in typed.unfiled_lines(puzzle, folders, "p")
        # one reader's preamble that no other reads is not dropped, and a prize notice alone is none
        assert "not filed" in typed.typed_preamble({"entries": []}, {"a": folders["a"]}, {}, "p")
        (folders["a"] / "p.note.txt").write_text("preamble: A book token to the first five correct solutions opened.\n")
        bare = {"entries": []}
        assert typed.typed_preamble(bare, folders, {}, "p") is None and "preamble" not in bare
def test_a_typed_preamble_goes_on_before_the_heading_gate():
    preamble = "Six answers are clued by definition only."
    with tempfile.TemporaryDirectory() as tmp:
        folders = {name: Path(tmp) / name for name in ("a", "b")}
        for folder in folders.values():
            folder.mkdir()
            (folder / "p.note.txt").write_text(f"preamble: {preamble}\n")
        puzzle = {"id": "p", "entries": []}
        assert typed.headed(puzzle, folders, {}, "p") is None and puzzle["preamble"] == preamble
        # one reader's alone is still held
        assert "not filed" in typed.headed({"id": "p", "entries": []}, {"a": folders["a"]}, {}, "p")


def two_lines_at_a_light(root, second, first="A 1 Site of a spring (3)"):
    folders = {}
    for name in ("m0", "m1"):
        folders[name] = root / name
        folders[name].mkdir(exist_ok=True)
        (folders[name] / "listener-9.txt").write_text(f"{first}\n{second}\nD 2 A nice day (4)\n")
    return folders


def test_a_linked_clue_beside_a_plain_one_is_taken_out_for_alsoleads():
    for second, first in (("A 1 (1,4) Shaped like a spade (5)", "A 1 Site of a spring (3)"),
                          ("A 1 Site of a spring (3)", "A 1 (1,4) Shaped like a spade (5)"),
                          ("A 1 (1,4) Shaped like a spade (5)", "A 1 (1,3) Site of a spring (6)")):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folders = two_lines_at_a_light(root, second, first)
            new, taken = typed.split_shared(folders, "listener-9", root / "out")
            assert taken["m0"] == taken["m1"] == {"1-across": ("(1,4) Shaped like a spade", "5")}, (first, second)
            assert "spade" not in (new["m0"] / "listener-9.txt").read_text()
            assert "spade" in (folders["m0"] / "listener-9.txt").read_text()  # the reading itself is untouched
    cells = {"1-across": 3, "3-across": 3, "4-across": 2}
    clues = {"1-across": ("Site of a spring", "3"), "4-across": ("See 1.", None)}
    got, why = typed.shared_lights(taken["m0"], clues, cells)
    assert why is None and got[0][0] == {"lights": [(1, "across"), (4, "across")], "clue": "Shaped like a spade (5)",
                                         "enumeration": "5"}
    assert typed.shared_lights(taken["m0"], clues, {**cells, "4-across": 4})[0] is None
    assert typed.shared_lights(taken["m0"], {**clues, "4-across": ("Its own", "2")}, cells)[0] is None
    # a light two heads share points at both ("See 1 & 3A"): no clue of its own
    assert typed.shared_lights(taken["m0"], {**clues, "4-across": ("See 1 & 3A", None)}, cells)[1] is None
    assert not typed.only_pointer("See the light & shade")
    assert typed.only_pointer("See 12 across, 5 down, and 13 down")
    assert typed.only_pointer("See above.") and not typed.only_pointer("See above the clouds")
    assert not typed.only_pointer("See 12 across, 5 down, and beyond")
    from file_held_copies import SEE_LIST
    assert SEE_LIST.fullmatch("See 12 across, 5 down, and 13 down")


def test_a_misprinted_pointer_is_read_as_its_row_has_it(monkeypatch):
    rows = {("p", "19-down"): ("See 14", "See 15", "why"), ("p", "1-down"): ("Wrods", "Words", "why")}
    monkeypatch.setattr(typed.source_rows, "SOURCE_CLUE_WRONG", rows)
    clues = {"19-down": ("See 14.", None), "1-down": ("Wrods", "5"), "2-down": ("See 14", None)}
    assert typed.meant_pointers("p", clues) == {**clues, "19-down": ("See 15", None)}


def test_see_above_at_a_light_several_answers_end_in_is_no_introduction():
    entry = lambda n, text, **more: {"number": n, "direction": "down", "clue": {"text": text}, **more}
    tail = entry(27, "See above")
    assert typed.unintroduced({"id": "p", "entries": [entry(5, "Part of it", group=["5-down", "27-down"]), tail]}) is None
    assert "27-down" in typed.unintroduced({"id": "p", "entries": [entry(5, "Part of it"), tail]})


def test_lights_a_head_cites_in_its_words_and_that_point_back_are_its_group():
    cells = {"18-across": 9, "5-down": 5, "24-down": 5}
    clues = {"18-across": ("5 down's 24 SP in sleep", "9,5,5"), "5-down": ("See 18 across and 20 down", None),
             "24-down": ("See 18 across", None)}
    assert typed.cited_tails("18-across", clues, cells) == ["5-down", "24-down"]
    laid, groups = typed.label_groups(clues, cells)
    assert groups == {"18-across": ["18-across", "5-down", "24-down"]} and laid["18-across"] == clues["18-across"]
    assert typed.cited_tails("18-across", {**clues, "18-across": ("24 SP in sleep", "9,5")}, cells) is None


def test_a_head_slash_tail_label_is_moved_to_its_head():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folders = two_lines_at_a_light(root, "D 6 (1a/6) Redrawn frontier (10)", "A 19 (35/19) Statement (9)")
        new = typed.slash_heads(folders, "listener-9", root / "out")
        assert (new["m0"] / "listener-9.txt").read_text().splitlines()[:2] == [
            "A 35 (35, 19A) Statement (9)", "A 1 (1, 6D) Redrawn frontier (10)"]
        assert typed.head_label("35-across", "(35, 19A) Statement")[0] == {"35-across", "19-across"}
        assert "(1a/6)" in (folders["m0"] / "listener-9.txt").read_text()  # the reading itself is untouched
        # a second number that is not the line's own is no such label
        other = two_lines_at_a_light(root, "D 6 (1a/7) Redrawn frontier (10)")
        assert typed.slash_heads(other, "listener-9", root / "no") == other


def test_two_readings_or_a_duplicate_at_a_light_still_hold_the_page():
    for first, second in (("A 1 Site of a spring (3)", "A 1 Site of a string (3)"),  # neither is labelled
                          ("A 1 (1,4) Shaped like a spade (5)", "A 1 (1,4) Shaped like a spare (5)"),  # one label twice
                          ("A 1 Shaped like a spade (5)", "A 1 (1,4) Shaped like a spade (5)"),  # the same words
                          ("A 1 Site of a spring (3)", "A 1 (1A,4A) Shaped like a spade (5)\nA 1 A third (2)"),
                          ("A 1 Site of a spring (3)", "A 1 (5A,4A) Shaped like a spade (5)"),):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folders = two_lines_at_a_light(root, second, first)
            assert typed.split_shared(folders, "listener-9", root / "out") == (folders, {}), (first, second)
    with tempfile.TemporaryDirectory() as tmp:  # one reader alone typed the second line
        root = Path(tmp)
        folders = two_lines_at_a_light(root, "A 1 (1,4) Shaped like a spade (5)")
        (folders["m1"] / "listener-9.txt").write_text("A 1 Site of a spring (3)\n")
        assert typed.split_shared(folders, "listener-9", root / "out") == (folders, {})
        # two others typed the pair: the third only lacks the second line, unless what it typed is neither's first
        folders["m2"] = root / "m2"
        folders["m2"].mkdir()
        (folders["m2"] / "listener-9.txt").write_text((folders["m0"] / "listener-9.txt").read_text())
        new, taken = typed.split_shared(folders, "listener-9", root / "out")
        assert taken["m0"] == taken["m2"] == {"1-across": ("(1,4) Shaped like a spade", "5")} and taken["m1"] == {}
        assert (new["m1"] / "listener-9.txt").read_text() == "A 1 Site of a spring (3)\n"
        (folders["m1"] / "listener-9.txt").write_text("A 1 Site of a string (3)\n")
        assert typed.split_shared(folders, "listener-9", root / "out") == (folders, {})


def test_a_line_one_reader_set_at_its_tail_goes_to_the_head_another_set_it_at():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folders = two_lines_at_a_light(root, "D 5 (5, 14) Within a manuscript (11)", "D 5 (5, 11) Conspiring (11)")
        late = folders["m1"] / "listener-9.txt"
        late.write_text(late.read_text().replace("D 5 (5, 14)", "D 14 (5, 14)"))
        new = typed.slash_heads(folders, "listener-9", root / "out")
        assert (new["m1"] / "listener-9.txt").read_text() == (folders["m0"] / "listener-9.txt").read_text()
        assert new["m0"] == folders["m0"]
        alone = {"m1": folders["m1"]}  # no other reader has it at the head
        assert typed.slash_heads(alone, "listener-9", root / "no") == alone


def test_a_look_at_a_shared_clue_under_its_tail_is_no_clue_of_the_tail():
    further = [{"27-across": ("(27, 31) P.M. (two words)", "4, 8")}]
    for line, stays in ((("P.M. (two words)", "4,8"), False), (("(27, 31) P.M. (two words)", "4,8"), False),
                        (("P.M. (two words)", "4,6"), True), (("A.M. (two words)", "4,8"), True), (("P.M. (two words)", None), True)):
        assert typed.off_shared({"eye": {"31-across": line}}, further) == {"eye": {"31-across": line} if stays else {}}, line
    other = {"eye": {"25-across": ("P.M. (two words)", "4,8")}}  # a light the label does not name
    assert typed.off_shared(other, further) == other


def test_a_line_that_stands_for_several_is_typed_out():
    assert typed.parted_lines("D 11 (11 and 14) See 5", ["D 11 (11 and 14) See 5"]) == ["D 11 See 5", "D 14 See 5"]
    for line, lines in (("D 11 (11, 14) See 5", ["D 14 Its own (4)"]), ("D 11 (11, 14) See 5 stars (4)", []),
                        ("A 27 (27, 28) Just so, but 27, 28 will do (5; 3)", [])):
        assert typed.parted_lines(line, lines) == [line]
    words = "Just so \u2013 but 27, 28, 7 will need to be remade"
    both = [f"A 27 (27, 28, 9) {words} (5-3,5)", f"A 27 (27, 28, 7) {words} (5-3,3)"]
    assert typed.parted_lines(f"A 27 (27, 28, 9) {words} (5-3,5; 5-3,3)", []) == both
    assert typed.second_of("27-across", [line[5:line.rindex(" (")] for line in both]) == 1
    assert typed.second_of("27-across", ["(27, 28, 9) Just so", "(27, 28, 7) Just so"]) is None
    same = ["(27, 28) P.M.", "(27, 31) P.M."]
    assert typed.second_of("27-across", same, ("4, 6", "4, 8")) == 1
    assert typed.second_of("27-across", same, ("4, 6", "4, 6")) is None
    assert typed.second_of("27-across", same, ("4, 6", None)) is None


def test_one_label_with_or_in_it_stands_for_two_answers():
    """ftcryptic-8641: "15, 5 (or 26), 20 Yearn to appear tough (or unworried) (4,4,4)"."""
    line = "A 15 (15, 5 (or 26), 20) Yearn (or not) (4,4,4)"
    both = ["A 15 (15, 5, 20) Yearn (or not) (4,4,4)", "A 15 (15, 26, 20) Yearn (or not) (4,4,4)"]
    assert typed.parted_lines(line, [line]) == both
    for other in ("A 15 (5, 15 (or 26), 20) Yearn (4,4,4)",   # does not open on the clue's own number
                  "A 15 (15, 5 (or 20), 20) Yearn (4,4,4)",   # names a light twice
                  "A 15 (15, 5, 20) Yearn (or 26) (4,4,4)"):  # the words' own bracket, not the label's
        assert typed.or_answers(other) is None, other
    texts = ["(15, 5, 20) Yearn", "(15, 26, 20) Yearn"]
    assert typed.second_of("15-across", texts, ("4,4,4", "4,4,4"), forked=True) == 1
    assert typed.second_of("15-across", texts, ("4,4,4", "4,4,4")) is None  # two lines typed apart say nothing of an "or"


def test_the_second_answer_may_take_a_light_whose_own_clue_says_see_the_head():
    shared = {"15-across": ("(15, 26, 20) Yearn", "4,4,4")}
    clues = {"15-across": ("Yearn", "4,4,4"), "26-down": ("See 15 for loco-motion?", "4"), "20-across": ("See 15 as convenience", "4")}
    cells = {"15-across": 4, "26-down": 4, "20-across": 4}
    got, why = typed.shared_lights(shared, clues, cells)
    assert why is None and got[0][0]["lights"] == [(15, "across"), (26, "down"), (20, "across")]
    for own in (("Motion of a train", "4"), ("See 16 for loco-motion?", "4"), ("See 15 for loco-motion?", "5")):
        assert typed.shared_lights(shared, {**clues, "26-down": own}, cells)[0] is None, own


def test_a_bare_pointer_line_is_parted_where_its_number_has_two_clues():
    """ftcryptic-10577: "12, 14 See 25" where two clues are printed at 25."""
    line, first, second = "A 12,14 See 25", "A 25,17,17,19,22 Whenever I (40)", "A 25,1 down,4,12,14 across Whenever the (28)"
    assert typed.parted_lines(line, [line, first, second]) == ["A 12 See 25", "A 14 See 25"]
    for lines in ([line, first], [line, first, "D 25 Other (4)"], [line, first, second, "A 14 Its own (6)"]):
        assert typed.parted_lines(line, lines) == [line]


def test_a_misnumbered_clue_is_found_beside_linked_lights_with_no_line():
    lengths = {"1-down": 6, "2-down": 6, "15-down": 8, "14-across": 10, "18-across": 10, "22-across": 6}
    clues = {"1-down": ("(1, 2) Feature", "6,6"), "15-down": ("Chase", "8"), "14-across": ("Unit", "6,4"),
             "15-across": ("Principle", "10"), "22-across": ("Doctor", "6")}
    assert typed.misnumbered_each_way(lengths, clues) == {"15-across": "18-across"}
    assert typed.misnumbered_each_way(lengths, {**clues, "1-down": ("Feature", "6")}) == {}


def test_a_numbered_list_that_goes_anywhere_is_a_jigsaw_record():
    """ftcryptic-6517: 28 clues under ACROSS, "numbered in alphabetical order of their solutions"."""
    said = "Solutions are to be inserted in the diagram jigsaw-wise, wherever they will go."
    assert typed.anywhere(said) and not typed.anywhere("One answer is a jigsaw.")
    copy = {"id": "ftcryptic-1", "number": 1, "series": "ftcryptic", "name": "No 1", "date": "1987-12-30",
            "dimensions": {"cols": 3, "rows": 3}, "source": {"url": "https://example.org/1"},
            "entries": [{"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}},
                        {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}}]}
    clues = {"2-across": ("Second", "3"), "1-across": ("First", "3")}
    record, why = typed.jigsaw_record(copy, clues, said, "tools/x.py")
    assert why is None and record["cluesUnplaced"] and record["grid"] == ["...", ".##", ".##"]
    assert [c["clue"]["text"] for c in record["clues"]["unplaced"]] == ["First", "Second"]
    for wrong in ({**clues, "2-across": ("Second", "4")}, {"1-across": clues["1-across"], "2-down": clues["2-across"]}):
        assert typed.jigsaw_record(copy, wrong, said, "tools/x.py")[0] is None


def test_a_daily_page_lettered_by_clue_is_a_jigsaw_record():
    """ftcryptic-7827's "Alphabetical Jigsaw": clues A on, two counts under one letter, no number, a blank diagram."""
    said = "Method: Solve the clues and fit the solutions into the diagram jigsaw-wise, wherever they will go."
    rows = [".......", ".#.#.#.", ".......", ".#.#.#.", "......."]
    lights = [*(("across", 0, y, 7) for y in (0, 2, 4)), *(("down", x, 0, 5) for x in (0, 2, 4, 6))]
    copy = {"id": "ftcryptic-1", "number": 1, "series": "ftcryptic", "name": "No 1", "date": "1992-04-18",
            "dimensions": {"cols": 7, "rows": 5}, "source": {"url": "https://example.org/1"},
            "entries": [{"number": n, "direction": way, "length": size, "position": {"x": x, "y": y}}
                        for n, (way, x, y, size) in enumerate(lights, 1)]}
    lines = ["[A] First (7)", "[B] Second (7); third (5)", "[C] Fourth (3,4)", "[D] Fifth (5)", "[E] Sixth (5)", "[F] Seventh (5)"]

    def read(*typed_by, preamble=said, numbered=""):
        with tempfile.TemporaryDirectory() as scratch:
            folders = {}
            for n, by in enumerate(typed_by):
                folders[f"r{n}"] = d = Path(scratch) / f"r{n}"
                d.mkdir()
                (d / "x.loose").write_text("".join(f"- {line}\n" for line in by), encoding="utf-8")
                (d / "x.note.txt").write_text(f"preamble: {preamble}\n", encoding="utf-8")
                (d / "x.txt").write_text(numbered, encoding="utf-8")
            return typed.daily_lettered(copy, folders, {}, "x", "tools/file_archive_org_puzzles.py")

    record, why = read(lines, lines)
    assert why is None and record["cluesUnplaced"] and record["grid"] == rows, why
    assert [c["length"] for c in record["clues"]["unplaced"]] == [7, 7, 5, 7, 5, 5, 5]
    assert [c["clue"]["text"] for c in record["clues"]["unplaced"]][1:3] == ["(B) Second", "(B) third"]  # the ";" parts the two
    # a count that leaves the lights unfilled, or fills them by another length's loss, is refused
    assert "40 letters" in read(*[[*lines[:-1], "[F] Seventh (4)"]] * 2)[1]
    assert "not the lengths" in read(*[["[A] First (6)", *lines[1:-1], "[F] Seventh (6)"]] * 2)[1]
    assert "differ" in read(lines, [*lines[:-1], "[F] Seventh (6)"])[1]
    # no rule that they go anywhere, or a clue typed by number: some other form's page
    assert read(lines, lines, preamble="Clues are in alphabetical order.") is None
    assert read(lines, lines, numbered="ACROSS\n1 A clue (7)\n") is None


def test_a_shared_head_s_group_takes_a_tail_with_a_clue_of_its_own():
    """ftcryptic-5715: "20, 22" (4,10) over 22 across's own clue (10), and "20, 26, 24D" (4,5,4)."""
    def copy():
        return {"entries": [{"number": n, "direction": way, "length": size} for n, way, size in (
            (20, "across", 4), (22, "across", 10), (26, "across", 5), (24, "down", 4))]}
    clues = {"20-across": ("(20, 22) Bit sheepish", "4,10"), "22-across": ("Plain", "10"),
             "26-across": ("See 20", None), "24-down": ("See 20", None)}
    further = [{"20-across": ("(20, 26, 24D) Dry pail", "4,5,4")}]
    laid = copy()
    typed.link_shared_heads(laid, clues, further)
    assert laid["entries"][0]["group"] == ["20-across", "22-across"]
    for count, own in (("14", "10"), ("4,10", "4,5")):  # a count not broken at the light, or a tail its own count does not fill
        laid = copy()
        typed.link_shared_heads(laid, {**clues, "20-across": (clues["20-across"][0], count), "22-across": ("Plain", own)}, further)
        assert "group" not in laid["entries"][0]


def test_a_numbered_grid_takes_a_linked_clue_s_count_over_all_its_lights_and_a_proven_count():
    fgl = SimpleNamespace(order=str, unlit=lambda rows: [], stray_bar=lambda rows: None)
    rows, to_usual = [".....", "#####", "....."], {"7-across": "1-across", "9-across": "2-across"}
    clues, group = {"7-across": ("Clue", "10")}, {"7-across": ["7-across", "9-across"]}
    assert "count does not fit" in typed.numbered_fit(fgl, rows, clues, to_usual, "")
    assert typed.numbered_fit(fgl, rows, clues, to_usual, "", group) is None
    assert typed.numbered_fit(fgl, rows, {"7-across": ("Clue", "9")}, to_usual, "", group)
    assert typed.numbered_fit(fgl, rows, {"7-across": ("Clue", "9")}, to_usual, "", group, {"7-across": 10}) is None
    six = {"7-across": ("Clue", "6")}
    assert typed.numbered_fit(fgl, rows, six, to_usual, "", proven={"7-across": 5}) is None
    assert typed.numbered_fit(fgl, rows, six, to_usual, "", proven={"9-across": 5})


def test_a_linked_clue_s_misprinted_count_is_held_to_all_its_lights():
    """Listener 1361's "41, 38. End in spring for instance (4)" over lights of 2 and 3, with "38. See 31 and 41"."""
    clues = {"41-down": ("(41, 38) End in spring for instance", "4"), "38-down": ("See 31 and 41", None),
             "38-across": ("A clue of its own", "7")}
    cells = {"41-down": 2, "38-down": 3, "38-across": 7}
    assert typed.resolved_tails("41-down", clues, cells) == ["38-down"]
    for said in ("See 31 and 40", "A clue of its own"):  # pointers elsewhere, or words: either light
        assert typed.resolved_tails("41-down", {**clues, "38-down": (said, None)}, cells) is None
    clue = {"group": ["41-down", "38-down"], "enumeration": "4"}
    assert typed.linked_off(clue, 5, cells) == "4"
    assert typed.linked_off(clue, 2, cells) is None  # the head's squares alone
    assert typed.linked_off({**clue, "group": ["41-down", "39-down"]}, 5, cells) is None
    assert typed.linked_off({"enumeration": "4"}, 2, cells) is None


def test_a_page_s_count_rows_wait_while_its_puzzle_has_the_grid_s_own_numbers():
    rows = {("listener-0", "41-down"): ("4", "5", "a test's row"), ("listener-1", "41-down"): ("3", "5", "a test's row")}
    with mock.patch.dict(typed.source_rows.PRINTED_COUNT_WRONG, rows):
        with typed.counts_aside("listener-0"):
            assert typed.source_rows.printed_count_wrong("listener-0", "41-down", "4") is None
            assert typed.source_rows.printed_count_wrong("listener-1", "41-down", "3") == "5"
        assert typed.source_rows.printed_count_wrong("listener-0", "41-down", "4") == "5"


def test_a_linked_light_with_no_line_of_its_own_points_to_its_head():
    # "10 & 11U." names 11 down in the head's line and the down list skips 11 (Listener 805)
    clues = {"10-across": {"text": "Clerical"}, "31-down": {"text": "Met"}, "35-down": {"text": "See 31"}}
    groups = {"10-across": ["10-across", "11-down"], "31-down": ["31-down", "34-down", "35-down"]}
    laid = typed.lineless_tails(clues, groups)
    assert laid["11-down"] == {"text": "See 10 across", "ours": True}
    assert laid["34-down"] == {"text": "See 31", "ours": True}
    assert laid["35-down"] == {"text": "See 31"}  # a typed line stands as typed
    assert set(laid) == {*clues, "11-down", "34-down"}  # no light outside a link
    assert "11-down" not in typed.lineless_tails({}, groups)  # no head's line, no pointer


def test_a_count_of_the_surname_only_is_not_the_lights():
    said = "Number of letters refers to surname only—_e.g._ ‘ Lion's damp-proof home ’ (6)=DRYDEN=JOHN"
    assert typed.source_rows.counts_waived({"preamble": said})
    for other in ("Clues refer to surnames only.", "The number of letters refers to the light.",
                  "Numbers of letters refer to each word of a surname."):
        assert not typed.source_rows.counts_waived({"preamble": other}), other


def test_a_linked_pointer_says_the_grids_number_in_the_join_and_the_printed_one_after():
    """The page's 3 across is the grid's 4 across, and 1 across is unclued: a tail still saying "See 3" was re-pointed at
    the unclued light across it."""
    import file_gale_listener as fgl
    have = {"1-across": 3, "1-down": 3, "4-across": 3}
    to_usual = {"1-down": "1-down", "3-across": "4-across"}

    def joined(clues):
        meant = {to_usual[k]: {**c, **({"group": [to_usual[g] for g in c["group"]]} if c.get("group") else {})}
                 for k, c in clues.items()}
        return fgl.linked_across(have, {**meant, "1-across": {"text": "", "noCluePrinted": True}})[0]
    clues = {"3-across": {"text": "Play", "enumeration": "6", "group": ["3-across", "1-down"]},
             "1-down": {"text": "See 3 across"}}
    assert joined(clues)["4-across"]["group"] == ["4-across", "1-across"]
    laid = joined(typed.pointers_to(clues, to_usual))
    assert laid["4-across"]["group"] == ["4-across", "1-down"] and laid["1-down"]["text"] == "See 4 across"
    # a pointer at another light than its head is the page's own words
    assert typed.pointers_to({**clues, "1-down": {"text": "See 5"}}, to_usual)["1-down"]["text"] == "See 5"
    puzzle = {"entries": [{"number": 4, "direction": "across", "group": laid["4-across"]["group"], "clue": {"text": "Play"},
                           "position": {"x": 0, "y": 1}, "length": 3},
                          {"number": 1, "direction": "down", "clue": {"text": "See 4 across"},
                           "position": {"x": 0, "y": 0}, "length": 3}]}
    typed.numbered_as_printed(puzzle, ["...", "...", "..."], to_usual, [])
    assert [(e["number"], e["clue"]["text"]) for e in puzzle["entries"]] == [(3, "Play"), (1, "See 3 across")]


def test_a_link_s_tail_and_a_solution_proof_go_by_the_printed_numbers():
    puzzle = {"entries": [{"number": 1, "direction": "down", "group": ["1-down", "2-across"], "clue": {},
                           "position": {"x": 0, "y": 0}, "length": 4}]}
    rows = ["....", ".b..", "....", "...."]
    typed.numbered_as_printed(puzzle, rows, {"5-down": "1-down", "9-across": "2-across"}, [])
    assert puzzle["entries"][0]["group"] == ["5-down", "9-across"]
    # a tail labelled without its way ("49R", reversed) is the way its own "See" line stands
    clues = {"54-down": ("(54, 49R) A clue", "6"), "49-across": ("See 54D.", None)}
    assert typed.pointed_way("54-down", "49-down", clues) == "49-across"
    assert typed.pointed_way("53-down", "49-down", clues) == "49-down"
    assert typed.as_printed({"2-across": [(0, 0)], "3-down": [(0, 1)]}, {(0, 0): 8}) == {"8-across": [(0, 0)], "u3-down": [(0, 1)]}


def test_counts_of_something_other_than_the_light_are_stated_by_the_preamble():
    for said in ("Figures in brackets refer to the words indicated by the clues.",
                 "Each answer is to be written in half as many squares as there are letters.",
                 "Not in every case, however, is it the solution that has to be entered in the diagram.",
                 "The answers are to be inserted in the diagram in Arabic numerals.",
                 "Each answer loses a double letter when inserted into the diagram.",
                 "From the solution to each clue remove three or more consecutive letters.",
                 "The number in brackets refers to the length of the untreated light.",
                 "A redundant word is involved in the mutation undergone by the answer before entry."):
        assert source_rows.counts_waived({"preamble": said}), said
    for said in ("Numbers in brackets refer to the number of letters.", "All answers are to be written in the diagram.",
                 "R = reversed. Punctuation should be ignored."):
        assert not source_rows.counts_waived({"preamble": said}), said


def test_a_count_of_unclued_lights_is_read_past_how_they_are_laid():
    import file_typed_pages as ftp
    for preamble in ("Ten symmetric unclued entries represent a full card.",
                     "Ten symmetrically placed unclued lights share a theme.",
                     "Ten other thematic unclued entries share a theme."):
        assert ftp.miscounted(preamble, ["across"] * 35), preamble
        assert ftp.miscounted(preamble, ["across"] * 10) is None, preamble


def test_the_box_a_preamble_sends_an_answer_into_is_no_unclued_light():
    said = "The ten unclued lights lead to a word, which should be entered in the box."
    box = {"x": 0, "y": 1, "direction": "across", "length": 4}
    other = {"x": 0, "y": 3, "direction": "across", "length": 4}
    rows = ["bbbb...", "bbbb...", ".......", "......."]  # bars above and below the box alone
    assert typed.entry_box(said, rows, [box, other]) is box
    assert typed.entry_box(said, ["bbbb...", ".......", ".......", "......."], [box, other]) is None  # open below
    assert typed.entry_box("The ten unclued lights are rivers.", rows, [box, other]) is None
    assert typed.entry_box(said, rows, [other]) is None


def test_a_loose_page_takes_the_altered_counts_table():
    """Clues at their numbers whose counts the preamble alters are judged by the page's row, on a loose page too."""
    import file_gale_listener as fgl
    rows = ["....", ".r..", "....", "...."]
    clues = {"1-across": ("Words", "5"), "7-across": ("More words", "5")}
    own = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (1, 0): 5, (1, 2): 6, (2, 0): 7, (3, 0): 8}
    row = {"across": {-1}, "down": {0}, "changed": 2, "words": "A letter is lost."}
    said, was = "A letter is lost.", typed.source_rows.counts_altered
    typed.source_rows.counts_altered = lambda pid, preamble, path=None: row if preamble == said else None

    def grid(clues=clues, preamble=said, readers="ab", numbers=(own, dict(own))):
        return typed.loose_grid(fgl, [], {n: rows for n in readers}, {}, clues, "listener-7", preamble, list(numbers))

    try:
        assert grid() == (rows, None), grid()
        assert "two readers" in grid(readers="a")[1]
        assert "do not type them alike" in grid(numbers=(own, {**own, (3, 0): 9}))[1]
        # one reader's numbers, or none, do not stand for the picture's grid; nor do two without the preamble's words
        assert grid(numbers=(own,))[1] and grid(numbers=())[1] and grid(preamble="")[1]
        assert "no light of the typed grid: ['9-across']" in grid({**clues, "9-across": ("Stray", "5")})[1]
        row["changed"] = 1
        assert "not the 1 the page has" in grid()[1]
        # the completeness test goes by each light's squares, and the printed count stays as printed
        reading = {"number": 7, "name": "x", "date": "1960-01-07", "source": {"url": "u"}, "clues": {}}
        puzzle = typed.loose_puzzle(fgl, typed.listener_reading(reading, clues, set()), rows, [])
        lights = {typed.held_copies.light_of(e): e["length"] for e in puzzle["entries"]}
        assert "does not fill its 4 squares" in typed.unwhole(fgl.fa, puzzle)
        assert "does not fill" not in str(typed.unwhole(fgl.fa, puzzle, waived=lights))
        assert puzzle["entries"][0]["clue"]["enumeration"] == "5"
    finally:
        typed.source_rows.counts_altered = was


def test_loose_page_leaving_unclued_lights_unnumbered_files_under_its_numbers():
    import reconstruct_grid
    # three across lights of five; the middle one has no number and no clue
    rows = (".....", "#####", ".....", "#####", ".....")
    fgl = SimpleNamespace(build=lambda reading, rows: {"entries": [
        {"number": n, "direction": d, "position": {"x": c[0][1], "y": c[0][0]}, "length": len(c),
         "clue": {"text": reading["clues"].get(f"{n}-{d}", {}).get("text", "")}}
        for (n, d), c in reconstruct_grid.light_cells(rows).items()]})
    numbers = {(0, 0): 1, (4, 0): 2}
    clued = {"1-across", "2-across"}
    preamble = "The one unclued light is a bird."
    numbering, why = typed.loose_numbering(rows, [numbers, dict(numbers)], clued, preamble)
    assert not why, why
    puzzle = typed.loose_puzzle(
        fgl, {"clues": {"1-across": {"text": "first"}, "2-across": {"text": "last"}}}, rows, [], numbering)
    assert [(e["number"], e["clue"]["text"]) for e in puzzle["entries"]] == [(1, "first"), (2, "last")]
    assert puzzle["unclued"] == [{"cells": [{"x": x, "y": 2} for x in range(5)]}]
    assert typed.loose_numbering(rows, [numbers, numbers], clued, "No count here.")[1]
    assert typed.loose_numbering(rows, [numbers, numbers], clued, "The two unclued lights.")[1]
    assert typed.loose_numbering(rows, [numbers], clued, preamble)[1]
    assert typed.loose_numbering(rows, [], clued, preamble) == (None, None)
    # a numbered run of two with no clue, crossed out by longer lights, is shut with the rest (Listener 509)
    rows = ("..", "..", "..")
    numbers = {(0, 0): 1, (0, 1): 2, (1, 0): 3}
    numbering, why = typed.loose_numbering(rows, [numbers, numbers], {"1-across", "1-down", "2-down"}, "Nothing is said.")
    assert not why, why
    assert "3-across" not in numbering[0].values() and "3-across" in numbering[1]


def test_a_line_for_two_opposite_lights_is_both_lights_line():
    import reconstruct_grid
    rows = (".....", "#####", ".....", "#####", ".....")
    fgl = SimpleNamespace(build=lambda reading, rows: {"entries": [
        {"number": n, "direction": d, "position": {"x": c[0][1], "y": c[0][0]}, "length": len(c), "clue": {}}
        for (n, d), c in reconstruct_grid.light_cells(rows).items()]})
    numbers, seen = {(0, 0): 1, (2, 0): 2, (4, 0): 3}, {"2-across": (1, None)}
    preamble = "Each clue is really two clues side by side, for symmetrically opposite entries."
    assert typed.OPPOSITE.search(preamble)
    laid = lambda text, count="5": {"clues": {"1-across": {"text": text, "enumeration": count}}}
    puzzle, why = typed.opposite_puzzle(fgl, laid("(1, 3) one two"), rows, numbers, preamble, seen)
    assert not why, why
    assert puzzle["offGrid"] == [{"label": "1, 3", "answers": 2, "clue": {"text": "one two", "enumeration": "5"}}]
    assert [(e["number"], e["clue"]) for e in puzzle["entries"]] == [(1, {"lines": [1]}), (2, {"lines": []}),
                                                                     (3, {"lines": [1]})]
    grouped = {"clues": {"1-across": {"text": "one two", "enumeration": "5", "group": ["1-across", "3-across"]},
                         "3-across": {"text": "See 1", "ours": True}}}
    assert typed.opposite_puzzle(fgl, grouped, rows, numbers, preamble, seen)[0] == puzzle
    for text, count, table in (("(1, 3) one two", "4", seen), ("(1, 2) one two", "5", seen),
                               ("one two", "5", seen), ("(1, 3) one two", "5", {}),
                               ("(1, 3) one (5; 4, two words)", None, seen)):
        assert typed.opposite_puzzle(fgl, laid(text, count), rows, numbers, preamble, table)[1], (text, count)
    assert not typed.opposite_puzzle(fgl, laid("(1, 3) one (5; 5, two words)", None), rows, numbers, preamble, seen)[1]


def test_typed_cells_are_the_grid_typed_alike():
    rows = [".....", "#####", "....."]
    numbers = {(0, 0): 1, (2, 0): 7}
    assert typed.typed_cells([rows, rows], [numbers, dict(numbers)]) == {"1-across": 5, "7-across": 5}
    assert typed.typed_cells([rows, rows], [{(0, 0): 1}, {(0, 0): 1}]) == {"1-across": 5}
    assert typed.typed_cells([rows, rows], [None, None]) == {"1-across": 5, "2-across": 5}
    assert not typed.typed_cells([rows])
    assert not typed.typed_cells([rows, [".....", ".....", "....."]])
    assert not typed.typed_cells([rows, rows], [numbers, {(0, 0): 1, (2, 0): 8}])
    assert not typed.typed_cells([rows, rows], [numbers, None])


def test_an_equations_letter_is_the_prints():
    import ocr_clues
    text = "'s + x = ? Hurry!"
    assert ocr_clues.suspect(text) == [("x", "a stray letter")]
    assert not ocr_clues.suspect(text, printed=text.split())
    worn = "Fur + x round t the heart"
    assert ocr_clues.suspect(worn, printed=worn.split()) == [("t", "a stray letter")]


def test_a_greek_word_of_one_letter_is_the_prints():
    """Listener 400's 37 across opens on the article."""
    import ocr_clues
    text = "ὁ μεντοι 27U εἰ — ὁδε οὐκ οἰδα."
    assert not ocr_clues.suspect(text, printed=text.split())
    for letter in ("ἡ", "ἤ", "ὦ"):
        assert ocr_clues.greek_word(letter), letter
    for letter in ("ό", "t", "o", "ὸ", "é"):  # no breathing mark, or not Greek
        assert not ocr_clues.greek_word(letter), letter


def test_the_ledgers_are_parsed_for_the_asked_pages_alone():
    def row(edition, number, at, **more):
        return json.dumps({"edition": edition, "readAt": at, **more, "verdicts": [{"id": f"telegraph-{number}", "number": number}]})
    rows = [row("p/1950-01-02", 7, "a"), row("p/1950-01-03", 8, "b"), row("p/1950-01-04", 7, "c"),
            row("p/1950-01-04", 9, "d"),   # read again as another number: no longer a page of No 7
            row("q/none", 8, "e", scan={"edition": "p/1950-01-02"}), "{torn", row("p/true", 5, "f")]
    parsed = []
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "filed.jsonl").write_text("\n".join(rows) + "\n")
        fa = SimpleNamespace(CACHE=Path(tmp), LEDGER_NAMES={}, paper_of=lambda d: "p", filing_series=lambda paper: "telegraph",
                             corrected_date=lambda d: datetime.date(1950, 1, 2) if d.name == "true" else None)
        loads = json.loads
        with mock.patch.object(json, "loads", lambda text: parsed.append(text) or loads(text)):
            assert {e: p[2] for e, p in typed.ledger_pages(fa, ["telegraph-7"])["telegraph-7"].items()} == {"p/1950-01-02": "a"}
            assert {e: r["readAt"] for e, r in typed.day_rows(fa, ["1950-01-02"]).items()} == {"p/1950-01-02": "a", "p/true": "f"}
            assert not [text for text in parsed if '"b"' in text], "a row of no asked page was parsed"
            parsed.clear()
            assert typed.day_rows(fa, []) == {} and not parsed


def test_a_number_of_words_inside_the_bracket_or_before_it_is_one_clue():
    inside = {"21-across": ("Loved ones are interrupting cleaner (7, two words)", None),
              "4-down": ("Highest pitch in Jerusalem? three words", "8")}
    before = {"21-across": ("Loved ones are interrupting cleaner, two words", "7"),
              "4-down": ("Highest pitch in Jerusalem? (8, three words)", None)}
    clues, _, _, lines = settled(inside, before)
    assert not lines and clues["21-across"] == inside["21-across"], "no closer look: inside the bracket"
    assert settled(before, inside)[0]["21-across"] == inside["21-across"]
    clues, _, _, lines = settled(inside, before, looks={"crop": before})
    assert not lines and clues == before, "the spelling a look at the print gave"
    for other in (("Loved ones are interrupting cleaner, three words", "7"), ("Loved ones are interrupting cleaner, two words", "8"),
                  ("Loved one is interrupting cleaner, two words", "7"), ("Loved ones are interrupting cleaner", "7")):
        assert settled({"21-across": inside["21-across"]}, {"21-across": other})[3], other
    # with no mark before it, "two words" is the clue's own
    assert settled({"1-across": ("A phrase of two words", "9")}, {"1-across": ("A phrase of (9, two words)", None)})[3]


def test_a_count_words_first_with_its_total_alone_is_a_worded_count():
    assert enumeration.worded("Gets out by mistake. (Two words 7)") == (7, 2)
    assert enumeration.worded("Total weight (5, hyphened)") == (5, "-")  # Listener 3329, with its "(9. two words)"
    assert enumeration.worded("Unaccompanied girl (9. two words)") == (9, 2)
    assert held.worded_total("Gets out by mistake. (Two words 7)") == 7
    assert enumeration.unworded("Gets out by mistake. (Two words 7)") == "Gets out by mistake."


def test_a_light_seen_to_print_its_number_alone_needs_no_words():
    one, two = {**LIST, "3-across": ("{?}", None)}, {**LIST, "3-across": ("", None)}
    clues, _, _, lines = settled(one, looks={"look1": {"3-across": two["3-across"]}}, one_reader=True,
                                 own={**LIST, "3-across": ("Another light's words", "9")}, alone={"3-across"})
    assert not lines and clues["3-across"] == ("", None)


def test_a_line_that_is_its_number_alone_passes_the_number_gate():
    import file_held_copies as held_copies
    entries = [{"number": n, "direction": "across", "length": 3, "position": {"x": 0, "y": n},
                "solution": None, "clue": {}} for n in (1, 2)]
    _, why = held_copies.typed_copy(None, {"id": "x-1", "entries": entries}, {"1-across": ("", None)},
                                    unprinted={"1-across"})
    assert "missing ['2-across'], extra []" in why, why


def test_a_total_after_the_number_of_words_is_no_spliced_line():
    import fa_clues
    assert not fa_clues.count_spliced("Gets out by mistake. (Two words 7)")
    assert fa_clues.count_spliced("A blooming fire-iron (two words hood)")


def test_a_misprint_seen_printed_is_no_slip_to_mend():
    import clue_repair
    text = "Skilled work by a gardener or surgeon\u2014not anknown in the political world"
    words = lambda t: clue_repair.mend_text(t, None, *clue_repair.lexicon())
    assert typed.slip_mended(text) and words(text) != text
    source_rows.see_print("test-1", "1-across", text, "test")
    try:
        assert words(text) == text and typed.slip_mended(text) is None
    finally:
        del source_rows.PRINTED_LETTERS["test-1", "1-across"]
        source_rows._seen_texts.cache_clear()


def test_a_told_grid_stands_on_a_second_blind_reading_where_our_reader_read_no_number():
    import file_gale_listener as fgl
    rows = ["...", "...", "..."]
    numbers = {"1": [0, 0], "2": [0, 1], "3": [0, 2], "4": [1, 0], "5": [2, 0]}
    fresh = {"rows": rows, "numbers": numbers, "looked": "a reader shown the picture alone"}
    assert "not tried" in typed.told_grids(fgl, [], {"rows": rows})[2]
    found, lit, why = typed.told_grids(fgl, [], {"rows": rows, "fresh": fresh})
    assert not why and lit == rows and len(found[0]["fit"]["printed"]) == 5
    # other bars, a number elsewhere, a number missed, and a reading nobody made are all refused
    for wrong in ({**fresh, "rows": ["r..", "...", "..."]}, {**fresh, "numbers": {**numbers, "5": [2, 1]}},
                  {**fresh, "numbers": {k: v for k, v in numbers.items() if k != "5"}}, {**fresh, "looked": None}):
        assert "second blind reading" in typed.told_grids(fgl, [], {"rows": rows, "fresh": wrong})[2], wrong
    # our own reader's numbers, where it read any, still bind
    ours = [{"grid": {"rows": rows}, "fit": {"rows": rows, "printed": [[2, 1, 9]]}}]
    assert "does not number" in typed.told_grids(fgl, ours, {"rows": rows, "fresh": fresh})[2]


def test_a_two_part_count_over_linked_lights_is_read_as_the_count():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "canberra-821211.txt"
        path.write_text("A 1 (1, 27) Seek a closed shop (6, 2, 5; 7, 2, 4)\n", encoding="utf-8")
        clues, why = held.typed_clues([path])
    assert not why and clues == {"1-across": ("(1, 27) Seek a closed shop", "6,2,5;7,2,4")}, (clues, why)


def test_two_linked_clues_under_one_head_are_split_and_each_counts_its_own_lights():
    lines = "D 2 (2, 13) Other times a loss? (4, 5)\nD 2 (2, 22D) Other times less? (4, 4)\nD 13 See 2\nD 22 See 2\n"
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for name in ("opus", "sonnet"):
            folders[name] = Path(tmp) / name
            folders[name].mkdir()
            (folders[name] / "canberra-841205.txt").write_text(lines, encoding="utf-8")
        kept, taken = typed.split_shared(folders, "canberra-841205", Path(tmp) / "split")
        clues, why = held.typed_clues([kept["opus"] / "canberra-841205.txt"])
    cells = {"2-down": 4, "13-down": 5, "22-down": 4}
    seconds, why = typed.shared_lights(taken["opus"], clues, cells)
    assert not why and seconds[0][0]["lights"] == [(2, "down"), (22, "down")], (seconds, why)
    assert seconds[0][0]["clue"] == "Other times less? (4,4)", seconds


def test_a_light_s_plain_clue_stands_beside_several_linked_ones_and_two_plain_ones_hold():
    plain, linked = "A 7 Stay still (5)\n", ["A 7 (7, 26) Fond of change (5, 5)\n", "A 7 (7A, 5D) Parts found (5, 5)\n",
                                             "A 7 (7A, 13D) Stop (10)\n"]

    def split_all(lines):
        """(the lines left, the lines taken in turn) of splitting until nothing more comes out."""
        with tempfile.TemporaryDirectory() as tmp:
            folders, out = {}, []
            for name in ("opus", "sonnet"):
                folders[name] = Path(tmp) / name
                folders[name].mkdir()
                (folders[name] / "canberra-830806.txt").write_text(lines, encoding="utf-8")
            while True:
                folders, taken = typed.split_shared(folders, "canberra-830806", Path(tmp) / "split")
                if not taken:
                    return (folders["opus"] / "canberra-830806.txt").read_text(), out
                out.append(taken["opus"]["7-across"][0])

    said = [line[4:].rsplit(" (", 1)[0] for line in linked]
    # wherever the plain clue stands, it is the one left
    for k in range(len(linked) + 1):
        assert split_all("".join([*linked[:k], plain, *linked[k:]])) == (plain, said[::-1]), k
    # two plain clues, one label twice, or the same words twice are no answers that share a light
    for extra in ("A 7 Another plain one (5)\n", "A 7 (7A, 5D) Parts lost (5, 5)\n", "A 7 (7A, 6D) Stay still (10)\n"):
        lines = "".join([plain, *linked, extra])
        assert split_all(lines) == (lines, []), extra


def test_a_one_word_count_over_a_light_with_its_own_clue_makes_it_an_answer_of_its_own():
    cells = {"7-across": 5, "9-across": 5, "20-down": 5}
    clues = {"7-across": ("Stay still", "5"), "9-across": ("(9, 7) Grasp sand turned over", "10"),
             "20-down": ("(20, 7A) A superb partnership?", "10")}
    groups = {"9-across": ["9-across", "7-across"], "20-down": ["20-down", "7-across"]}
    assert typed.self_clued(groups, clues, cells) == {"9-across": ["7-across"], "20-down": ["7-across"]}
    # a bare number the count does not bear out may be misread
    assert typed.self_clued(groups, {**clues, "9-across": ("(9, 7) Grasp sand turned over", "9")}, cells) == {"20-down": ["7-across"]}


def test_a_round_grid_with_a_clueless_number_and_a_one_letter_word_leaves_both_lights_right():
    clues = {str(n): {"clue": "" if n == 2 else f"Clue {n}", "enum": None} for n in range(1, 9)}
    page = {"clues": clues, "labels": {}, "preamble": None}
    grid = {"rings": [8, 4], "bars": {"0": [1, 2, 8]}, "unclued": [0]}
    board, why = typed.board_puzzle({"a": page, "b": copy.deepcopy(page)}, [grid, grid])
    assert not why, why
    assert 2 not in [e["number"] for e in board["entries"]] and board["squareLabels"][0][1] == "2", board
    assert [len(light["cells"]) for light in board["unclued"]] == [2, 6], board["unclued"]


def test_a_mephisto_that_alters_its_answers_counts_them_as_its_row_says_and_no_other_way():
    rows = BARRED
    on = {k: (f"Clue for {k}", str(n)) for k, n in lights(rows).items()}
    first, second, third = [k for k, (_, n) in on.items() if int(n) > 3][:3]

    def row(**said):
        return {"across": {0, -2}, "down": {0, -2}, "changed": 2, "most": None, "words": "w", "looked": "x", **said}

    def clued(**by):
        """The clues with the counts of `first` and `second` two over their squares, or by as much as told."""
        off = {first: 2, second: 2, **{{"first": first, "second": second, "third": third}[k]: n for k, n in by.items()}}
        return {k: (text, str(int(n) + off.get(k, 0))) for k, (text, n) in on.items()}

    def built(clues, altered, typings=(rows, rows)):
        made = []

        def build(name, n, day, grid, laid, printed):
            made.append(grid)
            return {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t, "enumeration": c}}
                                for k, (t, c, _) in laid.items()]}
        gm = SimpleNamespace(built=build, wanted_of=lambda laid: "typed counts")
        return typed.mephisto_puzzle(gm, {"file": "GALE_X.pdf", "number": 7, "date": "1960-02-07"}, clues, set(),
                                     lambda wanted: (None, None, "no lattice"), typed=dict(zip("ab", typings)), shortened=altered)
    puzzle, why = built(clued(), row())
    assert not why, why
    assert {f"{e['number']}-{e['direction']}": e["clue"]["enumeration"] for e in puzzle["entries"]} \
        == {k: n for k, (_, n) in clued().items()}  # filed as printed
    for wrong, altered in ((clued(second=0), row()), (clued(third=2), row()), (clued(first=0, second=0), row()),
                           (clued(second=1), row()), (clued(second=-2), row()), (clued(second=1), row(changed=None))):
        puzzle, why = built(wrong, altered)
        assert puzzle is None and why.startswith("held"), (wrong, altered, why)
    # a count over by the rule, on a grid no two typed alike or a page with no row, is refused as ever
    assert built(clued(), row(), [rows])[0] is None and built(clued(), False)[0] is None
    light = lights(rows)
    assert typed.full_counts(light, clued(), row(across={0}, down={0})) == (clued(), {})
    assert typed.full_counts(light, clued(first=1), row(across={"fewer"}, down={"fewer"}))[1].keys() == {first, second}


def test_a_mephisto_shortened_answer_counts_by_its_squares_and_a_printed_slip_by_its_row():
    lengths = {"1-across": 4, "5-across": 6}
    clues = {"1-across": ("x", "5"), "5-across": ("y", "6")}
    got, printed = typed.full_counts(lengths, clues, True)
    assert got["1-across"] == ("x", "4") and printed == {"1-across": "5"} and got["5-across"] == ("y", "6")
    assert typed.full_counts(lengths, clues, False) == (clues, {})
    assert typed.full_counts({"1-across": 6, "5-across": 6}, clues, True) == (clues, {})
    assert source_rows.counts_waived({"preamble": "These words have been deleted before being put in the diagram."})
    assert source_rows.counts_waived({"preamble": "A word is taken out before entry in the grid."})
    assert not source_rows.counts_waived({"preamble": "A word is deleted from each clue before solving."})
    rows = BARRED
    on = {k: ("x", str(n)) for k, n in lights(rows).items()}
    light = next(iter(on))
    wrong = {**on, light: ("x", "30")}
    with mock.patch.dict(source_rows.PRINTED_COUNT_WRONG, {("mephisto-1", light): ["30", on[light][1], "seen"]}):
        assert held.misfit(lights(rows), wrong)
        assert typed.typed_bars({"a": rows, "b": rows}, wrong, pid="mephisto-1") == (rows, None)


def test_a_mephisto_page_takes_the_ledger_row_its_date_and_heading_bear_out():
    ledger = [{"number": 927, "date": "1977-03-13", "file": "a"}, {"number": 928, "date": "1977-03-20", "file": "b"}]
    got = typed.mephisto_dated(928, "1977-03-13", ledger[1:], ledger)
    assert got == [{"number": 928, "date": "1977-03-13", "file": "a", "ledgered": 927}]
    assert typed.mephisto_dated(928, "1977-03-20", ledger[1:], ledger) == ledger[1:]
    gm = SimpleNamespace(heading_numbers=lambda day, text: [int(w) for w in text.split()[:1]],
                         printed_numbers=lambda text: [])
    assert typed.headed_as(gm, got[0], "928 Mephisto") is None
    assert "not read as 928" in typed.headed_as(gm, got[0], "927 Mephisto")
    assert "heads itself" in typed.headed_as(gm, ledger[0], "928 Mephisto")


def test_a_number_may_stand_between_a_misprint_and_its_light_only_in_list_order():
    lengths = {"30-across": 4, "32-across": 5, "33-across": 6}
    clues = {"30-across": ("a", "4"), "34-across": ("b", "5"), "33-across": ("c", "6")}
    assert typed.one_number_off(lengths, clues) == ("34-across", "32-across")
    sorted_ = {k: clues[k] for k in ("30-across", "33-across", "34-across")}
    assert typed.one_number_off(lengths, sorted_) is None
    bare = {**clues, "33-across": ("c", "")}
    assert typed.one_number_off(lengths, bare) is None
    assert typed.one_number_off(lengths, bare, uncounted={"33-across"}) == ("34-across", "32-across")


def test_a_settled_grid_needs_no_second_typing():
    clues = {k: ("x", str(n)) for k, n in lights(BARRED).items()}
    assert typed.typed_bars({"sourced": BARRED}, clues)[0] is None
    assert typed.typed_bars({"sourced": BARRED}, clues, sourced=True) == (BARRED, None)


def test_a_bar_recorded_as_printed_needs_no_half_turn_partner():
    rows = ["r.....", "......", "......", "......", "......", "......"]
    assert not typed.half_turn_printed("mephisto-1", rows, {})
    table = {("mephisto-1", "r1c1"): ("r", "r", "seen on the page")}
    assert typed.half_turn_printed("mephisto-1", rows, table)
    assert not typed.half_turn_printed("mephisto-2", rows, table)
    with mock.patch.dict(source_rows.DIAGRAM_BAR_WRONG, table):
        assert source_rows.mended_bars("mephisto-1", rows) == rows


def test_a_mephisto_heading_looked_at_on_the_page_stands():
    gm = SimpleNamespace(heading_numbers=lambda day, text: [], printed_numbers=lambda text: [])
    row = {"number": 878, "date": "1976-03-14", "ledgered": None}
    assert typed.headed_as(gm, row, "MEPHISTO No 87")
    assert typed.headed_as(gm, row, "MEPHISTO No 87", looked=True) is None


def test_a_rule_that_deletes_words_before_entry_is_no_erratum():
    import errata
    assert errata.find("These drinking words have been deleted before being put in the diagram.") == []
def test_a_letter_at_a_place_that_names_letters_passes_where_two_typed_it():
    import file_held_copies
    for said in ("b for bird in bed", "Second clue for t?", "a, b, c, d, f or g?",
                 "(c) Wanting a drink? No saint needs 100 millilitres", '"—, o shores, and ring, o bells" (W. Whitman)'):
        assert file_held_copies.odd_alike(said) and not [
            t for t, why in __import__("ocr_clues").suspect(said) if t not in file_held_copies.odd_alike(said)], said
    for stray in ("Try t find a similar backing. OK?", "round t the heart", "Is that t?", "t for the most part",
                  "Ring, o bells", "Rained off. (o)", "a, b the heart"):
        assert not set(file_held_copies.odd_alike(stray)) & {"t", "t?", "o", "b"}, stray
def test_a_reader_and_a_look_alike_to_the_space_vouch_for_what_a_print_can_set():
    heard = []
    read = {"1-across": ("g & t for an awful sailor", "4")}
    clues, *_ = typed.settled({"r": read}, one_reader=True, looks={"c": read},
                              witness=lambda light, text: heard.append((light, text)))
    assert heard == [("1-across", "g & t for an awful sailor")] and typed.needs_look(heard[0][1])
    heard.clear()
    for looks in ({}, {"c": {"1-across": ("gt for an awful sailor", "4")}}):
        typed.settled({"r": read}, one_reader=True, looks=looks, witness=lambda *a: heard.append(a))
    assert not heard


def test_a_spaced_comma_every_typing_sets_passes_as_printed():
    text = "Don – ah , he's gone"
    read, look = {"1-across": (text, "4")}, {"1-across": (text, "4")}
    heard = []
    typed.settled({"r": read}, one_reader=True, looks={"c": look}, witness=lambda light, said: heard.append(said))
    assert heard == [text] and typed.needs_look(text) == "a space before a comma"
    heard.clear()
    closed = {"1-across": ("Don – ah, he's gone", "4")}
    for readings, looks in (({"r": read}, {}), ({"r": read}, {"c": closed}), ({"r": read, "s": closed}, {"c": look})):
        typed.settled(readings, one_reader=True, looks=looks, witness=lambda light, said: heard.append(said))
    assert not heard
    assert typed.needs_look('"Roll over Beethoven , and tell" (Chuck Berry)') is None  # a quotation's lost dash


def test_a_cited_count_is_the_clues_own_only_where_it_was_seen_printed():
    import ocr_clues
    text = "(13) Vessel is draughty"
    assert "page's text" in ocr_clues.bled(text)
    with mock.patch.dict(source_rows.PRINTED_LETTERS):
        source_rows.see_print("x-1", "1-across", text, "test")
        assert ocr_clues.bled(text) is None
    source_rows._seen_texts.cache_clear()
    assert ocr_clues.bled(text)


def test_a_reference_opening_a_clue_seen_printed_is_no_neighbouring_line():
    import interleaved
    import source_rows
    texts = {"1-across": "(13) Vessel is draughty"}
    assert interleaved.interleaved_clues(texts)
    source_rows.see_print("test-1", "1-across", texts["1-across"], "test")
    try:
        assert not interleaved.interleaved_clues(texts)
    finally:
        del source_rows.PRINTED_LETTERS["test-1", "1-across"]
        source_rows._seen_texts.cache_clear()


def test_a_typed_semicolon_count_that_fills_its_light_is_a_comma():
    puzzle = {"entries": [{"number": 4, "direction": "down", "length": 10, "clue": {"enumeration": "5;5"}},
                          {"number": 5, "direction": "down", "length": 7, "clue": {"enumeration": "7;8"}}]}
    typed.join_semicolons(puzzle)
    assert [e["clue"]["enumeration"] for e in puzzle["entries"]] == ["5,5", "7;8"]


def test_an_ellipsis_after_the_count_is_the_words_and_the_count_goes_last():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "a.txt")
        for line in ("A 32 Carried in combat (7) . . . (7)", "A 32 Carried in combat (7) . . .",
                     "A 32 Carried in combat . . . (7)"):
            path.write_text(line + "\n", encoding="utf-8")
            assert held.typed_clues([path]) == ({"32-across": ("Carried in combat …", "7")}, None), line
        path.write_text("A 32 Carried in combat (7) . . . (5)\n", encoding="utf-8")
        assert held.typed_clues([path])[0]["32-across"] == ("Carried in combat (7) …", "5")


def test_a_gale_page_takes_its_own_address_not_the_editions_first():
    import file_archive_org_puzzles as fa
    url = "https://link.gale.com/apps/doc/FQ4201006764/INDA?u=x&sid=bookmark-INDA"
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "pages.json").write_text(json.dumps({"url": url, "crossword_pages": [
            {"leaf": 0, "file": "GALE_FQ4201006764.pdf"}, {"leaf": 1, "file": "GALE_FQ4201006817.pdf"}, {"leaf": 2}]}))
        assert typed.page_address(fa, d, "e", 1) == url.replace("FQ4201006764", "FQ4201006817")
        assert typed.page_address(fa, d, "e", 0) == typed.page_address(fa, d, "e", 2) == url
        # and so does the OCR filer's address of the leaf (Telegraph 10987's page, added to another's edition)
        assert fa.page_url(d, {"item": "x"}, 1) == url.replace("FQ4201006764", "FQ4201006817")
        assert fa.page_url(d, {"item": "x"}, 0) == url


def test_a_typists_remark_on_a_clue_is_no_preamble():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "a.note.txt")
        path.write_text("preamble:\nD 21 count is small and ragged: reads as (6), but could be (5).\n", encoding="utf-8")
        assert typed.note_of(path) == {}
        for text in ("A 12-letter word runs round the edge.", "Each answer to 21 down is entered reversed."):
            path.write_text(f"preamble:\n{text}\n", encoding="utf-8")
            assert typed.note_of(path) == {"preamble": text}


def test_a_preamble_is_filed_whole_or_held():
    # Listener 3332: the write took "the corrected clue" for the paper's correction and filed the rest without a word
    said = ("The removal of an extraneous letter always leaves a word, but the corrected clue does not necessarily "
            "make sense.")
    told = {"preamble": "Twenty-one is the theme. " + said, "entries": []}
    assert errata.apply(told) == set() and told["preamble"].endswith(said)
    assert errata.CORRECTED.search("This is the corrected clue.")
    whole = "Twenty-one is the theme. The clue for 5 down has been corrected."
    assert typed.cut_preamble(whole, "Twenty-one is the theme.") == ["The clue for 5 down has been corrected."]
    assert typed.cut_preamble(said, None) == [said]
    # a sentence a rule names may go: the paper's prize notice
    prize = "Twenty-one is the theme. Three winners will each receive book tokens."
    assert boilerplate.strip(prize) == "Twenty-one is the theme."
    assert typed.cut_preamble(prize, "Twenty-one is the theme.") is None
    # the write gate itself: a write that leaves a sentence out holds the page
    def cutting(path, puzzle, **kw):  # the writer mends a copy: the caller's puzzle keeps its words
        return {**puzzle, "preamble": "Twenty-one is the theme."}
    with mock.patch.object(puzzle_write, "prepared", cutting), \
            mock.patch.object(scan_queue, "file_puzzle", lambda write, tool, path, puzzle, verdict: write(path, puzzle) or True):
        result, wrote = typed.write_checked("test", "listener", {"number": 999999, "date": "2999-01-01",
                                                                 "preamble": whole, "entries": []}, False, {})
    assert result.startswith("held: the write would leave out of the preamble") and wrote is None, result


def test_a_cited_light_number_keeps_the_stop_the_print_sets_after_it():
    assert held.odd_alike("Add 41. 'Still would he loiter", {41}) == ["41."]


def nation_link(entries, clues, pid=None):
    """typed_copy's groups, clue words and refusal of a blocked page's linked `clues`."""
    copy_ = {"id": pid, "entries": [{"number": n, "direction": d, "length": k, "clue": {}} for n, d, k in entries]}
    clues, groups = typed.link_groups(copy_, clues)
    fa = SimpleNamespace(concise_gale=lambda *a, **k: False, GALE_TELEGRAPH=None)
    with mock.patch("quick_set_held.parsed_of", lambda p: None):
        puzzle, why = held.typed_copy(fa, copy_, clues, like={"entries": [{"clue": {"text": "a", "enumeration": "1"}}]}, groups=groups)
    return ({held.light_of(e): e["group"] for e in puzzle["entries"] if e.get("group")},
            {held.light_of(e): e["clue"].get("text") for e in puzzle["entries"]}, puzzle) if puzzle else why


def test_a_pointer_that_says_its_label_again_is_no_head():
    """The Nation, No 585: "1 and 5 see 15 down" under "15, 1 and 5 across, 34, 27"."""
    entries = [(1, "across", 7), (5, "across", 7), (1, "down", 7), (5, "down", 4), (15, "down", 6), (34, "across", 5)]
    clues = {"1-across": ("(1 and 5) see 15 down.", None), "1-down": ("Difficult shot", "7"), "5-down": ("Cronin's", "4"),
             "15-down": ("(15, 1 and 5 across, 34) A question of swap", "1,5,1,5,2,7,4")}
    groups, words, _ = nation_link(entries, clues)
    assert groups == {"15-down": ["15-down", "1-across", "5-across", "34-across"]}
    assert words["1-across"] == "see 15 down." and words["5-across"] == "See 15 down"
    # a light the head does not name, and a pointer at another light's list
    for line in ("(1 and 6) see 15 down.", "(1 and 5) see 15 across.", "(1 and 5) see 14 down."):
        assert typed.pointer_labels({**clues, "1-across": (line, None)}, {f"{n}-{d}": k for n, d, k in entries})["1-across"][0] == line


def test_a_pointer_at_one_head_or_another_ends_both_only_where_both_take_it():
    """The Nation, No 729: 18 across, "See 25 across, or 14 down."."""
    import validate_committed
    entries = [(14, "down", 5), (15, "down", 4), (18, "across", 5), (25, "across", 3)]
    clues = {"14-down": ("(14 and 18) Not satellite defenses", "10"), "15-down": ("Rest", "4"),
             "18-across": ("See 25 across, or 14 down.", None), "25-across": ("(25 and 18) Plant", "3,5")}
    groups, words, puzzle = nation_link(entries, clues)
    assert groups == {"14-down": ["14-down", "18-across"], "25-across": ["25-across", "18-across"]}
    assert words["18-across"] == clues["18-across"][0] and not any(e.get("selfClued") for e in puzzle["entries"])
    errors = []
    validate_committed.check_groups(puzzle, errors)
    assert not errors, errors
    for line in ("See 25 across, or 15 down.", "See 25 across or 14 across.", "See 25 across, 15 down or 14 down."):
        assert isinstance(nation_link(entries, {**clues, "18-across": (line, None)}), str), line
    # the typed clues' own labels are held to it too, before typed_copy sees the page
    cells = {f"{n}-{d}": k for n, d, k in entries}
    for line, heads in (("See 25 across, or 14 down.", 2), ("See 25 across, 15 down or 14 down.", 0), ("See 25 across and 14 down.", 2)):
        assert len(typed.label_groups({**clues, "18-across": (line, None)}, cells)[1]) == heads, line
    leads = ["25-across", "14-down"]
    assert puzzle_io.names_leaders("See 25 across, or 14 down.", leads) and puzzle_io.names_leaders("See 19, 22", leads)
    for line in ("See 25 or 14", "See 25 across", "See 25 across, or 15 down.", "See 25 across, or 14 down if lost"):
        assert not puzzle_io.names_leaders(line, leads), line


def test_a_pointer_at_one_leader_or_another_may_leave_the_directions_off_where_the_leaders_run_one_way():
    """Independent 6125, "See 17 or 22", and 8705, "See 5 Across, 16 Down or 18 Down"."""
    assert puzzle_io.names_leaders("See 17 or 22", ["17-across", "22-across"])
    assert puzzle_io.names_leaders("See 5 Across, 16 Down or 18 Down", ["5-across", "16-down", "18-down"])
    for line in ("See 17 or 23", "See 17 or 22 down", "See 17 or 22 or 24", "See 17, 22 or", "See 17 and 22 or so"):
        assert not puzzle_io.names_leaders(line, ["17-across", "22-across"]), line
    assert not puzzle_io.names_leaders("See 5 Across, 16 Down or 18 Across", ["5-across", "16-down", "18-down"])


def test_a_pointer_the_paper_misprinted_stands_as_printed_under_the_head_that_names_it():
    """The Nation, No 720: 9 across reads "See 9 down", which is no light; 29 down's label and count say it is its."""
    import paper_notes
    entries = [(9, "across", 7), (29, "down", 5), (8, "down", 9)]
    clues = {"9-across": ("See 9 down", None), "29-down": ("(29 and 9 across) Where Nelson put his glove", "2,3,3,4"),
             "8-down": ("You must be from someone", "9")}
    note = {"nation-1": "The paper printed a wrong number: \u201cSee 9 down\u201d should read \u201cSee 29 down\u201d."}
    with mock.patch.object(paper_notes, "ROWS", note):
        groups, words, puzzle = nation_link(entries, clues, "nation-1")
        assert groups == {"29-down": ["29-down", "9-across"]} and words["9-across"] == "See 9 down"
        assert not any(e.get("selfClued") for e in puzzle["entries"])

        def taken(entries=entries, pid="nation-1", **lines):
            copy_ = {"id": pid, "entries": [{"number": n, "direction": d, "length": k} for n, d, k in entries]}
            cells = {f"{n}-{d}": k for n, d, k in entries}
            return held.misprinted_tails(copy_, {**clues, **{k.replace("_", "-"): v for k, v in lines.items()}}, cells)
        assert taken() == {"9-across": "29-down"}
        assert taken(pid="nation-2") == {}  # no row for the misprint
        assert taken(entries=[*entries, (9, "down", 5)]) == {}  # the light it names is there
        assert taken(**{"9_across": ("See 8 down", None)}) == {}
        assert taken(**{"29_down": ("(29 and 9) Where Nelson put his glove", "2,3,3,4")}) == {}
        assert taken(**{"29_down": ("(29 and 9 across) Where Nelson put his glove", "2,3,3")}) == {}
        assert taken(**{"8_down": ("(8 and 9 across) You must be from someone", "16")}) == {}


def test_a_misprinted_pointer_at_a_light_with_a_whole_clue_of_its_own_is_the_label_s():
    """The Nation, No 449: 12 across reads "See 1.", and 1 across is an 11-letter clue filling its own light; 11 across's
    "11, 12 and 15" and count take 12 across."""
    import paper_notes
    entries = [(1, "across", 11), (11, "across", 7), (12, "across", 7), (15, "across", 8), (2, "down", 9)]
    clues = {"1-across": ("Indiscriminate mixture.", "11"), "12-across": ("See 1.", None), "15-across": ("See 11.", None),
             "11-across": ("(11, 12, 15) Implying the celestial origin of light?", "7,3,4,2,6"), "2-down": ("Hobo mountain", "4,5")}
    note = {"nation-1": "The paper printed a wrong number: \u201cSee 1\u201d should read \u201cSee 11\u201d."}
    with mock.patch.object(paper_notes, "ROWS", note):
        groups, words, puzzle = nation_link(entries, clues, "nation-1")
        assert groups == {"11-across": ["11-across", "12-across", "15-across"]} and words["12-across"] == "See 1."
        assert not any(e.get("selfClued") for e in puzzle["entries"])

        def taken(entries=entries, pid="nation-1", **lines):
            copy_ = {"id": pid, "entries": [{"number": n, "direction": d, "length": k} for n, d, k in entries]}
            cells = {f"{n}-{d}": k for n, d, k in entries}
            return held.misprinted_tails(copy_, {**clues, **{k.replace("_", "-"): v for k, v in lines.items()}}, cells)
        assert taken() == {"12-across": "11-across"}
        assert taken(pid="nation-2") == {}  # no row for the misprint
        assert taken(**{"1_across": ("Indiscriminate mixture.", "11,7")}) == {}  # 1 across's answer runs on past its light
        assert taken(**{"1_across": ("(1, 12) Indiscriminate mixture.", "11")}) == {}
        assert taken(**{"1_across": ("Indiscriminate mixture.", None)}) == {}
        assert taken(entries=[*entries, (12, "down", 7)]) == {}  # the label's 12 could be either


def test_a_label_closed_with_a_stop_keeps_the_mark_of_its_second_light():
    """Listener 945: "(40 and 38U.)" in one typing and "(40 and 38U)" in the other are one label, and its U is print."""
    lines = {"40-down": ("(40 and 38U) High social standard abroad", "3,3")}
    stopped = {"40-down": ("(40 and 38U.) High social standard abroad", "3,3")}
    clues, _, _, differ = settled(lines, stopped)
    assert not differ and clues == lines
    cells = {"40-down": 3, "38-down": 3}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["40-down"]["group"] == ["40-down", "38-down"] and laid["40-down"]["text"] == lines["40-down"][0]
    puzzle = {"entries": [{"number": n, "direction": "down", "clue": laid[f"{n}-down"]} for n in (40, 38)]}
    assert typed.lost_print(puzzle, {"a": lines, "b": stopped}, None) is None
    # a typing with no U reads another label, and a filed clue with no U has lost print
    assert settled(lines, {"40-down": ("(40 and 38) High social standard abroad", "3,3")})[3]
    puzzle["entries"][0]["clue"] = {"text": "High social standard abroad"}
    assert "marks" in typed.lost_print(puzzle, {"a": lines}, None)


def test_a_printed_number_with_no_clue_is_filed_only_where_another_clue_says_whose_it_is():
    """Listener 210's 41 ("Add 41." opens 38 down) and Listener 245's 42 ("(43 rev. in 42)")."""
    cells = {"38-down": 3, "41-down": 2, "43-across": 2, "42-across": 2, "44-across": 5}
    lines = {"38-down": ("Add 41. 'Still would he loiter", None), "43-across": ("(43 rev. in 42) Alleged destroyers", None),
             "44-across": ("With 10 men he took it", None)}
    of = lambda a, b=None, **kw: typed.cited_unclued({"a": a, "b": b or a}, kw.get("cells", cells), kw.get("own", ()))
    assert of(lines) == ([["38-down", "41-down"]], ["42-across"])
    assert of({**lines, "38-down": ("With 41 rev.: Sagittarian victory", None)})[0] == [["38-down", "41-down"]]
    # the typings differ on it, one alone cites it, or there is one typing
    for other in ("Add 44. 'Still would he loiter", "'Still would he loiter"):
        assert of(lines, {**lines, "38-down": (other, None)})[0] == [], other
    assert typed.cited_unclued({"a": lines}, cells) == ([], [])
    # one typing, or our reading, has a line for the number; a pointer says it has a clue both lost
    assert of(lines, {**lines, "41-down": ("A clue", None)})[0] == [] and of(lines, own={"41-down"})[0] == []
    assert of({**lines, "44-across": ("See 41.", None)})[0] == []
    # no stop after the number: the clue's own words; a number two lights start at, or none; one two clues take
    for text in ("Add 41 to the score", "Add 41 down and rest", "Total of 41. Add"):
        assert of({**lines, "38-down": (text, None)})[0] == [], text
    assert of(lines, cells={**cells, "41-across": 4})[0] == []
    assert of(lines, cells={k: v for k, v in cells.items() if k != "41-down"})[0] == []
    assert of({**lines, "44-across": ("Add 41. More", None)})[0] == []


def test_a_light_another_answer_is_set_in_needs_no_word_of_the_preamble():
    rows = ["...", "...", "..."]
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
    clued = ["1-across", "5-across", "1-down", "2-down", "3-down"]

    def lay(**page):
        return typed.printed_lights(rows, numbers, clued, "Solve.", ["Solve."] * 2, {"readers": {"a": (set(clued), {})}, **page})
    to_usual, blank, why = lay(inside=["4-across"])
    assert why is None and blank == ["4-across"] and to_usual["4-across"] == "4-across", why
    assert "no clue starts at: ['4-across']" in lay()[2] and lay(inside=["5-across"])[2]
    assert "has a clue" in lay(inside=["4-across"], own={"4-across"})[2]


def test_an_answer_may_run_through_a_light_that_heads_a_link_of_its_own():
    """Listener 439: "(52-13U)" over a 13 down that is clued and heads "(13-37)"."""
    cells = {"52-down": 3, "13-down": 2, "37-down": 2}
    clues = {"52-down": ("(52-13U) Three heavenly dimensions", None), "13-down": ("(13-37) His descendants", None),
             "37-down": ("See 13.", None)}

    def groups_of(clues):
        laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
        return {k: c["group"] for k, c in laid.items() if c.get("group")}, laid
    groups, laid = groups_of(clues)
    assert groups == {"52-down": ["52-down", "13-down"], "13-down": ["13-down", "37-down"]}
    assert laid["52-down"]["text"] == clues["52-down"][0]  # the U is print
    own = typed.self_clued(groups, clues, cells)
    assert own == {"52-down": ["13-down"]} and typed.overlinked(groups, clues, (), own) == []
    assert typed.overlinked(groups, clues) == ["13-down"]
    # a count that is the lights' bears out a bare number
    counted = {**clues, "52-down": ("(52, 13) Three heavenly dimensions", "5")}
    assert typed.self_clued(groups, counted, cells) == own
    # a bare number with no count, a count that is not theirs, a pointer for a clue, another light on the label
    for line in (("(52-13) Three heavenly dimensions", None), ("(52, 13) Three heavenly dimensions", "6"),
                 ("(52-37U) Three heavenly dimensions", None), ("Three heavenly dimensions", None)):
        assert typed.overlinked(groups, clues, (), typed.self_clued(groups, {**clues, "52-down": line}, cells)) == ["13-down"], line
    assert "52-down" not in groups_of({**clues, "52-down": ("(52-13) Three heavenly dimensions", None)})[0]
    pointed = {**clues, "13-down": ("See 52D.", None)}
    assert typed.self_clued(groups, pointed, cells) == {}
    # a bare number is borne out by groups settled on the page that name the light both ways, never by one of the two
    bare = {**clues, "52-down": ("(52-13) Three heavenly dimensions", None)}
    assert typed.self_clued(groups, bare, cells, list(groups.values())) == own
    assert typed.self_clued(groups, bare, cells, [groups["52-down"]]) == {}
    assert typed.self_clued(groups, bare, cells, [groups["13-down"]]) == {}
    assert typed.self_clued(groups, {**bare, "13-down": ("See 52D.", None)}, cells, list(groups.values())) == {}
    assert typed.overlinked(groups, pointed, (), {}) == ["13-down"]


def test_a_light_read_backwards_in_one_link_and_forwards_in_another():
    """Listeners 439 and 2129: "(1-2)" and "(3-2B)" share light 2, which stands as it is numbered."""
    import annotation
    import puzzle_integrity
    import puzzle_schema
    import validate_committed

    def light(n, x, y, text, solution, group=None, **keys):
        return {"number": n, "direction": "across", "position": {"x": x, "y": y}, "length": len(solution), "clue": {"text": text},
                "solution": solution, **({"group": group} if group else {}), **keys}

    def page(*names):
        first, second, head = names or ("(1-2) Goes on", "(3-2B) Goes back", "(4B-3) Heads back")
        return {"id": "listener-1", "preamble": "B: across reversed.", "dimensions": {"cols": 9, "rows": 5}, "entries": [
            light(1, 0, 0, first, "ABC", ["1-across", "2-across"]), light(2, 4, 0, "See 1 and 3", "TIP"),
            # 3 heads one answer and ends another
            light(3, 0, 2, second, "SO", ["3-across", "2-across"]),
            light(4, 4, 2, head, "NO", ["4-across", "3-across"], selfClued=["3-across"])]}

    def named(puzzle):
        return [e.get("backwards") for e in puzzle["entries"]]
    puzzle = page()
    assert typed.lay_shapes(puzzle, {}) is None and named(puzzle) == [None, None, ["2-across"], ["4-across"]]
    assert [annotation.display_answer(e, puzzle) for e in puzzle["entries"]] == ["ABC TIP", "TIP", "SO PIT", "ON SO"]
    errors = []
    validate_committed.check_groups(puzzle, errors)
    assert not errors and puzzle_integrity.backwards_faults(puzzle) == [], errors
    assert not [w for w in puzzle_schema.validate(puzzle_schema.order(puzzle)) if "backwards" in w]
    # labels from the clue list: a light every clue marks turns round in the grid, one that a clue leaves unmarked does not
    puzzle = page("Goes on", "Goes back", "Heads back")
    assert typed.lay_shapes(puzzle, {"clueLabels": {"1-across": "1-2", "3-across": "3-2B", "4-across": "4B-3"}}) is None
    assert named(puzzle) == [None, None, ["2-across"], None]
    assert [("cells" in e) for e in puzzle["entries"]] == [False, False, False, True]
    assert annotation.display_answer(puzzle["entries"][3], puzzle) == "ON SO" and puzzle_integrity.backwards_faults(puzzle) == []
    # an R is read only where the preamble explains it, and nothing but the print bears the key out
    puzzle = page("(1-2) Goes on", "(3-2R) Goes back", "(4-3) Heads on")
    assert typed.lay_shapes(puzzle, {}) is None and named(puzzle) == [None] * 4
    puzzle = {**page("(1-2) Goes on", "(3-2R) Goes back", "(4-3) Heads on"), "preamble": "R = reversed."}
    assert typed.lay_shapes(puzzle, {}) is None and named(puzzle) == [None, None, ["2-across"], None]
    for k, light_named, said in ((0, "2-across", "does not say"), (2, "3-across", "does not say"), (2, "4-across", "no light of its answer")):
        puzzle = page()
        puzzle["entries"][k]["backwards"] = [light_named]
        assert said in " ".join(puzzle_integrity.backwards_faults(puzzle)), (k, light_named)


def test_labels_put_on_a_filed_puzzle_take_its_links_and_clue_rows_with_them():
    """Listeners 1282 and 1702: the R labels were put on once the puzzle and its source_clue_wrong rows were filed."""
    import puzzle_integrity
    import relabel_filed

    def light(n, x, text, **keys):
        return {"number": n, "direction": "down", "position": {"x": x, "y": 0}, "length": 3, "clue": {"text": text}, "solution": None, **keys}

    puzzle = {"id": "listener-1", "preamble": "R = reversed.", "dimensions": {"cols": 3, "rows": 3}, "bars": ["..."] * 3, "entries": [
        light(1, 0, "(1, 2R) Goes on", group=["1-down", "2-down"], backwards=["2-down"]), light(2, 1, "See 1."), light(3, 2, "Plain")]}
    rows = {"listener-1/1-down": ["", "(1, 2R) Goes on", "Scan reads: (1, 2R) Goes on"], "listener-1/3-down": ["", "Plain", "Scan reads: Plain"]}
    labels = {"1-down": "1 and 2R", "2-down": "2R"}
    assert relabel_filed.relabelled(puzzle, labels) is None
    head, turned, _ = puzzle["entries"]
    assert head["clue"]["text"] == "Goes on" and "cells" in turned and "backwards" not in head
    assert puzzle_integrity.backwards_faults(puzzle) == []
    changed = relabel_filed.rows_followed(puzzle, rows)
    assert changed == {"listener-1/1-down": ["", "Goes on", "Scan reads: (1, 2R) Goes on"]}
    # a second run finds the labels on and the rows followed
    assert relabel_filed.relabelled(puzzle, labels) is None and relabel_filed.rows_followed(puzzle, {**rows, **changed}) == {}


def test_labels_a_filed_puzzle_carries_already_still_turn_its_unsolved_lights():
    """Listener 805 was filed with "1U" and "16B" as labels and every light forward."""
    import groups
    import relabel_filed

    def page(origin):
        entries = [{"number": n, "direction": "down", "position": {"x": x, "y": 0}, "length": 3, "label": label,
                    "clue": {"text": "Goes"}, "solution": None} for n, x, label in ((1, 0, "1U"), (2, 1, "2D"))]
        return {"id": "listener-1", "dimensions": {"cols": 2, "rows": 3}, "bars": [".."] * 3,
                "solutions": {"origin": origin}, "entries": entries}

    labels = {"1-down": "1U"}
    puzzle = page("unsolved")
    assert relabel_filed.relabelled(puzzle, labels) is None
    assert [groups.runs_back(e) for e in puzzle["entries"]] == [True, False]
    assert relabel_filed.relabelled(puzzle, labels) is None and puzzle["entries"][0]["position"] == {"x": 0, "y": 2}
    # a solved grid holds the letters as they stand, and is not turned again
    puzzle = page("model")
    assert relabel_filed.relabelled(puzzle, labels) is None and puzzle == page("model")


def test_a_printed_label_takes_the_place_of_its_copy_in_the_words():
    """Listener 938 prints "(14, 44U)" and "12-5..." at linked clues, and a plain number at the rest."""
    import puzzle_integrity
    for text, label, own in (("(14, 44U) Goes on", "14-44U", "Goes on"), ("12-5... Heads on", "12-5", "Heads on"),
                             ("(14 and 44) 'Tis so", "14, 44U", "'Tis so"), ("(12-5) ... and so", "12-5", "... and so"), (", 44U. Goes on", "14-44U", "Goes on"),
                             ("(14, 44) Goes on", "14-45", None), ("(44, 14) Goes on", "14-44", None), ("(14U) Goes on", "14U", None),
                             ("14 men and 44 dogs", "14-44", None), ("Goes on", "14-44", None), ("7-5 at tennis", "14U", None)):
        assert typed.without_copy(text, label) == own, (text, label)

    def light(n, d, x, y, text, count=None):
        return {"number": n, "direction": d, "position": {"x": x, "y": y}, "length": 3,
                "clue": {"text": text, **({"enumeration": count} if count else {})}, "solution": None}

    def page():
        return {"id": "listener-1", "preamble": "U is up.", "dimensions": {"cols": 3, "rows": 3}, "bars": ["..."] * 3, "entries": [
            light(1, "across", 0, 0, "(1, 3U) Goes on", "6"), light(4, "across", 0, 1, "4-5... Heads on", "6"),
            light(5, "across", 0, 2, "See 4."), light(1, "down", 0, 0, "Plain", "3"), light(2, "down", 1, 0, "Plainer", "3"),
            light(3, "down", 2, 0, "See 1.")]}
    puzzle = page()
    assert typed.lay_shapes(puzzle, {"clueLabels": {"1-across": "1, 3U", "4-across": "4-5"}}) is None
    across, second, *rest = puzzle["entries"]
    assert (across["clue"]["text"], across["group"]) == ("Goes on", ["1-across", "3-down"])
    assert (second["clue"]["text"], second["group"], second["label"]) == ("Heads on", ["4-across", "5-across"], "4-5")
    # labels at the linked clues alone are asked of no other, turned lights or none
    for bare in (puzzle, {**puzzle, "entries": [across, second, *({k: v for k, v in e.items() if k != "label"} for e in rest)]}):
        flags = []
        puzzle_integrity.check_paths(bare, flags)
        assert not flags, flags
    odd = {**puzzle, "entries": [{**across, "label": "zig"}, *({k: v for k, v in e.items() if k != "label"} for e in puzzle["entries"][1:])]}
    flags = []
    puzzle_integrity.check_paths(odd, flags)
    assert any("a label and some none" in why for _, _, why in flags), flags


def test_a_label_links_its_lights_on_a_page_with_no_counts():
    """Listener 422 prints "33B-60" at 33 across and "See 33 and 49." at 60 down, and no count anywhere."""
    def laid(count, pointer="See 33 and 49."):
        entries = {"33-across": {"number": 33, "length": 4, "clue": {"text": "Ice in winter only.", **count}},
                   "60-down": {"number": 60, "length": 3, "clue": {"text": pointer}}}
        typed.link_label(entries, "33-across", "33B-60")
        return entries["33-across"].get("group")
    assert laid({}) == ["33-across", "60-down"]
    assert laid({"enumeration": "4"}) is None, "a printed count still has to be the lights'"
    assert laid({}, "See 49.") is None, "the pointer has to name the head"


def test_a_link_label_may_say_rev():
    """Listener 233 prints "36 and 37 rev." at 36 down and "See 36" at 37."""
    assert typed.without_copy("(36 and 37 rev.) Goes on", "36 and 37 rev.") == "Goes on"
    assert typed.without_copy("(36 and 37 rev.) Goes on", "36 and 37") is None  # the label does not say so
    assert typed.without_copy("(36 and 37 review) Goes on", "36 and 37 rev.") is None

    def light(n, x, text, count=None):
        return {"number": n, "direction": "down", "position": {"x": x, "y": 0}, "length": 3,
                "clue": {"text": text, **({"enumeration": count} if count else {})}, "solution": None}
    puzzle = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3}, "bars": ["..."] * 3,
              "entries": [light(36, 0, "(36 and 37 rev.) Goes on", "6"), light(37, 1, "See 36")]}
    assert typed.lay_shapes(puzzle, {"clueLabels": {"36-down": "36 and 37 rev."}}) is None
    head = puzzle["entries"][0]
    assert (head["clue"]["text"], head["group"], head["label"]) == ("Goes on", ["36-down", "37-down"], "36 and 37 rev.")


def test_a_settled_line_stands_on_a_page_with_no_counts_where_the_other_word_is_none():
    """Listener 228's 23 down: a broken n reads as "sirg" to two typings, "sing" to one and to three looks."""
    good = "'So like the —— I sing, my verse shall glow'"
    bad = good.replace("sing", "sirg")
    of = lambda text, count=None: {"23-down": (text, count)}
    looks = {"opus-1": of(bad), "opus-2": of(good), "opus-3": of(good), "opus-4": of(good)}
    typings = {"opus-a": of(bad), "opus-b": of(bad), "sonnet-a": of(good)}

    def weigh(want=good, looks=looks, typings=typings, ink="a broken n"):
        return typed.weighed("23-down", (want, None), looks, typings, set(), ink)
    agree, why = weigh()
    assert agree == ["opus-2", "opus-3", "opus-4"] and f"opus-a read {bad}" in why and "opus-1 read" in why, why
    # the typings count towards the two models; without one of another model the looks are one reader's
    assert weigh(typings={"opus-a": of(bad)})[0] is None
    assert weigh(looks={k: looks[k] for k in ("opus-1", "opus-2", "opus-3")})[0] is None  # two looks
    assert weigh(ink=" ")[0] is None and weigh(want=bad)[0] is None
    # a known word against a known word, a second word apart, or a count printed on the page: refused
    assert weigh(typings={**typings, "opus-b": of(good.replace("sing", "sign"))})[0] is None
    assert weigh(typings={**typings, "opus-b": of(bad.replace("verse", "versc"))})[0] is None
    assert weigh(typings={**typings, "opus-b": {**of(bad), "1-down": ("Other", "4")}})[0] is None


def test_a_second_clue_on_one_number_reads_its_own_light_backwards():
    import groups
    lead = {"number": 16, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "clue": {"text": "A pair of lights"},
            "solution": "TIPS", "group": ["16-across", "29-across"],
            "alsoLeads": [{"label": "16R-57", "clue": {"text": "Back and on"}, "group": ["16-across", "57-across"]}]}
    puzzle = {"preamble": "R means reversed.", "entries": [lead, *({"number": n, "direction": "across", "position": {"x": 0, "y": n},
              "length": 2, "clue": {"text": "See 16"}, "solution": "ED"} for n in (29, 57))]}
    typed.read_back(puzzle)
    item = puzzle["entries"][0]["alsoLeads"][0]
    assert item["backwards"] == ["16-across"] and "backwards" not in lead
    import annotation
    assert annotation.display_answer(groups.item_entry(lead, 0), puzzle) == "SPIT ED"
    # a letter the number's own square prints names the square: "11B, 12B" (Listener 1054)
    for marked, back in (([], ["11-across", "12-across"]), ([{"x": 0, "y": 0, "text": "B"}], ["12-across"]),
                         ([{"x": 0, "y": 0, "text": "B"}, {"x": 0, "y": 1, "text": "B"}], None)):
        eleven, twelve = ({"number": n, "direction": "across", "position": {"x": 0, "y": y}, "length": 4, "clue": {"text": said}}
                          for n, y, said in ((11, 0, "A foul sickness"), (12, 1, "See 11A.")))
        eleven |= {"label": "11B, 12B", "group": ["11-across", "12-across"]}
        typed.read_back({"preamble": "Solve.", "marked": marked, "entries": [eleven, twelve]})
        assert eleven.get("backwards") == back, marked
    # the light's own clue's key is not the further clue's
    bare = {k: v for k, v in item.items() if k != "backwards"}
    assert "backwards" not in groups.item_entry({**lead, "backwards": ["29-across"], "alsoLeads": [bare]}, 0)


def test_two_clues_on_one_number_may_chain_their_labels_and_turn_the_light_round():
    """Listener 2136 prints "16-29" and "16R-57": the second is an alsoLeads item, its label kept for the R."""
    import groups
    first, second = "A 16 (16-29) A pair of lights (7)", "A 16 (16R-57) Back and on (6)"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folders = two_lines_at_a_light(root, second, first)
        new, taken = typed.split_shared(folders, "listener-9", root / "out")
        assert taken["m0"] == taken["m1"] == {"16-across": ("(16R-57) Back and on", "6")}
        clues, _ = held.typed_clues([new["m0"] / "listener-9.txt"])
        # one label twice, and the same words under two labels, hold the page as ever
        for line in ("A 16 (16-29) Back and on (6)", "A 16 (16R-57) A pair of lights (7)", "A 16 (15-57) Back and on (6)"):
            folders = two_lines_at_a_light(root, line, first)
            assert typed.split_shared(folders, "listener-9", root / "no") == (folders, {}), line
    cells = {"16-across": 4, "29-across": 3, "57-across": 2, "2-down": 4}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["16-across"]["group"] == ["16-across", "29-across"] and laid["16-across"]["text"] == "A pair of lights"
    got, why = typed.shared_lights(taken["m0"], clues, cells)
    assert why is None and got[0][0] == {"lights": [(16, "across"), (57, "across")], "clue": "Back and on (6)",
                                         "enumeration": "6", "label": "16R-57"}
    puzzle = {"entries": [{"number": n, "direction": "across", "clue": {"text": t}} for n, t in ((16, "A"), (29, "See 16"), (57, "-"))]}
    groups.join_shared(puzzle, got)
    assert puzzle["entries"][0]["alsoLeads"] == [{"label": "16R-57", "clue": {"text": "Back and on", "enumeration": "6"},
                                                  "group": ["16-across", "57-across"]}]
    assert puzzle["entries"][2]["clue"]["text"] == "See 16"
    # a count that is not the lights', and a further light with a clue of its own
    assert typed.shared_lights(taken["m0"], clues, {**cells, "57-across": 5})[0] is None
    assert typed.shared_lights(taken["m0"], {**clues, "57-across": ("Its own", "2")}, cells)[0] is None
    # a chain that turns nothing round comes off the words: the group says it all
    plain = typed.shared_lights({"16-across": ("(16-57) Back and on", "6")}, clues, cells)[0][0][0]
    assert plain["clue"] == "Back and on (6)" and "label" not in plain
    # the label says its light's own number, and is no other clue's of the light
    import puzzle_integrity
    light = puzzle["entries"][0]
    assert puzzle_integrity.also_label_faults(puzzle) == []
    for wrong in ({**light, "label": "16R-57"}, {**light, "number": 17},
                  {**light, "alsoLeads": [{**light["alsoLeads"][0], "label": "16"}]}):
        assert puzzle_integrity.also_label_faults({"entries": [wrong]}), wrong


def test_a_clue_typed_under_the_wrong_heading_moves_to_its_list():
    """No 599: one reader typed the foot of the down list across; the other reader and a closer look read it down."""
    clue = {"36-down": ("One of his fancies", "6")}
    readings = {"opus": dict(clue), "sonnet": {"36-across": ("One of his fancies", "6")}}
    assert typed.relisted(readings, {"look": dict(clue)})["sonnet"] == clue
    assert typed.relisted(readings, {}) == readings, "never without a look"
    assert typed.relisted(readings, {"look": {"36-down": ("Other words", "6")}}) == readings


def test_a_message_diagonal_explains_its_end_numbers():
    """No 940: "1-84, 14-80" are the grid's diagonals; 7-82 runs down, so the preamble's pair explains no number there."""
    at = {1: (0, 0), 14: (0, 14), 80: (14, 0), 84: (14, 14), 7: (0, 7), 82: (14, 7)}
    said = "1-84, 14-80, 7-82 carry a message to the solver"
    assert typed.marker_numbers(said, at) == {1, 84, 14, 80}
    assert typed.marker_numbers(said.replace("carry a message", "are easy"), at) == set()


def test_the_one_list_grid_takes_counts_the_preamble_says_are_off():
    import file_gale_listener as fgl
    rows = ["...", ".#.", "..."]
    preamble = "One letter is omitted from every answer before entry."
    clues = {n: {"clue": f"clue {n}", "enum": "4"} for n in ("1", "1b", "2", "3")}
    reader = {"clues": clues, "preamble": preamble}
    reading = {"id": "listener-1", "number": 1, "clues": {}}
    lights = ("1-across", "1-down", "2-down", "3-across")

    def filed(rule):
        row = rule and {"across": {rule}, "down": {-1}, "changed": None}
        with mock.patch.object(typed, "one_list", lambda rows, keys: (dict(zip(keys, lights)), None)), \
                mock.patch.object(fgl, "build", lambda reading, rows: {"entries": [], "clues": reading["clues"]}), \
                mock.patch.object(source_rows, "counts_altered", lambda pid, said: row):
            return typed.grid_puzzle(fgl, dict(reading), {"a": reader, "b": reader}, {"a": (rows, None), "b": (rows, None)})
    assert "the count does not fit" in filed(None)[1]
    assert "preamble's rule" in filed(-2)[1]
    puzzle, why = filed(-1)
    assert why is None and puzzle["clueGroups"] == [{"lights": list(lights)}]


def test_one_clue_over_two_lights_of_one_number_is_told_and_its_further_light_prints_no_line():
    # Mephisto 2035 prints one list of clues: its only 25, "(12)", is 25 across and 25 down
    lengths, clues, told = {"25-across": 6, "25-down": 6, "1-down": 4}, {"25-across": ("Doubled custom", "12"), "1-down": ("Dog", "4")}, \
        [["25-across", "25-down"]]
    assert typed.mephisto_linked(lengths, clues, told, {"25-down"}) == (clues, {"25-across": ["25-across", "25-down"]}, None)
    assert typed.mephisto_linked(lengths, clues, told, set())[2].startswith("held")  # no row says it has no line
    assert "not the squares" in typed.mephisto_linked(lengths, {**clues, "25-across": ("Doubled custom", "11")}, told, {"25-down"})[2]


def test_lights_with_a_count_and_no_words_are_as_many_as_the_preamble_counts_unclued():
    def entry(light, text, group=None):
        number, way = light.split("-")
        return {"number": int(number), "direction": way, "clue": {"text": text}, **({"group": group} if group else {})}
    puzzle = {"entries": [entry("1-across", ""), entry("31-across", "(6, two words)"), entry("8-down", "", ["8-down", "4-down"]),
                          entry("4-down", "See 8"), entry("5-across", "Dog-end?")]}
    assert typed.counted_unclued(puzzle, "Four unclued answers are things of Christmas.") is None
    assert typed.counted_unclued(puzzle, "Three unclued answers are things of Christmas.").startswith("held")
    assert typed.counted_unclued(puzzle, None).startswith("held")
    # one count said twice is one count (Mephisto 1827); two counts, or "the other four", are not
    assert typed.counted_unclued(puzzle, "The four unclued answers are definitions. Letters in the four unclued answers make WHS.") is None
    assert typed.counted_unclued(puzzle, "The four unclued answers are kin, and three unclued answers are not.").startswith("held")
    assert typed.counted_unclued(puzzle, "Four unclued answers, four unclued in turn, and the other four.").startswith("held")


def test_a_light_printed_as_its_count_alone_is_filed_as_missing_with_its_row():
    # Mephisto 1827: "1 (5,4)", "8 (11)"
    lengths, clues, bare = {"1-across": 9, "8-down": 11, "10-across": 5}, \
        {"1-across": ("", "5,4"), "8-down": ("", "11"), "10-across": ("Fallen angel", "5")}, {"1-across", "8-down"}
    misfit = typed.held_copies.misfit
    assert misfit(lengths, clues).startswith("held: unread")
    assert misfit(lengths, typed.count_as_text(clues, bare)) is None
    assert "8-down" in misfit(lengths, typed.count_as_text(clues, {"1-across"}))  # lost by a reader, not seen bare by both
    assert "does not fit" in misfit({**lengths, "1-across": 8}, typed.count_as_text(clues, bare))
    puzzle = {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": text, "enumeration": n}}
                          for k, (text, n) in clues.items()]}
    assert typed.bare_missing(puzzle, bare, {"1-across"}).startswith("held: ['8-down']")
    assert typed.bare_missing(puzzle, bare, bare) is None
    assert [e["clue"] for e in puzzle["entries"]] == [{"enumeration": "5,4", "missing": True}, {"enumeration": "11", "missing": True},
                                                      {"text": "Fallen angel", "enumeration": "5"}]


def unclued_by(rows, silent, preamble):
    """unnumbered_solutions' refusal of a grid `rows` with every light numbered and a clue for each but `silent`."""
    import reconstruct_grid as rg
    lights = rg.light_cells(rows)
    numbers = {cells[0]: n for (n, _), cells in lights.items()}
    return typed.unnumbered_solutions(rows, [numbers, numbers], {f"{n}-{d}" for n, d in lights} - silent, preamble, silent)[2]


#: Mephisto 1940's and 2021's grids as two readers typed them, and the lights they print no clue for.
GRID_1940 = [".b.r....b...", ".b......+rr.", ".b...r..b...", "rrr+rrrrb..b", "...br..bb..b", "..bb.+b.bb..",
             "b..bbr..b...", "b..b..r.b...", "...+rrrrrr+.", "...b.r....b.", "rrrb......b.", ".......r...."]
GRID_2021 = ["...b.b......", "...brb......", "...+rb......", "rrrr.b..rrr.", "..b..+rr.bb.", "rrb.b.rb.b..",
             ".bb.r.b..+r.", "...rrrb.....", "rrr...br+rr.", "......+rb...", "......+.b...", "............"]


def test_a_count_of_unclued_lights_in_italics_is_a_count():
    silent = {"8-down", "12-across", "16-across", "21-down", "23-down", "28-down"}
    said = "One across's answer signifies six _unclued_, numerically appropriate theme words (accents and apostrophes should be ignored)."
    assert unclued_by(GRID_1940, silent, said) is None
    assert "not as many" in unclued_by(GRID_1940, silent - {"8-down"}, said)
    assert "does not count" in unclued_by(GRID_1940, silent, said.replace("six ", ""))


def test_the_unclued_perimeter_is_the_lights_wholly_on_the_edge_and_no_other():
    edge = {"1-across", "1-down", "10-down", "37-across"}
    said = "Part of Star Wars can be read from the unclued perimeter of the grid, in 12 words, starting at 1 and ending at 11."
    assert unclued_by(GRID_2021, edge, said) is None
    for silent in (edge - {"1-down"}, edge | {"11-across"}):  # a clue at an edge light, or a clue lost inside the grid
        assert "does not count" in unclued_by(GRID_2021, silent, said)
    assert "does not count" in unclued_by(GRID_2021, edge, said.replace("unclued ", ""))
    # Sunday Telegraph 358 says what is written round it
    assert unclued_by(GRID_2021, edge, "Beginning at Square 1, and running right round the shaded band on the grid perimeter, is a seasonable "
                      "quotation from \"The Oxen.\"") is None


def test_a_curly_quote_is_no_difference_between_two_noted_preambles():
    curly, straight, other = ({"preamble": f"They spell out today{q}s milestone."} for q in ("\u2019", "'", ""))
    assert typed.noted_preamble(curly) == typed.noted_preamble(straight) != typed.noted_preamble(other)
    assert typed.noted_preamble({}) == ""


def test_a_mephisto_with_letters_in_squares_is_built_as_a_listener_is():
    """No 2182 letters its unclued lights: the preamble uses each letter, and a numbered light with no clue needs its row."""
    import gale_mephisto_read as gm
    rows = ["bbbb", "bbbb", "...."]
    at = {(0, 0): 1, (1, 0): "A", (2, 0): 2}
    row = {"file": "GALE_X.pdf", "number": 7, "date": "1960-02-07"}
    clues = {"1-across": ("Dog", "4"), "2-across": ("Cat", "4")}

    def filed(clues, preamble, silent=()):
        return typed.mephisto_puzzle(gm, row, clues, set(clues), lambda wanted: (rows, {}, None), sourced=rows, numbers=[at, at],
                                     preamble=preamble, silent=set(silent))
    puzzle, why = filed(clues, "The solution at A is unclued.")
    assert why is None, why
    assert {(e.get("label"), e["clue"].get("text")) for e in puzzle["entries"]} == {(None, "Dog"), ("A", None), (None, "Cat")}
    assert puzzle["squareLabels"][1][0] == "A"
    assert "nothing on the page uses its letter" in filed(clues, "One solution is unclued.")[1]
    lost = {"1-across": clues["1-across"]}
    assert "numbered lights with no clue" in filed(lost, "The solution at A is unclued.")[1]
    assert filed(lost, "The solution at A is unclued.", {"2-across"})[1] is None


def test_no_local_of_main_hides_a_function_of_the_module():
    """A dict named `settled` in main() stood before settled() in every page it reads: each clue file then crashed the page."""
    names = {*typed.main.__code__.co_varnames, *typed.main.__code__.co_cellvars}
    assert not [name for name in names if callable(getattr(typed, name, None))]


def test_unlisted_lights_are_the_rows_no_reader_typed():
    table = {"mephisto-1": {"11-across": "why", "4-down": "why"}}
    assert typed.unlisted_lights("mephisto-1", [{"4-down": ("x", "3")}, None], table) == {"11-across"}
    assert typed.unlisted_lights("mephisto-2", [{}], table) == set()


def test_a_hyphen_seen_printed_is_no_line_end():
    import source_rows
    said = "The range for these may be de-range!"
    assert typed.line_ends_joined(said, lambda a, b: False) == "The range for these may be derange!"
    source_rows.see_print("mephisto-0", "1-across", said, "why")
    try:
        assert typed.line_ends_joined(said, lambda a, b: False) == said
    finally:
        del source_rows.PRINTED_LETTERS["mephisto-0", "1-across"]
        source_rows._seen_texts.cache_clear()

def test_a_one_square_page_takes_a_light_two_looks_saw_no_clue_for():
    import types
    was = typed.seen_rows, typed.looked_twice, typed.lined
    laid = {"id": "listener-0", "preamble": "",
            "clues": {k: {"text": "Clue", "enumeration": "2"} for k in ("1-across", "3-across", "2-down")}}
    fgl = types.SimpleNamespace(build=lambda *a: {})

    def built():
        return typed.one_square_puzzle(fgl, laid, ["..", ".."], {(0, 0): 1, (0, 1): 2, (1, 0): 3}, "listener-0")
    try:
        typed.lined = lambda puzzle, laid_out: laid_out
        typed.seen_rows = lambda: {"listener-0": {"1-down": (None, 2)}}
        typed.looked_twice = lambda: {"listener-0"}
        puzzle, why = built()
        assert not why and [e["clue"] == {"missing": True} for e in puzzle["entries"]] == [False, False, True, False]
        typed.looked_twice = lambda: set()
        assert "lights without a clue" in built()[1]  # one look is not two
        typed.looked_twice = lambda: {"listener-0"}
        typed.seen_rows = lambda: {"listener-0": {"1-down": (None, 3)}}
        assert "lights without a clue" in built()[1]  # the row's numbers are not the clued ones
    finally:
        typed.seen_rows, typed.looked_twice, typed.lined = was


def test_a_light_that_turns_a_corner_is_one_unclued_light():
    """Listener 1712: the runs it is made of, one of two squares among them, are the page's though nothing names them."""
    bent = [[(1, 0), (0, 0), (0, 1), (0, 2)]]
    rows, numbers = ["...", "b..", "..."], {(0, 1): 1, (0, 2): 2, (1, 0): 3, (2, 0): 4}
    clued = ["1-down", "2-down", "3-across", "4-across"]
    counted = "The three unclued lights are a set."
    assert "have no clue" in typed.printed_lights(rows, numbers, clued, counted, ["Solve."] * 2)[2], "the legs count as lights"
    for said in ("Solve.", counted):
        assert not typed.printed_lights(rows, numbers, clued, said, ["Solve."] * 2, {"bent": typed.settled_grid.legs(bent)})[2]

    def filed(**more):
        return {"entries": [{"number": 1, "direction": "down", "position": {"x": 1, "y": 0}, "length": 3}],
                "unnumberedRuns": [{"x": 0, "y": 0, "direction": "across", "length": 3}, {"x": 0, "y": 0, "direction": "down"}],
                "unclued": [{"cells": [{"x": x, "y": 0} for x in range(3)]}], **more}
    puzzle = filed()
    assert typed.corner_lights(puzzle, bent) is None
    assert puzzle["unclued"] == [{"cells": [{"x": x, "y": y} for y, x in bent[0]]}]
    assert "not filed as one" in typed.corner_lights(filed(unnumberedRuns=[]), bent)
    clue = {"number": 3, "direction": "down", "position": {"x": 0, "y": 0}, "length": 2}
    assert "3-down" in typed.corner_lights(filed(entries=[clue]), bent)


def test_a_clue_in_italics_may_count_other_words_than_its_light():
    """Listener 1594: an italic clue is an anagram of two other words, each counted; a clue in roman counts its own light."""
    said = "Two are shown in the italicised clues as anagrams together with the number of letters in each. The other clues are normal."
    lists = [{"1-across": ("Hero palms cigar", "8,6"), "15-across": ("Line taken to sound a count", "5"), "2-down": ("A Crochet robot", "7,6")}]
    forms = {("italics", "1-across"): [(14, 0)], ("italics", "2-down"): [(13, 6)]}
    assert typed.counting_others(said, forms, lists) == {"1-across"}, "a word in italics is no clue in italics"
    labelled = [{"24-across": ("(24, 41A) A crochet robot", "7,6")}]
    assert typed.counting_others(said, {("italics", "24-across"): [(13, 0)]}, labelled) == {"24-across"}, "its label is not"
    assert typed.counting_others(said, None, lists) == set()
    assert typed.counting_others("Clues in italics are anagrams.", forms, lists) == set()
    rows = typed.source_rows
    clue = lambda text, count, **more: {"text": text, "enumeration": count, **more}
    puzzle = {"preamble": said, "entries": [
        {"number": 1, "direction": "across", "clue": clue("Hero palms cigar", "8,6", italics=[{"at": 0, "length": 16}])},
        {"number": 15, "direction": "across", "clue": clue("Line taken to sound a count", "5")}]}
    assert rows.count_waived(puzzle, "1-across", [14], 9) and not rows.count_waived(puzzle, "15-across", [5], 4)
    assert not rows.count_waived({**puzzle, "preamble": "The other clues are normal."}, "1-across", [14], 9)


def test_a_canberra_note_names_the_setter_the_ocr_byline_does_not():
    with tempfile.TemporaryDirectory() as tmp:
        folders = {name: Path(tmp) / name for name in ("opus", "sonnet")}
        for folder in folders.values():
            folder.mkdir()
            (folder / "canberra-900613.note.txt").write_text("title: English cryptic 1230\nsetter: BY Janus\npreamble: none\n",
                                                            encoding="utf-8")
        for byline in (None, "Janis"):
            puzzle = {"id": "canberra-900613", "setter": byline, "entries": []}
            assert typed.note_headed(puzzle, folders, {}, "canberra-900613") is None
            assert puzzle["setter"] == "Janus"
        puzzle = {"id": "canberra-900614", "setter": "Rufus", "entries": []}
        assert typed.note_headed(puzzle, folders, {}, "canberra-900614") is None and puzzle["setter"] == "Rufus"
        (folders["opus"] / "canberra-900613.note.txt").write_text("setter: Rufus\n", encoding="utf-8")
        puzzle = {"id": "canberra-900613", "setter": None, "entries": []}
        assert "setter" in typed.note_headed(puzzle, folders, {}, "canberra-900613")


def test_a_days_second_canberra_article_files_under_the_second_number():
    import file_trove_puzzles as ftp
    day = datetime.date(1990, 5, 27)
    assert ftp.day_number(day, "122249797", {}) == 900527
    assert ftp.day_number(day, "122249797", {"canberra-900527": "122249796"}) == 900527
    assert ftp.day_number(day, "122249797", {"canberra-900577": "122249797"}) == 900577
    assert ftp.day_number(day, "122249796", {"canberra-900577": "122249797"}) == 900527


def test_a_reader_whose_clues_do_not_parse_holds_a_settled_page_with_a_reason():
    with tempfile.TemporaryDirectory() as tmp:
        folders = {name: Path(tmp) / name for name in ("opus", "sonnet")}
        for folder in folders.values():
            folder.mkdir()
            (folder / "listener-9001.txt").write_text("# ACROSS\nA 1 Old oak (3)\n", encoding="utf-8")
        lists, why = typed.typed_lists(folders, "listener-9001")
        assert why is None and lists == [{"1-across": ("Old oak", "3")}] * 2
        (folders["sonnet"] / "listener-9001.txt").write_text("# ACROSS\nOld oak with no number\n", encoding="utf-8")
        lists, why = typed.typed_lists(folders, "listener-9001")
        assert lists is None and why.startswith("held: sonnet: not a clue line"), why


def test_a_paragraph_mark_one_typist_wrote_is_no_difference():
    first = "Across answers are thematic and their clues come in random order."
    second = "Down clues are normal but only alternate letters of each answer are entered."
    marked, plain = f"{first} / {second}", f"{first} {second}"
    assert typed.preamble_of(None, {"opus": marked, "sonnet": plain}) == (plain, None)
    assert typed.preamble_of(None, {"opus": marked, "sonnet": marked}) == (marked, None)
    # a mark inside a sentence, or a word that differs, is a difference as before
    assert typed.preamble_of(None, {"opus": plain.replace("and their", "and / their"), "sonnet": plain})[0] is None
    assert typed.preamble_of(None, {"opus": marked, "sonnet": plain.replace("normal", "special")})[0] is None


def test_a_page_filed_on_its_solution_takes_the_bars_and_rows(monkeypatch):
    wrote, told = [], {"solution": {"page": "p"}, "barsLeftOut": [[0, 0, "r"]]}
    monkeypatch.setattr(typed, "bars_left_out", lambda t: {"added": t["barsLeftOut"]})
    monkeypatch.setattr(typed, "solution_rows", lambda *a: [("diagram_bar_wrong", "listener-1/r1c1", ["r"])])
    import sharded_table
    monkeypatch.setattr(sharded_table, "update", lambda table, rows: wrote.append((table, rows)))
    puzzle, row = {}, {}
    typed.file_told(lambda: row.update(result="held: no"), "listener-1", puzzle, told, {}, None, row)
    assert puzzle == {"barsLeftOut": {"added": [[0, 0, "r"]]}} and not wrote
    typed.file_told(lambda: row.update(result="filed"), "listener-1", puzzle, told, {}, None, row)
    assert wrote == [("diagram_bar_wrong", {"listener-1/r1c1": ["r"]})]
    puzzle = {}
    typed.file_told(lambda: None, "listener-1", puzzle, {}, {}, None, row)
    assert not puzzle and len(wrote) == 1


def test_listener_3100_s_down_counts_are_of_more_letters_than_are_entered():
    said = "Down clues are normal but only alternate letters of each answer are to be entered in the diagram."
    puzzle = {"id": "listener-3100", "preamble": said}
    assert typed.source_rows.count_altered(puzzle, "2-down", [6], 3)
    assert not typed.source_rows.count_altered(puzzle, "2-down", [6], 7)
    assert not typed.source_rows.count_altered({**puzzle, "preamble": "Down clues are normal."}, "2-down", [6], 3)


def test_a_loose_page_takes_the_told_grid_only_where_its_diagram_leaves_bars_out(monkeypatch):
    asked = []
    monkeypatch.setattr(typed, "loose_grid", lambda *a: asked.append("typed") or (["typed"], None))
    monkeypatch.setattr(typed, "told_grids", lambda *a, **k: asked.append("told") or (None, ["told"], None))
    args = [None, [], {}, {}, {}, "listener-1", None, [], {}, False]
    assert typed.loose_page_grid(args[0], {"rows": ["x"]}, *args[1:]) == (["typed"], None)
    assert typed.loose_page_grid(args[0], {"barsLeftOut": [[0, 0, "r"]]}, *args[1:]) == (["told"], None)
    assert asked == ["typed", "told"]
    monkeypatch.setattr(typed, "told_grids", lambda *a, **k: (None, None, "held: no"))
    assert typed.loose_page_grid(args[0], {"barsLeftOut": [[0, 0, "r"]]}, *args[1:]) == (None, "held: no")


def test_one_typist_s_paragraph_mark_is_no_lost_line(tmp_path):
    plain, marked = "Across is one. Down is two.", "Across is one. / Down is two."
    paths = {name: tmp_path / name / "x.note.txt" for name in ("opus", "sonnet")}
    for name, path in paths.items():
        path.parent.mkdir()
        path.write_text(f"preamble: {marked if name == 'opus' else plain}\n")
    assert typed.rows_run_on({"preamble": plain}, paths) is None
    paths["sonnet"].write_text(f"preamble: {marked}\n")
    assert typed.rows_run_on({"preamble": plain}, paths).startswith("held: print is lost")
    paths["opus"].write_text("preamble: a line of verse / and another.\n")
    paths["sonnet"].write_text(f"preamble: {plain}\n")
    assert typed.rows_run_on({"preamble": plain}, paths).startswith("held: print is lost")


def test_a_second_clue_counted_with_a_note_of_its_words_is_counted_by_its_cells():
    """beelzebub-800: "A 35 (35, 21A) Road crew breaking up? (9, 2 words)" beside the head's own clue."""
    got, why = typed.shared_lights({"35-across": ("(35, 21A) Road crew breaking up? (9, 2 words)", None)},
                                   {"21-across": ("See 35", None)}, {"35-across": 5, "21-across": 4})
    assert why is None
    assert got[0][0] == {"lights": [(35, "across"), (21, "across")], "clue": "Road crew breaking up? (9, 2 words)",
                         "enumeration": "9"}


def test_a_daily_with_a_light_its_page_leaves_unnumbered_is_numbered_as_the_settled_line_says():
    """telegraph-1507: two down lights have no number and no clue, and the numbers after each run on without them."""
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    entries = [{"number": n, "direction": d, "position": {"x": x, "y": y}, "length": 5, "clue": {"text": "-"}}
               for (n, d), ((y, x), *_) in reconstruct_grid.light_cells(rows).items()]
    copy_ = {"entries": entries}
    line = {"rows": rows, "numbers": {(0, 0): 1, (0, 4): 2, (2, 0): 3, (4, 0): 4}, "unnumbered": {(0, 2, "down")},
            "lone": set(), "bent": {}, "beyond": {}}
    got = typed.settled_numbering(copy_, line)
    assert [(e["number"], e["direction"]) for e in got["entries"]] == [
        (1, "across"), (3, "across"), (4, "across"), (1, "down"), (2, "down")]
    assert got["unclued"] == [{"cells": [{"x": 2, "y": y} for y in range(5)]}]
    assert got["unnumberedRuns"] == [{"x": 2, "y": 0, "direction": "down", "length": 5}]
    assert len(copy_["entries"]) == 6
    # a line that is not of the copy's grid, or names no light unnumbered, leaves the copy to the join's gates
    assert typed.settled_numbering({"entries": entries[1:]}, line)["entries"] == entries[1:]
    assert typed.settled_numbering(copy_, {**line, "unnumbered": set()}) is copy_


def test_a_daily_with_an_unclued_light_round_its_edge_files_it_as_one_light():
    """times-1762: an epitaph runs clockwise from the star in the top right corner to the square before it."""
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    lights = reconstruct_grid.light_cells(rows)
    copy_ = {"entries": [{"number": n, "direction": d, "position": {"x": x, "y": y}, "length": 5, "clue": {"text": "-"}}
                         for (n, d), ((y, x), *_) in lights.items()]}
    ring = [(y, 4) for y in range(5)] + [(4, x) for x in (3, 2, 1, 0)] + [(y, 0) for y in (3, 2, 1, 0)] + [(0, x) for x in (1, 2, 3)]
    sides = {(0, 0, "across"), (0, 0, "down"), (0, 4, "down"), (4, 0, "across")}
    line = {"rows": rows, "numbers": {(0, 2): 1, (2, 0): 2}, "unnumbered": sides, "lone": set(),
            "bent": {tuple(ring): sorted(((y, x), d) for y, x, d in sides)}, "beyond": {}}
    got = typed.settled_numbering(copy_, line)
    assert [(e["number"], e["direction"]) for e in got["entries"]] == [(2, "across"), (1, "down")]
    assert got["unclued"] == [{"cells": [{"x": x, "y": y} for y, x in ring]}]
    # a side the page numbers is a light of its own, and the ring does not take it in
    assert typed.settled_numbering(copy_, {**line, "numbers": {(0, 0): 1, (0, 2): 2, (2, 0): 3}}) is copy_


def test_an_epitaph_along_the_outer_squares_is_the_perimeters_and_no_other_light():
    """times-1762's N.B. accounts for the four lights of the edge, and for nothing else left without a clue."""
    rows = [".....", ".#.#.", ".....", ".#.#.", "....."]
    lights = {f"{n}-{d}": c for (n, d), c in reconstruct_grid.light_cells(rows).items()}
    edge = {k for k, c in lights.items() if all(y in (0, 4) or x in (0, 4) for y, x in c)}
    said = ("Starting from * in the top right-hand corner, and continuing clockwise along the outer squares, are two lines "
            "from a well-known epitaph.")
    assert len(edge) == 4 and typed.perimeter_unclued(rows, lights, edge, said)
    assert not typed.perimeter_unclued(rows, lights, {*edge, *lights}, said)
    assert not typed.perimeter_unclued(rows, lights, sorted(edge)[1:], said)
    assert not typed.perimeter_unclued(rows, lights, edge, "The outer squares are easy. Read clockwise.")


def test_a_daily_of_several_diagrams_holds_each_diagram_to_a_grids_rules():
    """telegraph-16914: two grids side by side are no half-turn symmetric rectangle; each alone must be a grid."""
    one = [".........", ".#.#.#.#."] * 4 + ["........."]
    whole = [row + "#" + row for row in one]
    parts = [{"name": "L", "x": 0, "y": 0, "cols": 9, "rows": 9}, {"name": "S", "x": 10, "y": 0, "cols": 9, "rows": 9}]
    assert typed.diagrams_grid(None, {"a": whole, "b": whole}, parts) == (whole, None)
    assert typed.diagrams_grid(None, {"a": whole}, parts)[0] is None
    bent = [whole[0], whole[1][:12] + "#" + whole[1][13:], *whole[2:]]
    rows, why = typed.diagrams_grid(None, {"a": bent, "b": bent}, parts)
    assert rows is None and why.endswith("(diagram S)")
    assert typed.diagrams_grid(["." * 9] * 9, {"a": whole, "b": whole}, parts)[0] is None


def test_halves_of_one_square_are_borne_out_by_their_counts_not_their_symmetry():
    """telegraph-16247: two 7x15 sides of one printed square, neither a grid of its own and neither symmetric."""
    whole = [".........", ".#.#.#.#.", ".........", ".#.#.#.#.", "........#", ".#.#.#.#.", ".........", ".#.#.#.#.", "........."]
    halves = [{"name": "L", "x": 0, "y": 0, "cols": 4, "rows": 9}, {"name": "R", "x": 4, "y": 0, "cols": 5, "rows": 9}]
    assert typed.diagrams_grid(None, {"a": whole}, halves)[0] is None
    assert typed.diagrams_grid(None, {"a": whole, "b": whole}, halves) == (whole, None)
    assert typed.diagrams_grid(whole, {"a": whole, "b": whole}, halves) == (whole, None)
    square = [{"name": "L", "x": 0, "y": 0, "cols": 9, "rows": 9}]
    counted, bare = {"text": "Clue", "enumeration": "9"}, {"text": "Clue"}
    assert typed.lopsided_parts(whole, halves, {"1-across": counted}, None) is None
    assert typed.lopsided_parts(whole, halves, {"1-across": bare}, None)
    assert typed.lopsided_parts(whole, halves, {"1-across": counted}, [{"clue": bare}])
    assert typed.lopsided_parts(whole, square, {"1-across": bare}, None) is None


def test_a_count_the_paper_left_unclosed_is_read(tmp_path):
    page = tmp_path / "timesjumbo-280.txt"
    page.write_text("A 11 Talk about field event, including sport left out (7\n", encoding="utf-8")
    clues, why = typed.typed_clues([page])
    assert why is None
    assert clues["11-across"] == ("Talk about field event, including sport left out", "7")


def test_a_stop_between_two_counts_reads_as_the_comma(tmp_path):
    page = tmp_path / "ftcryptic-5715.txt"
    page.write_text("A 20 M a bit sheepish at bottom? (4. 10)\nA 25 No. 4. (5)\n", encoding="utf-8")
    clues, why = typed.typed_clues([page])
    assert why is None
    assert clues == {"20-across": ("M a bit sheepish at bottom?", "4,10"), "25-across": ("No. 4.", "5")}


def test_a_dated_mephisto_takes_the_page_editions_names_though_the_ledger_never_read_it():
    ledger = [{"number": 1975, "date": "1998-07-05", "file": "a"}]
    got = typed.mephisto_dated(1975, "1998-06-28", ledger, ledger, "b.pdf")
    assert got == [{"number": 1975, "date": "1998-06-28", "file": "b.pdf", "ledgered": None}]
    gm = SimpleNamespace(heading_numbers=lambda day, text: [], printed_numbers=lambda text: [])
    assert "--editions names the page" in typed.headed_as(gm, got[0], "no number read")


def test_an_undated_mephisto_is_never_another_page_than_the_one_editions_names():
    numbered = [{"number": 1107, "date": "1981-09-20", "file": "next-week.pdf"}]
    assert typed.mephisto_dated(1107, None, numbered, (), "typed.pdf") == []
    assert typed.mephisto_dated(1107, None, numbered, (), "next-week.pdf") == numbered
    assert typed.mephisto_dated(1107, None, numbered, ()) == numbered


def test_the_statistics_offer_is_no_part_of_a_preamble(tmp_path):
    note = tmp_path / "listener-3713.note.txt"
    note.write_text("preamble: Put a slip on the grid. \u25cf Listener crossword statistics, plus personal records, are available.\n",
                    encoding="utf-8")
    assert typed.note_of(note) == {"preamble": "Put a slip on the grid."}


def test_a_light_is_cited_only_where_one_clue_of_every_reading_names_it():
    both = [{"27-across": "No longer needed by a bride after 31."}] * 2
    assert typed.cited_by_all(both, "31-across")
    assert not typed.cited_by_all(both, "30-across")
    assert not typed.cited_by_all(both[:1], "31-across")
    assert not typed.cited_by_all([both[0], {"27-across": "No longer needed by a bride."}], "31-across")
    assert not typed.cited_by_all([{**said, "5-down": "See 31."} for said in both], "31-across")


def test_a_weight_with_grouped_thousands_is_print():
    import ocr_clues
    assert not ocr_clues.suspect("One who confiscates what weighs 1,000lbs?")
    assert ocr_clues.suspect("a 1,00lbs weight")


def test_a_count_most_looks_give_and_the_light_takes_beats_a_typing_that_does_not_fit():
    clues, lengths = {"23-down": ("Composer might be bigger when topless", "6")}, {"23-down": 5}
    said = lambda *counts: {n: {"23-down": ("Composer", c)} for n, c in enumerate(counts)}
    assert held.looked_counts("ftcryptic-1", lengths, clues, said("5", "6", "5"))["23-down"][1] == "5"
    for looks in (said("5"), said("5", "6"), said("5", "5", "6", "6"), said("4", "4"), None):
        assert held.looked_counts("ftcryptic-1", lengths, clues, looks) == clues
    assert held.looked_counts("ftcryptic-1", {"23-down": 6}, clues, said("5", "5")) == clues


def test_a_pointer_that_letters_its_way_points_at_the_head():
    assert held.points_at("See 12D.", 12, "down") and not held.points_at("See 12D.", 12, "across")
    assert held.points_at("See 16A.", 16, "across") and held.points_at("See 14Dn", 14, "down")


def test_a_linked_clue_with_a_count_for_each_answer_counts_them_all():
    cells = {"1-across": 13, "10-across": 9}
    text = "(1, 10) A contraption (6, 7) and an order (4, 5) familiar to 14"
    clues = {"1-across": (text, None), "10-across": ("See 1A.", None)}
    assert typed.split_link_counts(clues, cells)["1-across"] == (text, "6,7,4,5")
    # counts that do not fill the lights, and a line that counts them all at its end, are left
    assert typed.split_link_counts(clues, {**cells, "10-across": 8}) == clues
    for count in ("7", "13,9"):
        ends = {**clues, "1-across": (text, count)}
        assert typed.split_link_counts(ends, cells) == ends
    # the last count ends the line: a typing took it off as the whole, and the words keep it (Times 1,847)
    cells = {"28-across": 4, "29-across": 7}
    clues = {"28-across": ("(28, 29) Brother voyagers in 9 (4) and", "7")}
    assert typed.split_link_counts(clues, cells) == {"28-across": ("(28, 29) Brother voyagers in 9 (4) and (7)", "4,7")}
    assert typed.split_link_counts(clues, {**cells, "28-across": 5}) == clues


def test_a_light_two_linked_clues_share_ends_both():
    cells = {"17-across": 4, "18-across": 5, "19-across": 3, "20-across": 5, "22-across": 4}
    clues = {"17-across": ("(17, 19, 20) Rescue joiner", "4,3,5"), "18-across": ("See 22", None),
             "19-across": ("See 17 or 22", None), "22-across": ("(22, 19, 18) Bartok gets involved with Sand", "4,3,5")}
    copy_ = {"entries": [{"number": int(k.split("-")[0]), "direction": "across", "length": n, "clue": {}} for k, n in cells.items()]}
    laid, groups = typed.link_groups(copy_, clues)
    assert groups == {"17-across": ["17-across", "19-across", "20-across"], "22-across": ["22-across", "19-across", "18-across"]}
    import file_archive_org_puzzles as fa
    puzzle, why = held.typed_copy(fa, copy_, laid, groups=groups)
    assert why is None and [e.get("group") for e in puzzle["entries"]] == [
        groups["17-across"], None, None, None, groups["22-across"]]


def test_a_walled_grid_asks_no_count_the_page_does_not_print():
    walled = [r[:4] + "#" + r[5:] for r in ROWS]
    lights = {"1-across": 4, "3-across": 4}
    def copy_():
        return {"entries": [{"number": int(k.split("-")[0]), "direction": "across", "length": n} for k, n in lights.items()]}
    bare = {"1-across": ("Fish", None), "3-across": ("Fowl", None)}
    assert typed.unclued_of_walled(walled, copy_(), bare) == []  # Times 574 prints no count at all
    assert typed.unclued_of_walled(walled, copy_(), {**bare, "3-across": ("", None)}) == ["3-across"]
    assert typed.unclued_of_walled(walled, copy_(), {"1-across": ("Fish", None)}) == ["3-across"]
    some = {"1-across": ("Fish", "4"), "3-across": ("See 1 and 2.", None)}
    assert typed.unclued_of_walled(walled, copy_(), some) == ["3-across"]
    assert typed.unclued_of_walled(walled, copy_(), some, (), {"3-across"}) == []  # its row says the line has none
    # one count for two lights, no line for the second (Times 1,881)
    linked = copy_()
    laid, _ = typed.link_groups(linked, {"1-across": ("(1, 3) Dance", "8")})
    assert typed.unclued_of_walled(walled, linked, laid) == []


def test_a_look_that_types_a_linked_clue_again_under_its_tail_is_no_clue_of_the_tail():
    """Times 1,847: "28 and 29 Brother voyagers in 9 (4) and (7)" was typed by a look under 28 and under 29."""
    readings = {"sonnet": {"28-across": ("(28, 29) Brother voyagers in 9 (4) and", "7")}}
    twice = ("Brother voyagers in 9 (4) and (7).", None)
    assert typed.on_heads({"b": {"28-across": twice, "29-across": twice}}, readings) == {"b": {"28-across": twice}}
    other = ("Sister voyagers in 9 (4) and (7).", None)
    assert typed.on_heads({"b": {"29-across": other}}, readings) == {"b": {"29-across": other}}
    # a light a reader does type keeps its line
    both = {"sonnet": {**readings["sonnet"], "29-across": ("See 28", None)}}
    assert typed.on_heads({"b": {"29-across": twice}}, both) == {"b": {"29-across": twice}}


def test_a_look_at_another_clue_of_the_head_in_the_same_words_stays_where_it_was_typed():
    """Times 2,482's 27 across heads three clues, two of them "P.M."."""
    readings = {"opus": {"27-across": ("(27, 17) P.M.", "4,6"), "31-across": ("(27, 31) P.M.", "4,8")}}
    look = {"eye": {"31-across": ("(27, 31) P.M.", "4,8")}}
    assert typed.on_heads(look, readings) == look
    assert typed.on_heads({"eye": {"17-across": ("(27, 17) P.M.", "4,6")}}, readings) == {"eye": {"27-across": ("(27, 17) P.M.", "4,6")}}


def test_a_count_seen_printed_in_the_words_is_marked_as_their_own():
    """Sunday Times 2,857 prints "Left section indeed (8) (6)"."""
    import clue_repair
    import source_rows
    words = "A made-up section indeed (8)"
    puzzle = lambda: {"entries": [{"number": 9, "direction": "across", "clue": {"text": words, "enumeration": "6"}}]}
    plain = puzzle()
    typed.seen_brackets(plain)
    assert "pairedCount" not in plain["entries"][0]["clue"]
    cut = lambda text: dict(clue_repair.mend_steps(text, "6", words=False))["count_in_text"]
    assert cut("Another made-up section (6)") == "Another made-up section"
    source_rows.see_print("sundaytimes-99999", "9-across", words, "test")
    seen = puzzle()
    typed.seen_brackets(seen)
    assert seen["entries"][0]["clue"]["pairedCount"] is True
    source_rows.see_print("sundaytimes-99999", "10-across", "Another made-up part (6)", "test")
    assert cut("Another made-up part (6)") == "Another made-up part (6)"


def test_a_word_unread_in_its_middle_agrees_with_the_word_another_typed_in_full():
    whole, blotted = "Vanity will sicken soon (Milton)", "Vanity will si{?}en soon (Milton)"
    looks = {"opus": {"16-down": (whole, "8")}, "sonnet": {"16-down": (blotted, "8")}}
    weigh = lambda want, looks: typed.weighed("16-down", (want, "8"), looks, {"one": {"16-down": (blotted, "8")}}, set(),
                                              "the ink", "SPECKLED", "the next week's page")[0]
    assert weigh(whole, looks) == ["opus", "sonnet"]
    # it supplies no word: with nobody typing it in full, the line does not stand
    assert weigh(whole, {"sonnet": looks["sonnet"]}) is None
    # letters read that differ are another word, and so is a gap of more than three
    for other in ("Vanity will sadden soon (Milton)", "Vanity will sickeeen soon (Milton)", "Vanity will sien soon (Milton)"):
        assert typed.gap_filled(blotted, other) == blotted
        assert weigh(other, {"opus": {"16-down": (other, "8")}, "sonnet": looks["sonnet"]}) is None


def test_a_jumbo_lays_italics_and_no_other_form():
    routes = {"timesjumbo": None, "listener": None}
    italics = {("italics", "41-across"): [(0, 8)]}
    assert typed.lays_italics("timesjumbo", italics, routes)
    assert not typed.lays_italics("listener", italics, routes)
    assert not typed.lays_italics("timesjumbo", {"setting": []}, routes)
    in_a_list = {("italics", 3): [(4, 7)], "words": {}}     # a clue line of no light: laid on a page in parts alone
    assert typed.lays_italics("sundaytel", in_a_list, routes, True) and not typed.lays_italics("sundaytel", in_a_list, routes)
    assert not typed.lays_italics("timesjumbo", in_a_list, routes, True)


def test_three_who_type_one_setter_outrank_the_index():
    """Listener 192 prints "By AFRIT" and its year's index has Janus."""
    readers = {"sonnet": {}, "opus": {}}
    typed_by = {"sonnet": "AFRIT", "opus": "Afrit", "look third": "AFRIT"}
    assert typed.printed_setter(typed_by, readers) == "Afrit"
    assert typed.printed_setter({"sonnet": "AFRIT", "opus": "Afrit"}, readers) is None, "no look saw it"
    assert typed.printed_setter({**typed_by, "opus": "Janus"}, readers) is None
    assert typed.printed_setter({"opus": "Afrit", "look third": "AFRIT"}, readers) is None


def test_three_who_type_one_title_under_the_number_outrank_the_index():
    """The index has Listener 2325 as "Pentomino jigsaw", the unnumbered puzzle lower on its page."""
    def name(seen, second="Miss Play the Fool", number=2325):
        puzzle = {"series": "listener", "number": number, "name": f"Listener crossword No {number:,}: Pentomino jigsaw"}
        typed.titled_by_page(puzzle, {"opus": "Miss Play the fool", "sonnet": second}, seen)
        return puzzle["name"].split(": ", 1)[1]
    assert name({"eye": "Crossword 2,325: Miss Play the fool"}) == "Miss Play the fool"
    assert name({"eye": "No. 2325: Miss Play the fool", "other": None}) == "Miss Play the fool"
    for held_back in (name({}), name({"eye": "Miss Play the fool"}), name({"eye": "Crossword 2,326: Miss Play the fool"}),
                      name({"eye": "Crossword 2,325: Miss Play the fool"}, second=None),
                      name({"eye": "Crossword 2,325: Miss Play the fool"}, second="Pentomino jigsaw"),
                      name({"eye": "Crossword 2,325: Miss Play the fool", "other": "Pentomino jigsaw"})):
        assert held_back == "Pentomino jigsaw"
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {n: Path(tmp, n) for n in ("opus", "sonnet", "eye")}
        for n, d in dirs.items():
            d.mkdir()
            d.joinpath("x.note.txt").write_text(f"title: {'Crossword 2,325: ' * (n == 'eye')}Miss Play the fool\n", encoding="utf-8")
        puzzle = {"series": "listener", "number": 2325, "name": "Listener crossword No 2,325: Pentomino jigsaw"}
        assert typed.typed_heading(puzzle, {n: dirs[n] for n in ("opus", "sonnet")}, "x", {"eye": dirs["eye"]}) is None
        assert puzzle == {"series": "listener", "number": 2325, "name": "Listener crossword No 2,325: Miss Play the fool",
                          "title": "Miss Play the fool"}


def test_a_printed_label_typed_in_brackets_comes_off_only_where_the_looks_read_it():
    """Listener 2325 prints "P1. 1. Soak" and "TV. 18. Ring": the label is filed beside its light, not in its clue."""
    said = {"1-across": ("[P1. 1] Soak up", "4"), "18-across": ("[TV. 18] Ring", "3"), "5-down": ("[TV. 6] Row", "3"),
            "7-down": ("[P1. 7] Sun", None), "9-down": ("Plain", "5"), "10-down": (None, None)}
    labels = {"1-across": "P1. 1", "18-across": "TV. 18", "5-down": "TV. 5"}
    assert typed.seen_labels_off(said, labels) == {**said, "1-across": ("Soak up", "4"), "18-across": ("Ring", "3")}
    assert typed.seen_labels_off(said, {}) == said


def test_a_count_two_readers_type_with_no_word_is_their_line_on_every_path():
    read = {"1-across": ("", "8"), "13-across": ("Snakes seen beside dead aquatic plant", "5")}
    readings = {"opus": read, "sonnet": dict(read)}
    alone = typed.count_alone(readings, {})
    assert alone == {"1-across"}
    clues, _, _, lines = typed.settled(readings, alone=alone)
    assert not lines and clues["1-across"] == ("", "8")
    settle = Path(typed.__file__).read_text(encoding="utf-8").split("    def settle(pid,")[1]
    assert "alone = alone_lines(alone, " in settle.split("settled(readings, own, prints")[0]


def test_a_repeat_two_models_typed_stands_on_a_page_with_lines_printed_apart():
    def marked(by, lines=(1,), **line):
        entries = [{"number": n, "direction": "across", "length": 3, "clue": {"text": t}}
                   for n, t in ((22, "Product of two different values"), (33, "Product of two different values"), (40, "A square"))]
        p = {"id": "listener-1", "looseClues": True,
             "entries": [*entries, {"number": 1, "direction": "down", "length": 6, "clue": {"lines": []}}],
             "offGrid": [{"text": f"Line {n}", **line} for n in lines]}
        typed.printed_repeats(p, {"22-across": ["opus", "sonnet"], "33-across": by}, {"opus": None, "sonnet": None})
        return [e["number"] for e in p["entries"] if e["clue"].get("printedRepeat")]
    both = ["opus", "sonnet"]
    assert marked(both) == [22, 33]
    assert marked(["opus"]) == marked(["opus", "opus2"]) == []  # one model's reading of the second
    assert marked(both, lines=()) == marked(both, lines=(1, 2)) == []  # a line missing, and one too many
    assert marked(both, noAnswer=True) == marked(both, lights=["1-down"]) == []


def test_two_counted_links_may_end_on_a_light_the_page_gives_no_line():
    """Listener 830: "18-19 ... (6)" and "26-19 ... (6)", three lights each and no clue at 19."""
    cells = {"18-across": 3, "19-across": 3, "26-across": 3}
    clues = {"18-across": ("(18, 19) Reel On", "6"), "26-across": ("(26, 19) Treat or Fad", "6")}
    assert typed.tails_twice(clues, cells) == {"19-across": ["18-across", "26-across"]}
    laid = typed.listener_reading({"clues": {}}, clues, set(), cells)["clues"]
    assert laid["19-across"] == {"text": "See 18A and 26A.", "ours": True}
    groups = {k: c["group"] for k, c in laid.items() if c.get("group")}
    printed = typed.shared_by_print(groups, clues, cells)
    assert printed == {"18-across": "18, 19", "26-across": "26, 19"}
    assert typed.overlinked(groups, clues, printed=printed, cells=cells) == []
    # a count that is not its lights', none, a line at the light that names one leader: a label misread
    for other in (("(26, 19) Treat or Fad", "5"), ("(26, 19) Treat or Fad", "")):
        assert typed.tails_twice({**clues, "26-across": other}, cells) == {}, other
    for line in (("See 18.", ""), ("A clue of its own", "3")):
        assert typed.tails_twice({**clues, "19-across": line}, cells) == {}, line


def test_our_readings_head_clue_or_another_lights_at_a_further_light_is_none_of_its_own():
    """Listener 138: our reader set 15's clue, cut short, at 18 across, and 4 down's at 4 across."""
    said = held.words("First, second and fifth terms of an Arithmetical Progression. See 3, 8 and 14 Down.")
    assert typed.said_again("First, second and fifth terms of an Arithmetical Progression. See 3,8 and", said)
    assert not typed.said_again("First, second and fifth", said)
    assert not typed.said_again("First, second and fifth terms of a Geometrical Progression.", said)
    cells = {"1-across": 3, "4-across": 4, "4-down": 6}
    clues = {"1-across": ("(1, 4) A progression", ""), "4-down": ("Prime factor of 15 Across.", "")}
    own = {"4-across": {"text": "Prime factor of across"}}
    laid = typed.listener_reading({"clues": own}, clues, set(), cells)["clues"]
    assert laid["1-across"]["group"] == ["1-across", "4-across"] and laid["4-across"]["text"] == "See 1A."
    own = {"4-across": {"text": "Words of its own here"}}
    assert "group" not in typed.listener_reading({"clues": own}, clues, set(), cells)["clues"]["1-across"]
def test_two_dashless_labels_with_a_side_letter_share_their_first_light():
    """Listener 1174 prints "4U, 20." and "4U, 42." among the downs: one is taken out for alsoLeads."""
    first, second = "D 4U, 20. Sent up (6)", "D 4U, 42. Going back (5)"
    with tempfile.TemporaryDirectory() as tmp:
        folders = two_lines_at_a_light(Path(tmp), second, first)
        new, taken = typed.split_shared(folders, "listener-9", Path(tmp) / "out")
        assert taken["m0"] == taken["m1"] and list(taken["m0"]) == ["4-down"], taken
        clues, why = held.typed_clues([new["m0"] / "listener-9.txt"])
        assert why is None and {clues["4-down"][1], taken["m0"]["4-down"][1]} == {"5", "6"}
        # the same lights named by both, or the same words, hold the page as ever
        for line in ("D 4U, 20. Going back (5)", "D 4U, 42. Sent up (6)"):
            folders = two_lines_at_a_light(Path(tmp), line, first)
            assert typed.split_shared(folders, "listener-9", Path(tmp) / "no") == (folders, {}), line


def test_a_way_letter_in_round_brackets_is_the_same_mark_as_the_bare_one():
    assert typed.marks_said("(U) Retained by law") == typed.marks_said("U. Retained by law")


if __name__ == "__main__":
    _calls.run(globals())
