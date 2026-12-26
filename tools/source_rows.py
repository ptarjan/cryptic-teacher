#!/usr/bin/env python3
"""What the source got wrong: the tables of corrections.

Model layer: nothing here writes."""

import lean_tables  # tables held without building the whole thing
import sharded_table  # the big ledgers kept as shard folders



def load_source_table(name):
    """{(puzzle id, entry id): (served, corrected, why)} from tools/data/<name>.json
    (or its shard folder, tools/sharded_table.py), a flat object keyed "puzzle
    id/entry id", one row per line, sorted: writers add different lines, and
    tools/json_merge.py (named in .gitattributes) merges them. Every writer
    replaces a file whole (json_merge.write_atomic), so a read never meets half a file."""
    if sharded_table.sharded(name):
        # A shard is read when a key of it is asked for (tools/lean_tables.py): most processes ask one puzzle's.
        return lean_tables.ShardRows(name)
    held = sharded_table.load(name)
    return {tuple(key.split("/", 1)): tuple(row) for key, row in held.items()}


# The answers the SOURCE got wrong, and what its own clues say they are.
#
# A key with one letter out is invisible to every check this repo has: both
# lights crossing the bad cell agree with each other, so tools/puzzle_integrity's
# CROSS check is silent; both still hold the letters their enumerations count, so
# LENGTH is silent too. The grid is perfectly self-consistent — it is the PAPER
# that is wrong, not the data made of it — and nothing downstream can tell.
#
# So the correction has to be stated somewhere, and the file on disk is not
# somewhere: carry_recovered_clues carries clue text across a re-fetch and
# nothing carries a solution, so one deliberate re-fetch of cryptic-23053
# silently restores the Guardian's letter. This is the statement, and
# correct_source_answers applies it every time an answer is read off a page,
# and corroborate.known_wrong on every write, whichever fetcher made it.
#
# Keyed by puzzle AND entry, holding BOTH values, because an entry is only good
# while the paper is still serving the wrong one. `served` is what the page
# sends, `corrected` is what goes in the file; a page since fixed no longer
# matches `served` and is warned about rather than rewritten — a stale key here
# must be deleted, exactly as a stale key in tools/puzzle_integrity.py's
# PUBLISHED_WRONG must. Liveness is checked at fetch time, the one moment the
# source is actually in front of us, because nothing in this repo's tests
# touches the network; tests/test_source_answer_wrong.py holds the half that can
# be proved offline.
#
# This is for answers the source got WRONG, never for a guess or a preference.
# The note has to be evidence that settles it — an enumeration that splits into
# no words, a light that is not a word, the wordplay, the crossing — and an
# answer merely solved here belongs in `solutions` (tools/apply_solution.py),
# which marks a whole puzzle's fill unofficial. This table is the opposite case:
# an official key, published, with a known error in two of its letters.
#
# The rows live in tools/data/source_answer_wrong/<shard>.json, keyed "puzzle id/entry id".
SOURCE_ANSWER_WRONG = load_source_table("source_answer_wrong")


# The clues the SOURCE serves wrong: a light whose clue text is not the one
# printed, most often a copy of another light's clue. Keyed by puzzle and entry
# like SOURCE_ANSWER_WRONG, holding how the served text opens, the clue as
# printed (words only, no enumeration), and the evidence. Every converter reads
# its clue text through source_clue(), so a re-fetch prints the correction
# again, and tools/validate_annotations.py lets an annotation written for the
# corrected clue land in the same run as the correction. A page that no longer
# serves `served` is taken as it is: the table names an error, not a preference.
# The rows live in tools/data/source_clue_wrong/, keyed "puzzle id/entry id".
SOURCE_CLUE_WRONG = load_source_table("source_clue_wrong")
