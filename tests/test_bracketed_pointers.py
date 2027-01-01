"""A page that brackets its light numbers ("See (20).", Listener 244): the bracket is a pointer, not a count."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages
import puzzle_io


def light(number, text, label=None, direction="across"):
    return {"number": number, "direction": direction, "clue": {"text": text}, **({"label": label} if label else {})}


def test_a_bracketed_pointer_links_to_one_of_two_leaders():
    leaders = [light(20, "Nymphs.", "(20) & (47)"), light(9, "Shoes, perhaps Wellingtons.", "(9) (18) & (47)", "down")]
    assert puzzle_io.links_printed(light(47, "See (20)."), leaders)
    assert not puzzle_io.links_printed(light(47, "See (21)."), leaders)


def test_see_above_points_back_where_every_leader_prints_its_link():
    leaders = [light(5, "Part of it", "5, 27", "down"), light(8, "Character", "8, 27", "down")]
    assert puzzle_io.links_printed(light(27, "See above", direction="down"), leaders)
    assert not puzzle_io.links_printed(light(27, "See above", direction="down"), [leaders[0], light(8, "Character")])


def test_a_figure_that_names_a_light_goes_back_on_the_words():
    line = {"rows": ["." * 13] * 13, "numbers": [[14, 1, 9], [39, 9, 6], [43, 11, 0]]}
    readings = {"a": {"43-across": ("(a letter dropped)", "39"), "17-across": ("Would be beneath (14).", None)}}
    assert file_typed_pages.cited_not_counts(readings, line) == {"43-across", "17-across"}
    assert readings["a"]["43-across"] == ("(a letter dropped) (39)", None)


def test_a_page_with_a_real_count_is_left_alone():
    line = {"rows": ["." * 13] * 13, "numbers": [[39, 9, 6]]}
    readings = {"a": {"1-across": ("Words", "39"), "2-down": ("More words", "7")}}
    assert file_typed_pages.cited_not_counts(readings, line) == set()
    assert readings["a"]["1-across"] == ("Words", "39")


def test_two_looks_with_a_seen_row_stand_over_the_word_the_typings_meant():
    typed = {"48-across": ("—— βλεπειν 'To look daggers'.", None)}
    seen = {"48-across": ("—— ρλεπειν ‘To look daggers’.", None)}  # the page's misprint, a printed_letters row
    settled = lambda looks: file_typed_pages.settled({"a": typed, "b": typed}, looks=looks)[0]["48-across"][0]
    assert settled({"x": seen, "y": seen}) == "—— ρλεπειν 'To look daggers'."
    assert settled({"x": seen}) == "—— βλεπειν 'To look daggers'."


if __name__ == "__main__":
    _calls.run(globals())
