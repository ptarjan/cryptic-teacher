"""HELD_CUT: a page is read again for a cut clue only while its held clue still shows the cut."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa


def held(text):
    return {"entries": [{"number": 8, "direction": "down", "clue": {"text": text}}]}


def due(text):
    was = fa.held_file, fa.readers_of
    fa.held_file, fa.readers_of = lambda series, number: held(text), lambda key: [[], []]
    try:
        return fa.held_cut("1951-08-21_8038", "telegraph-8038")
    finally:
        fa.held_file, fa.readers_of = was


def test_a_listed_clue_is_due_only_as_filed_cut():
    assert due("Compensation for the wardrobe?")
    assert not due("Compensation for the ruin of one's wardrobe?")


def test_the_list():
    rows = [r for rs in fa.cut_listed().values() for r in rs]
    assert rows and all(old != new and light[:-1].isdigit() and light[-1] in "ad" for light, old, new in rows)


def readings(cut_at_edge):
    """Two readers' windows of 8 Down's first line: a wide one reading it whole, and one whose right edge is at `cut_at_edge`."""
    wide = (900, [(10, 100, 400, 120, "8 Skilled but not necessarily in po")])
    narrow = (300, [(10, 100, 299, 120, f"8 Skilled but not {cut_at_edge}")])
    return [[wide, narrow], [wide, narrow]]


def test_a_clue_the_list_lacks_is_due_only_where_a_window_cut_a_word():
    puzzle = held("Skilled but not necessarily")
    assert fa.cut_in_word(readings("necessari"), puzzle) == ["8-down"]
    assert not fa.cut_in_word(readings("necessarily"), puzzle), "a line ending on a whole word may just end there"


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
