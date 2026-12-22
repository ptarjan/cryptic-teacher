"""CUT_SHOWN: the second read's acceptance (fuller_merge) and the number's level (number_levelled). Pure tests on the cached lines of
independent-3974 (1999-07-14) and the filed clues of independent-4795 (2002-03-01)."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa


def puzzle(**clues):
    return {"entries": [{"number": i + 1, "direction": "across", "id": k, "clue": {"text": t}} for i, (k, t) in enumerate(clues.items())]}


def test_fuller_merge():
    first = puzzle(a="on corrupting rest", b="Fossil expert has time to see substance overlooked", c="in 2 retrograde move",
                   d="gaunt,3 struggling", e="x y", f="")
    more = puzzle(a="Crooked lawyer's to start on corrupting rest", b="see substance overlooked", c="in retrograde move",
                  d="gaunt, struggling", e="w x y z", f="filled")
    merged, n = fa.fuller_merge(first, more)
    texts = [e["clue"]["text"] for e in merged["entries"]]
    # a fuller first line and a glued number out are laid in; a clue that lost its first line, one the second read
    # lengthened with words no reading backs (e: "w x y z" holds "x y" but fuller_reading decides), and a blank one are not
    assert texts[0] == "Crooked lawyer's to start on corrupting rest"
    assert texts[1] == "Fossil expert has time to see substance overlooked"
    assert texts[2] == "in retrograde move" and texts[3] == "gaunt, struggling"
    assert texts[5] == ""
    # the first read is untouched
    assert first["entries"][0]["clue"]["text"] == "on corrupting rest"
    assert fa.fuller_merge(first, first)[1] == 0


def test_level():
    # "2" (4809-4833) opens "Fossil expert has time to" (615, 4809-4834); the cut box under it (613, 4832-4865) touches by 1 px: not its line
    col = [(4809, 4833, 571, 589, "2"), (4809, 4834, 615, 913, "Fossil expert has time to"), (4832, 4865, 613, 933, "see substance overlooked")]
    on = fa._UNGLUE["on"]
    try:
        fa._UNGLUE["on"] = True
        assert [r[4] for r in fa.merge_rows(col)] == ["2 Fossil expert has time to", "see substance overlooked"]
        # the first read levels as ever (byte-identical to the tree without LEVEL_OVERLAP)
        fa._UNGLUE["on"] = False
        assert [r[4] for r in fa.merge_rows(col)] == ["Fossil expert has time to", "2 see substance overlooked"]
        # a number level with the line beside it takes that line's rows in both (NUMBER_LEVEL's case)
        col = [(3163, 3181, 110, 130, "23"), (3148, 3172, 140, 400, "but not eggs."), (3161, 3187, 140, 400, "As if in a word.")]
        for state in (True, False):
            fa._UNGLUE["on"] = state
            assert [r[4] for r in fa.merge_rows(col)] == ["but not eggs.", "23 As if in a word."]
    finally:
        fa._UNGLUE["on"] = on


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
