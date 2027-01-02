"""A dash the press dropped: a blank gap one blind reading notes, and the dash the newspaper article's own text has there (made-up clues)."""
import _path  # puts tools/ on sys.path

import _calls
import file_typed_pages as typed

WORDS = "Small bird {?} converted into green money"
BARE = "Small bird converted into green money"
DASHED = "Small bird \u2014 converted into green money"
ARTICLE = "7 Old house (5)\n8 Small bird \u2014 con\nverted into green money (4,3)\n9 Tall tree (3)\n"


def dashes(article, look=WORDS, reader=BARE, **more):
    return typed.unprinted_dashes({"a": {"8-down": (reader, "4,3")}, **more}, {"b": {"8-down": (look, "4,3")}}, article)


def test_a_gap_with_the_articles_dash_is_a_printed_dash():
    for article in (ARTICLE, ARTICLE.replace("\u2014", "--"), ARTICLE.replace("bird", "hird"), ARTICLE.replace("bird", "birul"), ARTICLE.replace("Small bird \u2014", "Small bird\n\u2014")):
        filled, sure = dashes(article)
        assert filled == {"8-down": {WORDS: DASHED}} and sure["8-down"][:2] == (DASHED, "4,3"), article


def test_no_dash_in_the_article_leaves_the_gap_unread():
    for article in ("", ARTICLE.replace("\u2014 ", ""), ARTICLE.replace("\u2014", "-"), ARTICLE.replace("\u2014", ",")):
        assert dashes(article) == ({}, {}), article


def test_a_dash_at_another_place_says_nothing():
    for article in ("Small \u2014 bird converted into green money", "Small bird converted \u2014 into green money",
                    "Large bird \u2014 flew over some other garden", "Small bird converted into green money \u2014"):
        assert dashes(article) == ({}, {}), article


def test_the_gap_must_be_blank():
    assert dashes(ARTICLE, reader="Small bird was converted into green money") == ({}, {})     # a lost word, not a sign
    assert dashes(ARTICLE, reader=WORDS) == ({}, {})                                         # nobody read on across it
    assert dashes(ARTICLE, reader="Small bird, converted into green money") == ({}, {})        # another mark
    assert dashes(ARTICLE, look="Small bi{?} converted into green money") == ({}, {})          # inside a word
    assert dashes(ARTICLE, look="Small bird {?} converted into gr{?} money") == ({}, {})


def test_each_gap_of_a_clue_needs_its_own_dash():
    look, reader = "Small bird {?} converted into green {?} money", BARE
    assert dashes(ARTICLE, look=look) == ({}, {})
    filled, _ = dashes(ARTICLE.replace("green", "green \u2014"), look=look)
    assert filled == {"8-down": {look: "Small bird \u2014 converted into green \u2014 money"}}


def test_readers_who_differ_elsewhere_are_left_to_the_vote():
    filled, sure = dashes(ARTICLE, reader="Small bird converted into green money;")
    assert filled and not sure


if __name__ == "__main__":
    _calls.run(globals())
