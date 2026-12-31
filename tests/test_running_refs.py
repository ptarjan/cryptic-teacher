"""Running text citing a light the numbering lacks, or with another length, holds the puzzle."""
import _calls
import _path  # puts tools/ on sys.path
import typed_forms


def test_stray_refs():
    puzzle = {"entries": [{"number": 1, "direction": "down", "length": 4, "clue": {}}],
              "offGrid": [{"clue": {"text": "my 1U (4), then 1D (5) and 9A"}}]}
    assert typed_forms.stray_refs(puzzle) == ["1D (5)", "9A"]


def test_one_count_after_two_lights():
    """The Listener No 2085: "a holiday home at 34U, 44U(4)", two lights of two squares each."""
    entries = [{"number": n, "direction": "down", "length": 2, "clue": {}} for n in (34, 44)]
    stray = lambda text: typed_forms.stray_refs({"entries": entries, "offGrid": [{"clue": {"text": text}}]})
    assert stray("a home at 34U, 44U(4), and") == []
    assert stray("a home at 34U, 44U(5)") == ["44U (5)"]
    assert stray("a home at 34U and 44U(4)") == ["44U (4)"]


if __name__ == "__main__":
        import _calls; _calls.run(globals())


if __name__ == "__main__":
    _calls.run(globals())
