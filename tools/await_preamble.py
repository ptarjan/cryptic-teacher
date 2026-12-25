#!/usr/bin/env python3
"""Hold back a puzzle that cannot be explained without the preamble we lack.

    python3 tools/await_preamble.py <ID> --which   # the entries a run left to the preamble, one line
    python3 tools/await_preamble.py <ID>           # mark the puzzle awaitsPreamble
    python3 tools/await_preamble.py <ID> --release # drop the mark where the paper printed undefined clues

A themed puzzle filed from a blog post often lacks the preamble the paper
printed ("five detectives and their creators are undefined"): the post
paraphrases it at most. Its annotator marks those answers definedByPreamble,
or gives a block the letters the preamble supplies with no clue words, and the
validator refuses both on a puzzle with no preamble. Another run fails
the same way, and no change to the clues mends it, so the verdict is kept on
the puzzle: `awaitsPreamble`. puzzle_integrity.awaits_preamble reads it, the
index row carries it, and both annotation pickers leave the puzzle out until a
preamble is filed, when write_puzzle_file drops the flag.

--which reads the file as the run left it, before the burn discards it. It
lists the entries only when the missing preamble is the run's sole failure:
the run's file, given a stand-in preamble, validates. Otherwise it prints
nothing, and the run is parked like any other.

Clues the run left blank do not count as a failure of their own: once a
preamble is filed the whole puzzle is annotated again, blanks included, so
holding it loses nothing. Gozo's 13 undefined instruments plus one blank 29A
were parked with an alert this way. At least one entry must lean on the
preamble, though; blanks alone are the worker's business.

A paper and year whose style profile allows `wordplayOnly` printed clues with no
definition (the Times to 1959: "Visit Cade (anag.)"), so there an undefined
answer shows no missing preamble: --which lists nothing, no mark is made, and
write_puzzle_file drops one made before the profile reached that year.
"""
import copy
import re
import sys

import annotation
import preamble_grants
import puzzle_paths
import puzzle_schema
import style_profile
import validate_annotations
import validate_committed
from fetch_puzzle import read_puzzle_file, write_puzzle_file

# Grants what licenses leaving an answer to it (preamble_grants).
STAND_IN = "The paper's preamble, which we do not hold: some clues lack a definition."
STAND_IN_GRANTS = [{"grants": [preamble_grants.NO_DEFINITION], "words": "some clues lack a definition"}]

#: The start of validate_committed.check_hand_filed_unchanged's refusal of a changed preambleGrants.
GRANTS_CHANGED = "preambleGrants changed"

# A clue left blank ("29A: no annotation. ..."), the shape puzzle_worker.sh's
# worker_only_blanks matches.
BLANK = re.compile(r"[0-9]+[AD](,[0-9]+[AD])*: no annotation\.")


def left_to_preamble(puzzle):
    """The tags of the entries whose annotation leans on the preamble: it
    defines them, or a block takes letters no clue word gives (Genius 135's
    body parts, which the preamble says the wordplay leaves out). Read off
    annotation.view_puzzle(), which derives the file's blocks."""
    return [f"{e['number']}{'A' if e['direction'] == 'across' else 'D'}"
            for e in annotation.view_puzzle(puzzle).get("entries") or []
            if (e.get("annotation") or {}).get("definedByPreamble") is True
            or any(b.get("gives") and not b.get("clueFragment")
                   for b in (e.get("annotation") or {}).get("blocks") or [])]


def undefined_allowed(puzzle):
    """Whether the puzzle's paper printed clues with no definition in its year (style_profile, wordplayOnly)."""
    return style_profile.of(puzzle).allows_flag("wordplayOnly")


def which(path, puzzle):
    """The entries that make the run's file wait for its preamble, or [] when
    the file fails for anything else too, or has a preamble already. Errors
    that are only blank clues are ignored (see the module docstring)."""
    tags = left_to_preamble(puzzle)
    if puzzle.get("preamble") or not tags or undefined_allowed(puzzle):
        return []
    given = puzzle_schema.order(dict(copy.deepcopy(puzzle), preamble=STAND_IN, preambleGrants=STAND_IN_GRANTS))
    # The stand-in grants are ours, so HEAD's file always differs from `given` in them: that refusal is
    # judged on the run's own file instead.
    errors = [e for e in validate_annotations.run_errors(path, given)
              if not BLANK.match(e) and not e.startswith(GRANTS_CHANGED)]
    validate_committed.check_hand_filed_unchanged(puzzle, path, errors)
    return [] if errors else tags


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    path = puzzle_paths.find(argv[0])
    if path is None:
        print(f"await_preamble: no puzzle file for {argv[0]}", file=sys.stderr)
        return 1
    puzzle = read_puzzle_file(path)
    if argv[1:] == ["--which"]:
        print(" ".join(which(path, puzzle)))
        return 0
    if argv[1:] == ["--release"]:
        if puzzle.get("awaitsPreamble") is not True or not undefined_allowed(puzzle):
            print(f"await_preamble: {argv[0]} is not marked, or its paper defined every clue: it stays as it is", file=sys.stderr)
            return 1
        write_puzzle_file(path, puzzle)  # which drops the mark
        print(f"await_preamble: {argv[0]} awaits no preamble")
        return 0
    if undefined_allowed(puzzle):
        print(f"await_preamble: {argv[0]}'s paper printed clues with no definition then (wordplayOnly)", file=sys.stderr)
        return 1
    if puzzle.get("preamble"):
        print(f"await_preamble: {argv[0]} holds a preamble already", file=sys.stderr)
        return 1
    puzzle["awaitsPreamble"] = True
    write_puzzle_file(path, puzzle)
    print(f"await_preamble: {argv[0]} awaits its preamble")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
