"""What a typed page's own words say of lights with no clue, and of a light named by the numbers at both its ends (made up)."""
import _path  # puts tools/ on sys.path

import file_typed_pages as typed
import unclued_counts

OTHER = "Six other unclued entries are of one kind. Solvers must relate 16 down and 17 across to these."
BLANK = ["16-down", "17-across", "1-across", "2-down", "9-across", "11-down", "20-across", "21-down"]


def test_lights_the_preamble_names_come_off_a_count_of_the_others():
    assert typed.miscounted_lights(OTHER, BLANK, "have no clue") is None and typed.accounts_for(OTHER, BLANK, BLANK)
    # a light more with no clue, which nothing said accounts for; and a count that is not of the others
    assert "7 lights" in typed.miscounted_lights(OTHER, [*BLANK, "30-down"], "have no clue")
    assert "8 lights" in typed.miscounted_lights(OTHER.replace("other ", ""), BLANK, "have no clue")


def test_the_unclued_entry_is_one_in_its_direction():
    said = "The unclued across entry is the author."
    assert unclued_counts.unclued_said(said) == (1, None)
    each = "Each segment I-XII contains one unclued thematic entry (rim to centre)"
    assert unclued_counts.unclued_said(each) == (12, None)
    assert unclued_counts.unclued_said("The unclued entries are authors.") == (None, unclued_counts.UNCOUNTED)
    assert unclued_counts.unclued_said("The unclued entry crosses two others, both unclued.") == (None, unclued_counts.UNCOUNTED)
    assert typed.accounts_for(said, ["5-across"], ["5-across", "5-down"])
    assert not typed.accounts_for(said, ["5-down"], ["5-across", "5-down"])
    assert not typed.accounts_for(said, ["5-across", "7-across"], ["5-across", "7-across"])


def test_a_light_named_by_the_numbers_at_both_its_ends():
    clues = {"1-across": ("(1-2) Old bird", "4"), "7-down": ("(4-32) Other", "5"), "8-down": ("(8-9-10) Chain", "5")}
    assert typed.both_ends(clues) == {"1-across": 2}

    def lights(last):
        return typed.printed_lights(["....", "####"], {(0, 0): 1, (0, 3): 2}, {"1-across"}, None, [], {"last": last})
    assert lights({"1-across": 2}) == ({"1-across": "1-across"}, [], None)
    assert lights({})[2] == "printed numbers no clue starts at: [2]"
    import puzzle_integrity
    entry = {"number": 1, "direction": "across", "length": 4, "position": {"x": 0, "y": 0}, "label": "1-2"}
    puzzle = {"squareLabels": [["1", "", "", "2"]], "dimensions": {"rows": 1, "cols": 4}, "bars": ["...."], "entries": [entry]}
    assert puzzle_integrity.page_numbers_fault(puzzle) is None
    assert "does not name: ['2']" in puzzle_integrity.page_numbers_fault({**puzzle, "entries": [{**entry, "label": "1-3"}]})


def test_two_whole_clues_share_a_phrase_on_a_page_with_unclued_lights():
    phrase = "Often to blame for loss of balance."

    def marked(*texts):
        puzzle = {"entries": [{"number": n, "direction": "down", "length": 5, "clue": {"text": t} if t else {"missing": True}}
                              for n, t in enumerate(texts, 1)]}
        typed.printed_repeats(puzzle, {}, {"opus": None, "sonnet": None})
        return ["printedRepeat" in e["clue"] for e in puzzle["entries"]]
    assert marked(phrase, "Now and then to blame for loss of balance, though its reverse is a scale.", None) == [True, True, False]
    assert marked(phrase, phrase + " Sailor drinks up", None) == [False] * 3  # the next line run on
    assert marked(phrase, "Lost tooth " + phrase, None) == [False] * 3


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
