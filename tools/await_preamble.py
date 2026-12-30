#!/usr/bin/env python3
"""Hold back a puzzle that cannot be explained without the preamble we lack.

    python3 tools/await_preamble.py <ID> --which   # the entries a run left to the preamble, one line
    python3 tools/await_preamble.py <ID>           # mark the puzzle awaitsPreamble
    python3 tools/await_preamble.py <ID> --release # drop the mark where the paper printed undefined clues
    python3 tools/await_preamble.py <ID> --withhold 4-down "why"  # hint all but this clue instead
    python3 tools/await_preamble.py <ID> --clear "why"  # drop a mark made wrongly

A themed puzzle filed from a blog post often lacks the preamble the paper
printed ("five detectives and their creators are undefined"): the post
paraphrases it at most. Its annotator marks those answers definedByPreamble,
or gives a block the letters the preamble supplies with no clue words, and the
validator refuses both on a puzzle with no preamble. Another run fails
the same way, and no change to the clues mends it, so the verdict is kept on
the puzzle: `awaitsPreamble`. puzzle_integrity.awaits_preamble reads it, the
index row carries it, and both annotation pickers leave the puzzle out until a
preamble or a themeClue is filed, when write_puzzle_file drops the flag. A
puzzle that has either is never marked: what it lacks is a grant
(tools/preamble_grants.py).

--which reads the file as the run left it, before the burn discards it. It
lists the entries only when the missing preamble is the run's sole failure:
the run's file, given a stand-in preamble, validates. Otherwise it prints
nothing, and the run is parked like any other.

Clues the run left blank do not count as a failure of their own: once a
preamble is filed the whole puzzle is annotated again, blanks included, so
holding it loses nothing. Gozo's 13 undefined instruments plus one blank 29A
were parked with an alert this way. At least one entry must lean on the
preamble, though; blanks alone are the worker's business.

--withhold is a person's verdict on one puzzle, never a rule: the puzzle is ordinary but for the one clue the
run could not define, so that clue is withheld (puzzle_io.WITHHELD) and the mark goes, and the others get
their hints. A theme that leaves two clues undefined is a theme, and waits.

--clear is for a mark that was wrong: read clue by clue, every answer is defined in its clue or by a clue it
points to, so no instruction is missing. Say why in the commit too: the file keeps no trace of the mark.

Marking a puzzle also lists what the blogs quote of its instructions (tools/find_preambles.py), to file from.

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
from fetch_puzzle import entry_id
from puzzle_write import write_puzzle_file
from puzzle_io import WITHHELD, read_puzzle_file, withheld_note

# Grants what licenses leaving an answer to it (preamble_grants).
STAND_IN = "The paper's preamble, which we do not hold: some clues lack a definition."
STAND_IN_GRANTS = [{"grants": [preamble_grants.NO_DEFINITION], "words": "some clues lack a definition"}]

#: The start of validate_committed.check_hand_filed_unchanged's refusal of a changed preambleGrants.
GRANTS_CHANGED = "preambleGrants changed"

# A clue left blank ("29A: no annotation. ..."), the shape
# worker_verdict.only_blanks matches.
BLANK = re.compile(r"TAG(,TAG)*: no annotation\.".replace("TAG", "[0-9]+([AD]|-offgrid)(/[0-9]+)?"))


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
    the file fails for anything else too, or has a preamble already, or names
    the clue that stands in for one. Errors that are only blank clues are
    ignored (see the module docstring)."""
    tags = left_to_preamble(puzzle)
    if validate_annotations.theme_source(puzzle) or not tags or undefined_allowed(puzzle):
        return []
    given = puzzle_schema.order(dict(copy.deepcopy(puzzle), preamble=STAND_IN, preambleGrants=STAND_IN_GRANTS))
    # The stand-in grants are ours, so HEAD's file always differs from `given` in them: that refusal is
    # judged on the run's own file instead.
    errors = [e for e in validate_annotations.run_errors(path, given)
              if not BLANK.match(e) and not e.startswith(GRANTS_CHANGED)]
    validate_committed.check_hand_filed_unchanged(puzzle, path, errors)
    return [] if errors else tags


def withhold(path, puzzle, clue_id, why):
    """Withhold the one clue that kept `puzzle` waiting, and end the wait. What is wrong with the ask, or None."""
    entry = next((e for e in puzzle["entries"] if entry_id(e) == clue_id), None)
    if puzzle.get("awaitsPreamble") is not True or entry is None or entry.get("annotation") or not why.strip():
        return f"{puzzle['id']} is not marked, or {clue_id} is no unhinted clue of it, or no reason is given"
    entry[WITHHELD] = withheld_note(why, entry)
    del puzzle["awaitsPreamble"]
    write_puzzle_file(path, puzzle, awaits=False)
    return None


def list_quoted(pid):
    """What the blogs quote of the instructions, on stderr. A site that is down costs the mark nothing."""
    import find_preambles
    try:
        find_preambles.say(pid, find_preambles.look(pid), sys.stderr)
    except (Exception, SystemExit) as error:  # the mark is made; the lookup can be run again by hand
        print(f"await_preamble: blogs not read for {pid} ({error}); tools/find_preambles.py {pid}", file=sys.stderr)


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
    if argv[1:2] == ["--withhold"] and len(argv) == 4:
        wrong = withhold(path, puzzle, argv[2], argv[3])
        print(f"await_preamble: {wrong or argv[0] + ' waits no more, ' + argv[2] + ' is withheld'}",
              file=sys.stderr if wrong else sys.stdout)
        return 1 if wrong else 0
    if argv[1:2] == ["--clear"] and len(argv) == 3 and argv[2].strip():
        if puzzle.pop("awaitsPreamble", None) is not True:
            print(f"await_preamble: {argv[0]} is not marked", file=sys.stderr)
            return 1
        write_puzzle_file(path, puzzle, awaits=False)
        print(f"await_preamble: {argv[0]} awaits no preamble: {argv[2]}")
        return 0
    if argv[1:]:
        print(f"await_preamble: {' '.join(argv[1:])}: no such option", file=sys.stderr)
        return 2
    if undefined_allowed(puzzle):
        print(f"await_preamble: {argv[0]}'s paper printed clues with no definition then (wordplayOnly)", file=sys.stderr)
        return 1
    if validate_annotations.theme_source(puzzle):
        print(f"await_preamble: {argv[0]} holds a preamble or a themeClue already", file=sys.stderr)
        return 1
    puzzle["awaitsPreamble"] = True
    if read_puzzle_file(write_puzzle_file(path, puzzle)).get("awaitsPreamble") is not True:
        print(f"await_preamble: {argv[0]}: the write dropped the mark", file=sys.stderr)
        return 1
    print(f"await_preamble: {argv[0]} awaits its preamble")
    list_quoted(argv[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
