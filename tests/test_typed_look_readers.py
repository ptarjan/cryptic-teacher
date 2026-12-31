"""file_typed_pages: a look's model is its READER line's, and a pair's label moved to the entry is still the page's."""
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


def looks(said):
    """{name: folder} of looks, each with a READER line where `said` ({name: model}) gives one."""
    out, top = {}, Path(tempfile.mkdtemp())
    for name, model in said.items():
        (out.setdefault(name, top / name)).mkdir()
        (out[name] / "listener-1.original").write_text(f"READER\t{model}\n" if model else "a line\n", encoding="utf-8")
    return out


def test_the_reader_line_names_the_model_of_a_look():
    got, why = ft.look_models(looks({"A": "claude-opus-5-6", "B": "claude-sonnet-5-6", "sonnet-2": None}), "listener-1")
    assert why is None and got == {"A": "opus", "B": "sonnet", "sonnet-2": "sonnet"}


def test_a_folder_name_and_a_reader_line_that_differ_are_refused():
    assert ft.look_models(looks({"opus": "claude-sonnet-5-6"}), "listener-1")[1].startswith("held:")


def test_three_looks_of_one_model_are_still_refused():
    seen = {n: ("I sing", None) for n in "ABC"}
    one = dict.fromkeys("ABC", "sonnet")
    assert ft.misread("23-down", ("I sing", None), seen, {}, "a broken n", one)[0] is None
    assert ft.misread("23-down", ("I sing", None), seen, {}, "a broken n", {**one, "A": "opus"})[0] == ["A", "B", "C"]


def test_a_pairs_label_moved_to_the_entry_is_read_from_there():
    filed = {"36-down": "Remonstratory end", "37-down": "See 36"}
    assert ft.paired_head("37-down", filed) == ""
    assert ft.paired_head("37-down", filed, {"36-down": "36 and 37 rev."}) == "(36 and 37 rev.) Remonstratory end"


if __name__ == "__main__":
    _calls.run(globals())
