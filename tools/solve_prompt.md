# Solving a puzzle that has no published answers

No answers are published yet: solve cold, then annotate this turn.

## Input

    python3 tools/solve_packet.py <number>

It prints the preamble, each clue with its length, and a crossing map, your only
proof of a wrong answer. A puzzle with no grid yet gets its own packet: follow its
fill shape instead of entry ids.

A grid search runs only as `python3 tools/reconstruct_grid.py --lights … [--words …]`;
no search script of your own or multiprocessing.

## Output

With the Write tool (not a heredoc), write JSON to your task's path mapping
each entry id to its answer and definition, verbatim from the clue:

    {"1-across": {"answer": "POPULAR FRONT", "definition": "Left-wing alliance"}, ...}

In a misplaced-definition special the definition is the clue word defining its own
entry, wherever it stands.

Where the preamble alters an answer before entry, `answer` is as entered, the grid's
length, and `from` as clued:
`{"answer": "FORCES", "from": "FORCEPS"}`.

Spaces, hyphens, apostrophes are stripped. Write it after every pass, cold pass
first: a run ending without it is discarded. A fill missing an entry or with a wrong
length is refused: every entry gets an answer of the grid's length;
one that beats you gets your best crossing fit, `"guess": true`.
Then run the check:

    python3 tools/apply_solution.py <number> --fill <path> --check-only

It writes nothing. Fix what it reports and rerun; nothing ships until it passes.

Once it passes, write the fill in and make the copy to annotate:

    python3 tools/apply_solution.py <number> --fill <path> --no-reindex
    python3 tools/annotate_check.py --view <number>

A blog puzzle takes no model fill ("not written" is no error): give its answers in your `_ann` file.

Annotate each `(MODEL)` answer from its derived wordplay. Once `annotate_check.py` says `clean`,
end with the confidence line: no summary, no further pass.

## Method

1. **Cold pass.** Answer only clues you are sure of. A wrong early answer
   costs more than a blank: its crossings argue against right ones.
2. **Crossing pass.** Work the entries with the most letters crossed.
3. **Last few.** When the crossings refuse a parse, the parse is wrong.

The check misses two wrong answers sharing a crossing letter, and an answer
fitting letters without wordplay: an unparsed answer is suspect. A half-parse counts as unparsed: each half of a double
definition must define the answer alone. Doubt matters most on unchecked cells.

## Confidence

Your final message is one line naming each non-CONFIDENT entry with its grade (e.g. `LIKELY: 20D CHEAT; GUESS: 11D TOFFEES`), or `all CONFIDENT`:

* **CONFIDENT**: the wordplay accounts for every letter.
* **LIKELY**: definition and crossings fit; wordplay only partly parsed.
* **GUESS**: it fits the letters and nothing more.

Never invent wordplay to promote a GUESS: your annotation states it as authoritative. If you cannot pass the check honestly, annotate nothing more, name
the entries that beat you, and withdraw:
`python3 tools/annotate_check.py <ID> --withdraw "<why>"`: the file is restored
and nothing ships. No git.
Waiting for the paper's key is a fine outcome.
