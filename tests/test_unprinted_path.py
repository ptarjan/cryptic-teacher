"""A Listener path page that prints no square numbers (file_typed_pages.unprinted_path): taken only where the
preamble says how the path runs and a solver can tell where each answer goes."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft
import puzzle_integrity as pi

SPIRAL = "The answers form a clockwise spiral, starting in the top left-hand corner."
EDGES = {"left": {"labels": ["A", "B"]}}


def test_clues_in_sequence():
    assert ft.unprinted_path(["1", "2", "unnumbered-1"], SPIRAL, None) is None


def test_no_word_of_the_path():
    assert "how the path runs" in ft.unprinted_path(["1", "2"], "Clues are normal.", None)


def test_lettered_clues_the_preamble_puts_in_sequence():
    said = SPIRAL + " Each clue is in its correct sequence."
    assert ft.unprinted_path(["*(a)", "(b)"], said, None) is None
    assert "edgeLabels" in ft.unprinted_path(["(b)", "(a)"], said, None)


def test_places_need_edge_labels():
    for labels, preamble in ((["1G", "B 7.6."], SPIRAL), (["a", "b"], SPIRAL),
                             (["1"], SPIRAL + " Enter letters by co-ordinates.")):
        assert "edgeLabels" in ft.unprinted_path(labels, preamble, None)
        assert ft.unprinted_path(labels, preamble, EDGES) is None


def test_clues_naming_their_squares_are_listed_lights():
    edges = {"top": {"labels": ["1", "2", "3"]}, "left": {"labels": ["A", "B", "C"]}}
    spiral = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0), (1, 1)]
    typed = {"diagram": {"rows": 3, "columns": 3, "highest_number": 0},
             "preamble": SPIRAL + " Words are entered by co-ordinates.",
             "clues": {"1-across": {"clue": "A fish? A1 B2   C3"}, "2-across": {"clue": "A tree. 3A\u20142B"}},
             "labels": {"1-across": "a", "2-across": "b"}}
    layout = (None, {}, {"-": [spiral]})
    body, why = ft.path_puzzle({"x": typed, "y": typed}, {"x": layout, "y": layout}, edges=edges)
    assert why is None, why
    assert body["lightPaths"] == "listed" and body["noNumbers"] and len(body["unclued"][0]["cells"]) == 9
    assert [(e["label"], e["route"], e["length"], e["clue"]["text"]) for e in body["entries"]] == [
        ("a", "A1 B2   C3", 3, "A fish?"), ("b", "3A\u20142B", 2, "A tree.")]
    flags = []
    pi.check_paths({"id": "listener-0", **body}, flags)
    assert not flags, flags
    lines = {**body, "lightPaths": "line", "looseClues": True,
             "offGrid": [{"label": "a", "clue": {"text": "A fish? A1 B2 C3"}}]}
    pi.check_paths({"id": "listener-0", **lines}, flags)
    assert any("not a line" in why for _, _, why in flags), flags


def test_clues_ending_in_bracketed_squares_need_no_path_told():
    """Listener 3596: unnumbered clues, one list's squares in capitals and the other's small, and a centre none fills."""
    edges = {"top": {"labels": ["1", "2", "3"]}, "left": {"labels": ["A", "B"]}}
    typed = {"diagram": {"rows": 2, "columns": 3, "highest_number": 0}, "preamble": "The centre A2 is unclued.",
             "clues": {"unnumbered-1": {"clue": "A fish (old) (A1, B3)"}, "unnumbered-2": {"clue": "A tree (b1, a3 \u2014 two words)"}}, "labels": {}}
    layout = (["...", ".#."], {}, {"-": [[(0, 1)]]})
    body, why = ft.path_puzzle({"x": typed, "y": typed}, {"x": layout, "y": layout}, edges=edges)
    assert why is None, why
    assert [(e.get("label"), e["route"], e["cells"][0], e["clue"]["text"]) for e in body["entries"]] == [
        (None, "A1, B3", {"x": 0, "y": 0}, "A fish (old)"), (None, "b1, a3", {"x": 0, "y": 1}, "A tree (two words)")]
    flags = []
    pi.check_paths({"id": "listener-0", **body}, flags)
    assert not flags, flags
    typed["clues"]["unnumbered-2"]["clue"] = "A tree"
    _, why = ft.path_puzzle({"x": typed, "y": typed}, {"x": layout, "y": layout}, edges=edges)
    assert "how the path runs" in why


def test_squares_named_by_two_letters_told_apart_by_case():
    edges = {"top": {"labels": ["a", "b", "c"]}, "left": {"labels": ["A", "B", "C"]}}
    assert pi.light_squares(edges, "BaAcCb", "Clue") == (None, "Clue", [(0, 1), (2, 0), (1, 2)])
    assert pi.light_squares(edges, "a", "To be or not to be") is None


if __name__ == "__main__":
    _calls.run(globals())
