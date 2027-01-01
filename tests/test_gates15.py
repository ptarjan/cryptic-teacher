"""Rules of tools/file_typed_pages.py, settled_grid.py and typed_forms.py for marks two closer looks add, a look at some of the loose
clues, a linked label whose other light has no line, and a told clue that stands under another's number. Made-up words."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import settled_grid
import typed_forms


STAR = {"opus-1": ("*The old stone road", "5"), "sonnet-1": ("* The old stone road", "5")}


def test_two_models_looks_add_a_mark_and_one_never_does():
    mark = lambda looks, text="The old stone road": typed.marked_by_two(text, "5", looks)
    assert mark(STAR) == "*The old stone road"
    assert mark({"opus-1": ("The *old stone* road", "5"), "sonnet-1": ("The *old stone* road", "5")}) == "The *old stone* road"
    plain = "The old stone road"
    assert mark({"opus-1": STAR["opus-1"]}) == plain
    assert mark({"opus-1": STAR["opus-1"], "opus-2": STAR["opus-1"]}) == plain  # one model twice is one reader
    assert mark({"opus-1": STAR["opus-1"], "blind": STAR["opus-1"]}) == plain  # a folder that names no model is no reader
    assert mark({**STAR, "haiku-1": (plain, "5")}) == plain  # a third look saw none
    assert mark({**STAR, "sonnet-1": ("The *old* stone road", "5")}) == plain
    assert mark({**STAR, "sonnet-1": ("*The cold stone road", "5")}) == plain  # other words
    assert mark({**STAR, "sonnet-1": ("*The old stone road", "6")}) == plain
    both = {n: (plain, "5") for n in STAR}
    assert mark(both, "*The old stone road") == "*The old stone road"  # a typed mark is never taken away


def test_a_look_at_one_loose_clue_settles_that_clue(tmp_path):
    def lines(**files):
        folder = tmp_path / str(len(list(tmp_path.iterdir())))
        for name, text in files.items():
            (folder / name).mkdir(parents=True)
            (folder / name / "p.loose").write_text(text)
        at = {n: folder / n for n in files}
        return typed.loose_lines({n: at[n] for n in ("one", "two")}, {n: d for n, d in at.items() if n not in ("one", "two")}, "p")
    one, two = "- River by the old road (5)\n- Stone, in a field (5)\n", "- River by the old road (5)\n- Stone in a field (5)\n"
    assert lines(one=one, two=two)[0] is None
    got, why = lines(one=one, two=two, opus="- Stone, in a field (5)\n")
    assert why is None and [c["clue"]["text"] for c in got] == ["River by the old road", "Stone, in a field"], (got, why)
    got, why = lines(one=one, two=two, opus="- Cloud over a field (5)\n")
    assert got is None and "no one line of the loose clues has its words" in why, why


def test_a_look_settles_a_loose_line_one_reader_has_wrong_or_not_at_all(tmp_path):
    def texts(one, two, look=None):
        folder = tmp_path / str(len(list(tmp_path.iterdir())))
        at = {n: folder / n for n, text in (("one", one), ("two", two), ("opus", look)) if text}
        for name, text in zip(("one", "two", "opus"), (one, two, look)):
            if text:
                at[name].mkdir(parents=True)
                (at[name] / "p.loose").write_text(text, encoding="utf-8")
        got, why = typed.loose_lines({n: at[n] for n in ("one", "two")}, {n: d for n, d in at.items() if n == "opus"}, "p")
        return why or [line["clue"]["text"] for line in got]
    first, ell, figure, torn = "= F = 2L\n", "= k + l = C\n", "= k + 1 = C\n", "= k + [?] = C\n"
    right = ["F = 2L", "k + 1 = C"]
    assert "differ on the loose clues [2]" in texts(first + figure, first + ell)
    assert texts(first + figure, first + ell, figure) == right    # two of three have the figure
    assert "no one line" in texts(first + figure, first + ell, "= k + 7 = C\n")
    assert "no whole clue line" in texts(first + torn, first + figure)
    assert texts(first + torn, first + figure, figure) == right
    assert "differ on the loose clues [2]" in texts(first + torn, first + figure, first + ell)
    assert "differ on the loose clues [2]" in texts(first + torn, first + figure, first)    # one reading of it is not two
    assert texts(first, first + figure, first + figure) == right    # one reader lost the end of the list
    # a prime and a minus typed on other keys are the same signs, and kept as the signs; another letter is not
    assert texts("= B'—G = 2\n", "= B\u2032 \u2212 G = 2\n") == ["B\u2032 \u2212 G = 2"]
    assert "differ" in texts("= B'—G = 2\n", "= H\u2032 \u2212 G = 2\n")
    assert "differ" in texts("= B—G = 2\n", "= B\u2032 \u2212 G = 2\n")
    assert "typed" in texts("= G = 9\n", first + figure, first + figure)    # its one line is not the list's first


def test_a_label_naming_a_light_with_no_line_goes_to_the_link():
    clues = {"16-across": ("(16, 35) On the old road", "9"), "2-down": ("(16, 35) Stone", "5")}
    off = typed.silent_labels_off(clues, [["16-across", "35-across"]], ["35-across"])
    assert off == {"16-across": ("On the old road", "9"), "2-down": clues["2-down"]}
    assert typed.silent_labels_off(clues, [["16-across", "35-across"]], []) == clues  # 35 has a line of its own
    assert typed.silent_labels_off(clues, [["16-across", "36-across"]], ["36-across"]) == clues


def test_a_theme_light_and_loose_clues_have_no_number_to_stand_under(tmp_path):
    dirs = {n: tmp_path / n for n in ("one", "two")}
    for d in dirs.values():
        d.mkdir()
    lights = {"r7c1-across": [(6, x) for x in range(13)], "1-across": [(0, x) for x in range(5)]}
    left = lambda bare, agreed=True: typed.clues_elsewhere(dirs, {}, "p", lambda lights, bare, agreed: list(bare), lights, bare, agreed)
    assert left(["r7c1-across"]) == ["r7c1-across"]
    (dirs["one"] / "p.note.txt").write_text("title: Made up\npreamble: Theme: (7,6)\n")
    assert left(["r7c1-across"]) == [] and left(["r7c1-across", "1-across"]) == ["1-across"]
    assert left(["r7c1-across"], False) == ["r7c1-across"]
    lights["r7c1-across"].pop()  # a count that does not fill the light
    assert left(["r7c1-across"]) == ["r7c1-across"]
    (dirs["one"] / "p.loose").write_text("- River (5)\n")
    assert left(["1-across"]) == ["1-across"]
    (dirs["two"] / "p.loose").write_text("- River (5)\n")
    assert left(["1-across"]) == [] and left(["1-across"], False) == ["1-across"]
    assert left(["1-across", "5-across"]) == ["1-across", "5-across"]  # more lights than loose clues: one is missing


def test_our_reading_lost_a_digit_of_a_number():
    two = {"one": {"11-down": ("River by the old road …", "4")}, "two": {"11-down": ("River by the old road . . .", "4")}}
    ours = {"1-down": ("River by the old road (4)", None), "2-down": ("Stone in a field", "5")}
    assert typed.read_misnumbered(ours, two) == {"1-down"}
    assert typed.read_misnumbered(ours, {"one": two["one"]}) == set()  # one reader
    assert typed.read_misnumbered(ours, {**two, "two": {"12-down": two["two"]["11-down"]}}) == set()
    assert typed.read_misnumbered(ours, {**two, "two": {**two["two"], "1-down": ("Cloud", "5")}}) == set()


def test_our_words_at_a_light_whose_clue_is_in_another_are_not_its_clue():
    one = {"9-across": ("THEME-WORD C (6). _Variations:_ 11A (9) and 19D! (8)", None)}
    two = {"9-across": ("THEME-WORD C. Variations: 11A (9) and 19D! (8)", "6")}
    ours = {"19-down": ("Dictionary of", None), "2-down": ("Stone in a field", "5")}
    assert typed.cited_with_count(ours, {"one": one, "two": two}) == {"19-down"}
    assert typed.cited_with_count(ours, {"one": {"9-across": (one["9-across"][0][:-4], "8")}, "two": two}) == {"19-down"}
    assert typed.cited_with_count(ours, {"one": one}) == set()  # one reader
    assert typed.cited_with_count(ours, {"one": one, "two": {**two, "19-down": ("Cloud", "8")}}) == set()
    other = lambda text, count: {"9-across": (text, count)}
    assert typed.cited_with_count(ours, {"one": one, "two": other("THEME-WORD C. Variations: 11A (9) and 19D! (7)", "6")}) == set()
    for said in (other("THEME-WORD C. Variations: 11A and 19D", "6"), other("Variations: 11A (9) and 19D! (8)", None),
                 other("Partner of 19D (8)", "6")):  # no count for the light, none of the clue's own, no list
        assert typed.cited_with_count(ours, {"one": said, "two": said}) == set(), said


def test_a_told_clue_moves_to_its_own_light():
    text = "A 14 River by the old road (5)\nA 14 *Stone* in a field (5)\n"
    lines = typed_forms.read_clues(text, moved={("14-across", typed_forms.held_copies.words("Stone in a field")): "15-across"})[0]
    assert [line.split()[:2] for line in lines] == [["A", "14"], ["A", "15"]], lines


def test_a_number_printed_where_no_light_starts():
    rows = [".....", "#####", "....."]
    line = {"id": "p", "rows": rows, "method": "counts", "by": "a person", "evidence": ["the page"],
            "numbers": [[1, 0, 0], [2, 0, 2], [3, 2, 0]]}
    clues = {"1-across": ("River", "5"), "3-across": ("Stone", "5")}
    why = lambda line, clues=clues: settled_grid.checked(line, [clues, clues])[1] or ""
    assert "do not stand in the first squares" in why(line)
    assert "do not stand" not in why({**line, "lone": [2]}) and "lone" not in why({**line, "lone": [2]})
    assert "calls lone is not in it, or has a clue" in why({**line, "lone": [9]})
    assert "calls lone is not in it, or has a clue" in why({**line, "lone": [2]}, {**clues, "2-down": ("Cloud", "3")})


if __name__ == "__main__":
    _calls.run(globals())
