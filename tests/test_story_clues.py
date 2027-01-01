"""story_clues: a page whose story cites its lights by number is held to its grid, way letters, diagonals and all (plain
script)."""
import _calls
import _path  # puts tools/ on sys.path
import story_clues


ROWS = [".....", ".#.#.", ".....", ".#.#.", "....."]
AT = {(0, 0): 1, (0, 2): 2, (0, 4): 3, (2, 0): 4, (4, 0): 5}
STORY = "Six 1A (5) met a 1D (5) by the 2 (5), and 3U (5) ran. Then 4B (5) sang of 5 (5)."


def read(text, other=None, note=None):
    return story_clues.read([text, other or text], [ROWS, ROWS], [AT, AT], note=note)


def test_way_letters_turn_the_light():
    found, why = read("B = Back : U = Up. " + STORY)
    assert why is None, why
    assert found["turned"] == {"3-down", "4-across"}, found
    assert found["preamble"] == "B = Back : U = Up." and found["story"] == STORY, found


def test_two_way_letters_and_a_count_for_each_word():
    """The Listener No 2586: "Where haven't you 8AR yet?", "8DU, lettuce and egg", "11U (2, 2, 3) please"."""
    found, why = read(STORY.replace("1A (5)", "1AR (2, 3)").replace("1D (5)", "1DU"))
    assert why is None, why
    assert found["turned"] == {"1-across", "1-down", "3-down", "4-across"}, found
    assert "cites do not fit" in read(STORY.replace("1A (5)", "1A (2, 2)"))[1]


def test_ways_spelled_out_are_held_to_the_grid():
    """Daily Telegraph 3,151: "For 13 across (8) to-day ...", "6 down reversed (2, 3)"."""
    lengths = {"1-across": 5, "6-down": 5, "26-across": 9}
    said = "Who shall 1 across (5) us? Shall we 6 down reversed (2, 3)? The Genevan 26 across (9) of Nations."
    assert story_clues.spelled_misfit(said, lengths) is None
    assert "'1 across (4)' (5 squares)" in story_clues.spelled_misfit(said.replace("1 across (5)", "1 across (4)"), lengths)
    assert "no such light" in story_clues.spelled_misfit(said.replace("6 down", "7 down"), lengths)
    assert "no cite of 6-down" in story_clues.spelled_misfit(said.replace("6 down", "it"), lengths)
    wrong = said.replace("26 across (9)", "26 across (8)")
    assert "26 across (8)" in story_clues.spelled_misfit(wrong, lengths)
    assert story_clues.spelled_misfit(wrong, lengths, "“26 across (8)” should read “26 across (9)”.") is None


def test_a_keyed_anagram_mark_is_no_part_of_the_number():
    """The Listener No 618: "X = anagram." is said, and "4X" is light 4, its letters jumbled."""
    found, why = read("X = anagram. " + STORY.replace("5 (5)", "5X (5)"))
    assert why is None, why
    assert found["preamble"] == "X = anagram." and "5X (5)" in found["story"], found


def test_r_turns_an_across_light_and_may_stand_after_the_way():
    """The Listener No 864: "11R", "23acRs", "33dnR"."""
    for cite in ("4AR", "4acR", "4R"):
        found, why = read(STORY.replace("4B", cite))
        assert why is None, why
        assert "4-across" in found["turned"], (cite, found)


def test_a_bare_number_is_the_light_not_spelt_out_with_the_other_way():
    """The Listener No 864: "27-28" is 27 across, the page writing "27dn" for the other."""
    text = STORY.replace("1A (5)", "1 (5)").replace("1D (5)", "1dn (5)")
    found, why = read(text)
    assert why is None, why
    assert "two lights at 1" in read(text.replace("1dn", "1D"))[1]


def test_a_misprint_row_may_name_the_light_a_bare_number_leaves_open():
    """The Listener No 836: "she 35 up" where two lights start at 35."""
    note = "The paper left out a letter: “1 (5)” should read “1A (5)”."
    assert read(STORY.replace("1A (5)", "1 (5)"), note=note)[1] is None


def test_a_light_cited_both_ways_goes_forwards():
    assert read(STORY + " And 3D (5) ran home.")[0]["turned"] == {"4-across"}


def test_a_bare_number_two_lights_start_at_is_held():
    assert "two lights at 1" in read(STORY.replace("1A", "1"))[1]


def test_a_light_of_one_square_may_be_cited_with_its_way():
    """The Listener No 276: 34 stands inside an across light, a bar above it and one below, and the verse cites 34D."""
    at = {**{cell: n + (n > 3) for cell, n in AT.items()}, (0, 3): 4}  # 4 is inside 1 across, over a block
    def with_lone(cite):
        text = STORY.replace("4B", "5B").replace("of 5 (5)", "of 6 (5)") + f" O {cite}!"
        return story_clues.read([text] * 2, [ROWS] * 2, [at] * 2)
    assert with_lone("4D")[1] is None and with_lone("4")[1] is None, with_lone("4D")
    assert "no light at 4" in with_lone("4A")[1]
    assert "(1 squares)" in with_lone("4D (2)")[1]


def test_a_count_that_is_not_the_lights_is_held():
    assert "cites do not fit" in read(STORY.replace("2 (5)", "2 (4)"))[1]


def test_letters_every_answer_lacks_are_counted():
    lacking = "The answers, as written, all lack three consecutive letters. " + STORY.replace("(5)", "(8)")
    assert read(lacking)[1] is None
    assert read(STORY.replace("(5)", "(8)"))[1]


def test_readers_may_space_the_words_but_not_change_them():
    assert read(STORY, STORY.replace("4B (5)", "4 B(5)"))[1] is None
    assert "differ in their words" in read(STORY, STORY.replace("sang", "sank"))[1]


def test_one_uncited_light_is_told_and_two_are_held():
    assert read(STORY.replace("5 (5)", "it"))[0]["uncited"] == ["5 across"]
    assert "no cite of" in read(STORY.replace("5 (5)", "it").replace("4B (5)", "she"))[1]


def test_uncited_lights_the_page_counts_as_unclued_are_no_slip():
    """The Listener No 2586: "The 23 unclued lights are names of Scottish islands", 21 with no number and two numbered."""
    text = STORY.replace("5 (5)", "it").replace("4B (5)", "she")
    found, why = read("The 2 unclued lights are islands. " + text)
    assert why is None and found["uncited"] == [], (found, why)
    assert found["preamble"] == "The 2 unclued lights are islands." and found["story"] == text, found
    assert "no cite of" in read("The 3 unclued lights are islands. " + text)[1]


def test_the_page_may_spell_its_count_of_unclued_lights():
    """The Listener No 2085: "The twenty-five unclued lights are names of Scottish hills"."""
    text = STORY.replace("5 (5)", "it").replace("4B (5)", "she")
    assert read("The two unclued lights are hills. " + text)[1] is None
    assert "no cite of" in read("The twenty-two unclued lights are hills. " + text)[1]


def test_one_count_may_stand_after_two_lights():
    """The Listener No 2085: "a holiday home at 34U, 44U(4)", two lights of two squares, and "5D, 39D (4)"."""
    text = STORY.replace("5 (5)", "5A")
    found, why = read(text.replace("1A (5) met a 1D (5)", "1A, 1D (10)"))
    assert why is None, why
    assert "cites do not fit" in read(text.replace("1A (5) met a 1D (5)", "1A, 1D (9)"))[1]
    assert "cites do not fit" in read(text.replace("1A (5) met a 1D (5)", "1A and 1D (10)"))[1]


def test_a_way_letter_takes_the_ending_of_its_word():
    """The Listener No 865: "she 41Dd him"."""
    assert story_clues.cites("she 41Dd him")[0][0] == [(41, "down", False)]
    assert story_clues.cites("two 9Ds.")[0][0] == [(9, "down", False)]


def test_a_key_may_shorten_the_anagram():
    """The Listener No 865: "(A = Across: U = Up: X = anag. of)"."""
    assert story_clues.split("(A = Across: U = Up: X = anag. of) The 1A sat.")[1] == "The 1A sat."


def test_diagonals_may_be_listed_under_their_own_heading():
    """The Listener No 865: "DIAGONALS ... ‘1-60 12-56’"."""
    assert story_clues.headed_slants("DIAGONALS He would have done it, and ‘ 1-60 12-56 ’ (2 words).") == [(1, 60), (12, 56)]
    assert story_clues.headed_slants("He read ‘1-60’.") == []


def test_a_page_that_cites_few_lights_is_no_story():
    assert read("See 1A and nothing else.") is None


def test_a_cite_the_paper_misprinted_is_read_as_its_note_says():
    note = "The paper printed a wrong number in one clue: \u201c9 Dn.\u201d should read \u201c3 Dn.\u201d."
    starts = {3: {"down": 5}}
    assert story_clues.mended("ran (9 Dn.) home (29 Dn.)", note, starts) == "ran (3 Dn.) home (29 Dn.)"
    assert story_clues.cites("(3 Dn.)")[0][0] == [(3, "down", False)]
    assert story_clues.mended("ran (3 Dn.)", "\u201c3 Dn.\u201d should read \u201c9 Dn.\u201d", starts) == "ran (3 Dn.)"


def test_a_story_of_blanks_is_held_to_the_list_of_its_missing_words():
    """The Listener No 135: a diary with ". . ." for each word, and "Missing words are in following order: 13, 14, 23 Ac., ...",
    "30 rev. 42" and "12 22 18" each one blank of several lights."""
    def why(order, lines=("A . . . met . . ., a . . . of . . .", "Then . . . slept.")):
        return story_clues.blanks(f"A diary. Missing words are in following order: {order}.", lines, ROWS, AT)
    good = "2, 1 Ac., 5 rev. 3, 4 Anag., 1 Dn"
    assert why(good) == ""
    assert story_clues.blanks("Missing words are in italics.", ["A . . ."], ROWS, AT) is None
    assert why(good, ["A . . . only."]) == "1 blanks and 5 missing words listed"
    assert why(good.replace("1 Ac.", "1")) == "1 is two lights"
    assert why(good.replace("2,", "2 Ac.,")) == "2 Ac is no light"
    assert why(good.replace("2,", "9,")) == "9 is no light"
    assert why(good.replace("2,", "3,")) == "3-down listed twice"
    assert why(good.replace("5 rev. 3", "5")) == "3-down not listed"
    assert why(good.replace("4 Anag.", "4 Anag. and")) == "'4 Anag. and' is no list of lights"
    # a light of two squares may be left out, one of three may not, numbered or not
    short = "Missing words are in following order: 1 Dn., 2."
    assert story_clues.blanks(short, [". . . and . . ."], ["..", "..", ".."], {(0, 0): 1, (0, 1): 2}) == ""
    wide = ["...", "...", "..."]
    at = {(0, 0): 1, (0, 1): 2, (0, 2): 3}
    assert story_clues.blanks(short, [". . . and . . ."], wide, at) == "a light starts at (1, 0), which prints no number"


def test_lettered_lines_are_held_to_the_letters_beside_the_numbers():
    """The Listener No 214: "X=Diagonal", "7cj" printed in a square for clues c and j, and a broken figure before a 7."""
    letters = {1: "ab", 2: "a", 3: "ab", 4: "b", 5: "a"}
    lines = [("a", "A T1A met X1 by ?2D; A5A and 3U"), ("b", "So 3U a 4B of 1D.")]

    def held(lines=lines, letters=letters, rows=["....."] * 5):
        return story_clues.ruled(lines, rows, AT, letters)
    texts, aslant = held()
    assert texts == ["A T1A met X1 by 2D; A5A and 3U", lines[1][1]], texts
    assert aslant == {"X1": [(k, k) for k in range(5)]}, aslant
    assert held([("a", lines[0][1].replace("X1", "X3")), lines[1]])[1] == {"X3": [(k, 4 - k) for k in range(5)]}
    assert "X2" in held([("a", lines[0][1].replace("X1", "X2")), lines[1]])
    assert "X1" in held(rows=ROWS)
    assert "line b does not cite" in held([lines[0], ("b", "So 3U of 1D.")])
    assert "no line's letter" in held(letters={**letters, 4: "bq"})
    assert "print no line's letter" in held(letters={**letters, 4: ""}, lines=lines)
    # a "?" that more figures than one would fit, and one that none does
    both = {1: "ab", 2: "a", 3: "ab", 4: "b", 5: "a", 12: "", 22: ""}
    at = {**AT, (1, 0): 12, (1, 2): 22}
    assert "two ways" in story_clues.ruled([("a", "1A X1 2D ?2D 5A 3U"), lines[1]], ["....."] * 5, at, both)
    assert "line a does not cite" in held([("a", "1A X1 ?7D 5A 3U 2D"), lines[1]])


def test_a_table_names_the_line_each_light_is_in():
    """The Listener No 192: "1. g." under ACROSS, the rhyme's "34**U" with its footnote, and "27-14-28A"."""
    table = {"rows": [["ACROSS", "", "DOWN"], ["1. a.", "5. b.", "1. b."], ["4. b.", "", "2. a."], ["", "", "3. b."]]}
    where = story_clues.reference(table)
    assert where == {(1, "across"): "a", (4, "across"): "b", (5, "across"): "b", (1, "down"): "b", (2, "down"): "a", (3, "down"): "b"}
    assert story_clues.reference({"rows": [["T", "H"], ["E", "W"]]}) is None
    assert story_clues.reference({"rows": [["1. a.", "2. b."]]}) is None, "a cell under no heading"
    lines = [("a", "The 1A of 2*U"), ("b", "So 4-5B, 1D and 3D")]
    rows, head = ["....."] * 5, "* Last letter missing."
    held = lambda lines=lines, where=where, head=head: story_clues.referred(lines, where, ROWS, AT, head)
    assert held() == ["The 1A of 2U", "So 4B-5B, 1D and 3D"], held()
    assert "what * is" in held(head="** Two letters transposed.")
    assert "line a and the reference table differ on 2 down" in held([("a", "The 1A"), lines[1]])
    assert "differ on 2 down" in held([lines[0], ("b", lines[1][1] + " 2D")])
    assert "one letter" in held([lines[0], ("a", "So")])
    assert "leaves out 2 down" in held([("a", "The 1A"), lines[1]], {k: v for k, v in where.items() if k != (2, "down")})
    assert "7 down, no light" in held([("a", "The 1A of 2*U 7D"), lines[1]], {**where, (7, "down"): "a"})
    assert "leaves out" in story_clues.referred(lines, where, rows, AT, head)


def test_a_count_of_words_is_no_length():
    """The Listener No 1079: "the numbers in brackets indicate the number of words in the answer"."""
    said = "The numbers in brackets indicate the number of words in the answer. "
    worded = STORY.replace("1A (5)", "1A (2)").replace("1D (5)", "1D (1)")
    found, why = read(said + worded)
    assert why is None, why
    assert found["story"] == worded, found
    assert "cites do not fit" in read(worded)[1], "a page that does not say so"
    assert "cites do not fit" in read(said + worded.replace("1A (2)", "1A (6)"))[1], "more words than squares"


def test_a_heading_one_typist_set_is_where_the_story_starts():
    """The Listener No 304: "Humpty-Dumpty-ish! CLUES Watts Ena Name?"."""
    bare = "All are names. " + STORY
    found, why = read("All are names. CLUES " + STORY, bare)
    assert why is None, why
    assert (found["preamble"], found["story"]) == ("All are names.", STORY), found
    found, why = read("All are names. NAMES " + STORY, bare)
    assert why, "any other word only one reader has still holds the page"


def test_a_key_at_the_foot_stays_in_the_story():
    """The Listener No 1643: the story ends "A=Across, D=Down, R=Reversed, U=Up."."""
    found, why = read("* * * " + STORY + " B = Back : U = Up.")
    assert why is None, why
    assert found["story"].endswith("U = Up.") and not found["preamble"].endswith("U = Up."), found


def test_a_clue_cut_from_the_story_is_a_quotation_whose_count_stands_after_it():
    """The Listener No 1079: "fell to the ground from 30A (2) at Paddington." is typed "... from 30A at Paddington. (2)"."""
    story = "The Toff fell to the ground from 30A (2) at Paddington. Though 22D (1) 3 (1), there was 35A (1) on her coat."
    for clue in ("fell to the ground from 30A at Paddington.", "Though 22D 3 (1)", "Though 22D (1) 3 (1),", "35A (1) on her coat."):
        assert story_clues.quoted(clue, story), clue
    for clue in ("fell to the ground from 31A at Paddington.", "fell from 30A at Paddington.", "Though 22D there was", "(2)", "", None):
        assert not story_clues.quoted(clue, story), clue


if __name__ == "__main__":
    _calls.run(globals())
