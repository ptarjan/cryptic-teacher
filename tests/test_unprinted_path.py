"""A Listener path page that prints no square numbers (file_typed_pages.unprinted_path): taken only where the
preamble says how the path runs and a solver can tell where each answer goes."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft

SPIRAL = "The answers form a clockwise spiral, starting in the top left-hand corner."
EDGES = {"left": {"labels": ["A", "B"]}}


def test_clues_in_sequence():
    assert ft.unprinted_path(["1", "2", "unnumbered-1"], SPIRAL, None) is None


def test_no_word_of_the_path():
    assert "how the path runs" in ft.unprinted_path(["1", "2"], "Clues are normal.", None)


def test_places_need_edge_labels():
    for labels, preamble in ((["1G", "B 7.6."], SPIRAL), (["a", "b"], SPIRAL),
                             (["1"], SPIRAL + " Enter letters by co-ordinates.")):
        assert "edgeLabels" in ft.unprinted_path(labels, preamble, None)
        assert ft.unprinted_path(labels, preamble, EDGES) is None


if __name__ == "__main__":
    _calls.run(globals())
