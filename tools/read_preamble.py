#!/usr/bin/env python3
"""Read a puzzle's preamble for what it lets its clues leave out, before any hint is written.

    python3 tools/read_preamble.py ID [ID ...] [--model M] [--effort E]

Each named puzzle that prints a preamble and has no `preambleGrants` yet gets one, from a fresh,
tool-less model run that sees only the preamble, the clues and any published answers. The reading is refused unless every
phrase it quotes is in the preamble (tools/preamble_grants.py problems), and asked for again once.
The ids written are printed, one a line, for tools/puzzle_worker.sh to commit: a hint run may not
change what is committed (validate_committed.check_hand_filed_unchanged), so the run that writes the hints
is never the one that says what they may leave out. A puzzle held as its clues alone (clues_only/) is not found:
a grant names clues by number and its record has none, so it is read once its solve has given the grid
(tools/puzzle_worker.sh worker_file_unread). Exits 1 when a reading could not be had; the
puzzle then waits for the next run.
"""
import argparse
import json
import sys

import preamble_grants
import puzzle_paths
import puzzle_schema
from enumeration import printed
from fetch_puzzle import read_puzzle_file, write_puzzle_file
from groups import entry_id

ASK = """A cryptic crossword's preamble may change the rules for some of its clues. Say which of these it does:

- "noDefinition": the clue has no word defining its answer (it is undefined, partial, incomplete, unclued, wordplay only, or the preamble defines it).
- "letterStep": the clue's wordplay lacks letters of the answer, or builds extra ones, and no clue word says so (clues that lead to a longer or shorter word than the answer are this, for every clue). Add "letters": "any" when that is not exactly one letter. A word or letter printed in the clue that the solver removes first is not this.
- "buildsEntry": the answer is altered before entry and the clue's wordplay builds the ALTERED form, not the full answer. Grant it when the preamble says the subsidiary indications (anagrams and the like) refer to the altered, mutilated or entered forms, even when its definitions refer to the full answers.
- "partnerClue": the preamble says some clues are run together, so one entry's printed text holds the partner's clue as well (the other entry reads "See 12"). Grant it only for the entry whose text holds both, with "clues" naming it, or "across" when every across clue is a pair; it excuses only the words that belong to the partner clue.
- "clueElsewhere": the preamble says some whole clues are printed at the wrong number ("all clues to words of six and seven letters are wrongly numbered", clues misplaced or jumbled within a group), so an entry's clue, definition and wordplay together, stands beside another entry's number. With "clues" name by id every entry it covers (for a length, each one whose printed count is that length), never one it says is correctly numbered. Not this: only the definition or only the wordplay is moved, clues printed with no numbers or in alphabetical order, or answers entered at another place.
- "numeralsAsFigures": the preamble says answers are written in the grid with figures in place of Roman numerals ("figures must be substituted for any of the following Roman numerals"). Not this: digits or numbers in the grid by any other rule, or Roman numerals in the clues only.
- "definitionAnywhere": the preamble says each clue's definition may be at any place in it, or that each clue holds a definition and other indications of the answer "not necessarily in this order". Not this: clues that only have extra or misprinted words, or definitions moved to another clue.
- "anagram", "hidden", "reversal", "first", "last", "homophone", "deletion", "container", "substitution": the preamble says every such clue works that way, so no clue word need signal it.
- Printer's Devilry ("each clue is a passage from which the printer has removed a hidden answer, closing the gap") signs two things: the clue defines nothing, and its answer is what the printer deleted. Grant ["noDefinition", "deletion"], for every clue of this kind that the preamble does not except.
- A preamble that says each clue hides a word "a synonym of which is the answer" signs two steps: grant ["hidden", "substitution"] (the hidden word, then its synonym swapped in: sub(hid(...), HIDDEN, ANSWER)), with "noDefinition" when the clue has no other defining words.

Reply with one JSON object and nothing else:

{"grants": [{"grants": ["noDefinition"], "clues": ["across"], "count": 7, "words": "Seven across clues are undefined"}]}

- "words": the preamble's own words that say so, copied exactly, as few as say it.
- "clues": the clues it covers, when the preamble picks them out by number, direction, length, or a mark printed in the clue: "across", "down", or ids such as "7-down". Leave it out when the preamble does not say which.
- "count": how many clues, when the preamble gives a number and not which. Leave it out otherwise.
- A preamble often supplies a definition or a signal without saying the clue lacks it: "each across solution is one of a kind, an anagram of which is hidden in the clue", "answers to the asterisked clues are characters in a play". When it says what the answers to some clues are, or how those clues work, read several of those clues against their answers: where they print no word that defines the answer, or none that signals the anagram, grant it, for those clues only. Where they do, grant nothing.
- When such a preamble marks its clues (an asterisk, italics) and the mark is lost below, name the clues it must mean.
- Grant nothing else. A jigsaw, altered entries with normal clues, a misprint in the definition, an anniversary, a theme whose clues define their answers: most preambles give {"grants": []}.
"""


def ask(puzzle, read):
    """The grants `read` (prompt -> reply object) finds in `puzzle`'s preamble, checked."""
    clues = "\n".join(f"{entry_id(e)}: {printed(e['clue'])}{' = ' + e['solution'] if e.get('solution') else ''}"
                      for e in puzzle["entries"])
    prompt = f"{ASK}\nPreamble:\n{puzzle['preamble']}\n\nClues:\n{clues}\n"
    wrong = []
    for _ in range(2):
        grants = read(prompt + ("\nYour last reply was refused:\n" + "\n".join(wrong) if wrong else "")).get("grants")
        new = puzzle_schema.order({**puzzle, "preambleGrants": grants})
        wrong = [p for p in puzzle_schema.validate(new) if "preambleGrants" in p] or preamble_grants.problems(new) + preamble_grants.devilry_problems(new)
        if not wrong:
            return new
    raise ValueError("; ".join(wrong))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--again", action="store_true",
                    help="also read a puzzle whose preamble says clues are run together and whose reading grants no partnerClue; "
                         "its earlier grants stay and the new partnerClue ones are added")
    args = ap.parse_args(argv)
    failed = 0
    for pid in args.ids:
        path = puzzle_paths.find(pid)
        # A blind run is hiding this puzzle's answers: its file is not the one to write back.
        if path is None or (puzzle_paths.ROOT / ".blind" / f"{pid}.json").exists():
            continue
        puzzle = read_puzzle_file(path)
        again = args.again and preamble_grants.wants_partner(puzzle)
        if not (preamble_grants.unread(puzzle) or again):
            continue
        from author_trial import claude, parse_object
        try:
            new = ask(puzzle, lambda p: parse_object(claude(p, args.model, args.effort, timeout=600)))
        except (ValueError, RuntimeError, OSError, TimeoutError) as e:
            print(f"read_preamble: {pid}: {e}", file=sys.stderr)
            failed = 1
            continue
        if again:
            keep = [g for g in new["preambleGrants"] if preamble_grants.PARTNER_CLUE in g["grants"]]
            if not keep:
                print(f"read_preamble: {pid}: the reading found no partnerClue", file=sys.stderr)
                failed = 1
                continue
            new = puzzle_schema.order({**puzzle, "preambleGrants": puzzle["preambleGrants"] + keep})
        write_puzzle_file(path, new)
        print(pid)
        print(f"read_preamble: {pid}: {json.dumps(new['preambleGrants'], ensure_ascii=False)}", file=sys.stderr)
    return failed


if __name__ == "__main__":
    sys.exit(main())
