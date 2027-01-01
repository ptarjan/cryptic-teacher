import _path  # puts tools/ on sys.path
import ocr_clues


def test_three_spaced_asterisks_are_the_setters_blank():
    for clue in ("German version of two * * * characters", "* * *'s number in danger points", "K part 1 for * * * could be\u2026",
                 "Village food permitted for * * *"):
        assert ocr_clues.clean(clue) == clue


def test_other_asterisks_are_specks():
    assert ocr_clues.clean("Village food * permitted *") == "Village food permitted"
    assert ocr_clues.clean("Village food ** permitted") == "Village food permitted"


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
