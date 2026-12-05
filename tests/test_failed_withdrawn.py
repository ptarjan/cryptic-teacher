#!/usr/bin/env python3
# Is a withdrawn annotate record held against code edits, and listed for triage?
#
#     python3 tests/test_failed_withdrawn.py
import contextlib
import io
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

import _path  # puts tools/ on sys.path
tmp = tempfile.mkdtemp()
os.environ["FAILED_INPUTS_FILE"] = str(Path(tmp) / "ledger.json")
import failed_inputs as fi

fi.input_hash = lambda pid, held=None: "same"
fi.code_version = lambda kind, pid, reason: "new"
W = fi.WITHDRAWN + " 1-down has no clean parse"
rec = {"puzzle": "same", "code": "old", "date": "2020-01-01", "retries": 0, "reason": W}
assert not fi.due("annotate", "a-1", rec), "a code-only change must not release a withdrawal"
assert not fi.due("annotate", "a-1", {k: v for k, v in rec.items() if k != "code"}), "nor a legacy row"
assert fi.due("annotate", "a-1", {**rec, "puzzle": "other"}), "a changed puzzle releases it"
assert fi.due("annotate", "a-1", {**rec, "reason": "x"}), "other failures keep the code release"
assert fi.due("solve", "a-1", {**rec}), "solve keeps the code release"

data = {"annotate": {
    "b-2": {**rec, "date": "2026-11-03", "retries": 2},
    "a-1": {**rec, "date": "2026-10-30"},
    "c-3": {**rec, "reason": "plain failure"}}, "solve": {}}
fi.save(data)
out = io.StringIO()
with contextlib.redirect_stdout(out):
    fi.cmd_triage(SimpleNamespace(kind="annotate"))
lines = out.getvalue().splitlines()
marker = [i for i, l in enumerate(lines) if l.startswith("-- parked annotate")]
assert marker, "the other parked failures are listed by class after the withdrawals"
classes, lines = lines[marker[0] + 1:], lines[:marker[0]]
assert [l.split("\t")[0] for l in lines] == ["a-1", "b-2"], lines
assert len(classes) == 1 and classes[0].startswith("1\t2020-01-01..2020-01-01\tc 1\tplain failure"), classes
assert fi.reason_class("times-10000: its clues do not belong to its answers: only 1 of 28 clues") == \
    fi.reason_class("azed-2189: its clues do not belong to its answers: only 0 of 36 clues"), "one class, not one per puzzle"
assert fi.reason_class("book-10028: clue 5 of down holds a clue number and text: '1 Centigrade be': an OCR misread") == \
    fi.reason_class("book-9: clue 2 of down holds a clue number and text: '14 Don't go': an OCR misread"), "quoted clue text is no class"
assert lines[1].split("\t")[1:3] == ["2026-11-03", "retries=2"] and "no clean parse" in lines[1], lines

fi.cmd_clear(SimpleNamespace(kind="annotate", ids=["a-1"], reason=None, all=False))
assert "a-1" not in fi.load()["annotate"], "clear releases it"

# A withdrawn retry of a model's partial solve spends the solve's retry, not the puzzle's hints.
def partial_puzzle(model=True):
    sol = {"model": "test", "partial": ["18-down"]} if model else {"partial": ["18-down"]}
    return {"id": "p-1", "solutions": sol,
            "entries": [{"number": 1, "direction": "across", "length": 3, "solution": "CAT"},
                        {"number": 18, "direction": "down", "length": 3, "solution": ""}]}


def record(pid, held, withdrawn=True):
    fi.committed = lambda _pid: held
    fi.save({"annotate": {}, "solve": {}})
    fi.cmd_record(SimpleNamespace(kind="annotate", id=pid, reason=W, judged=True, hold=False,
                                  withdrawn=withdrawn))
    return fi.load()


with contextlib.redirect_stdout(io.StringIO()):
    got = record("p-1", ("puzzle", partial_puzzle()))
    assert "p-1" in got["solve"] and "p-1" not in got["annotate"], "the retry is spent on the solve ledger"
    assert "p-1" in fi.skipped(got, "solve") and "p-1" not in fi.skipped(got, "annotate"), \
        "so the puzzle is hinted, not parked"
    fi.cmd_record(SimpleNamespace(kind="annotate", id="p-1", reason=W, judged=True, hold=False, withdrawn=True))
    assert "p-1" in fi.load()["annotate"], "a second withdrawal, the retry already spent, parks the puzzle"
    got = record("p-1", ("puzzle", partial_puzzle(model=False)))
    assert "p-1" in got["annotate"] and "p-1" not in got["solve"], "a blog's partial key is not a model's"
    got = record("p-1", ("puzzle", partial_puzzle()), withdrawn=False)
    assert "p-1" in got["annotate"], "only a withdrawal is moved"
print("ok")
