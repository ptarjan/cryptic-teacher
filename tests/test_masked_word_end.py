"""A clue may end in a masked word, "b!d"; a letter stuck to a whole word's last mark is still stray."""
import _calls
import _path  # puts tools/ on sys.path
import puzzle_integrity


def test_masked_end():
    assert puzzle_integrity.MASKED_END.search("initially not goin' b!d")
    assert not puzzle_integrity.MASKED_END.search("Cake of a sort: gateau?d")
    assert not puzzle_integrity.MASKED_END.search("What a cake!d")


if __name__ == "__main__":
    import _calls


if __name__ == "__main__":
    _calls.run(globals())
