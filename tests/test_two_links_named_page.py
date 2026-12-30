"""Two clues at one light of a page typed with names ("A 12 [12.R] ..."): taken where both print a link of their own that the
filer can tell apart (Listener 2136's "16-29" and "16R-57"), held in every other case."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import typed_forms


NAMED = "A 12 [12.R] Measure the first person (5)\n"
CLOG, DUTY = "(16-29) Clog with a stick outside (4)", "(16R-57) It's a duty to remove a tail (4)"


def read(*clues, head=NAMED, linked=typed.two_links):
    return typed_forms.read_clues(head + "".join(f"A 16 {c}\n" for c in clues), linked=linked)


def test_two_links_at_one_light_are_kept_apart():
    plain, found, words = read(CLOG, DUTY)
    assert plain and found[("name", "12-across")] == "12.R", (found, words)
    assert "\n".join(plain).count("16 (") == 2, plain


def test_any_other_two_clues_hold_the_page():
    for clues in ((CLOG, "It's a duty to remove a tail (4)"),            # one of them has no link
                  ("Clog with a stick (4)", "It's a duty (4)"),           # neither has
                  (CLOG, "(16-29) It's a duty (4)"),                      # one link typed twice
                  (CLOG, "(16-57) Clog with a stick outside (4)"),        # one clue typed twice
                  (CLOG, "(17-57) It's a duty (4)"),                      # a link of another number
                  (CLOG, "[16X] (16R-57) It's a duty (4)"),               # a name that could be either's
                  (CLOG, DUTY, "(16-58) A third (4)")):
        assert "two clues at 16-across" in (read(*clues)[2] or ""), clues
    assert "two clues at 16-across" in read(CLOG, DUTY, linked=None)[2]   # a caller that keeps no second clue


def test_the_second_clues_line_points_back():
    assert typed.only_pointer("See 16R") and not typed.only_pointer("See 16R for a duty")


if __name__ == "__main__":
    _calls.run(globals())
