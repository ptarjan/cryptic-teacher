"""A typed page the picture's edge clips, and the looks that clear it (file_typed_pages.uncut)."""
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_held_copies as held_copies
import file_typed_pages as ft


TYPED = "A 1 Whole clue here (5)\nD 2 Eat up, gi (4)\nCUT D 2\n"
WHOLE = "D 2 Eat up, girl (4)\n"


def refused(typings, looks):
    """Why each typed file is refused once uncut() has seen the looks, and the first file's clues."""
    with tempfile.TemporaryDirectory() as tmp:
        def laid(kind, texts):
            out = {}
            for k, text in enumerate(texts):
                (folder := Path(tmp) / kind / str(k)).mkdir(parents=True)
                (folder / "x-1.txt").write_text(text, encoding="utf-8")
                out[str(k)] = folder
            return out
        now = ft.uncut(laid("typed", typings), laid("looks", looks), "x-1", Path(tmp) / "uncut")
        read = [held_copies.typed_clues([folder / "x-1.txt"]) for folder in now.values()]
        return [bool(clues is None) for clues, _ in read], read[0][0]


def test_two_looks_that_agree_clear_a_clipped_clue_and_its_clipped_words_go():
    assert refused([TYPED], [WHOLE, WHOLE]) == ([False], {"1-across": ("Whole clue here", "5")})


def test_every_clue_called_cut_needs_its_two_looks():
    for looks in ([], [WHOLE], [WHOLE, "D 2 Eat up, {?} (4)\n"], [WHOLE, "D 2 Eat up, girl\n"], [WHOLE, "D 2 Eat up, girl (5)\n"],
                  [WHOLE, WHOLE, "D 2 Eat up, girls (4)\n"], [WHOLE, WHOLE + "CUT D 2\n"]):
        assert refused([TYPED], looks)[0] == [True], looks
    assert refused([TYPED + "CUT D 3\n"], [WHOLE, WHOLE])[0] == [True]


def test_a_cut_line_that_names_no_clue_is_never_cleared():
    for line in ("CUT", "CUT right edge", "CUT D 2 and below"):
        assert refused([TYPED + line + "\n"], [WHOLE, WHOLE])[0] == [True], line


def test_a_typing_that_read_the_clue_whole_and_otherwise_keeps_the_refusal():
    assert refused([TYPED, "D 2 Eat up, grl (4)\n"], [WHOLE, WHOLE])[0] == [True, False]
    assert refused([TYPED, WHOLE], [WHOLE, WHOLE])[0] == [False, False]


def test_a_clue_called_cut_by_a_dropped_reader_wants_two_others_who_read_it():
    read, other = {"2-down": ("Eat up, girl", "4")}, {"2-down": ("Eat up, girls", "4")}
    cut = {"sonnet": {"2-down"}}
    held = lambda *args: bool(ft.cut_unseen(*args))
    assert held(cut, {"opus": read}, {})  # one reader alone, who may have filled it in
    assert held(cut, {"opus": read}, {"look": other}) and held(cut, {"opus": read}, {"look": {"2-down": ("Eat up, {?}", "4")}})
    assert not held(cut, {"opus": read}, {"look": read}) and not held(cut, {"opus": read, "fable": read}, {})
    assert not held(cut, {"opus": read}, {}, {"2-down"})  # its damage is told
    assert held({"sonnet": None}, {"opus": read}, {"look": read}) and not held({"sonnet": None}, {"opus": read, "fable": read}, {})
    assert not held({}, {"opus": read}, {})


if __name__ == "__main__":
    _calls.run(globals())
