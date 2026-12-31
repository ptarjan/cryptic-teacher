"""file_typed_pages.marker_numbers: a chain of three or more printed numbers in a preamble names squares on diagonals."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


AT = {7: (0, 6), 29: (6, 0), 33: (6, 12), 56: (12, 6), 57: (12, 7)}  # No 2038's diamond


def test_a_diamond_of_three_numbers_names_its_squares():
    said = "Diamond clues: 7-29-56 Of all its divisors the sum it will be (2 words) 7-33-56 In Shrovetide, one in the kitchen"
    assert typed.marker_numbers(said, AT) == {7, 29, 33, 56}


def test_a_chain_off_the_diagonal_or_of_two_names_nothing():
    assert typed.marker_numbers("7-29-57 Of all its divisors", AT) == set()
    assert typed.marker_numbers("7-29 Of all its divisors", AT) == set()


CORNERS = {1: (0, 0), 11: (0, 11), 47: (11, 0), 49: (11, 11), 30: (7, 4)}  # No 2787


def test_a_boundary_named_by_its_corners_names_their_squares():
    said = "The forty-five letters of the boundary 49—11—1—47—49, when read from the correct starting point, provide a quote."
    assert typed.marker_numbers(said, CORNERS) == {1, 11, 47, 49}
    assert typed.marker_numbers(said.replace("—47—", "—30—"), CORNERS) == set(), "30 is in no line with the corner before it"
    assert typed.marker_numbers(said.replace("—47—49", "—47"), CORNERS) == set(), "it does not come back to where it began"
    assert typed.marker_numbers(said.replace("the boundary", "lights"), CORNERS) == set()


if __name__ == "__main__":
    _calls.run(globals())
