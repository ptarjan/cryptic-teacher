#!/usr/bin/env python3
"""Correct one stored clue's text, keeping everything that indexes it true.

    python3 tools/fix_clue_text.py PUZZLE-ID CLUE-ID "new clue text" "evidence"

CLUE-ID is the entry id ("12-across"). Evidence "Web page: <url>" has code fetch the page and refuse unless
it proves the text (tools/web_clue_proof.py); the row then carries the page's own words. The text goes through
definitions.set_clue_text, so italics follow their words and each definition's
`at` is placed again; a text that leaves a definition absent or ambiguous is
refused naming the clue, and nothing is written. The correction is also filed
as the clue's tools/data/source_clue_wrong row (served text, printed text,
evidence; the served text of an existing row is kept, and its evidence too
when the new text has the same words), so a re-fetch writes the same words.
Editing a puzzle file's clue text by hand instead leaves its annotation
offsets behind."""
import sys

import definitions
import fetch_puzzle as fetcher
import puzzle_write
import puzzle_io
from groups import entry_id
import sharded_table
import validate_committed
import web_clue_proof

TABLE = "source_clue_wrong"


def joined_evidence(row, text, why):
    """The evidence for `text` on a clue whose filed `row` already corrects it. A change that keeps the
    clue's words (a dash, a space) keeps what proved them, `why` after it; a web page's proof is read
    whole, so it stays as it is. A new page reading or web page stands by itself."""
    fresh = validate_committed.page_read(why) or why.startswith(validate_committed.WEB_PAGE)
    if not row or fresh or puzzle_io.clue_words(row[1]) != puzzle_io.clue_words(text):
        return why
    served, _, filed = row
    if filed.startswith(validate_committed.WEB_PAGE):
        return filed if validate_committed.web_page_read(served, text, filed) else why
    return filed if why in filed else f"{filed}. {why}"


def fix(puzzle, eid, text, why):
    """Set clue `eid` of `puzzle` to `text`; return (served text, the row to file)."""
    held = [e for e in puzzle["entries"] if entry_id(e) == eid]
    if len(held) != 1:
        raise ValueError(f"{puzzle['id']} has no single entry {eid!r}")
    old = held[0]["clue"].get("text") or ""
    rows = sharded_table.load(TABLE)
    row = rows.get(f"{puzzle['id']}/{eid}")
    served = row[0] if row else old
    if why.startswith(validate_committed.WEB_PAGE) and not validate_committed.web_page_read(served, text, why):
        # a page's URL as the evidence: code fetches it, and the row carries the page's own words
        url = (why[len(validate_committed.WEB_PAGE):].split() or [""])[0]
        why, refused = web_clue_proof.evidence(url, served, text, str(held[0].get("solution") or ""))
        if refused:
            raise ValueError(f"{puzzle['id']} {eid}: {refused}")
    why = joined_evidence(row, text, why)
    if problems := validate_committed.clue_row_problems(served, text, why):
        raise ValueError(f"{puzzle['id']} {eid}: " + "; ".join(problems))
    definitions.set_clue_text(held[0], text, f"{puzzle['id']} {eid}")
    return served, [served, text, why]


def main(argv):
    if len(argv) != 4:
        raise SystemExit(__doc__)
    pid, eid, text, why = argv
    path = fetcher.puzzle_paths.find(pid)
    if path is None:
        raise SystemExit(f"{pid} is not held")
    puzzle = puzzle_io.read_puzzle_file(path)
    try:
        _, row = fix(puzzle, eid, text, why)
    except ValueError as err:
        raise SystemExit(str(err))
    puzzle_write.write_puzzle_file(path, puzzle)
    sharded_table.update(TABLE, {f"{pid}/{eid}": row})
    print(f"{pid} {eid}: {text!r}")


if __name__ == "__main__":
    main(sys.argv[1:])
