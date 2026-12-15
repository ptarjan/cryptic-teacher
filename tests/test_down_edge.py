"""DOWN_EDGE: edge_laid keeps a clue whole when any reading of the cut line goes on as the clue does (and lays the tail most readings
print otherwise), lays a clue that dropped the cut line's stray last letter, edge_reach moves a column's crop out to the far end of the
lines a wider window reads longer, and cut_clues names a clue whose first line a cached window reads longer than the clue holds."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

# Two readers' narrow window (right edge 100) cut three lines; the wide window (right edge 300) holds them whole.
NARROW = (100, [(10, 10, 99, 30, "20 Medley of a distant bit"), (10, 40, 99, 60, "7 This is done to a joint b"),
                (10, 70, 99, 90, "3 It claimed to be older")])
WIDE_A = (300, [(10, 10, 200, 30, "20 Medley of a distant bit of fun amd"), (10, 40, 210, 60, "7 This is done to a joint by cooks and"),
                (10, 70, 220, 90, "3 It claimed to be older than Alice")])
WIDE_B = (300, [(10, 10, 200, 30, "20 Medley of a distant bit of fun and"), (10, 40, 210, 60, "7 This is done to a joint by cooks and"),
                (10, 70, 220, 90, "3 It claimed to be older than Alle")])
WINDOWS = [NARROW, WIDE_A, WIDE_B]


def test_variants():
    pairs = fa.edge_pairs(WINDOWS)
    whole = "Medley of a distant bit of fun and nothing more"
    assert fa.edge_laid(whole, pairs) == whole, "a clue that goes on with one reading of the line is whole"
    assert fa.edge_laid("Medley of a distant bit nothing more", pairs).startswith("Medley of a distant bit of fun")
    twice = [(["a", "distant", "bit"], ["bit", "of", "fun", "amd"]), (["a", "distant", "bit"], ["bit", "of", "fun", "and"]),
             (["a", "distant", "bit"], ["bit", "of", "fun", "and"])]
    assert fa.edge_laid("Medley of a distant bit nothing more", twice) == "Medley of a distant bit of fun and nothing more"


def test_fragment():
    pairs = fa.edge_pairs(WINDOWS)
    assert fa.edge_laid("This is done to a joint dressmakers", pairs) == "This is done to a joint by cooks and dressmakers"
    done = "This is done to a joint by cooks and dressmakers"
    assert fa.edge_laid(done, pairs) == done


def test_reach():
    assert fa.edge_reach(WINDOWS, (10, 10, 100, 90), 10) == (10, 10, 230, 90)
    assert fa.edge_reach([NARROW], (10, 10, 100, 90), 10) == (10, 10, 100, 90), "no wider line: the crop stays"


def test_cut_clues():
    def puzzle(*clues):
        return {"entries": [{"number": n, "direction": "down", "clue": {"text": t}} for n, t in clues]}
    readers = [[NARROW, WIDE_A], [NARROW, WIDE_B]]
    cut = fa.cut_clues(readers, puzzle((3, "It claimed to be older"), (7, "This is done to a joint dressmakers")))
    assert cut == ["3-down", "7-down"], cut
    whole = fa.cut_clues(readers, puzzle((3, "It claimed to be older than Alice"), (20, "Medley of a distant bit of fun and nothing more"),
                                         (7, "This is done to a joint by cooks and dressmakers")))
    assert whole == [], whole
    assert fa.cut_clues([[NARROW, WIDE_A]], puzzle((3, "It claimed to be older"))) == [], "one reader's line is no proof"
    assert fa.cut_clues([[NARROW], [NARROW]], puzzle((3, "It claimed to be older"))) == [], "no longer reading of the line"
    # A lowercase clue run into a capitalised footer is another print's words; a letter off a long word or a spaced word is the clue's own.
    foot = (300, [(10, 10, 200, 30, "14 Mount of jet with unknown The Sunday")])
    assert fa.cut_clues([[foot], [foot]], puzzle((14, "Mount of jet with unknown value"))) == []
    spaced = (300, [(10, 10, 200, 30, "15 Feeling quite equal to Hfting the cup")])
    assert fa.cut_clues([[spaced], [spaced]], puzzle((15, "Feeling quite equal to lifting the cup?"))) == []
    assert fa.cut_clues([[spaced], [spaced]], puzzle((15, "Feelingquiteequalto lifting the cup?"))) == []


if __name__ == "__main__":
    test_variants()
    test_fragment()
    test_reach()
    test_cut_clues()
    print("ok")
