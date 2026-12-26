#!/usr/bin/env python3
# Every mender in repairs.MENDERS runs in both places: the sweep (tools/repairs.py NAME) and annotate_check on
# fresh annotations.
#
#     python3 tests/test_repairs_menders.py
import contextlib
import io
import itertools
import json
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import annotate_check as C
import repairs as R
from _check import indented as check, fails
from _draft import step


# The steps on the _ann file hold every stage but the last once, in STAGES' order; check() ends with that one.
stage_of = {m.name: m.stage for m in R.MENDERS}
reached = [stage for stage, _ in itertools.groupby(stage_of[s.name] for s in C.STEPS if s.name in stage_of)]


class Noted:
    """Stands in for one of annotate_check's steps: notes its mender's stage and mends nothing."""
    def __init__(self, name):
        self.name = name

    def run(self, draft):
        ran.append(stage_of[self.name])

    def sentences(self, done, draft):
        return []


ran = []
with tempfile.TemporaryDirectory() as d:
    path, pending = Path(d) / "t-1.json", Path(d) / "pending.json"
    path.write_text(json.dumps({"id": "t-1", "entries": [
        {"number": 1, "direction": "across", "solution": "CAT", "clue": {"text": "Pet (3)"}}]}), encoding="utf-8")
    pending.write_text(json.dumps({"1-across": {"def": "Pet"}}), encoding="utf-8")
    nothing = {n: mock.Mock(return_value=[]) for n in ("hint_leak_report", "leaks", "renarrated", "notes", "awaiting_preamble", "write_view")}
    with mock.patch.multiple(C, STEPS=[Noted(s.name) for s in C.STEPS if s.name in stage_of], resolve_puzzle=lambda arg: path,
                             default_input=lambda p: pending, run_apply=lambda argv: (0, ""),
                             applied_mends=lambda p, shown: ran.append("applied") or [], **nothing), \
            mock.patch.object(C.validate_annotations, "main", lambda argv: 0), contextlib.redirect_stdout(io.StringIO()):
        C.check(["t-1"])
check("annotate_check reaches every stage once, in order",
      tuple(stage for stage, _ in itertools.groupby(ran)) == R.STAGES and ran.count("applied") == 1 and tuple(reached) == R.STAGES[:-1])
check("the steps hold every fresh mender once, in the order they run",
      [s.name for s in C.STEPS if s.name in stage_of] == [m.name for m in R.MENDERS if m.stage != "applied"])
check("every mender is at a stage", all(m.stage in R.STAGES for m in R.MENDERS))
check("menders are listed in the order they run",
      [R.STAGES.index(m.stage) for m in R.MENDERS] == sorted(R.STAGES.index(m.stage) for m in R.MENDERS))
check("names are unique", len({m.name for m in R.MENDERS}) == len(R.MENDERS))

with tempfile.TemporaryDirectory() as d:
    path, pending = Path(d) / "t-1.json", Path(d) / "pending.json"
    path.write_text(json.dumps({"id": "t-1", "entries": [
        {"number": 1, "direction": "across", "solution": "CAT", "clue": {"text": "Pet (3)"}}]}), encoding="utf-8")
    pending.write_text(json.dumps({"1-across": {"def": "Pet"}}), encoding="utf-8")
    for m in R.MENDERS:
        halves = ["stored"] + ([] if m.stage == "applied" else ["fresh"])
        spies = {h: mock.Mock(return_value=([], []) if h == "stored" else False) for h in halves}
        with mock.patch.multiple(m.module, **{getattr(m, h): spy for h, spy in spies.items()}), \
                mock.patch.object(R, "MENDERS", (m,)):
            R.sweep(m, [str(path)])
            if m.stage == "applied":
                C.applied_mends(path, "t-1")
                check(f"{m.name}: swept, and run on the applied file", spies["stored"].call_count == 2)
            else:
                step(m.name, path, pending)
                check(f"{m.name}: swept, and run on fresh annotations",
                      spies["stored"].called and spies["fresh"].called)

    # the two that had no sweep, on a stored cryptic definition; the label sweep
    clue = "A pet that purrs on the mat"
    stored = {"id": "t-1", "entries": [{"number": 1, "direction": "across", "solution": "CAT",
              "clue": {"text": clue}, "annotation": {
                  "definitions": [{"text": clue, "at": 0}],
                  "wordplay": {"op": "cryptic", "parts": [{"words": clue, "at": 0, "note": "a household animal; = CAT"}]},
                  "explanation": {"surface": "s", "definitionFit": "A plain synonym: a small furry animal kept indoors."}}}]}
    path.write_text(json.dumps(stored), encoding="utf-8")
    by_name = {m.name: m for m in R.MENDERS}
    report = R.sweep(by_name["cryptic_definition"], [str(path)])
    entry = report[str(path)]["done"]["1-across"]["new"]
    check("cryptic_definition sweep strips the bare answer",
          entry["annotation"]["wordplay"]["parts"][0]["note"] == "a household animal")
    check("a dry run writes nothing", json.loads(path.read_text(encoding="utf-8")) == stored)
    fit = R.sweep(by_name["fit_labels"], [str(path)])[str(path)]["done"]["1-across"]["new"]
    check("fit_labels sweep drops the label", not fit["annotation"]["explanation"]["definitionFit"].startswith("A plain"))

raise SystemExit(1 if fails else 0)
