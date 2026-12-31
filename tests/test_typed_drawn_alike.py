"""A count no reader could read is taken from a barred grid that two readers drew alike."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ftp


def test_a_grid_two_readers_drew_alike_gives_the_lights():
    rows = ["....", "....", "....", "...."]
    other = ["r...", "....", "....", "...."]
    alike = ftp.drawn_alike({"a": rows, "b": rows})
    assert alike and set(alike.values()) == {4}
    assert ftp.drawn_alike({"a": rows}) is None
    assert ftp.drawn_alike({"a": rows, "b": other}) is None


if __name__ == "__main__":
    _calls.run(globals())
