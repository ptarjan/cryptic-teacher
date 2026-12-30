#!/usr/bin/env python3
"""Read a puzzle's preamble for what it lets its clues leave out, before any hint is written.

    python3 tools/read_preamble.py ID [ID ...] [--model M] [--effort E]

Each named puzzle that prints a preamble, or holds a `preambleReport` of one, and has no `preambleGrants`
yet gets one, from a fresh, tool-less model run that sees only the preamble, the clues and any published
answers. The reading is refused unless every phrase it quotes is in the preamble (tools/preamble_grants.py problems), and asked for again once.
The ids written are printed, one a line, for tools/puzzle_worker.sh to commit: a hint run may not
change what is committed (validate_committed.check_hand_filed_unchanged), so the run that writes the hints
is never the one that says what they may leave out. A puzzle held as its clues alone (clues_only/) is not found:
a grant names clues by number and its record has none, so it is read once its solve has given the grid
(tools/puzzle_worker.sh worker_file_unread). Exits 1 when a reading could not be had; the
puzzle then waits for the next run. It exits 75 when the model call itself failed (out of time, a
spent window): that is no verdict on the puzzle. Until a reading is had, no hint run is started on a
due puzzle, at home or in the cloud (due()). A cloud batch makes a first reading itself, by this same command before
the puzzle's hint run (tools/cloud_run.sh), and home files it as it lands the hints (tools/cloud_burn.py
file_readings). A second reading, asked for by a run that withdrew, is home's alone (asked below, ask_path()).

    python3 tools/read_preamble.py --missing tools/_withdrawn_ID.grant --why "..." ID

reads a preamble a second time for a run that withdrew naming the grant it lacked (annotate_check.py
--withdraw --grant; tools/puzzle_worker.sh worker_reread_preamble). The run's claim only sends the reader
back: what is filed is what this reading grants of the named kinds, checked as any reading is, added to
the earlier one. Once per puzzle and preamble (.failed_fills/<id>.reread). The id is printed when a grant
was added; nothing is, when the reading adds none, and the puzzle stays held. The ask is kept
(.failed_fills/<id>.ask) until a reading is had: after a failed call the puzzle is not parked, and the
plain form above has the second reading made before its next run, which parks it if nothing is added.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import traceback
from pathlib import Path

import gitio
import preamble_grants
import puzzle_paths
import puzzle_schema
from enumeration import printed
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file
import groups

ASK = """A cryptic crossword's preamble may change the rules for some of its clues. Say which of these it does:

- "noDefinition": the clue has no word defining its answer (it is undefined, partial, incomplete, unclued, wordplay only, or the preamble defines it). So too where the preamble says the answers of its theme are not labelled, named or identified ("I forgot to label any of the vegetables"): grant it to each clue whose answer is one and is entered whole, by id, not to one that prints a definition of a longer word.
- "letterStep": the clue's wordplay lacks letters of the answer, or builds extra ones, and no clue word says so (clues that lead to a longer or shorter word than the answer are this, for every clue). Add "letters": "any" when that is not exactly one letter. A word or letter printed in the clue that the solver removes first is not this.
- "buildsEntry": the answer is altered before entry and the clue's wordplay builds the ALTERED form, not the full answer. Grant it when the preamble says the subsidiary indications (anagrams and the like) refer to the altered, mutilated or entered forms, even when its definitions refer to the full answers.
- "partnerClue": the preamble says some clues are run together, so one entry's printed text holds the partner's clue as well (the other entry reads "See 12"). Grant it only for the entry whose text holds both, with "clues" naming it, or "across" when every across clue is a pair; it excuses only the words that belong to the partner clue.
- "clueElsewhere": the preamble says some whole clues are printed at the wrong number ("all clues to words of six and seven letters are wrongly numbered", clues misplaced or jumbled within a group), so an entry's clue, definition and wordplay together, stands beside another entry's number. With "clues" name by id every entry it covers (for a length, each one whose printed count is that length), never one it says is correctly numbered. Not this: only the definition or only the wordplay is moved (a clue that contains a one-word definition of the light at its number but belongs as a whole to another word is that), clues printed with no numbers or in alphabetical order, or answers entered at another place.
- "clueReads": the preamble says clues must be put right before they can be solved: they are printed in code ("All Down clues are encoded", "rule-modified clues" beside a rule that changes letters), or each one's second half is printed after another clue's first half ("taken the tail-pieces out of the galley, and replaced ... in different positions"). With "clues" say which, when the preamble does. Not this: a misprint, an extra or a missing word, or whole clues at the wrong number.
- "numeralsAsFigures": the preamble says answers are written in the grid with figures in place of Roman numerals ("figures must be substituted for any of the following Roman numerals"). Not this: digits or numbers in the grid by any other rule, or Roman numerals in the clues only.
- "replacedWord": the preamble says answers are entered as another whole word: a synonym, opposite, translation, slang or foreign equivalent, partner, associate or converted form of the word clued. Give "clues" or "count" when it says which or how many. Not this: answers entered with letters moved, dropped, added, misprinted or reversed.
- "replacedPart": the preamble says part of an answer gives way to other letters before entry (a word in it is swapped for another, an abbreviation completed with other letters). When it says the change is to all or part of an answer ("answers need adjusting in part or wholly", with changes that are not of single letters: a literary link, a theme), grant both this and "replacedWord". Read every sentence for this one: it may stand after sentences about other clues.
- "lettersAsDigits": the preamble says each letter of an answer is entered as a digit standing for it ("the numerical equivalents of the letters: A=1; B=2"). Not this: Roman numerals, or answers that are numbers.
- "fullSquares": the preamble says some squares of the grid take more than one letter ("where letters clash, enter both", "thirteen squares each contain two letters", "there is a clash of letters" in some squares of the finished grid). An item of its own, with no "clues"; its "count" is the number of squares, when the preamble gives it. So too where the squares in which crossing answers clash are left blank in the final grid ("20 squares where crossing words clash should be left blank"). Not this: letters that clash and only one of them is entered, a square left empty where nothing clashes, or a method of entry the solver has to discover for every square ("a consistent method of entry for each square in the grid, whether or not there is an apparent conflict").
- "definitionAnywhere": the preamble says each clue's definition may be at any place in it, or that each clue holds a definition and other indications of the answer "not necessarily in this order", or that a clue is as a whole a reply, remark or passage from which the answer is guessed (the answer sounds like the question the clue replies to), so its defining words have no fixed place. Not this: clues that only have extra or misprinted words, or definitions moved to another clue.
- "anagram", "hidden", "reversal", "first", "last", "homophone", "deletion", "container", "substitution": the preamble says every such clue works that way, so no clue word need signal it.
- Clues that work by sound are "homophone" though the preamble never uses the word: it says a part of the clue clues a word that sounds like the answer (a homonym, homophone or pun of it), or clues the parts of the answer "split by sound". When it sorts the clues into kinds and every kind has such a part ("some clues are in two parts ... other clues are in three parts ..."), that is every clue: one grant, with no "clues" and no "count".
- Printer's Devilry ("each clue is a passage from which the printer has removed a hidden answer, closing the gap") signs two things: the clue defines nothing, and its answer is what the printer deleted. Grant ["noDefinition", "deletion"], for every clue of this kind that the preamble does not except.
- A clue that also indicates what is removed from its answer ("subsidiary indications to the word removed and to the residue to be entered") builds that piece too, and no clue word says to take it out: grant ["buildsEntry", "deletion"] for those clues.
- A preamble that says each clue hides a word "a synonym of which is the answer" signs two steps: grant ["hidden", "substitution"] (the hidden word, then its synonym swapped in: sub(hid(...), HIDDEN, ANSWER)), with "noDefinition" when the clue has no other defining words.

Reply with one JSON object and nothing else:

{"grants": [{"grants": ["noDefinition"], "clues": ["across"], "count": 7, "words": "Seven across clues are undefined"}]}

- "words": the preamble's own words that say so, copied exactly, as few as say it.
- "clues": the clues it covers, when the preamble picks them out by number, direction, length, or a mark printed in the clue: "across", "down", or ids such as "7-down", as the list below has them. Leave it out when the preamble does not say which.
- "count": how many clues, when the preamble gives a number and not which. Leave it out otherwise.
- A preamble often supplies a definition or a signal without saying the clue lacks it: "each across solution is one of a kind, an anagram of which is hidden in the clue", "answers to the asterisked clues are characters in a play". When it says what the answers to some clues are, or how those clues work, read several of those clues against their answers: where they print no word that defines the answer, or none that signals the anagram, grant it, for those clues only. Where they do, grant nothing.
- When such a preamble marks its clues (an asterisk, italics) and the mark is lost below, name the clues it must mean.
- Grant nothing else. A jigsaw, entries altered letter by letter with normal clues, a misprint in the definition, an anniversary, a theme whose clues define their answers: most preambles give {"grants": []}.
"""


REREAD = """
An earlier reading of this preamble was too narrow, or a solver has misread the preamble: a run solving the puzzle gave up
saying {clues} need {kinds}. What it said is below. It is a claim, not the preamble: read the preamble again yourself
and grant only what its own words say, to the clues they cover.
The run said: {why}
"""


def refused(puzzle):
    """What is wrong with a fresh reading, `puzzle` with its `preambleGrants` just read: [] when it may be filed. One
    made in a cloud batch is asked the same as it lands (tools/cloud_burn.py file_readings)."""
    return ([p for p in puzzle_schema.validate(puzzle) if "preambleGrants" in p]
            or preamble_grants.problems(puzzle) + preamble_grants.devilry_problems(puzzle)
            + preamble_grants.removed_clued_problems(puzzle) + preamble_grants.misplaced_problems(puzzle))


def clue_list(puzzle):
    """The puzzle's clues, one a line under its id, as the reader is shown them: of a page whose clues are lines no light holds
    (`offGrid`), those lines too, each title above its own. A light there with no words of its own (`clue.lines`) says nothing."""
    out = []
    for cid, e in groups.clue_holders(puzzle):
        text = printed(e["clue"])
        if "direction" not in e and e.get("heading"):
            out.append(f"[{e['heading']}]")
        if text or "offGrid" not in puzzle:
            out.append(f"{cid}: {text}{' = ' + e['solution'] if e.get('solution') else ''}")
    return "\n".join(out)


def clue_ids(puzzle):
    """The ids a reading may name a clue by."""
    return [cid for cid, _ in groups.clue_holders(puzzle)]


def ask(puzzle, read, hint=""):
    """The grants `read` (prompt -> reply object) finds in `puzzle`'s preamble, checked."""
    clues = clue_list(puzzle)
    note = "" if puzzle.get("preamble") else f" ({preamble_grants.REPORT_NOTE[puzzle['preambleReport']['from']]})"
    prompt = f"{ASK}\nPreamble{note}:\n{preamble_grants.stated(puzzle)}\n\nClues:\n{clues}\n{hint}"
    wrong = []
    for _ in range(2):
        grants = read(prompt + ("\nYour last reply was refused:\n" + "\n".join(wrong) if wrong else "")).get("grants")
        new = puzzle_schema.order({**puzzle, "preambleGrants": preamble_grants.with_counted(
            puzzle, preamble_grants.with_squares_read(puzzle, grants))})
        wrong = [p for p in puzzle_schema.validate(new) if "preambleGrants" in p]
        if not wrong:
            new, dropped = preamble_grants.without_misplaced(new)
            for words in dropped:
                print(f"read_preamble: {puzzle.get('id')}: dropped the clueElsewhere grant of {words!r}: those clues hold their own "
                      "lights' definitions, so they are not at the wrong number; the rest of the reading stands", file=sys.stderr)
            wrong = refused(new)
        if not wrong:
            return new
    raise ValueError("; ".join(wrong))


def widened(puzzle, grants, kinds):
    """The part of the reading `grants` that gives a clue one of `kinds` which `puzzle`'s reading does not."""
    ids = clue_ids(puzzle)
    out = []
    for g in grants:
        got = [k for k in g["grants"] if k in kinds
               and any(g in preamble_grants.of_entry({**puzzle, "preambleGrants": [g]}, i) and not preamble_grants.allows(puzzle, k, i) for i in ids)]
        if got:
            keep = {k: v for k, v in g.items() if k != "letters" or preamble_grants.LETTER_STEP in got}
            out.append({**keep, "grants": got})
    return out


#: main's exit status when a model call failed, or its reading could not be filed: the ask stands, nothing was judged.
DEFERRED = 75


def reread_mark(pid):
    return gitio.live_checkout(puzzle_paths.ROOT) / ".failed_fills" / f"{pid}.reread"


def ask_path(pid):
    """The second reading a withdrawn run on `pid` asked for and nobody has made: {"grants", "clues", "why"}."""
    return reread_mark(pid).with_suffix(".ask")


def due(pid, puzzle):
    """Whether a preamble reading must be had before a hint run on the puzzle `pid`."""
    return preamble_grants.unread(puzzle) or ask_path(pid).exists()


def met(puzzle, asked):
    """Whether `puzzle`'s reading already gives what a withdrawn run asked for, another reading having added it."""
    ids = clue_ids(puzzle)
    want = asked.get("clues")
    return all((all if want else any)(preamble_grants.allows(puzzle, k, i) for i in want or ids) for k in asked["grants"])


def park(pid, why):
    """Record the withdrawal that was left unrecorded while its second reading was still to be made."""
    subprocess.run([sys.executable, str(Path(__file__).with_name("failed_inputs.py")), "record", "annotate", pid,
                    "--judged", "--withdrawn", "--reason", f"the run withdrew its own work: {why}"],
                   stdout=sys.stderr, check=False)


def reread(puzzle, asked, why, read, mark):
    """`puzzle` with what a second reading of its preamble adds of the kinds a withdrawn run named (`asked`:
    {"grants": [...], "clues": [...]}), or None when it adds nothing or this preamble was read again before
    (`mark`, written once a reading is had, so a failed model call does not use it up)."""
    if not preamble_grants.stated(puzzle):
        return None
    said = hashlib.sha256((puzzle.get("preamble") or preamble_grants.stated(puzzle)).encode()).hexdigest()[:16]
    unfiled = mark.with_suffix(".reading").exists()   # that reading was had and never reached the file: it is this one
    if mark.exists() and mark.read_text().strip() == said and not unfiled:
        print(f"read_preamble: {puzzle['id']}: this preamble was already read again once", file=sys.stderr)
        return None
    hint = REREAD.format(kinds=" and ".join(f'"{k}"' for k in asked["grants"]),
                         clues=", ".join(asked.get("clues") or []) or "some clues", why=" ".join(why.split())[:2000])
    new = ask(puzzle, read, hint)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(said + "\n")
    add = widened(puzzle, new["preambleGrants"], asked["grants"])
    if not add:
        return None
    return puzzle_schema.order({**puzzle, "preambleGrants": (puzzle.get("preambleGrants") or []) + add})


def settled(*files):
    """A reading is filed, or judged to add nothing: its ask and the saved reply (`files`) go."""
    for f in files:
        f.unlink(missing_ok=True)


def reply_to(prompt, saved, model):
    """The reply to `prompt`: the one the file `saved` holds, or `model(prompt)`, put there before anything is done
    with it. A reply is paid for, so a step that fails after it costs the next run no second call."""
    try:
        had = json.loads(saved.read_text())
    except (OSError, ValueError):
        had = {}
    if prompt not in had:
        had[prompt] = model(prompt)
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(had, ensure_ascii=False))
    return had[prompt]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--again", action="store_true",
                    help="also read a puzzle whose preamble says clues are run together and whose reading grants no partnerClue; "
                         "its earlier grants stay and the new partnerClue ones are added")
    ap.add_argument("--missing", type=Path, help="the grant a withdrawn run lacked (its .grant file): read the one ID again")
    ap.add_argument("--why", default="", help="with --missing: the run's stated reason")
    args = ap.parse_args(argv)
    asked = json.loads(args.missing.read_text()) if args.missing else None
    failed = 0
    for pid in args.ids:
        path = puzzle_paths.find(pid)
        # A blind run is hiding this puzzle's answers: its file is not the one to write back.
        if path is None or (puzzle_paths.ROOT / ".blind" / f"{pid}.json").exists():
            continue
        puzzle = read_puzzle_file(path)
        again = args.again and preamble_grants.wants_partner(puzzle)
        kept = ask_path(pid)
        if asked:
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps({**asked, "why": args.why}))
        pending = json.loads(kept.read_text()) if kept.exists() else None
        if pending and not asked and met(puzzle, pending):
            kept.unlink()
            pending = None
        if not (due(pid, puzzle) or again):
            continue
        from author_trial import claude, parse_object

        saved = reread_mark(pid).with_suffix(".reading")

        def model(p, saved=saved):
            return parse_object(reply_to(p, saved, lambda q: claude(q, args.model, args.effort, timeout=600)))
        try:
            new = reread(puzzle, pending, pending["why"], model, reread_mark(pid)) if pending else ask(puzzle, model)
        except ValueError as e:   # the reading was had and refused
            print(f"read_preamble: {pid}: {e}", file=sys.stderr)
            saved.unlink(missing_ok=True)
            failed = failed or 1
            continue
        except (RuntimeError, OSError) as e:
            print(f"read_preamble: {pid}: {e}", file=sys.stderr)
            failed = DEFERRED
            continue
        if new is None:
            settled(kept, saved)
            print(f"read_preamble: {pid}: the second reading grants nothing new", file=sys.stderr)
            if not asked:
                park(pid, pending["why"])
                failed = failed or 1
            continue
        if again:
            keep = [g for g in new["preambleGrants"] if preamble_grants.PARTNER_CLUE in g["grants"]]
            if not keep:
                settled(kept, saved)
                print(f"read_preamble: {pid}: the reading found no partnerClue", file=sys.stderr)
                failed = failed or 1
                continue
            new = puzzle_schema.order({**puzzle, "preambleGrants": puzzle["preambleGrants"] + keep})
        try:
            write_puzzle_file(path, new)
        except (ValueError, ImportError, AttributeError, LookupError, TypeError, AssertionError, OSError, SystemExit) as e:
            # The reply and the ask stay, so the next run files the reading with no new call.
            traceback.print_exc()
            print(f"read_preamble: {pid}: its reading is kept, not filed", file=sys.stderr)
            failed = (failed or 1) if isinstance(e, ValueError) else DEFERRED   # ValueError: a guard refused the file
            continue
        settled(kept, saved)
        print(pid)
        print(f"read_preamble: {pid}: {json.dumps(new['preambleGrants'], ensure_ascii=False)}", file=sys.stderr)
    return failed


if __name__ == "__main__":
    sys.exit(main())
