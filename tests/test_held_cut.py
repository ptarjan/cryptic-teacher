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


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
