"""Rules of 30 December for clue words printed on several lights, linked clues and running text (file_typed_pages, typed_forms)."""
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import typed_forms


def page(*lights):
    return {"entries": [{"number": n, "direction": "across", "clue": {"text": "Title", "enumeration": "12"}} for n in lights]}


def marked(puzzle):
    return [bool(e["clue"].get("printedTwice")) for e in puzzle["entries"]]


def test_two_models_typing_the_words_at_each_number_mark_them():
    both = {"19-across": ("Title", "12"), "54-across": ("Title", "12")}
    puzzle = page(19, 54)
    typed.printed_twice(puzzle, {"opus": both, "sonnet56marks": dict(both)})
    assert marked(puzzle) == [True, True]


def test_one_model_or_an_unlike_reading_marks_nothing():
    both = {"19-across": ("Title", "12"), "54-across": ("Title", "12")}
    one = {"19-across": ("Title", "12")}
    for typings in ({"opus": both}, {"opus": both, "opus-1227b": both}, {"opus": both, "sonnet": one},
                    {"opus": one, "sonnet": {"54-across": ("Title", "12")}}, {"scan": both, "ocr": both}):
        puzzle = page(19, 54)
        typed.printed_twice(puzzle, typings)
        assert marked(puzzle) == [False, False], typings


def linked(clues, own, cells):
    laid = {k: {"text": text, "enumeration": count} for k, (text, count) in clues.items()}
    typed.label_tails(laid, own, clues, cells)
    return laid


def test_a_pointer_back_at_the_head_is_no_word_of_the_tail():
    cells = {"22-across": 5, "14-across": 3, "14-down": 6, "36-down": 4}
    clues = {"22-across": ("(22, 14, 36D) A long story", ""), "14-down": ("Another", "")}
    own = {"22-across": {"text": "A long story"}, "14-across": {}, "36-down": {"text": "See 22A."}}
    laid = linked(clues, own, cells)
    assert laid["22-across"]["group"] == ["22-across", "14-across", "36-down"], laid
    assert laid["14-across"]["text"] == "See 22A.", laid
    laid = linked(clues, {**own, "36-down": {"text": "Words of its own"}}, cells)
    assert "group" not in laid["22-across"] and "14-across" not in laid, laid


def test_a_label_with_a_count_for_each_light():
    cells = {"1-across": 5, "33-across": 8}
    laid = linked({"1-across": ("(1, 33) Two men", "7;7")}, {}, cells)
    assert laid["1-across"]["group"] == ["1-across", "33-across"] and laid["33-across"]["text"] == "See 1A.", laid
    for text, count in (("(1, 33) Two men", "7,7"), ("(1, 33) Two men", "7;7;3"), ("Two men", "7;7")):
        laid = linked({"1-across": (text, count)}, {}, cells)
        assert "33-across" not in laid, (text, count)
    laid = linked({"1-across": ("(1, 33) Two men", "7;7")}, {"33-across": {"text": "Words of its own"}}, cells)
    assert "33-across" not in laid, laid


def joined(*texts):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, text in zip(("opus", "sonnet"), texts, strict=True):
            (tmp / name).mkdir()
            (tmp / name / "p-1.loose").write_text(text)
        side = {n: tmp / n for n in ("opus", "sonnet")}
        out, _ = typed_forms.rejoined([side, {}], "p-1", tmp / "out")
        return out == side, typed.loose_lines(out, {}, "p-1")


def test_running_text_is_compared_joined():
    one = "## running text\n= 21D 20D / As our _Messidor_ is 14D, / ‘3U 5D . . . / 6U’ and then\n"
    lines = "## running text\n= 21D 20D\n= As our _Messidor_ is 14D,\n= '3U 5D . . .\n= 6U' and\n= then\n"
    kept, (got, why) = joined(one, lines)
    assert not kept and why is None and len(got) == 1, why
    text = got[0]["clue"]["text"]
    assert "/" not in text and "_" not in text, text
    assert [text[at:].split()[0] for at in got[0]["clue"]["breaks"]] == ["As", "'3U", "6U'"], got


def test_running_text_with_other_words_is_held():
    kept, (_, why) = joined("## running text\n= 21D 20D / As our 14D\n", "## running text\n= 21D 20D\n= As our 14D\n= *36D. Two words\n")
    assert kept and why
    kept, _ = joined("## running text\n= yes / no\n= so\n", "## running text\n= yes / no so\n")
    assert kept
    kept, _ = joined("## running text\n= [1] yes\n= so\n", "## running text\n= [1] yes so\n")
    assert kept


if __name__ == "__main__":
    _calls.run(globals())
