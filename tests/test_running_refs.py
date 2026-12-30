"""Running text citing a light the numbering lacks, or with another length, holds the puzzle."""
import _calls
import _path  # puts tools/ on sys.path
import typed_forms


def test_stray_refs():
    puzzle = {"entries": [{"number": 1, "direction": "down", "length": 4, "clue": {}}],
              "offGrid": [{"clue": {"text": "my 1U (4), then 1D (5) and 9A"}}]}
    assert typed_forms.stray_refs(puzzle) == ["1D (5)", "9A"]


if __name__ == "__main__":
        import _calls; _calls.run(globals())


if __name__ == "__main__":
    _calls.run(globals())
