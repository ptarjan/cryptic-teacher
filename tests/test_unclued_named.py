"""A preamble that names every blank light by number serves unclued_listed as one saying "unclued" does."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


JAGO = ("Something is happening in 42. Starting at 28dn, this part of the 18 22dn of the 41 7 10 35 goes via the "
        "42 22ac and 8, ending in 1ac where the 15dn 23 should be seen. The Chambers Dictionary (2011) is the primary "
        "reference.")


def lights(short):
    return {typed.light_id(k) for k in short.split()}


def test_names_every():
    assert typed.names_every(JAGO, lights("1A 7A 18A 22A 41A 42A 8D 10D 15D 22D 23D 28D 35D"))
    assert typed.names_every("The missing clues to 8, 31 and 18 across are three words.", lights("8A 18A 31A"))
    assert typed.names_every("The rows numbered 1 and 42 contain a phrase.", lights("1A 42A"))
    assert not typed.names_every("The rows numbered 1 and 42 contain a phrase.", lights("1A 41A"))
    assert not typed.names_every("The missing clues to 8 and 18 across are words.", lights("8D 18A"))
    assert not typed.names_every("There are 8 words and 18 letters.", lights("8A 18A"))
    assert not typed.names_every("The Chambers Dictionary (2011).", lights("20A 11A"))


def test_missing_clues_to():
    said = "The missing clues to 8, 31 and 18 across are three words."
    assert typed.accounts_for(said, lights("8A 18A 31A"), lights("1A 8A 18A 31A"))


def test_a_list_under_a_title_the_preamble_calls_unclued():
    said = ("Eight pseudonyms (unclued and all with something in common) have been chosen. Clues are in pairs. "
            "Pseudonyms: _Across:_ 1 (10), 11 (11). _Down:_ 5 (10), 6 (10, two words).")
    blank, grid = lights("1A 11A 5D 6D"), lights("1A 1D 5A 5D 6D 11A 12D")
    assert typed.accounts_for(said, blank, grid)
    assert not typed.accounts_for(said, blank | lights("12D"), grid)
    assert not typed.accounts_for(said.replace("unclued and", "well known and"), blank, grid)
    assert not typed.accounts_for(said.replace("Pseudonyms:", "Contestants:"), blank, grid)


def test_lights_named_beside_the_count():
    said = "Nineteen unclued lights are all of a kind, each of which might be described as the 39 27."
    blank, grid = lights("39D 27A 1A 4D"), lights("39D 27A 1A 4D 5A")
    looked = {"a": ({}, lights("39A 39D 27A 27D")), "b": ({}, True)}
    assert typed.named_apart([said] * 3, blank, grid, looked) == lights("39D 27A")
    quoted = 'Six unclued words require "11" treatment.'
    both = {"a": ({}, True), "b": ({}, True)}
    assert typed.named_apart([quoted] * 3, lights("11D 2A"), lights("11D 2A"), both) == lights("11D")
    assert not typed.named_apart([said] * 3, blank, grid, {**looked, "b": ({}, None)})  # one reader did not look
    assert not typed.named_apart([said] * 2 + [said.replace("39 27", "39 28")], blank, grid, looked)
    assert not typed.named_apart([said] * 3, blank, grid | lights("27D"), looked)  # which of the two is not said
    assert not typed.named_apart([said] * 3, blank - lights("27A"), grid, looked)  # it has a clue
    assert not typed.named_apart(["Nineteen unclued lights are all of a kind."] * 3, blank, grid, looked)


def test_count_with_words():
    assert typed.WORDS_COUNT.search("Rode about informally returning (5, two words)")[1] == "5"
    assert typed.WORDS_COUNT.search("Cover front and rear of naked one in this? (8,2 words)")[1] == "8"
    assert not typed.WORDS_COUNT.search("Cover front and rear (8,2)")


def test_counts_do_not_end_a_light_with_no_clue():
    import types
    import reconstruct_grid as rg
    fgl = types.SimpleNamespace(order=lambda k: k, blocked=lambda rows: False)
    counted = {"fit": {"rows": ["...", "r..", "b..", "..."]}}
    lit = {k: (cells[0], len(cells)) for k, cells in rg.light_cells(counted["fit"]["rows"]).items()}

    def judged(seen):
        entries = [{"number": n, "direction": d, "position": {"y": y, "x": x}, "length": length}
                   for (n, d), ((y, x), length) in lit.items()]
        return typed.judged_by_counts(fgl, [], counted, lambda grids: ({"entries": entries}, {"uncluedSeen": seen}, None))[2]
    assert judged([]) is None
    assert lit[1, "down"] == ((0, 0), 3)
    lit[1, "down"] = ((0, 0), 4)
    assert judged(["1-down"]) is None
    assert judged([]).startswith("held: the counts settle another grid")
    assert judged(["2-down"]).startswith("held: the counts settle another grid")


def test_entered_light_is_not_counted():
    said = "An anagram must be entered at 26 across; this name is associated with the five unclued entries."
    left = ["13-across", "19-across", "26-across", "47-across", "1-down", "12-down"]
    assert typed.miscounted_lights(said, left, "are left unclued") is None
    assert "26-across" in typed.counted_blank(said.replace("five", "six"), left)


def test_joined_pair_is_not_among_the_others():
    said = "They reveal a quotation by 16-17, which should allow the six other unclued entries to be deduced."
    six = ["18-across", "20-down", "22-down", "47-across", "49-across", "6-across"]
    assert typed.counted_blank(said, six + ["16-down", "17-across"]) == six
    assert typed.miscounted_lights(said, six + ["16-down", "17-across"], "have no clue") is None
    assert "17-across" in typed.counted_blank(said, six + ["17-down", "17-across"])
    assert "16-down" in typed.counted_blank(said.replace("other ", ""), six + ["16-down", "17-across"])
    assert not typed.JOINED_PAIR.search("In 1939-45 the bird (16-17) was 3-4 down.")


def test_page_with_one_list():
    puzzle = {"entries": [{"number": 1, "direction": "across", "clue": {}},
                          {"number": 1, "direction": "down", "clue": {"text": "A line of verse"}}]}
    said = "The names of the players will be revealed by entering the Down Clues."
    assert typed.silent_way(puzzle, [said, said], ["1-across"]) is None
    assert typed.silent_way(puzzle, [said, said])
    assert typed.silent_way(puzzle, [said], ["1-across"])
    assert typed.silent_way(puzzle, [said, said + " The Across Clues are normal."], ["1-across"])
    assert typed.silent_way(puzzle, [said, "The names will be revealed."], ["1-across"])


def test_lights_indicated_part_by_part():
    said = ("Four Ks (11, 8, 7 and 9) appear to represent a thematic object. Ten grid entries \u2014 the mixed ingredients "
            "of these four Ks \u2014 enter the diagram as groups of real words loosely indicated as follows: K1 (43 and 31) "
            "Carry marsupial too far K2 (17 and 24) Result of crossing border K3 (27 and 38) Made countless caricatures "
            "K4 (28, 49, 33a and 41) In a frenzy, beat some egg with long pin K5 (two words) is given by the lettered cells.")
    blank = lights("43A 31A 17A 24D 27D 38A 28A 49A 33A 41A")
    grid = blank | lights("1A 17D 24A 33D")
    assert typed.accounts_for(said, blank, grid)
    assert not typed.accounts_for(said, blank - lights("41A"), grid)
    assert not typed.accounts_for(said, blank | lights("1A"), grid)
    assert not typed.accounts_for(said.replace("Ten grid entries", "Nine grid entries"), blank, grid)
    assert not typed.accounts_for(said.replace("indicated as follows", "shown below"), blank, grid)
    assert not typed.accounts_for(said.replace("K3 (27 and 38)", "K3"), blank, grid)
    assert not typed.accounts_for(said, blank | lights("24A"), grid)  # 24 is then either of two lights


def test_entries_without_clues():
    assert typed.SAYS_UNCLUED.search("Nine entries without explicit clues could be the result of 5 Down.")
    assert not typed.SAYS_UNCLUED.search("Some entries are made without clue numbers.")


if __name__ == "__main__":
    _calls.run(globals())
