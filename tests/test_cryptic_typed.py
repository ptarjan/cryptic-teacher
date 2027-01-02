"""file_typed_pages.cryptic_typed and english_beside: which of a Canberra Times page's cryptics was typed."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed

WORDS = ("Discipline required", "Ancient mariner", "Bitter complaint", "Curious lantern", "Drunken sailor", "Elegant furniture")


def lists(name):
    """The typed clues of puzzle `name`, and its two printed lists."""
    clues = {f"{n}-{way}": (f"{words} of {name} {way}", "5") for way in ("across", "down") for n, words in enumerate(WORDS, 1)}
    printed = "\n".join(f"{way.upper()}\n" + "\n".join(f"{k.split('-')[0]} {t} ({n})" for k, (t, n) in clues.items() if k.endswith(way))
                        for way in ("across", "down"))
    return clues, printed


def page(*heads):
    return "\n".join(f"{head}\n{lists(name)[1]}" for head, name in heads)


BOTH = page(("Australian cryptic 179", "wattle"), ("English cryptic 931", "bluebell"))


def test_the_heading_is_the_one_over_the_typed_clues():
    assert typed.cryptic_typed(BOTH, "", [lists("wattle")[0]])[0] == "australian"
    what, text = typed.cryptic_typed(BOTH, "", [lists("bluebell")[0]])
    assert what == "cryptic" and "bluebell" in text and "wattle" not in text


def test_a_page_naming_no_australian_is_left_as_it_was():
    for ocr in (page(("English cryptic 931", "bluebell")), page(("Cryptic 931", "bluebell"), ("Quick 920", "wattle"))):
        assert typed.cryptic_typed(ocr, "", [lists("bluebell")[0]]) == (None, ocr)


def test_the_article_title_alone_may_say_australian():
    ocr = page(("Aostrallan cryptic 300", "wattle"))
    assert typed.cryptic_typed(ocr, "Australian cryptic 300 - Trove", [lists("wattle")[0]])[0] == "australian"


def test_clues_on_neither_or_both_tell_nothing():
    assert typed.cryptic_typed(BOTH, "", [lists("heather")[0]])[0] == ""
    assert typed.cryptic_typed(BOTH, "", [lists("wattle")[0], lists("bluebell")[0]])[0] == ""
    assert typed.cryptic_typed(BOTH, "", [])[0] == ""


def test_clues_the_article_lacks_are_of_the_puzzle_beside_it():
    ocr = page(("English cryptic 1525", "bluebell"))
    assert typed.cryptic_typed(ocr, "", [lists("heather")[0]]) == ("other", ocr)
    few = dict(list(lists("heather")[0].items())[:5])
    assert typed.cryptic_typed(ocr, "", [few]) == (None, ocr)


def beside(stems, heading="australian", filed=(), editions=None):
    return typed.english_beside(stems, editions or dict.fromkeys(stems, "1"), lambda stem: heading, set(filed))


def test_the_english_one_takes_the_plain_id_of_a_typed_australian():
    both = ["canberra-5-english", "canberra-5", "canberra-6"]
    assert beside(both) == ({"canberra-5": "canberra-5-english"}, {})
    assert beside(both, heading="other") == beside(both)
    assert beside(["canberra-5", "canberra-6"]) == ({}, {})


def test_the_english_one_is_held_where_the_plain_id_is_not_free():
    both = ["canberra-5-english", "canberra-5"]
    for more, why in (({"heading": "cryptic"}, "not its Australian"), ({"heading": ""}, "does not show"), ({"heading": None}, "does not show"),
                      ({"filed": ["canberra-5"]}, "already on the site"),
                      ({"editions": {"canberra-5-english": "1", "canberra-5": "2"}}, "one article"),
                      ({"editions": {"canberra-5": "2"}}, "one article")):
        ids, held = beside(both, **more)
        assert not ids and list(held) == both[:1] and why in held[both[0]], why
    ids, held = beside(both[:1])
    assert not ids and "no typing of canberra-5" in held[both[0]]


if __name__ == "__main__":
    _calls.run(globals())
