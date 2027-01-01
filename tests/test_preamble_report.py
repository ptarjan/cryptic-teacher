"""`preambleReport`: special instructions in our words end the wait, are read for grants, are never passed off as
the printed wording, and give way to it."""
import sys

import _path  # puts tools/ on sys.path

import file_preambles
import preamble_grants
import preamble_rows
import puzzle_integrity
import puzzle_schema
import validate_annotations
from _check import want_got_colon as check, fails

REPORT = {"from": "blog", "text": "Five across answers are undefined.", "url": "https://example.org/post"}
ENTRY = {"number": 1, "direction": "across", "clue": {"text": "A clue", "enumeration": "3"}}
waiting = {"id": "genius-1", "awaitsPreamble": True, "entries": [ENTRY]}

filed, moved = file_preambles.apply(waiting, {"preambleReport": REPORT})
check("filing it ends the wait", (True, False, False),
      (moved, "awaitsPreamble" in filed, puzzle_integrity.awaits_preamble(filed)))
check("it stands where a preamble does", ("the preamble", True),
      (validate_annotations.theme_source(filed), preamble_grants.unread(filed)))
check("it is not the printed field", False, "preamble" in filed)

grant = {"grants": ["noDefinition"], "words": "answers are undefined"}
check("a grant quotes its text", [], preamble_grants.problems({**filed, "preambleGrants": [grant]}))
check("and only its text", True, bool(preamble_grants.problems(
    {**filed, "preambleGrants": [{**grant, "words": "answers have no definition"}]})))

printed, _ = file_preambles.apply(filed, {"preamble": "Five answers are undefined."})
check("a printed wording replaces it", False, "preambleReport" in printed)
# What the printed preamble does not say stays beside it, and is read after it (Listener 2817).
beside = {"from": "answers", "beside": True, "text": "Every answer loses a letter."}
both, _ = file_preambles.apply({"id": "genius-1", "preamble": "Add the bars.", "entries": [ENTRY]}, {"preambleReport": beside})
check("a report beside the preamble stays", beside, both.get("preambleReport"))
check("and both are read", "Add the bars. Every answer loses a letter.", preamble_grants.stated(both))
for said, puzzle in ((False, both), (True, {**both, "preamble": None}), (True, {**both, "preambleReport": REPORT})):
    flags = []
    puzzle_integrity.check_preamble(puzzle, flags)
    check(f"{puzzle['preambleReport']} with the preamble {puzzle['preamble']!r}", said, any("beside" in str(f) for f in flags))

flags = []
puzzle_integrity.check_preamble({**filed, "preambleReport": {"from": "blog", "text": "x"}}, flags)
check("a blog report names its post", True, any("url" in str(f) for f in flags))

pid, row = next((i, r) for i, r in preamble_rows.held().items() if r.get("preambleReport"))
for said, puzzle in ((True, {"id": pid}), (False, preamble_rows.apply({"id": pid}, row)[0])):
    flags = []
    puzzle_integrity.check_preamble(puzzle, flags)
    check(f"a row {'left off' if said else 'on'} its puzzle's file", said, any("file_preambles.py" in str(f) for f in flags))

# A reading made after the row (tools/read_preamble.py --missing) lives on the file: a row that grants less does not refuse it,
# as canberra-910630's `[]` did. Its report and its own grants must still be there.
step = {"grants": ["noDefinition"], "words": "Five across answers are undefined"}
more = {"grants": ["letterStep"], "words": "across answers are undefined"}
real = preamble_rows.held
for said, in_row, on_file, report in ((False, [], [more], REPORT), (False, [step], [step, more], REPORT), (False, [], [], REPORT),
                                      (True, [step], [more], REPORT), (True, [step], [], REPORT), (True, [], None, REPORT),
                                      (True, [], [more], None), (True, [], [more], {**REPORT, "text": "Another wording."})):
    preamble_rows.held = lambda row={"preambleReport": REPORT, "preambleGrants": in_row}: {"genius-1": row}
    reread = {"id": "genius-1", **({} if report is None else {"preambleReport": report}),
              **({} if on_file is None else {"preambleGrants": on_file})}
    flags = []
    puzzle_integrity.check_preamble(reread, flags)
    check(f"row grants {in_row}, file {on_file} under {report and report['text']}", said, any("file_preambles.py" in str(f) for f in flags))
    if not said:
        check("and the row leaves the later reading on it", (reread, False), preamble_rows.apply(reread, preamble_rows.held()["genius-1"]))
preamble_rows.held = real

# A record of clues alone has no place for grants: it takes the words, and its row still grants (book-9007).
row = preamble_rows.held()["book-9007"]
check("a held record takes its row less the grants", (row["preamble"], False, True),
      ((given := file_preambles.for_clues_only(row))["preamble"], "preambleGrants" in given, bool(row["preambleGrants"])))

# A report worked out from the answers may say that the wordplay builds what goes in, but for a clue it names (listener-2454).
row = preamble_rows.held()["listener-2454"]
lights = [i for g in row["preambleGrants"] for i in g["clues"]]
noon = preamble_rows.apply({"id": "listener-2454", "entries": [
    {"number": int(i.split("-")[0]), "direction": i.split("-")[1], "clue": {"text": "x"}} for i in {*lights, "18-down"}]}, row)[0]
check("its grants quote the report", [], preamble_grants.problems(noon))
check("a clue builds what goes in, but the one the report sets apart", (True, False),
      tuple(preamble_grants.allows(noon, preamble_grants.BUILDS_ENTRY, i) for i in ("8-across", "18-down")))
check("one definition stands mid-clue", (True, False),
      tuple(preamble_grants.allows(noon, preamble_grants.DEFINITION_ANYWHERE, i) for i in ("12-across", "8-across")))

for kind, note in preamble_grants.REPORT_NOTE.items():
    check(f"a run is told a {kind} report is not the printed wording", True, "printed" in note)
check("the schema takes both kinds", True,
      puzzle_schema.SCHEMA["properties"]["preambleReport"]["properties"]["from"]["enum"]
      == list(preamble_grants.REPORT_NOTE))

sys.exit(1 if fails else 0)
