"""--stale-offsets (check.yml) fails a puzzle that carries a STALE_OFFSET warning.

    python3 tests/test_validate_stale.py
"""
import _calls
import _path  # puts tools/ on sys.path

import validate_annotations as va


def test_a_stale_offset_is_red_only_with_the_flag(monkeypatch, tmp_path):
    puzzle = tmp_path / "t-1.json"     # main() refuses a path that is no file; check_all never reads it here
    puzzle.write_text("{}", encoding="utf-8")
    said = f"WARN t-1 1A: wordplay is not at 8: {va.STALE_OFFSET}\n"
    monkeypatch.setattr(va, "check_all", lambda paths, *a: [(said, None, False)])
    monkeypatch.setattr(va, "load_backlog", dict)
    assert va.main(["--deploy", str(puzzle)]) == 0
    assert va.main(["--deploy", "--stale-offsets", str(puzzle)]) == 1


if __name__ == "__main__":
    _calls.run(globals())
