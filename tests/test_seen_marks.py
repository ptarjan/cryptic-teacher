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


def taken(readers, looks):
    """(the forms, why held) of a page typed as `readers`, whose closer looks hold the .marks files `looks`."""
    with tempfile.TemporaryDirectory() as tmp:
        def folders(kind, texts, end):
            out = {}
            for k, text in enumerate(texts):
                out[f"{kind}{k}"] = Path(tmp, kind, str(k))
                out[f"{kind}{k}"].mkdir(parents=True)
                (out[f"{kind}{k}"] / f"listener-0{end}").write_text(text, encoding="utf-8")
            return out
        return typed_forms.taken(folders("r", readers, ".txt"), "listener-0", Path(tmp, "plain"),
                                 looks=folders("look", looks, ".marks"))[1:]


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


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
