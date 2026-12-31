"""A mark the typings give as "[symbol]" is filled only from its typed_marks.tsv row."""
import _path  # puts tools/ on sys.path

import _calls
import file_typed_pages as typed

PID = "canberra-841221"
CLUE = "D 11 Trap for the bearer of [symbol] ? (4, 8)"


def marked(folder, patch, row, clue=CLUE):
    """What marked_typings says of two readers typing `clue`, where typed_marks.tsv holds `row` (a light, or None)."""
    folder = folder / str(len(list(folder.iterdir())))
    for name in ("one", "two"):
        (folder / name).mkdir(parents=True)
        (folder / name / f"{PID}.txt").write_text(f"# DOWN\n{clue}\n", encoding="utf-8")
    table = folder / "marks.tsv"
    table.write_text("#\n" + (f"{PID}\t{row}\t\u24e1\tsomeone\tuncertain\tread as r\n" if row else ""), encoding="utf-8")
    patch.setattr(typed, "TYPED_MARKS", table)
    out, got, why = typed.marked_typings({n: folder / n for n in ("one", "two")}, PID, PID, folder / "out")
    assert (folder / "one" / f"{PID}.txt").read_text(encoding="utf-8") == f"# DOWN\n{clue}\n"  # never written to
    return [(out[n] / f"{PID}.txt").read_text(encoding="utf-8") for n in out], got, why


def test_the_row_gives_its_character_to_its_clue(tmp_path, monkeypatch):
    texts, got, why = marked(tmp_path, monkeypatch, "11-down")
    assert why is None and all("bearer of \u24e1 ? (4, 8)" in t for t in texts)
    assert got["11-down"][0] == "Trap for the bearer of \u24e1 ?" and got["11-down"][1][5] == "read as r"


def test_no_row_or_a_row_of_another_clue_is_held(tmp_path, monkeypatch):
    for row in (None, "12-down"):
        texts, got, why = marked(tmp_path, monkeypatch, row)
        assert "no row of typed_marks.tsv" in why and not got and all("[symbol]" in t for t in texts)


def test_the_row_passes_no_other_stray_letter(tmp_path, monkeypatch):
    why = marked(tmp_path, monkeypatch, "11-down", "D 11 Trap q for the bearer of [symbol] ? (4, 8)")[2]
    assert "is refused beside" in why


if __name__ == "__main__":
    _calls.run(globals())
