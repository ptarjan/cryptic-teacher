"""What every row of SOURCE_ANSWER_WRONG and SOURCE_CLUE_WRONG says of its puzzle, held against the file.

The tables name some 34,000 puzzles. tests/test_puzzle_invariants.py reads every puzzle there is, a third of them in each of
its slices, and hands each to Rows.take() as it goes; tests/test_source_answer_wrong.py, which says what the tables are
for, once read the same files again. A row whose puzzle no slice was handed is a fault too (Rows.left).
"""
import re

import _path  # puts tools/ on sys.path
import source_rows
import provenance
import validate_annotations as V
import validate_committed
from check_source_answer_table import row_problems
from groups import clue_holders, is_pointer, label_cut, pointer_target

_whole_distance = validate_committed.edit_distance


def edit_distance(a, b):
    """validate_committed.edit_distance, asked only of what lies between the start and the end the two share, which no
    shortest edit touches: a mended misread is a letter or two of a clue, and all of it was 13 s of CPU over the table."""
    start = 0
    while start < min(len(a), len(b)) and a[start] == b[start]:
        start += 1
    end = 0
    while end < min(len(a), len(b)) - start and a[-1 - end] == b[-1 - end]:
        end += 1
    return _whole_distance(a[start:len(a) - end], b[start:len(b) - end])


validate_committed.edit_distance = edit_distance


def doubled_start(served, printed, why):
    """Whether a row only drops one fragment that begins the very word after it ("for print printing"),
    its evidence being an earlier reading and the page text: a line break read twice, not a reword."""
    if not why.startswith("OCR doubled the start of a word"):
        return False
    return any(served[:m.start(1)] + served[m.end():] == printed
               and served[m.end():].lower().startswith(m.group(1).lower())
               for m in re.finditer(r"([^\W\d_]{2,})[-',]*\s*", served))


def cut_pointer(served, printed):
    """Whether a row only cuts what ran on after a linked light's bare pointer ("See 19 words required. Copies ..."
    to "See 19"): the pointer itself is as served, so no clue is reworded."""
    return is_pointer(printed) and re.match(re.escape(printed) + r"(?!\w)", served) is not None


def linked_pointer(printed, eid, entries):
    """Whether a row gives a linked light the bare pointer at its own leader: the file's group says the light is a
    later leg of that leader's answer, so what was read there (a page footer, "Set 6.") was no clue to reword."""
    return any(eid in (e.get("group") or [])[1:] and pointer_target(printed) == e["number"] for e in entries)


def run_in_end(served, printed, rows):
    """Whether a row only gives a clue back its end, which another row of the puzzle takes off the front of a linked
    clue, where it ran in ahead of that clue's label (link_see_pointers._cut_label)."""
    end = printed[len(served):].strip() if printed.startswith(served) else ""
    return bool(end) and any(other.startswith(end + " (") and not now.startswith(end) for _, (other, now, _) in rows)


def by_puzzle(table, mine):
    held = {}
    for (pid, eid), row in table.items():
        if mine(pid):
            held.setdefault(pid, []).append((eid, row))
    return held


def answer_problems(pid, rows, puzzle):
    return [p for eid, row in rows for p in row_problems(pid, eid, row, puzzle)]


def clue_problems(pid, rows, puzzle):
    bad = []
    entries = dict(clue_holders(puzzle)) if puzzle else {}
    ocr = bool(puzzle) and puzzle["source"].get("retrievedFrom") in provenance.OCR_CHANNELS
    for eid, (served, printed, why) in rows:
        ent = entries.get(eid)
        if not ent:
            bad.append(f"{pid} {eid}: no such entry")
        else:
            # One rule with tools/discard_clue_rows.py, which drops such a row
            # before the burn commits it: the file holds the printed clue, the
            # text changes, and the note is evidence.
            for problem in V.clue_row_disk_problems(ent["clue"].get("text"), served, printed, why):
                bad.append(f"{pid} {eid}: {problem}")
        if why.startswith(validate_committed.SUPPLIED) and not validate_committed.supplied_pointer(printed, why):
            bad.append(f"{pid} {eid}: evidence says the filer supplied {printed!r}, which is no bare pointer")
        # An OCR'd clue's correction mends a misread, never rewords the clue,
        # unless it was read off the scan.
        if ocr and \
                not V.page_read(why) and not V.web_page_read(served, printed, why) and not doubled_start(served, printed, why) and \
                not cut_pointer(served, printed) and not linked_pointer(printed, eid, puzzle["entries"]) and \
                not validate_committed.supplied_pointer(printed, why) and \
                not label_cut(served, printed, eid, puzzle["entries"]) and not run_in_end(served, printed, rows) and \
                V.ocr_misread_edits(served, printed) > V.OCR_MISREAD_EDITS:
            bad.append(f"{pid} {eid}: an OCR clue reworded, not a misread mended")
    return bad


class Rows:
    """The rows of the puzzles `mine` (a function of the id) says yes to."""

    def __init__(self, mine):
        self.left = {"answers": by_puzzle(source_rows.SOURCE_ANSWER_WRONG, mine), "clues": by_puzzle(source_rows.SOURCE_CLUE_WRONG, mine)}
        self.count = sum(len(rows) for table in self.left.values() for rows in table.values())
        self.bad = {"answers": [], "clues": []}

    def take(self, pid, puzzle):
        for table, problems in (("answers", answer_problems), ("clues", clue_problems)):
            rows = self.left[table].pop(pid, None)
            if rows:
                self.bad[table] += problems(pid, rows, puzzle)

    def rows_of(self, pid):
        """The rows still held against puzzle `pid`, as text: part of what keys a kept verdict of it (tests/_swept.py)."""
        return repr([sorted(self.left[table].get(pid, [])) for table in ("answers", "clues")])

    def found_right(self, pid):
        """Whether every row of `pid` has been judged with nothing to say: no table names it among its problems."""
        return not any(problem.startswith(f"{pid} ") for bad in self.bad.values() for problem in bad)

    def passed(self, pid):
        """`pid` came, and its rows were found right before: they are not judged again."""
        for table in ("answers", "clues"):
            self.left[table].pop(pid, None)

    def end(self):
        """The problems of each table, with those of the rows whose puzzle never came."""
        for pid in {*self.left["answers"], *self.left["clues"]}:
            self.take(pid, None)
        return {table: "; ".join(bad) or "none" for table, bad in self.bad.items()}
