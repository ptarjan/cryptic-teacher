"""file_held_copies: the ledger verdict it judges a held copy with, and the reason it names for the page's having been held."""
import json
import subprocess
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_held_copies as held
import ocr_clues


class Fa:
    LEDGER_NAMES = {"gale": "filed-gale.jsonl"}

    def __init__(self, cache):
        self.CACHE = Path(cache)


def row(edition, *verdicts, at="2999-01-01"):
    return json.dumps({"edition": edition, "readAt": at, "verdicts": list(verdicts)}) + "\n"


def test_last_verdict_of_each_puzzle_over_the_ledgers():
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "filed.jsonl").write_text(row("A/1", {"id": "telegraph-1", "number": 1, "agreed": 2})
                                            + row("A/1", {"id": "telegraph-1", "number": 1, "answersOnly": True}))
        Path(tmp, "filed-gale.jsonl").write_text(row("B/1", {"id": "times-2", "number": 2}))
        got = held.verdicts(Fa(tmp))
    assert got["telegraph-1"][1]["agreed"] == 2 and got["times-2"][0] == "B/1"


def test_the_verdicts_of_a_few_ids_are_those_of_them_all():
    scan = {"scan": {"puzzles": [{"number": 1, "box": [1]}]}}
    rows = [json.dumps({**json.loads(row("A/1", {"id": "telegraph-1", "number": 1, "agreed": 2})), **scan}) + "\n",
            row("A/2", {"id": "telegraph-11", "number": 11}), "{torn\n", row("A/3", {"id": "telegraph-1", "number": 1}),
            row("A/4", {"id": "telegraph-1", "number": 1, "refused": "x"})]
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "filed.jsonl").write_text("".join(rows))
        every, one = held.verdicts(Fa(tmp)), held.verdicts(Fa(tmp), {"telegraph-1"})
    assert one == {"telegraph-1": every["telegraph-1"]} and one["telegraph-1"][0] == "A/3"
    assert one["telegraph-1"][3] == {"number": 1, "box": [1]}


class Edge:
    """A clues-above page of 1000 px with its grid at y 600-900, its two readers' windows cached under `crops`."""
    READERS = ("ch", "en5")
    GRID_RIGHT = ()

    class paper:
        clues_above = True

    def __init__(self, tmp):
        self.CACHE, self.CROPS = Path(tmp), Path(tmp)

    def paper_of(self, d):
        return self.paper

    def grid_under_clues(self, img, box):
        return (100, 600, 700, 900)

    def reader_key(self, which):
        return which


def test_window_over_the_grid_cut_at_its_right_edge():
    from PIL import Image, ImageDraw
    with tempfile.TemporaryDirectory() as tmp:
        page = Image.new("L", (1000, 1000), 255)
        draw = ImageDraw.Draw(page)
        lines = [(400, 100 + 60 * n, 600, 130 + 60 * n, f"{n + 1} Clue that runs on past") for n in range(6)]
        for x0, y0, _, y1, _ in lines:
            draw.rectangle((x0, y0, 660, y1), fill=0)  # the print runs 60 px past the window
        (Path(tmp) / "A" / "1").mkdir(parents=True)
        page.save(Path(tmp) / "A" / "1" / "leaf_0000.jpg")
        (Path(tmp) / "rapid").mkdir()
        hit, verdict = {"box": [100, 20, 300, 60]}, {"number": 5, "leaf": 0}
        assert held.right_edge(Edge(tmp), "A/1", verdict, hit) == "unjudged: no cached window"
        for which in Edge.READERS:
            (Path(tmp) / "rapid" / f"1_5.{which}.json").write_text(json.dumps({"box": [50, 80, 600, 600], "words": lines}))
        assert held.right_edge(Edge(tmp), "A/1", verdict, hit) == "window cut at its right edge"
        for which in Edge.READERS:
            (Path(tmp) / "rapid" / f"1_5.{which}.json").write_text(json.dumps({"box": [50, 80, 750, 600], "words": lines}))
        assert held.right_edge(Edge(tmp), "A/1", verdict, hit) is None
        assert held.right_edge(Edge(tmp), "A/2", verdict, hit) == "unjudged: no page picture"
        assert held.right_edge(Edge(tmp), "A/1", verdict, {**hit, "leaf": 0}) is None
        assert held.right_edge(Edge(tmp), "A/1", verdict, {**hit, "leaf": 1}) == \
            "unjudged: the page read is another leaf than its title's"


def test_a_titles_leaf_is_the_scans_own():
    one, two = {"number": 5, "leaf": 0}, {"number": 5, "leaf": 1}
    assert held.title_leaf(one, two) == 1 and held.title_leaf(two, one) == 0
    assert held.title_leaf(two, {"number": 5}) == held.title_leaf(two, None) == 1
    assert held.title_hit([one, two], {"number": 5, "leaf": 1}) is two
    assert held.title_hit([one], {"number": 5, "leaf": 1}) is one, "the scan is newer than the verdict"
    assert held.title_hit([one], {"number": 6, "leaf": 0}) is None


def test_why_held():
    assert held.why_held_before({"refusedWrite": "x"}, {"changed": {}}).startswith("a write gate")
    assert held.why_held_before({}, {"changed": {"1-across": ["a", "b"]}}).startswith("older code")
    assert held.why_held_before({"cutClues": ["1-across"]}, {"changed": {}}).startswith("older code")


def test_a_reads_derived_marks_are_judged_again():
    assert {"cutClues", "wrote", "refusedWrite", "cutReply"} <= set(held.DERIVED)


def test_a_solution_grids_letters_run_onto_a_clue():
    tail = held.letters_tail
    assert "Native vehicle or South Sea island E R 1 O R 2 R R U V E L"[:tail("Native vehicle or South Sea island E R 1 O R 2 R R U V E L")] == "Native vehicle or South Sea island "
    assert tail("A B C D F or G") is None
    assert tail("Hidden in A B C D and E F, five of them") is None
    assert tail("Few R.A.s go in for such biscuits") is None


def test_one_clue_needs_two_like_readings_of_the_missing_light_with_a_fitting_count():
    copy_ = {"entries": [{"number": 1, "direction": "across", "length": 5, "clue": {"missing": True}},
                         {"number": 2, "direction": "down", "length": 4, "clue": {"text": "Kept", "enumeration": "4"}}]}
    puzzle, typed, why = held.one_clue(copy_, ["A 1 \u201cOdd\u201d one (5)", "A 1 \"Odd\"  one (5)."])
    assert not why and typed == {"1-across"} and puzzle["entries"][0]["clue"] == {"text": '"Odd" one', "enumeration": "5"}
    for lines, word in ((["A 1 Odd one (5)", "A 1 Old one (5)"], "differ"), (["A 1 Odd one (4)"] * 2, "fit"),
                        (["D 2 Odd one (5)"] * 2, "another light"), (["A 1 Od{?} one (5)"] * 2, "unread"),
                        (["A 1 Odd one"] * 2, "no printed count"), (["A 1 Odd one (5)", "NOT HERE"], "not two readings")):
        assert word in held.one_clue(copy_, lines)[2], lines
    odd = held.one_clue(copy_, ["A 1 One between 135\u00b0 and 45\u00b0 (5)"] * 2)[0]["entries"][0]["clue"]
    assert odd["asPrinted"] == ["135\u00b0", "45\u00b0"]


def test_a_word_typed_letter_by_letter_is_the_word_or_holds_the_puzzle():
    with tempfile.TemporaryDirectory() as folder:
        typed = Path(folder) / "typed.txt"
        typed.write_text("A 1 M i s t a k i n g a moose for a mouse for example (12)\nD 20 A B r i t i s h heroine (8)\n"
                         "A 5 Sounds like the letters R S V P (4)\n", encoding="utf-8")
        assert [text for text, _ in held.typed_clues([typed])[0].values()] == [
            "Mistaking a moose for a mouse for example", "A British heroine", "Sounds like the letters R S V P"]
    copy_ = {"entries": [{"number": 1, "direction": "across", "length": 9, "clue": {"missing": True}}]}
    puzzle, why = held.typed_copy(None, copy_, {"1-across": ("They went a b o u t it", "9")})
    assert not puzzle and "letter by letter" in why
    assert not ocr_clues.typed_apart("The a b c of mathematics") and not ocr_clues.typed_apart("Outcome of l x w x h?")
    assert not ocr_clues.typed_apart("a, b, c, d, f or g?")
    assert ocr_clues.typed_apart("They went a b o u t, it") and ocr_clues.typed_apart("They went a, b o u t it")


def test_a_linked_label_that_says_its_direction_in_a_word_leaves_none_of_it_in_the_clue():
    """Sunday Telegraph 255: "& 21 across." left "across." at the head of the clue."""
    with tempfile.TemporaryDirectory() as folder:
        typed = Path(folder) / "typed.txt"
        typed.write_text("A 1 & 21 across. How the snow appeared (4, 3, 5, 3, 4)\nD 13 & 6 down. When the king looked out (2, 3, 5, 2, 7)\n"
                         "D 2 & 3 down to earth (4, 3)\n", encoding="utf-8")
        assert list(held.typed_clues([typed])[0].values()) == [
            ("(1, 21A) How the snow appeared", "4,3,5,3,4"), ("(13, 6D) When the king looked out", "2,3,5,2,7"),
            ("(2, 3) down to earth", "4,3")]


def test_a_small_letter_direction_before_the_clues_capital_is_the_labels():
    """Listener 88: "1 & 13 down Her image." left "down" at the head of the clue."""
    with tempfile.TemporaryDirectory() as folder:
        typed = Path(folder) / "typed.txt"
        typed.write_text("A 1 & 13 down Her image.\nA 4 & 5 down \u201cHer\u201d image (4, 3)\nD 2 & 3 down to earth (4, 3)\n",
                         encoding="utf-8")
        assert [text for text, _ in held.typed_clues([typed])[0].values()] == [
            "(1, 13D) Her image.", "(4, 5D) \u201cHer\u201d image", "(2, 3) down to earth"]


def test_a_direction_may_stand_before_more_of_the_label_and_after_and():
    """The Nation: "1, 5 across, 13 and 30 down The demand ..." (664, 755) kept its link words in the clue."""
    for number, line, want in [
            ("1", ", 5 across, 13 and 30 down The demand", "(1, 5A, 13, 30D) The demand"),
            ("23", ", 21 across, 5 down, 4 down, and 31 down Therefore", "(23, 21A, 5D, 4D, 31D) Therefore"),
            ("10", "and 14 down A clarinetist", "(10, 14D) A clarinetist"),
            ("19", "and 16. Your standing", "(19, 16) Your standing"),
            ("14", "/20D Hymn one", "(14, 20D) Hymn one"),
            ("16", "/2/3D/18 Reaction", "(16, 2, 3D, 18) Reaction")]:
        tail = held.LINKED_TAIL.match(line)
        assert f"{held.bracketed_tail(number, tail[0])} {line[tail.end():]}" == want
    assert not held.LINKED_TAIL.match("and 3 down to earth") and not held.LINKED_TAIL.match("and 8 legs")
    assert not held.LINKED_TAIL.match("1/2 a pound") and not held.LINKED_TAIL.match("/20th century")


def test_a_words_note_keeps_its_words_and_its_figures_are_the_count():
    with tempfile.TemporaryDirectory() as folder:
        typed = Path(folder) / "typed.txt"
        typed.write_text("A 10 They would be sweet if one could get them (two words\u2014 (4,6)\n"
                         "D 1 A plant (two words\u20145,4)\nD 2 Another (two words \u2014 8, 3) (7,4)\n", encoding="utf-8")
        assert list(held.typed_clues([typed])[0].values()) == [
            ("They would be sweet if one could get them (two words)", "4,6"), ("A plant (two words)", "5,4"),
            ("Another (two words \u2014 8, 3)", "7,4")]


def test_a_dash_printed_after_a_comma_is_read_as_the_count_prints_it():
    """nation-274's 1 across, a comma and a long dash with no space between."""
    with tempfile.TemporaryDirectory() as tmp:
        typed = Path(tmp) / "nation-274.txt"
        for dash in ("\u2014", "-", " - "):
            typed.write_text(f"A 1 Words of several lights (4, 3, 4, 3, 6,{dash}3, 5, 6, 6, 8, 5)\n")
            clues, why = held.typed_clues([typed])
            assert why is None and clues == {"1-across": ("Words of several lights", "4,3,4,3,6,-3,5,6,6,8,5")}, (dash, clues)


def test_one_clue_of_a_paper_that_prints_no_counts():
    def typed(line, other):
        copy_ = {"entries": [{"number": 1, "direction": "across", "length": 9, "clue": {"missing": True}},
                             {"number": 2, "direction": "down", "length": 4, "clue": {"text": "Kept", **other}}]}
        puzzle, _, why = held.one_clue(copy_, [line] * 2)
        return why or {k: v for k, v in puzzle["entries"][0]["clue"].items() if k != "text"}
    assert typed("A 1 Odd one", {"enumeration": "4", "countFrom": "grid"}) == {"enumeration": "9", "countFrom": "grid"}
    assert typed("A 1 Odd one (two words)", {}) == {}
    assert typed("A 1 Odd one (two words\u20145, 4)", {"enumeration": "4"}) == {"enumeration": "5,4"}
    assert "does not fit" in typed("A 1 Odd one (two words\u20145, 5)", {"enumeration": "4"})
    assert "no printed count" in typed("A 1 Odd one", {"enumeration": "4"})
    assert "no printed count" in typed("A 1 ?", {})


def test_one_grid_count_in_a_copy_of_none_does_not_give_every_clue_one():
    """times-602: a count the grid gave one garbled clue of the copy was filed on all 32."""
    def count(*others):
        copy_ = {"entries": [{"clue": {"text": "Kept", **o}} for o in others]}
        return held.count_of("Odd one", copy_, 9)
    grid = {"enumeration": "4", "countFrom": "grid"}
    assert count(grid, {}, {}) == {}
    assert count(grid, grid, {}) == {"enumeration": "9", "countFrom": "grid"}
    assert count(grid, {"enumeration": "4"}, {"enumeration": "4"}) is None  # a paper that prints counts: still refused


def test_a_whole_typed_list_of_a_paper_that_prints_no_counts():
    """telegraph-2037: every light was refused for its count, which the 1930s Telegraph never printed."""
    import file_archive_org_puzzles as fa

    def typed(second, other):
        copy_ = {"entries": [{"number": 1, "direction": "across", "length": 9, "clue": {"text": "Od", **other}},
                             {"number": 2, "direction": "down", "length": 4, "clue": {"text": "Kept", **other}}]}
        puzzle, why = held.typed_copy(fa, copy_, {"1-across": ("Odd one", None), "2-down": second})
        return why or [{k: v for k, v in e["clue"].items() if k != "text"} for e in puzzle["entries"]]
    grid = {"enumeration": "4", "countFrom": "grid"}
    assert typed(("Kept", None), grid) == [{"enumeration": "9", "countFrom": "grid"}, {"enumeration": "4", "countFrom": "grid"}]
    assert "does not fit" in typed(("Kept", "4"), grid)
    # The Nation counts an answer of several words alone, and such a count must still fill its light.
    assert typed(("Kept", "1-3"), grid) == [{"enumeration": "9", "countFrom": "grid"},
                                             {"enumeration": "1-3", "separators": [{"at": 1, "mark": "-"}]}]
    assert "does not fit" in typed(("Kept", "1-4"), grid)
    assert "does not fit" in typed(("Kept", "1-3"), {"enumeration": "4"})
    # A list with no figure at all prints none, whatever the paper's other weeks do.
    assert typed(("Kept", None), {"enumeration": "4"}) == typed(("Kept", None), grid)
    assert "does not fit" in typed(("Kept (two words\u20142, 2)", None), {"enumeration": "4"})


def test_a_clue_with_no_count_needs_a_second_reading_of_it():
    """nation-1073 prints six of its clues with no count among the counted ones."""
    lengths = {f"{n}-across": 4 for n in range(1, 9)}
    counted = {k: ("Kept.", "4") for k in lengths}
    bare = {**counted, "1-across": ("Surpasses lost causes, possibly.", None), "2-across": ("Author of \u201cEvensong.\u201d", None)}
    every = lambda light, text: True
    assert held.omitted_counts(bare) == set()  # the typing alone
    assert "does not fit" in held.misfit(lengths, bare, omitted=held.omitted_counts(bare))
    assert held.omitted_counts(bare, lambda light, text: light == "1-across") == {"1-across"}
    assert held.misfit(lengths, bare, omitted=held.omitted_counts(bare, every)) is None
    for text in ("A line cut short of its", "Mantle. (??)"):  # a cut line, a count not read
        assert held.omitted_counts({**counted, "1-across": (text, None)}, every) == set()
    assert "does not fit" in held.misfit(lengths, {**bare, "3-across": ("Kept.", "5")}, omitted=held.omitted_counts(bare, every))


def test_a_copy_holding_the_quicks_list_is_not_written():
    """sundaytel-841: one clue typed into a copy whose others were the Quick's filed all of them."""
    import file_archive_org_puzzles as fa
    import quick_set_held

    class Decide(Fa):
        def held_numbers(self, series):
            return set()

        def decide(self, verdict, puzzle, series, puzzles, filed, commit):
            verdict["wrote"] = commit(("held", verdict["number"]), puzzle, verdict)

    wrote = []
    for text, want in (("Wild", "gate: " + quick_set_held.HELD),
                       ("Honours one who said the British were coming", "files")):
        copy_ = {"id": "sundaytel-841", "source": {"acquiredBy": fa.TOOL},
                 "entries": [{"number": n, "direction": "across", "length": 4, "clue": {"text": text}}
                             for n in range(1, 31)]}
        got, _ = held.judge(Decide("."), lambda series, dry: lambda *a: not wrote.append(a), "sundaytel-841", copy_,
                            ("A/1", {"number": 841}), {}, False, typed=True)
        assert got["result"] == want, got
    assert len(wrote) == 1


def test_a_list_with_no_counts_links_a_heads_label_and_counts_the_whole_group_off_the_grid():
    class Fa:
        GALE_TELEGRAPH = None

        def concise_gale(self, *a, **k):
            return False
    copy_ = {"entries": [{"number": n, "direction": "across", "length": length,
                          "clue": {"text": "A", "enumeration": str(length), "countFrom": "grid"}}
                         for n, length in ((1, 8), (5, 6), (9, 4))]}
    clues = {"1-across": ("(1, 5) The sun at dawn", None), "9-across": ("A bird", None)}
    got, why = held.typed_copy(Fa(), copy_, clues)
    assert why is None, why
    head, tail, _ = got["entries"]
    assert head["group"] == ["1-across", "5-across"] and head["clue"]["enumeration"] == "14"
    assert head["clue"]["text"] == "The sun at dawn" and tail["clue"] == {"text": "See 1"}


def test_a_tail_line_may_shorten_its_direction():
    assert held.points_at("See 1 dn.", 1, "down") and not held.points_at("See 1 dn.", 1, "across")
    assert held.points_at("See 1 ac", 1, "across") and not held.points_at("See 11.", 1, "down")


def test_a_clue_seen_printed_keeps_the_number_it_ends_on(monkeypatch):
    import clue_repair
    import source_rows
    assert clue_repair.trailing_count("He ought to be 8", "8") == "He ought to be"
    monkeypatch.setattr(source_rows, "seen_print", lambda text: text == "He ought to be 8")
    assert clue_repair.trailing_count("He ought to be 8", "8") == "He ought to be 8"


def test_a_page_held_as_not_whole_says_why():
    class Fa:
        def faults(self, puzzle):
            return {"1-across": "count (4) does not fill its 5 cells"}

        def read_twice(self, puzzle):
            return []
    puzzle = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "A"}},
                          {"number": 2, "direction": "down", "clue": {"text": ""}}]}
    why = held.unwhole_why(Fa(), puzzle, {"cutClues": ["2-down"]})
    assert "does not fill" in why and "no clue" in why and "cut short" in why


def test_a_heads_label_links_the_lights_the_list_prints_no_line_for():
    copy_ = {"entries": [{"number": n, "direction": "across", "length": 4} for n in (1, 5)]}
    lengths = {"1-across": 4, "5-across": 4}
    clues = {"1-across": ("(1, 5) The sun at dawn", None)}
    assert held.linked_tails(copy_, clues, lengths) == {"1-across": ["1-across", "5-across"]}
    assert held.linked_tails(copy_, {"1-across": ("(1, 5) The sun", "3")}, lengths) == {}
    assert held.linked_tails(copy_, {**clues, "5-across": ("Its own clue", None)}, lengths) == {}


def test_a_tail_of_the_other_direction_points_back_at_its_heads():
    from types import SimpleNamespace
    fa = SimpleNamespace(concise_gale=lambda *a, **k: False, GALE_TELEGRAPH=None)
    copy_ = {"entries": [{"number": 1, "direction": "across", "length": 4},
                         {"number": 5, "direction": "down", "length": 4}]}
    puzzle, why = held.typed_copy(fa, copy_, {"1-across": ("(1, 5) The sun at dawn", "8")})
    assert not why and puzzle["entries"][1]["clue"] == {"text": "See 1 across"}


def test_a_bare_number_of_one_light_with_its_own_clue_links_where_the_count_fills_both():
    copy_ = {"entries": [{"number": n, "direction": "down", "length": 5} for n in (3, 8)]}
    clues = {"3-down": ("(3, 8) Meet place for the races.", "5,5"), "8-down": ("Oddly enough they go up", "5")}
    out, got = held.label_links(copy_, clues)
    assert got["entries"][0]["group"] == ["3-down", "8-down"] and got["entries"][0]["selfClued"] == ["8-down"]
    assert out["3-down"][0].strip() == "Meet place for the races." and out["8-down"] == clues["8-down"]
    out, got = held.label_links(copy_, {**clues, "3-down": ("(3, 8) Meet place for the races.", "5")})
    assert "group" not in got["entries"][0] and out["3-down"][0].startswith("(3, 8)")


def test_a_list_with_no_counts_links_a_bare_number_only_one_light_has():
    copy_ = {"entries": [{"number": n, "direction": "across", "length": 4} for n in (11, 20)]}
    clues = {"11-across": ("(11, 20) Tennyson's Elaine.", None), "20-across": ("Merely a game when old.", None)}
    out, got = held.label_links(copy_, clues)
    assert got["entries"][0]["group"] == ["11-across", "20-across"] and got["entries"][0]["selfClued"] == ["20-across"]
    assert out["11-across"][0].strip() == "Tennyson's Elaine." and out["20-across"] == clues["20-across"]
    # a list that counts some clue holds the number to this one's count
    assert "group" not in held.label_links(copy_, {**clues, "20-across": ("Merely a game when old.", "4")})[1]["entries"][0]
    # two lights of the number, and neither is named
    both = {"entries": [*copy_["entries"], {"number": 20, "direction": "down", "length": 4}]}
    two = {**clues, "20-down": ("Another.", None)}
    assert "group" not in held.label_links(both, two)[1]["entries"][0]
    # a light that heads a label of its own
    assert "group" not in held.label_links(copy_, {**clues, "20-across": ("(20, 11) Merely.", None)})[1]["entries"][0]


def test_a_typed_clue_that_loses_a_number_or_word_is_named():
    typed = {"27-across": "Cheat to get double 7", "1-across": "(1, 5) The sun", "2-down": "Pot-herb of to-day"}
    filed = {"27-across": "Cheat to get double", "1-across": "The sun", "2-down": "Potherb of today"}
    assert held.lost_words(typed, filed) == ["27-across"]


def test_a_full_stop_directly_after_a_closing_count_is_no_lost_word():
    typed = {"1-across": "The sun (8).", "2-down": "Pot-herb (3, 5)."}
    filed = {"1-across": "The sun", "2-down": "Potherb"}
    assert held.lost_words(typed, filed, {"1-across": "8", "2-down": "3,5"}) == []


def test_a_stopped_count_excuses_no_other_loss():
    filed = {"1-across": "The sun"}
    for typed, count in (("The sun (8).", None), ("The sun (8).", "7"), ("The sun (8). Bright", "8"),
                         ("The big. sun (8).", "8"), ("The sun 8.", "8"), ("The sun (8) today.", "8")):
        assert held.lost_words({"1-across": typed}, filed, {"1-across": count}) == ["1-across"], (typed, count)


def test_a_number_that_is_a_lights_is_not_cut_as_the_total_of_a_count():
    import clue_repair
    assert clue_repair.trailing_count("Cheat to get double 7", "3-4", {7, 27}) == "Cheat to get double 7"
    assert clue_repair.trailing_count("Cheat to get twice 7.", "3-4", {27}) == "Cheat to get twice"
    assert clue_repair.trailing_count("He might supervise a 6.", "6", {6, 22}) == "He might supervise a 6."
    assert clue_repair.trailing_count("How one regards one's 6.", "6", {6}) == "How one regards one's 6."
    assert clue_repair.trailing_count("Gather up one's 9.", "9", {6}) == "Gather up one's"


def test_a_heads_label_links_tails_typed_as_see_and_a_label_left_over_is_refused():
    lengths = {"7-down": 6, "8-down": 6}
    copy_ = {"entries": [{"number": n, "direction": "down", "length": 6} for n in (7, 8)]}
    clues = {"7-down": ("(7, 8) Like him", "12"), "8-down": ("See 7", None)}
    assert held.linked_tails(copy_, clues, lengths) == {"7-down": ["7-down", "8-down"]}
    assert held.linked_tails(copy_, {**clues, "7-down": ("(7, 8) Like him", "6")}, lengths) == {}


def test_an_id_this_tree_renamed_is_free_for_the_puzzle_that_prints_it():
    with tempfile.TemporaryDirectory() as tmp:
        _renamed_id_is_free(Path(tmp))


def _renamed_id_is_free(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                       capture_output=True)

    def put(pid, url):
        path = tmp_path / "puzzles" / "timesjumbo" / f"{pid}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"id": pid, "source": {"url": url}}))
        return path

    git("init", "-q")
    old = put("timesjumbo-221", "page-of-04-24")
    git("add", "-A")
    git("commit", "-qm", "x")
    git("update-ref", "refs/remotes/origin/master", "HEAD")
    old.unlink()
    put("timesjumbo-222", "page-of-04-24")
    table = tmp_path / "tools" / "data" / "renamed_ids.json"
    table.parent.mkdir(parents=True)
    table.write_text(json.dumps({"timesjumbo-221": "timesjumbo-222"}))
    assert held.filed_ids(tmp_path) == {"timesjumbo-222"}
    # another puzzle now at the new id: origin/master's 221 is still held
    put("timesjumbo-222", "another-page")
    assert held.filed_ids(tmp_path) == {"timesjumbo-221", "timesjumbo-222"}
    # asked of a few: the same answers, for them alone
    assert held.filed_ids(tmp_path, {"timesjumbo-221", "timesjumbo-9"}) == {"timesjumbo-221"}
    put("timesjumbo-222", "page-of-04-24")
    assert held.filed_ids(tmp_path, {"timesjumbo-221", "timesjumbo-222"}) == {"timesjumbo-222"}
    waiting = tmp_path / "clues_only" / "nation" / "nation-7.json"
    dated = tmp_path / "puzzles" / "nation" / "1950" / "nation-8.json"
    for path in (waiting, dated):
        path.parent.mkdir(parents=True)
        path.write_text("{}")
    assert held.filed_ids(tmp_path, {"nation-7", "nation-8", "nation-9"}) == {"nation-7", "nation-8"}
    assert held.filed_ids(tmp_path, set()) == set()


def test_a_linked_label_typed_as_printed_reads_as_the_bracketed_one():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.txt", Path(tmp) / "b.txt"
        a.write_text("A 1 (1, 6) Fruit in flight (6,3,5)\nD 3 (3, 24) Auntie aches (10,4)\nD 9 (9, 20D) Irrelevant (6,3,4)\n"
                     "D 4 (4, 12) Sound of hair (6 and 6)\nD 7 and 22 e.g. a degree (4)\n", encoding="utf-8")
        b.write_text("A 1 , 6 Fruit in flight (6,3,5)\nD 3 & 24 Auntie aches (10,4)\nD 9 and 20 Down Irrelevant (6,3,4)\n"
                     "D 4 and 12 Sound of hair (6 and 6)\nD 7 and 22 e.g. a degree (4)\n", encoding="utf-8")
        assert held.typed_clues([a]) == held.typed_clues([b])


def test_a_side_letter_typed_against_its_number_opens_the_clue():
    assert held.apart("A 12R Subversion in Rumania (4)") == "A 12 R. Subversion in Rumania (4)"
    assert held.TYPED.match(held.apart("D 7R. True (4)")).groups() == ("D", "7", "R. True (4)")
    assert held.apart("A 12 Rum (3)") == "A 12 Rum (3)" and held.apart("A 12Rum (3)") == "A 12Rum (3)"
    assert held.apart("A 52R, 36A. Circular set (5)") == "A 52 (52R, 36A) Circular set (5)"  # a link label with no bracket (Listener 1594)
    assert held.apart("A 52, 36A. Circular set (5)") == "A 52 (52, 36A) Circular set (5)"  # the stop ends it: a label (Listener 1685)
    assert held.apart("A 52, 36 Circular set (5)") == "A 52, 36 Circular set (5)"  # no stop: left for the typed tail


def test_a_way_letter_typed_against_its_number_needs_no_stop():
    assert held.apart("A 12B As hot as hell (3)") == "A 12 B. As hot as hell (3)"
    assert held.apart("D 5U Not borne by Hecuba alone.") == "D 5 U. Not borne by Hecuba alone."


def test_a_lettered_chain_typed_with_no_stop_is_a_linked_label():
    assert held.apart("A 14-24U Foolish to treat") == "A 14 (14-24U) Foolish to treat"
    assert held.apart("D 35U-44A Thin pole (6)") == "D 35 (35U-44A) Thin pole (6)"
    assert held.apart("D 25-35 Intended for sale (4)") == "D 25-35 Intended for sale (4)"  # no letter: maybe a range


def test_a_star_typed_before_or_against_its_number_opens_the_clue():
    assert held.apart("A *11 MISS") == "A 11 * MISS"
    assert held.apart("A 15* Hell or such atonement.") == "A 15 * Hell or such atonement."
    assert held.apart("A 28B* Walls bright.") == "A 28 B. * Walls bright."


def test_a_star_printed_after_the_count_opens_the_clue(tmp_path):
    assert held.apart("A 4 Very expensive strike (4)*") == "A 4 *Very expensive strike (4)"
    assert held.apart("A 4 _Very expensive strike_ (4, 2) *") == "A 4 *_Very expensive strike_ (4, 2)"
    assert held.apart("A 4 _Very expensive strike (4)_*") == held.apart("A 4 _Very expensive strike (4)*_") == "A 4 *_Very expensive strike (4)_"
    for same in ("A 4 *Very expensive strike (4)", "A 4 Rude word **** (4)", "A 14 (14, 15)* Presumably (4,3)*", "A 4 Name of a *"):
        assert held.apart(same) == same
    typed = tmp_path / "listener-3240.txt"
    typed.write_text("A 33 Mother returned blind (4)*\n", encoding="utf-8")
    assert held.typed_clues([typed])[0] == {"33-across": ("*Mother returned blind", "4")}


def test_an_earlier_reads_link_goes_where_the_typed_page_clues_its_tail():
    from types import SimpleNamespace
    fa = SimpleNamespace(concise_gale=lambda *a, **k: False, GALE_TELEGRAPH=None)
    copy_ = {"entries": [{"number": 8, "direction": "down", "length": 9, "group": ["8-down", "12-down"]},
                         {"number": 12, "direction": "down", "length": 4, "clue": {"text": "See 8"}}]}
    puzzle, why = held.typed_copy(fa, copy_, {"8-down": ("A fresh one to record", "9"),
                                              "12-down": ("Old Scottish weighing machine", "4")})
    assert not why and "group" not in puzzle["entries"][0]


def test_typed_copy_unprinted_tail():
    """A light two linked answers end on and the page prints no line for (cryptic-20578's 24-across under the heads "10,24"
    and "23,24") is filed with no clue, in both groups, and no pointer of ours is written on it."""
    from types import SimpleNamespace
    lights = [(10, 4), (23, 10), (24, 4)]
    copy_ = {"id": "cryptic-1", "entries": [{"number": n, "direction": "across", "length": size, "position": {"x": 0, "y": y},
                                             "clue": {"text": "", "missing": True}} for y, (n, size) in enumerate(lights)]}
    fa = SimpleNamespace(GALE_TELEGRAPH=None, concise_gale=lambda *a, **k: False)
    puzzle, why = held.typed_copy(fa, copy_, {"10-across": ("Enterprising person takes wrong view", "4,4"),
                                              "23-across": ("Choose characters for rail crew", "10,4")},
                                  unprinted={"24-across"}, groups={"10-across": ["10-across", "24-across"],
                                                                   "23-across": ["23-across", "24-across"]})
    assert not why, why
    assert [e.get("group") for e in puzzle["entries"]] == [["10-across", "24-across"], ["23-across", "24-across"], None]
    assert puzzle["entries"][2]["clue"] == {"missing": True}


def test_a_label_chained_with_hyphens_is_a_linked_label():
    line = held.apart("A 32-34D-36D Seminated in the refiner\u2019s fire.")
    assert line == "A 32 (32, 34D, 36D) Seminated in the refiner\u2019s fire."
    assert held.TYPED.match(line).group(2) == "32"
    assert held.apart("A 5 2-3 years (4)") == "A 5 2-3 years (4)"


def test_a_label_typed_at_no_light_of_the_grid_names_no_group():
    assert held.counted_label("10-down", {"10-down": ("(10, 2) Words", "8")}, {"2-down": 8}) is None


def test_a_light_with_no_line_points_at_both_heads_of_one_number():
    """ftcryptic-8928: "1, 5" across and "1, 2, 5" down, with no line for 5 across."""
    copy_ = {"entries": [{"number": n, "direction": way, "length": size} for n, way, size in (
        (1, "across", 8), (5, "across", 6), (1, "down", 6), (2, "down", 6))]}
    clues = {"1-across": ("(1, 5) Seen in promotion", "4,4,6"), "1-down": ("(1, 2, 5) Of program", "6,6,6")}
    out, got = held.label_links(copy_, clues)
    assert out["5-across"] == ("See 1 across and 1 down", None) and out["2-down"] == ("See 1", None)
    assert [e.get("group") for e in got["entries"]] == [["1-across", "5-across"], None, ["1-down", "2-down", "5-across"], None]


def test_a_label_naming_a_light_twice_links_it_twice_where_the_count_does():
    """ftcryptic-10577: "25, 17, 17, 19, 22", 40 letters only with 17 across counted twice."""
    cells = {"25-across": 9, "17-across": 7, "19-across": 7, "19-down": 7, "22-across": 10}
    head = "(25, 17, 17, 19, 22) Whenever I find one"
    pointers = {"17-across": ("See 25", None), "19-across": ("See 25", None), "22-across": ("See 25", None)}
    group = ["25-across", "17-across", "17-across", "19-across", "22-across"]
    copy_ = {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": n} for k, n in cells.items()]}
    for said in (head, "25-across"):
        text = head if said == head else ", 17, 17, 19, 22 Whenever I find one"
        clues = {"25-across": (text, "5,4,2,5,2,5,7,4,6"), **pointers}
        out, got = held.label_links(copy_, clues)
        assert out["25-across"][0] == "Whenever I find one", text
        assert got["entries"][0]["group"] == group, text
        short = {**clues, "25-across": (text, "33,2")}  # a count that holds neither reading
        assert "group" not in held.label_links(copy_, short)[1]["entries"][0], text
    import file_typed_pages as typed
    clues = {"25-across": (head, "40"), **pointers}
    assert typed.resolved_tails("25-across", clues, cells) == group[1:]
    assert typed.resolved_tails("25-across", {**clues, "25-across": (head, "33")}, cells) is None
    assert typed.label_groups(clues, cells)[1] == {"25-across": group}
    assert typed.overlinked({"25-across": group}, clues, cells=cells) == []
    assert typed.overlinked({"25-across": group}, {**clues, "25-across": (head, "33")}, cells=cells) == ["17-across"]
    assert typed.overlinked({"25-across": group}, clues) == ["17-across"]



def test_a_full_stop_after_a_count_is_no_word_of_the_clue(tmp_path):
    (path := tmp_path / "x.txt").write_text(
        "D 22 Was Buller one? (7).\nD 21 A really magnificent b (6).\nD 5 Stories of a forest (10, 5).\n", encoding="utf-8")
    assert held.typed_clues([path]) == ({"22-down": ("Was Buller one?", "7"), "21-down": ("A really magnificent b", "6"),
                                         "5-down": ("Stories of a forest", "10,5")}, None)


def test_counts_off_their_lights_need_the_pages_row_and_its_words(tmp_path):
    import source_rows
    words = "two clues are to be replaced by other words"
    (rows := tmp_path / "rows.tsv").write_text(
        f"page\tacross\tdown\tchanged\twords\tlooked\nlistener-1\t-1,0\t0,2\t2\t{words}\tseen\n", encoding="utf-8")
    lengths = {"1-across": 4, "3-across": 6, "2-down": 7}
    clues = {"1-across": ("One.", "5"), "3-across": ("Kept.", "6"), "2-down": ("Two.", "5")}

    def gate(pid="listener-1", preamble=f"The answers to {words}.", at=lengths, said=clues):
        return held.misfit(at, said, pid=pid, altered=source_rows.counts_altered(pid, preamble, rows))

    assert gate() is None
    assert "does not fit" in gate(pid="listener-2")  # no row
    assert "does not fit" in gate(preamble="Solve as usual.") and "does not fit" in gate(preamble=None)
    assert "3-across" in gate(at={**lengths, "3-across": 8})  # an amount the row does not give
    assert "3 lights differ" in gate(at={**lengths, "3-across": 5})
    assert "1 lights differ" in gate(at={**lengths, "1-across": 5})
    assert "3-across" in gate(said={**clues, "3-across": ("Kept.", None)})  # a lost count is still held
    assert "numbers differ" in gate(at={**lengths, "9-down": 3})


def test_a_typed_page_is_judged_by_the_row_its_own_preamble_earns(monkeypatch):
    import file_archive_org_puzzles as fa
    import source_rows
    asked = []
    monkeypatch.setattr(source_rows, "counts_altered", lambda pid, preamble: asked.append((pid, preamble)))
    copy_ = {"id": "listener-1", "entries": [{"number": 1, "direction": "across", "length": 2, "clue": {"missing": True}}]}
    puzzle, why = held.typed_copy(fa, copy_, {"1-across": ("One", "3")}, preamble="As printed.")
    assert puzzle is None and "does not fit" in why and asked == [("listener-1", "As printed.")]


def test_a_dash_after_the_count_runs_on_only_into_a_clue_that_opens_on_it(tmp_path):
    def read(*lines):
        (page := tmp_path / "p.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return held.typed_clues([page])[0]["22-down"]

    first = "D 22 Fish that is dead at heart (3) \u2014\u2014"
    assert read(first, "D 23 \u2014\u2014 as it is not in life (4)") == ("Fish that is dead at heart \u2014\u2014", "3")
    for after in ("D 23 As it is not in life (4)", "A 23 \u2014\u2014 as it is not in life (4)"):
        assert read(first, after)[1] is None


if __name__ == "__main__":
    _calls.run(globals())
