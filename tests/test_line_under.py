"""LINE_UNDER: a cut line's longer words stand where the clue's scrap of them stood, up to the first word of the line printed under it."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa


def clue(y, head, under):
    """The two printed lines of a clue: its numbered one at `y`, the line under it indented at the page's pitch."""
    return [(400, y, head[0], y + 20, head[1]), (430, y + 20, 640, y + 40, under)]


def page(cut, whole, under):
    """A narrow window that ends at x 700 and a wide one, both holding five other clues and the clue of `cut` / `whole`."""
    others = [ln for n in range(5) for ln in clue(200 + 60 * n, (640, f"{n + 1} Another clue of this"), "page's list (4)")]
    return [(700, [*clue(100, (699, cut), under), *others]), (900, [*clue(100, (820, whole), under), *others])]


def laid(text, windows):
    return fa.edge_laid(text, fa.edge_pairs(windows), windows=windows)


def test_the_scrap_is_replaced():
    windows = page("14 When it comes to settli", "14 When it comes to settling he will", "always avoid it (5)")
    assert laid("When it comes to settle always avoid it", windows) == "When it comes to settling he will always avoid it"
    windows = page("25 Where it falls something", "25 Where it falls something is sure to", "rise! (4)")
    assert laid("Where it falls something some rise!", windows) == "Where it falls something is sure to rise!"


def test_a_clue_that_goes_on_with_the_line_under_is_laid_as_before():
    windows = page("25 Where it falls something", "25 Where it falls something is sure to", "rise! (4)")
    assert laid("Where it falls something rise!", windows) == "Where it falls something is sure to rise!"


def test_a_clue_that_holds_the_line_already_stands():
    windows = page("18 This headache would be in", "18 This headache would be in Germisny", "they say (8)")
    assert laid("This headache would be in Germany they say", windows) == "This headache would be in Germany they say"


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
