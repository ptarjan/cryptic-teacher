#!/usr/bin/env python3
"""json_merge.atomic and write_atomic: a file is written whole or not at all, flushed unless the caller says no; and
tools/code_checks.py refuses a new hand-made os.replace."""
import os
import pickle

import _calls
import _path  # puts tools/ on sys.path
import code_checks
import json_merge


def test_whole_and_flushed(tmp_path, monkeypatch):
    path, flushed, real = tmp_path / "a.json", [], os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: flushed.append(real(fd)))
    for data, held in (("é\n", "é\n".encode()), (b"\0\1", b"\0\1")):
        assert json_merge.write_atomic(path, data) == path.stat().st_ino
        assert path.read_bytes() == held
    assert len(flushed) == 2, "flushed unless told not to"
    assert json_merge.write_atomic(str(path), "cache", sync=False) == path.stat().st_ino
    with json_merge.atomic(path, "wb", sync=False) as f:
        pickle.dump({1: 2}, f)
    assert pickle.loads(path.read_bytes()) == {1: 2}
    assert len(flushed) == 2
    with json_merge.atomic(path) as f:
        f.write("é")
    assert path.read_text(encoding="utf-8") == "é"
    assert len(flushed) == 3
    assert os.listdir(tmp_path) == ["a.json"]


def test_a_failed_write_leaves_the_old_file(tmp_path):
    path = tmp_path / "a"
    json_merge.write_atomic(path, "old")
    try:
        with json_merge.atomic(path) as f:
            f.write("half")
            raise KeyError
    except KeyError:
        pass
    assert path.read_text() == "old"
    assert os.listdir(tmp_path) == ["a"]


def test_a_new_os_replace_is_refused():
    by_hand = ("import os\ndef f(p, tmp):\n    os.replace(tmp, p)\n    tmp.replace(p)\n"
               "    'a'.replace('a', 'b')\n    p.replace(year=1)\n")
    assert code_checks.own_replaces(by_hand) == 2
    files = {"tools/new.py": by_hand, "tests/test_x.py": by_hand, "tools/held.py": by_hand}
    said = code_checks.check_own_replace(files, {"held": 2})
    assert len(said) == 1
    assert said[0].startswith("tools/new.py: 2 os.replace, 0 allowed")
    assert len(code_checks.check_own_replace(files, {"held": 1})) == 2


if __name__ == "__main__":
    _calls.run(globals())
