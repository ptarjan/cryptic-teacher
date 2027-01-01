"""A page filed from --boards (a round grid, or one of cells of any shape) takes what its two rows of listener_shape_eye.tsv
saw of it, as a page of listed lights does: the art `drawn` behind its squares (Listener 1356's black disc)."""
import _listener_page  # before any tool: it sets the media folder

import json

import _calls
import file_archive_org_puzzles as fa
import file_held_copies as held
import file_typed_pages as typed
import gale_listener as gl
import puzzle_paths

PID = "listener-9001"
DISC = [{"circle": [2, 0.5, 0.4], "fill": "black", "layer": "behind"}]
PREAMBLE = "The word is read along the row."
BODY = {"dimensions": {"cols": 4, "rows": 1}, "lightPaths": "line", "board": {"shape": "tiles", "net": "halves"},
        "squareLabels": [["1", "", "", ""]], "preamble": PREAMBLE,
        "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4,
                     "clue": {"text": "A stone by the old road", "enumeration": "4"}, "solution": None}]}
READING = {"id": PID, "number": 9001, "series": "listener", "date": "2026-12-24", "name": "Listener crossword No 9,001: Made up", "clues": {},
           "source": {"publisher": "The Listener", "retrievedFrom": "gale", "file": "", "url": "https://go.gale.com/ps/i.do?id=x"}}


def filed(folder, patch, shapes):
    """The puzzle shown for the page, its readers' typing laid on a board as BODY, with `shapes` in both rows of its shape."""
    for reader in ("one", "two"):
        (folder / "boards" / reader).mkdir(parents=True, exist_ok=True)
        (folder / "boards" / reader / f"{PID}.json").write_text("{}", encoding="utf-8")
    (folder / "store").mkdir(exist_ok=True)
    (folder / "repo" / "puzzles" / "listener").mkdir(parents=True, exist_ok=True)
    patch.setattr(gl, "STORE", folder / "store")
    patch.setattr(gl, "index", lambda *a, **k: [])
    patch.setattr(fa, "ROOT", folder / "repo")
    patch.setattr(puzzle_paths, "PUZZLE_DIR", folder / "repo" / "puzzles")
    patch.setattr(held, "filed_ids", lambda *a, **k: set())
    patch.setattr(typed, "board_puzzle", lambda *a, **k: (json.loads(json.dumps(BODY)), None))
    patch.setattr(typed, "unread_reading", lambda *a: READING)
    patch.setattr(typed, "seen_shapes", lambda *a: {PID: {k: [v, v] for k, v in shapes.items()}})
    typed.main(["--boards", str(folder / "boards"), "--listed", "9001", "--out", str(folder / "out"), "--show", str(folder / "show")])
    return json.loads((folder / "show" / f"{PID}.json").read_text(encoding="utf-8"))


def test_art_two_rows_saw_is_filed_on_a_board(tmp_path, monkeypatch):
    assert filed(tmp_path, monkeypatch, {"drawn": DISC}).get("drawn") == DISC


def test_a_board_with_no_rows_has_no_art(tmp_path, monkeypatch):
    assert "drawn" not in filed(tmp_path, monkeypatch, {})


if __name__ == "__main__":
    _calls.run(globals())
