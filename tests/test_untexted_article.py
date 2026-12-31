"""A Canberra article whose meta.json and text are not cached is filed off two blind typings and its --editions row, and
no other way: a made-up 15x15 lattice and clues."""
import _path  # puts tools/ on sys.path

import json
import os
import tempfile
from pathlib import Path

HOME = tempfile.TemporaryDirectory()  # stands in for the media disk, before downloads reads where it is
os.environ["CT_DOWNLOADS"] = HOME.name + "/cryptic-setter-data"
os.environ["CT_DESKTOP_MEDIA_COPY"] = ""

import _calls
import file_archive_org_puzzles as fa
import file_held_copies as held
import file_trove_puzzles as ftp
import file_typed_pages as typed
import grids_apart
import puzzle_paths

PID = "canberra-890201"
GRID = "".join("".join("#" if x % 2 and y % 2 else "." for x in range(15)) + "\n" for y in range(15))
WORDS = ("river stone cloud paper light table music bread glass horse train plant world night heart dream").split()
#: Across runs on the even rows and down runs on the even columns, numbered in reading order.
ACROSS = (1, 9, 10, 11, 12, 13, 14, 15)
DOWN = tuple(range(1, 9))


def lines(changed=""):
    words = iter(WORDS)
    out = []
    for way, head, numbers in (("A", "# ACROSS", ACROSS), ("D", "# DOWN", DOWN)):
        out.append(head)
        out += [f"{way} {n} The {next(words)} by the old road (15)" for n in numbers]
    return "\n".join(out).replace("river by", f"river{changed} by") + "\n"


def filed(folder, patch, readers=None, row=("1989-02-01", "English cryptic 747C")):
    """(the filer's word, the puzzle or None); `readers` {name: {extension: text}}."""
    folder = folder / str(len(list(folder.iterdir())))
    numbers = "".join(f"{n} 0 {x}\n" for n, x in zip(DOWN, range(0, 15, 2))) + "".join(f"{n} {y} 0\n" for n, y in zip(ACROSS[1:], range(2, 15, 2)))
    one = {"txt": lines(), "grid": GRID, "numbers": numbers, "note.txt": "setter: Custos\n"}
    for name, files in (readers or {"one": one, "two": {**one, "note.txt": "setter: Custos\npreamble: none\n"}}).items():
        (folder / "typed" / name).mkdir(parents=True)
        for end, text in {**one, **files}.items():
            (folder / "typed" / name / f"{PID}.{end}").write_text(text, encoding="utf-8")
        # each reader's own answer, which shows two people typed files that are alike to the byte
        (folder / "typed" / name / f"{PID}.answer.json").write_text(json.dumps({"model": name, "text": "{}", "cost": 1}))
    (folder / "editions.tsv").write_text("id\tpage\tdate\ttitle\n" + "\t".join((PID, "1001", *row)) + "\n", encoding="utf-8")
    (folder / "repo" / "puzzles" / "canberra").mkdir(parents=True)
    patch.setattr(ftp, "CACHE", folder / "trove")
    patch.setattr(ftp, "ROOT", folder / "repo")
    patch.setattr(fa, "ROOT", folder / "repo")
    patch.setattr(puzzle_paths, "PUZZLE_DIR", folder / "repo" / "puzzles")
    patch.setattr(held, "filed_ids", lambda *a, **k: set())
    patch.setattr(grids_apart, "page_grids", lambda path, sha: [])
    typed.main(["--readings", str(folder / "typed"), "--editions", str(folder / "editions.tsv"),
                "--out", str(folder / "out"), "--show", str(folder / "show")])
    shown = list((folder / "show").glob("*.json")) if (folder / "show").exists() else []
    return json.loads((folder / "out").read_text())["result"], json.loads(shown[0].read_text()) if shown else None


def test_two_typings_and_the_row_file_an_article_with_no_text(tmp_path, monkeypatch):
    result, puzzle = filed(tmp_path, monkeypatch)
    assert result == "files", result
    assert puzzle["date"] == "1989-02-01" and puzzle["source"]["articleUnread"] is True
    assert puzzle["source"]["url"].endswith("/1001") and len(puzzle["entries"]) == 16


def test_every_reader_heading_it_english_files_whatever_else_the_article_prints(tmp_path, monkeypatch):
    noted = {name: {"note.txt": "setter: Custos\ntitle: English cryptic 747C\n"} for name in ("one", "two")}
    for title in ("", "Australian cryptic 302"):
        result, puzzle = filed(tmp_path, monkeypatch, noted, row=("1989-02-01", title))
        assert result == "files", (title, result)
    noted["two"] = {"note.txt": "setter: Custos\n"}
    assert "not the English cryptic's" in filed(tmp_path, monkeypatch, noted, row=("1989-02-01", "Australian cryptic 302"))[0]


def test_every_other_gate_stands(tmp_path, monkeypatch):
    assert "gives no date" in filed(tmp_path, monkeypatch, row=("", "English cryptic 747C"))[0]
    assert "number and date disagree" in filed(tmp_path, monkeypatch, row=("1989-02-02", "English cryptic 747C"))[0]
    assert "gives the puzzle's heading" in filed(tmp_path, monkeypatch, row=("1989-02-01", ""))[0]
    assert "not the English cryptic's" in filed(tmp_path, monkeypatch, row=("1989-02-01", "Australian cryptic 302"))[0]
    other = GRID.replace(".", "#", 1)
    for readers in ({"one": {}}, {"one": {}, "two": {"grid": other}}, {"one": {}, "two": {"txt": lines(" mouth")}}):
        result, puzzle = filed(tmp_path, monkeypatch, readers)
        assert result != "files" and puzzle is None, (readers, result)


if __name__ == "__main__":
    _calls.run(globals())
