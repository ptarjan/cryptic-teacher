#!/usr/bin/env python3
"""What tools/prereset_backfill.sh's field backfills ask a model for, and of which puzzles.

    tools/backfill_fields.py fields                  # the backlog's fields, in drain order
    tools/backfill_fields.py ids FIELD               # FIELD's puzzles, smallest backlog first
    tools/backfill_fields.py prompt FIELD EXCEPTION  # two lines, FIELD_WHAT and the prompt; exit 3 and why: no backfill
    tools/backfill_fields.py shape-ids LEAD          # "id rule" for every puzzle on a shape rule, LEAD's first
    ids | tools/backfill_fields.py kept RUNS_DIR     # those a carried-over shape queue keeps

Read in the burn's tree (the current directory). A prompt is a prompt-cache prefix: a moved byte is paid for again.
"""
import json
import os
import sys

BACKLOG = "tools/annotation_backlog.json"
SKIPPED = 3


def backlog():
    with open(BACKLOG, encoding="utf-8") as f:
        return json.load(f)


def fields():
    """The file's key order, which is BACKLOG_MARKERS order in tools/validate_annotations.py, so a rule added there
    is drained without anyone editing the burn."""
    return [k for k in backlog() if not k.startswith("_")]


def is_shape(field):
    """A wordplay.<rule> key is a shape rule, not a field to add."""
    return field.startswith("wordplay.") and field != "wordplay.unchecked"


def ids(field):
    """Smallest backlog first: with an unknown amount of quota left, finishing four puzzles beats getting most of the
    way through one. A shape rule's run can only redo the clues tools/shape_queue.py still lists for the puzzle, so a
    puzzle with none pending stays on the backlog but is not bought."""
    out = [pid for pid, _ in sorted(backlog().get(field, {}).items(), key=lambda kv: kv[1])]
    if is_shape(field) and out:
        import clue_bag
        listed = clue_bag.pickable_ids()
        out = [pid for pid in out if pid in listed]
    return out


def shape_ids(lead):
    """[(id, rule)]: the whole shape list, `lead`'s puzzles first, not the puzzles awaiting a preamble."""
    import clue_bag
    import shape_queue
    listed = clue_bag.pickable_ids()
    held = backlog()
    rules = sorted((k for k in held if is_shape(k)), key=lambda k: k != lead)
    out, seen = [], set()
    for rule in rules:
        for pid, _ in sorted(held[rule].items(), key=lambda kv: kv[1]):
            if pid in listed and pid not in seen:
                seen.add(pid)
                out.append((pid, rule))
    # A puzzle listed only by a detector row (poolGap, nestedContainer, ...) is named by that row's rule, not by the
    # lead's, so the burn log charges its run to the rule that asked for it.
    pend = shape_queue.pending()
    for pid in sorted(listed - seen):
        why = pend[pid][min(pend[pid])]
        out.append((pid, "wordplay." + (why.split(":")[0].split(";")[0].strip() or lead.split(".", 1)[-1])))
    return out


def kept(queued, runs_dir):
    """Those of `queued` the shape list still holds, and those with a conversation already under way (a sid file in
    runs_dir). A puzzle with no clue on the list is no tail to clue_bag.py, so it would run alone."""
    import clue_bag
    listed = clue_bag.pickable_ids()
    return [pid for pid in queued if pid in listed or os.path.exists(os.path.join(runs_dir, pid + ".sid"))]


# indicators.for and assembly.anagrams are derived (the op names the type; the evaluator works the shuffle out) and
# refused if written, so a puzzle leaves those lists at the --tighten that follows the migration.
# Spelling is display only (the grid holds letters): tools/fill_spellings.py writes it where it is unambiguous and the
# rest stays a warning, since a model run costs more than the field is worth. An unchecked step is a re-parse, not an
# additive field.
NOT_BACKFILLS = {"spelling.unsaid": "not a backfill (tools/fill_spellings.py fills it); skipped",
                 "wordplay.unchecked": "not a backfill (a re-parse of the step); skipped"}
# field -> (what the prompt calls it, or None for `field`; what it is)
NAMED = {
    "explanation.definitionFit": (
        None, "ONE sentence saying why the answer means the definition; it renders last in the walkthrough"),
    "indicators.note": (
        "`note` on each indicator object (the `indicators` on the `wordplay` tree's ops and on `definitions`)",
        "ONE sentence saying why THOSE words carry THAT instruction — never the generic sentence about what the "
        "device does, and never a word of the answer"),
    "blocks.note": (
        "`notes` entry on each block (the `[words]LETTERS` leaf in `wp`)",
        "ONE sentence saying why THOSE words give THOSE letters, keyed in `notes` by the leaf's words"),
    "explanation.surface": (
        None, "ONE sentence, 25 words max, of the picture the clue pretends to paint — never its mechanics"),
    "indicators.for": (
        "`for` on each indicator object", "the one name from the clue's own `type` whose operation those words signal"),
    "messages": (
        "`hiddenLetter` on each clue the preamble's hidden-letter device touches, and the puzzle's `messages` "
        "(the _ann file's \"messages\" key),",
        "the letter the clue's wordplay adds, omits or misprints, and the phrase those letters spell, as "
        "tools/annotate_prompt.md describes; an omitted letter is written in the wordplay as the prompt's grammar says"),
    "assembly.anagrams": (
        "`assembly.anagrams` entry",
        "{fodder, gives} for the clue's shuffle: every letter that goes in, and what it becomes"),
}
OTHER = "the field as tools/annotate_prompt.md describes it"
# Said after the exception: a hidden-letter run that goes reading the tooling costs several times the clues.
EXTRA = {"messages": (
    " Work from the output of python3 tools/annotate_check.py --view @ and the grammar in tools/annotate_prompt.md "
    "alone: do not Read the puzzle JSON (50 KB+), tools/hidden_messages.py, annotate_check.py, apply_annotations.py, "
    "annotation.py or wordplay.py, and do not read tools/ code to find out how a check works (84 turns of that cost "
    "400k tokens on genius-211, 12-01). Only the clues the preamble's device touches change: write each in the _ann "
    "file with its hiddenLetter, plus the \"messages\" key, in one edit, then run annotate_check.py until clean. A "
    "bare letter the preamble supplies is a piece with no clue words (`ins<in>(X, [two]I + T)`: the T has no "
    "brackets); an extra letter is `del(<part>, L)` with no indicator. If the check still refuses after two edits, "
    "run python3 tools/annotate_check.py @ --withdraw \"<the check's own words>\" and stop: do not debug the "
    "tooling.")}


def prompt(field, exception):
    """(FIELD_WHAT, the prompt) for one of the backlog's fields, `@` and `@PATH@` still to fill; None when it is no
    backfill. `exception` is the burn's SHAPE_EXCEPTION, which every "change nothing else" prompt carries."""
    if field in NOT_BACKFILLS:
        return None
    name, what = NAMED.get(field, (None, OTHER))
    name = name or f"`{field}`"
    if is_shape(field):
        # Worded as a redo: "add the missing wordplay.x" reads as a field to add, and a run says there is none.
        text = ("In this repo, the annotated crossword @ (@PATH@) has hints whose wordplay tree breaks the shape rule "
                "`@RULE@` (a validator check, not a field to add). Run python3 tools/annotate_check.py --view @: the "
                "entries it lists under `flagged` in tools/_puzzle_@.json are the ones to redo. Write a new "
                "annotation for each as the view says, following tools/annotate_prompt.md (appended to your system "
                "prompt), and change nothing else. Run python3 tools/annotate_check.py @ until it reports clean. Do "
                "not commit — the calling script commits.")
    else:
        text = (f"In this repo, add the missing {name} to every annotated clue in @PATH@ that lacks one. It is {what}. "
                "tools/annotate_prompt.md (appended to your system prompt) and docs/STYLE.md set the voice, and read "
                "an existing puzzle that already has the field so yours match. This is ADDITIVE: change nothing else, "
                "do not rewrite existing hints, types, indicator texts or assembly. Run python3 "
                "tools/annotate_check.py @ until it reports clean. Do not commit — the calling script commits."
                f"{exception}{EXTRA.get(field, '')}")
    return f"{name}, {what}", text


def main(argv):
    command, args = argv[0], argv[1:]
    if command == "fields":
        print(" ".join(fields()))
    elif command == "ids":
        print(" ".join(ids(args[0])))
    elif command == "prompt":
        made = prompt(args[0], args[1])
        if made is None:
            print(NOT_BACKFILLS[args[0]])
            return SKIPPED
        sys.stdout.buffer.write(("\n".join(made) + "\n").encode("utf-8"))
    elif command == "shape-ids":
        for pid, rule in shape_ids(args[0]):
            print(pid, rule)
    elif command == "kept":
        print("".join(pid + "\n" for pid in kept(sys.stdin.read().split(), args[0])), end="")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
