"""EDGE_GOES_ON: edge_laid keeps a clue whole when it already goes on with the longer line's words, each a misread letter off the clue's
own ("couid spoul" for "could spoil", telegraph-9261's 21 down): the readers' misreads were laid before the clue's right words and the page
was held for words the print never had. A clue that lacks the words, or holds others, is still laid."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

# The cut line "Weather conditions c" (window edge), whole in a wider window with the readers' misreads.
PAIRS = [(["weather", "conditions", "c"], ["couid", "spoul"])] * 3


def test_misread_tail_not_laid_again():
    whole = "Weather conditions could spoil this fabled bird's mating plans"
    assert fa.edge_laid(whole, PAIRS) == whole


def test_missing_tail_still_laid():
    assert fa.edge_laid("Weather conditions this fabled bird's mating plans", PAIRS) \
        == "Weather conditions couid spoul this fabled bird's mating plans"
    other = "Weather conditions might ruin this fabled bird's mating plans"
    assert fa.edge_laid(other, PAIRS) == "Weather conditions couid spoul might ruin this fabled bird's mating plans"


def test_short_words_exact():
    pairs = [(["it", "was", "t"], ["the", "end"])] * 2
    assert fa.edge_laid("It was she end of it", pairs) == "It was the end she end of it", "a short word a letter off is another word"


def test_flag_off_is_old_rule():
    fa.EDGE_GOES_ON = False
    try:
        assert fa.edge_laid("Weather conditions could spoil this fabled bird's", PAIRS) \
            == "Weather conditions couid spoul could spoil this fabled bird's"
    finally:
        fa.EDGE_GOES_ON = True


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("ok")
