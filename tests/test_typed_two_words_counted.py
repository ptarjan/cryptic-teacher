"""A page whose down lights are what two clued words have in common, each word with its own count, and whose across lights
make a text and have no clue (made up, over Listener 1210's rule)."""
import _calls
import _path  # puts tools/ on sys.path

import enumeration
import file_archive_org_puzzles as fa
import file_typed_pages as typed
import source_rows

RULE = source_rows.counts_altered("listener-1210", "For each down light, clues are given to two words, the light being the "
                                  "G.C.S. of these two words")


def test_the_lights_one_way_make_a_text():
    said, lights = "4. Across lights: These, in order, form a proverb.", {"1-across", "3-across", "1-down", "2-down"}
    across = {"1-across", "3-across"}
    assert typed.ordered_way(said, lights, across) and typed.accounts_for(said, across, lights)
    # one of them clued, a down light with no clue, or a page that does not say it
    assert not typed.ordered_way(said, lights, {"1-across"})
    assert not typed.ordered_way(said, lights, across | {"1-down"})
    assert not typed.ordered_way("Across lights: these are cars.", lights, across)


def test_the_words_of_one_way_share_a_link_and_no_clue():
    """times-1798: under ACROSS stands only "All the words are associated with the word "green."."""
    said, lights = 'All the words are associated with the word "green."', {"1-across", "r3c1-across", "1-down", "2-down"}
    across = {"1-across", "r3c1-across"}
    assert typed.linked_way(said, lights, across) and typed.accounts_for(said, across, lights)
    # an across light with a clue, a down light with none, a grid all of whose lights want a clue, or other words
    assert not typed.linked_way(said, lights, {"1-across"})
    assert not typed.linked_way(said, lights, across | {"1-down"})
    assert not typed.linked_way(said, across, across)
    assert not typed.linked_way("Not all the words are associated with green.", lights, across)
    assert not typed.linked_way("Some of the words are associated with green.", lights, across)


def test_two_words_each_with_its_count():
    clue = {"text": "athlete (7); agree (5).", "pairedCount": True}
    assert enumeration.word_by_word(clue, {3}) == (7, 5)
    assert enumeration.disagrees(clue, {3}) is None and not enumeration.unsplit(clue, {3})
    # a light longer than either word, a clue no step marked, and one that is not two whole parts with a count each
    assert enumeration.word_by_word(clue, {6}) == () and enumeration.disagrees(clue, {6}) == "5"
    assert enumeration.word_by_word({"text": clue["text"]}, {3}) == ()
    assert enumeration.disagrees({"text": clue["text"]}, {3}) == "5"
    for text in ("athlete; agree (5).", "athlete (7); (5).", "athlete (7); agree (5); run (3).", "athlete (7) agree (5)."):
        assert enumeration.word_by_word({"text": text, "pairedCount": True}, {3}) == ()


def page(pid, **clue):
    return {"id": pid, "preamble": RULE["words"], "dimensions": {"rows": 3, "cols": 1}, "entries": [
        {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}, "group": ["1-down"],
         "clue": {"text": "athlete (7); agree (5).", **clue}}]}


def test_only_a_page_whose_rule_says_so_keeps_them():
    mine, other = page("listener-1210"), page("listener-9999")
    for p in (mine, other):
        typed.words_marked(p)
    assert mine["entries"][0]["clue"].get("pairedCount") and "pairedCount" not in other["entries"][0]["clue"]
    assert fa.faults(mine) == {}
    assert "does not fill" in fa.faults(page("listener-9999", pairedCount=True))["1-down"]


if __name__ == "__main__":
    _calls.run(globals())
