"""A printed count can open with a part of no letters, "(0,5,8)": no separator sits at 0."""
import _calls
import _path  # puts tools/ on sys.path
import puzzle_io


def test_no_separator_at_zero():
    assert puzzle_io.separators("0,5,8", [13]) == [[{"at": 5, "mark": ","}]]
    assert puzzle_io.separators("4,2,3", [9]) == [[{"at": 4, "mark": ","}, {"at": 6, "mark": ","}]]


if __name__ == "__main__":
    import _calls


if __name__ == "__main__":
    _calls.run(globals())
