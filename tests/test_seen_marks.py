#!/usr/bin/env python3
# tests/test_seen_marks.py: marks two closer looks see alike on the page (<id>.marks) stand for readers who typed none;
# looks that differ, one look alone, or a reader who typed another name do not settle them.
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import typed_forms

PLAIN = "A 1 Cold dish (3)\nA 4 Variations: old king (3)\nD 2 River runs (3)"
SLANTED = PLAIN.replace("Variations:", "_Variations:_")
MARKS = "A 1 [1.**]\nA 4 _Variations:_\n"


def taken(readers, looks, plain=None):
    """(the forms, why held) of a page typed as `readers`, whose closer looks hold the .marks files `looks`; `plain` takes
    each reader's .txt as it is left."""
    with tempfile.TemporaryDirectory() as tmp:
        def folders(kind, texts, end):
            out = {}
            for k, text in enumerate(texts):
                out[f"{kind}{k}"] = Path(tmp, kind, str(k))
                out[f"{kind}{k}"].mkdir(parents=True)
                (out[f"{kind}{k}"] / f"listener-0{end}").write_text(text, encoding="utf-8")
            return out
        left, forms, why = typed_forms.taken(folders("r", readers, ".txt"), "listener-0", Path(tmp, "plain"),
                                             looks=folders("look", looks, ".marks"))
        if plain is not None:
            plain += [(folder / "listener-0.txt").read_text(encoding="utf-8").strip() for folder in left.values()]
        return forms, why


def test_two_looks_alike_give_the_marks_to_readers_who_typed_none():
    forms, why = taken([SLANTED, PLAIN], [MARKS, MARKS])
    assert why is None, why
    assert forms["name", "1-across"] == "1.**", forms
    assert ("italics", "4-across") in forms, forms


def test_looks_that_differ_hold_the_page():
    assert "alike" in taken([SLANTED, PLAIN], [MARKS, MARKS.replace("**", "*")])[1]
    assert "alike" in taken([SLANTED, PLAIN], [MARKS, "A 4 _Variations:_\n"])[1]


def test_one_look_alone_settles_nothing():
    assert taken([PLAIN, PLAIN], [MARKS]) == ({}, None)
    assert taken([SLANTED, PLAIN], [MARKS])[1]


def test_a_reader_who_typed_another_name_holds_the_page():
    other = SLANTED.replace("A 1 ", "A 1 [1.*] ")
    assert "closer looks see" in taken([other, PLAIN], [MARKS, MARKS])[1]


def test_italics_no_reader_typed_hold_the_page():
    assert "no reader types the italics" in taken([PLAIN, PLAIN], [MARKS, MARKS])[1]


def test_a_label_may_print_square_brackets_of_its_own():
    typed = PLAIN.replace("D 2 ", "D 2 [(2[R])] ")
    forms, why = taken([typed, PLAIN], ["D 2 [(2[R])]\n"] * 2)
    assert why is None and forms["name", "2-down"] == "(2[R])", (forms, why)
    assert typed_forms.read_clues(typed)[1]["name", "2-down"] == "(2[R])"
    assert typed_forms.MARKED.match("D 2 [(2[R])] <XY> River runs (3)")[2] == "XY"


def test_brackets_that_do_not_close_or_another_number_are_no_label():
    for mark in ("[(2[R)]", "[(2R])]", "[(2[[R]])]", "[(3[R])]"):
        assert "no mark of a clue" in taken([PLAIN, PLAIN], [f"D 2 {mark}\n"] * 2)[1], mark


def test_a_label_that_ends_anag_takes_the_word_off_the_head_of_its_clue():
    plain = []
    typed = PLAIN.replace("A 1 ", "A 1 anag. ")
    forms, why = taken([typed, PLAIN], ["A 1 [(1) anag.]\n"] * 2, plain)
    assert why is None and forms["name", "1-across"] == "(1) anag.", (forms, why)
    assert plain == [PLAIN, PLAIN], plain
    for label in ("31 anag.", "(31 anag.)", "(31) anag. *"):
        assert typed_forms.marks_off("D 31 anag. Cold dish (3)", {("name", "31-down"): label}) == "D 31 Cold dish (3)", label


def test_anag_stays_at_the_head_of_a_clue_whose_label_does_not_end_in_it():
    plain = []
    typed = PLAIN.replace("A 1 ", "A 1 anag. ")
    assert taken([typed, typed], ["A 1 [(1)]\n"] * 2, plain)[1] is None
    assert plain == [typed, typed], plain
    for label, line in ((None, "D 31 anag. Cold (3)"), ("(31) anag. (one short)", "D 31 anag. Cold (3)"),
                        ("31 anag.", "D 31 Anagram of a dish (3)"), ("31 anag.", "D 31 anag of a dish (3)")):
        assert typed_forms.marks_off(line, {("name", "31-down"): label}) == line, (label, line)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
