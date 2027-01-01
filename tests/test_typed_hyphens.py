"""file_typed_pages: a typed hyphen is joined only where the page shows it at a line's end."""
from unittest import mock

import _calls
import _path  # puts tools/ on sys.path


def test_a_hyphen_inside_a_printed_line_stays():
    import clue_text
    import file_typed_pages
    ended = file_typed_pages.ended_on([[[0, 0, 1, 1, "Pot-herb called"], [0, 0, 1, 1, "A vege-"], [0, 0, 1, 1, "table"]]])
    word, compound = lambda w: True, lambda a, b: (0, 5)
    assert clue_text.line_end_hyphens("Pot-herb and vege-table", word, compound, ended) == "Pot-herb and vegetable"


def test_a_half_that_is_no_word_needs_no_line():
    import clue_text
    import file_typed_pages
    ended = file_typed_pages.ended_on([[[0, 0, 1, 1, "a line with no hyphen"]]])
    word, compound = lambda w: w.lower() in {"document", "ment", "potherb", "pot", "herb"}, lambda a, b: (0, 5)
    assert clue_text.line_end_hyphens("docu-ment of Pot-herb", word, compound, ended) == "document of Pot-herb"


def test_a_hyphen_the_typings_agree_on_stays_though_a_half_is_no_word():
    import file_typed_pages as pages
    import ocr_clues
    said = "He left shame-facedly, say"
    agreed = pages.agreed_hyphens([{"28-across": (said, "7")}, {"28-across": (said, "7")}])
    assert agreed == {"28-across": {("shame", "facedly")}}
    nowhere = pages.ended_on([[[0, 0, 1, 1, "a line with no hyphen"]]])
    at_end = pages.ended_on([[[0, 0, 1, 1, "He left shame-"], [0, 0, 1, 1, "facedly, say (7)"]]])
    with mock.patch.object(ocr_clues, "is_word", lambda w: w.lower() in {"shame", "shamefacedly"}), \
            mock.patch.object(ocr_clues, "compound", lambda a, b: (0, 0)):
        assert pages.line_ends_joined(said, nowhere, agreed["28-across"]) == said
        assert pages.line_ends_joined(said, at_end, agreed["28-across"]) == "He left shamefacedly, say"
        assert pages.line_ends_joined(said, nowhere) == "He left shamefacedly, say"
        of = lambda text: {"28-across": (text, "7")}
        assert pages.settled({"a": of(said), "b": of(said)})[0]["28-across"][0] == said


def test_one_typing_or_two_at_odds_agree_on_no_hyphen():
    import file_typed_pages as pages
    hyphened, shut = {"1-across": ("A docu-ment", "4")}, {"1-across": ("A document", "4")}
    assert pages.agreed_hyphens([hyphened]) == {}
    assert pages.agreed_hyphens([hyphened, shut]) == {"1-across": set()}


def test_a_stop_of_anag_before_its_comma_is_print():
    import punctuation
    assert punctuation.faults("Mike's anger (anag., two words).") == []


def test_a_shortened_words_stop_before_a_comma_is_print():
    import punctuation
    for text in ('"I can call" (Henry IV., Pt. I.)', "Might also cover 11 ac., but is far more likely to rob"):
        assert punctuation.faults(text) == [] and punctuation.mended(text) == text
    assert punctuation.mended("By the water., perhaps") == "By the water, perhaps"


def test_a_hyphen_inside_a_printed_line_stays_though_a_half_is_no_word():
    import clue_text
    import file_typed_pages
    word, compound = lambda w: w.lower() in {"midinette", "midi", "document"}, lambda a, b: (0, 0)
    join = lambda text, *lines: clue_text.line_end_hyphens(
        text, word, compound, file_typed_pages.ended_on([[[0, 0, 1, 1, line] for line in lines]]))
    assert join("Town (midi-nette ?)", "16. Town (midi-nette ?) (4)") == "Town (midi-nette ?)"
    assert join("Old docu-ment", "4. Old docu-", "ment (4)") == "Old document"


def test_a_measures_stop_before_a_comma_is_print():
    import punctuation
    for text in ("rather less than 1/100 sq. in., approximately", "It is 6 in., say", "Takes 3 cu. yds., perhaps", "5 cwt.: a load"):
        assert punctuation.faults(text) == [] and punctuation.mended(text) == text
    assert punctuation.mended("Come in., perhaps") == "Come in, perhaps"


def test_a_closer_looks_hyphen_goes_before_a_spaced_one():
    import file_typed_pages
    typed, look = "Village name, of Anglo \u2014 Saxon origin", "Village name, of Anglo-Saxon origin"
    of = lambda text: {"a": {"3-down": (text, "6")}}
    assert file_typed_pages.settled(of(typed), one_reader=True, looks={"b": of(look)["a"]})[0]["3-down"][0] == look
    assert file_typed_pages.look_hyphens(typed, "6", {}) == typed
    assert file_typed_pages.look_hyphens(typed, "6", {"b": (look, "6"), "c": (typed, "6")}) == typed


def _typed(folder, name, text):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_stretched_hyphen_is_joined_on_a_held_fact():
    import tempfile
    from pathlib import Path
    from unittest import mock
    import file_typed_pages as pages
    import ocr_clues
    with tempfile.TemporaryDirectory() as d, mock.patch.object(
            ocr_clues, "compound", lambda a, b: {("resting", "place"): (10, 0), ("time", "out"): (3, 2)}.get((a, b), (0, 0))):
        page = _typed(Path(d), "a.txt", "A 1 Resting - place for a few (5)\nA 2 Fish - spears (8)\nA 3 The fish-spears lost (4)\n"
                                        "A 4 Parti - coloured (4)\nD 1 Take time - out of the rain (3)\nD 2 Said \u2014 spears (4)\n")
        joined, open_ = pages.spaced_hyphens([page])
        assert joined == {("resting", "place"), ("fish", "spears")} and open_ == {("parti", "coloured"), ("time", "out")}
        assert pages.unstretched("Resting \u2014 place for a few", joined) == "Resting-place for a few"
        assert pages.unstretched("Parti \u2014 coloured", joined) == "Parti-coloured"
        assert pages.unstretched("Early Anglo \u2014 Saxon", ()) == "Early Anglo-Saxon"
        assert pages.unstretched("An Anglo \u2014 rich in Texas", ()) == "An Anglo \u2014 rich in Texas"
        clues = {"1-down": ("Take time \u2014 out of the rain", "3"), "4-across": ("Parti-coloured", "4")}
        assert pages.undecided_hyphens(clues, open_, []) == ["1-down time - out"]
        assert pages.undecided_hyphens(clues, open_, [_typed(Path(d), "l.txt", "D 1 Take time \u2014 out of the rain (3)\n")]) == []


def test_a_typing_that_sets_its_dashes_plain_has_dashes():
    import tempfile
    from pathlib import Path
    from unittest import mock
    import file_typed_pages as pages
    import ocr_clues
    with tempfile.TemporaryDirectory() as d, mock.patch.object(
            ocr_clues, "compound", lambda a, b: (5, 0) if b in ("place", "going", "headed") else (0, 0)):
        page = _typed(Path(d), "a.txt", "A 1 College - it's liable to erupt (3)\nA 2 Look - witching (5)\nA 3 Resting - place it here (4)\n")
        assert pages.spaced_hyphens([page]) == (set(), {("resting", "place")})
        for line, found in (("Open sea - going around", (set(), {("sea", "going")})), ("Light - headed", ({("light", "headed")}, set()))):
            assert pages.spaced_hyphens([_typed(Path(d), "e.txt", f"A 1 {line} (4)\n")]) == found
        assert pages.spaced_hyphens([_typed(Path(d), "b.txt", "A 1 Seed - containers (4)\n")]) == (set(), {("seed", "containers")})
        assert pages.spaced_hyphens([_typed(Path(d), "c.txt", "A 1 Retire early - about the time (4)\n")]) == (set(), set())


def test_two_stops_are_an_ellipsis():
    from file_held_copies import two_stops
    assert two_stops('"The Justice . . full of') == '"The Justice \u2026 full of'
    assert two_stops("One bright spot . .") == "One bright spot \u2026"
    for text in ("[. . = CA] Mate", ". \u2014 . .", "m . . al . mania", "Landl . . d!", "a, b . . . c", "of jocose M.P. ."):
        assert two_stops(text) == text


def test_a_heading_line_is_no_clue():
    import tempfile
    from pathlib import Path
    import file_held_copies
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "x.txt"
        path.write_text("ACROSS.\nA 1 Cat (5)\nDOWN\nD 2 Dog (3)\n")
        assert file_held_copies.typed_clues([path]) == ({"1-across": ("Cat", "5"), "2-down": ("Dog", "3")}, None)


def test_a_stroke_every_reading_spaces_on_both_sides_is_a_dash():
    import tempfile
    from pathlib import Path
    from unittest import mock
    import file_typed_pages as pages
    import ocr_clues
    line = "A 3 Duly tips - excessively so? (8)\n"
    with tempfile.TemporaryDirectory() as d, mock.patch.object(ocr_clues, "compound", lambda a, b: (0, 0)):
        one, two = _typed(Path(d), "a.txt", line), _typed(Path(d), "b.txt", line)
        assert pages.spaced_hyphens([one, two]) == (set(), set())
        # one reading alone, or one that differs or leaves a side unspaced, settles nothing
        assert pages.spaced_hyphens([one]) == (set(), {("tips", "excessively")})
        for other in ("tips- excessively", "tips -excessively", "tips excessively", "tips, excessively"):
            third = _typed(Path(d), "c.txt", f"A 3 Duly {other} so? (8)\n")
            assert ("tips", "excessively") in pages.spaced_hyphens([one, two, third])[1], other


if __name__ == "__main__":
    _calls.run(globals())
