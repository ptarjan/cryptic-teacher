"""A made-up Listener page that two readers type alike, judged by tools/file_typed_pages.py as a page of the paper is, but for its
picture. Import it before any tool: it sets the folder that stands in for the media disk."""
import _path  # puts tools/ on sys.path

import json
import os
import tempfile

HOME = tempfile.TemporaryDirectory()  # stands in for the media disk, before downloads reads where it is
os.environ["CT_DOWNLOADS"] = HOME.name + "/cryptic-setter-data"
os.environ["CT_DESKTOP_MEDIA_COPY"] = ""

import file_archive_org_puzzles as fa
import file_held_copies as held
import file_typed_pages as typed
import gale_listener as gl
import grids_apart
import puzzle_paths

PID = "listener-9001"


def filed(folder, patch, files, second=None, shapes=None, settled=None):
    """(the filer's word, the puzzle or None) of the page whose two readers type `files` ({ending: text}); `second` is what the other
    one types otherwise (None: nothing of that ending), `shapes` the attributes two rows of listener_shape_eye.tsv give of it, `settled`
    its line of --grids, settled by the clue counts unless it says otherwise (tools/settled_grid.py)."""
    folder = folder / str(len(list(folder.iterdir())))
    (folder / "store").mkdir(parents=True)
    patch.setattr(gl, "STORE", folder / "store")
    reading = {"id": PID, "number": 9001, "series": "listener", "date": "2026-12-24", "name": "Listener crossword No 9,001: Made up", "clues": {},
               "source": {"publisher": "The Listener", "retrievedFrom": "gale", "file": "", "url": "https://go.gale.com/ps/i.do?id=x"}}
    (gl.STORE / f"{PID}.json").write_text(json.dumps(reading))
    (gl.STORE / gl.LEDGER).write_text(json.dumps({"sha": "a", "file": "a.pdf", "number": 9001, "why": None}) + "\n")
    patch.setattr(typed, "seen_shapes", lambda *a: {PID: {k: [v, v] for k, v in (shapes or {}).items()}})
    for reader in ("one", "two"):
        (folder / "typed" / reader).mkdir(parents=True)
        for end, text in {**files, **((second or {}) if reader == "two" else {})}.items():
            if text is not None:
                (folder / "typed" / reader / f"{PID}.{end}").write_text(text, encoding="utf-8")
    (folder / "repo" / "puzzles" / "listener").mkdir(parents=True)
    patch.setattr(fa, "ROOT", folder / "repo")
    patch.setattr(puzzle_paths, "PUZZLE_DIR", folder / "repo" / "puzzles")  # else its date and clues are held to every filed puzzle's
    patch.setattr(held, "filed_ids", lambda *a, **k: set())
    patch.setattr(grids_apart, "page_grids", lambda path, sha: [])
    (folder / "away.json").write_text(json.dumps({PID: ["the picture"]}))
    (folder / "grids").write_text(json.dumps({"id": PID, "method": "counts", "by": "a person", "evidence": ["the page"], **settled}) if settled else "")
    typed.main(["--readings", str(folder / "typed"), "--grids", str(folder / "grids"), "--out", str(folder / "out"), "--away", str(folder / "away.json"), "--show", str(folder / "show")])
    shown = list((folder / "show").glob("*.json")) if (folder / "show").exists() else []
    return json.loads((folder / "out").read_text())["result"], json.loads(shown[0].read_text()) if shown else None
