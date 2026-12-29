#!/usr/bin/env python3
# `paperErrorNote`, our note of what the paper got wrong: told from the rows of
# tools/data, held to them by puzzle_integrity, and given to a solve run apart
# from the paper's preamble. Fixtures only: no corpus needed.
import _path  # puts tools/ on sys.path

import paper_notes
import puzzle_integrity
import solve_packet
from _check import detailed_got as check, fails

paper_notes.ROWS = {"mephisto-9": "The paper left a bar off."}
paper_notes.MISCOUNTS = {"listener-9": {"says": "1 unclued words", "true": "2 unclued words"}}
check("a hand row is the note", paper_notes.of("mephisto-9") == "The paper left a bar off.")
got = paper_notes.of("listener-9")
check("a miscount row makes its own", got == "The paper prints “1 unclued words”; its printed solution has 2 unclued words.", got)
paper_notes.MISCOUNTS["listener-8"] = {"true": "2 unclued words"}
check("a preamble that gives no count is no mistake", paper_notes.of("listener-8") is None)
check("no row, no note", paper_notes.of("mephisto-8") is None)

faults = puzzle_integrity.paper_note_faults
check("the row's note passes", faults({"id": "mephisto-9", "paperErrorNote": "The paper left a bar off."}) == [])
check("a puzzle with a row must carry it", faults({"id": "mephisto-9"}))
check("a note with no row is refused", faults({"id": "mephisto-8", "paperErrorNote": "x"}))

got = "\n".join(solve_packet.preamble_lines({"preamble": "Printed.", "paperErrorNote": "A bar is missing."}))
check("a solve run is told both, the note as ours", "Printed." in got and f"NOTE ({paper_notes.IS}):\nA bar is missing." in got, got)

raise SystemExit(1 if fails else 0)
