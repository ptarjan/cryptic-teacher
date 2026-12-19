"""WEAK_SUSPECT: a clue whose text holds a word no print has ("fgure") is a weak light even where the variant readings confirmed it
(RapidOCR's two readers share a misread), so the image reader is asked of it; a clean confirmed clue stays settled."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

LAID = {"1-across": ("An important fgure in part of Upper Siam", "4", None), "2-across": ("An important figure in part of Upper Siam", "4", None)}
LENGTHS = {"1-across": 4, "2-across": 4}


def test_suspect_word_is_weak_though_confirmed():
    weak = fa.weak_lights({}, LAID, set(), LENGTHS, confirmed=("1-across", "2-across"))
    assert weak == {"1-across"}


def test_flag_off_is_old_rule():
    fa.WEAK_SUSPECT = False
    try:
        assert fa.weak_lights({}, LAID, set(), LENGTHS, confirmed=("1-across", "2-across")) == set()
    finally:
        fa.WEAK_SUSPECT = True


if __name__ == "__main__":
    test_suspect_word_is_weak_though_confirmed()
    test_flag_off_is_old_rule()
    print("ok")
