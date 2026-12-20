"""INDY_COLUMN_EDGE reread reason: due for a listed Independent page read before the stamp, written, not refused; not otherwise. A pure test: no OCR, no page."""
import _path  # puts tools/ on sys.path
import importlib.util
from pathlib import Path

import file_archive_org_puzzles as fa


def test_reason():
    spec = importlib.util.spec_from_file_location("indy_column_edge_reason", Path(__file__).resolve().parent.parent
                                                  / "tools/reasons/20261231_2359_zzzzzzzzzzz_indy_column_edge.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fa.specific_fix_reason = lambda r: None
    listed = sorted(mod.ids())
    assert listed and "independent-3850" in listed and "independent-4030" in listed, listed[:5]
    verdict = {"id": "independent-4030", "wrote": True, "complete": False}
    row = {"edition": "GaleIndependent1999UKEnglish/1999-09-17", "inputs": "x", "readAt": "2026-12-15T17:00:00+00:00", "verdicts": [verdict]}
    assert mod.due(row), "a listed page, read before the stamp"
    assert not mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"}), "read after the stamp"
    assert not mod.due({**row, "verdicts": [{**verdict, "wrote": False}]}), "nothing written"
    assert not mod.due({**row, "verdicts": [{**verdict, "refused": "x"}]}), "refused"
    assert not mod.due({**row, "verdicts": [{**verdict, "id": "independent-1"}]}), "not a listed page"


if __name__ == "__main__":
    test_reason()
    print("ok")
