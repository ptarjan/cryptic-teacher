"""`preambleReport`: special instructions in our words end the wait, are read for grants, are never passed off as
the printed wording, and give way to it."""
import sys

import _path  # noqa: F401  puts tools/ on sys.path

import file_preambles
import preamble_grants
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

flags = []
puzzle_integrity.check_preamble({**filed, "preambleReport": {"from": "blog", "text": "x"}}, flags)
check("a blog report names its post", True, any("url" in str(f) for f in flags))

for kind, note in preamble_grants.REPORT_NOTE.items():
    check(f"a run is told a {kind} report is not the printed wording", True, "printed" in note)
check("the schema takes both kinds", True,
      puzzle_schema.SCHEMA["properties"]["preambleReport"]["properties"]["from"]["enum"]
      == list(preamble_grants.REPORT_NOTE))

sys.exit(1 if fails else 0)
