# Solving a puzzle that has no published answers

No answers are published yet: solve cold, then annotate this turn.

## Input

    python3 tools/solve_packet.py <number>

It prints the preamble, each clue with its length, and a crossing map, your only
proof an answer is wrong. A puzzle with no grid yet gets its own packet: follow its
fill shape instead of entry ids.

A grid search runs only as `python3 tools/reconstruct_grid.py --lights … [--words …]`;
no search script of your own, no multiprocessing.

## Output

With the Write tool (not a heredoc), write JSON to your task's path mapping
each entry id to its answer and its definition, verbatim from the clue:

    {"1-across": {"answer": "POPULAR FRONT", "definition": "Left-wing alliance"}, ...}

In a misplaced-definition special the definition is the one clue word defining its own
entry, wherever it stands.

Where the preamble has an answer altered before it is entered (a letter dropped, as Nation 3373's
"sacrifice a pawn": a clue counting 7 over 6 cells), `answer` is the letters entered, the grid's
length, and `from` the answer as the clue counts it:
`{"answer": "FORCES", "from": "FORCEPS", "definition": "instrument"}`.

Spaces, hyphens, apostrophes are stripped. Write it after every pass, cold pass
first: a run ending without it is thrown away. A fill missing an entry or with one
of the wrong length is refused, so every entry gets an answer of the grid's length;
one that beats you gets your best fit to its crossings, with `"guess": true`.
Then run the check:

    python3 tools/apply_solution.py <number> --fill <path> --check-only

It writes nothing. Fix what it reports and rerun it; nothing ships until it passes.

## Then annotate

Once the check passes, write the fill in and make the copy you annotate:

    python3 tools/apply_solution.py <number> --fill <path> --no-reindex
    python3 tools/annotate_check.py --view <number>

A blog puzzle takes no model fill: "not written" is no error; give those answers in your `_ann` file.

Annotate each `(MODEL)` answer from the wordplay you derived it by. Once `annotate_check.py` says `clean`,
end with the confidence line below: no summary, no further pass.

## Method

1. **Cold pass.** Answer only clues you are sure of. A wrong early answer
   costs more than a blank: its crossings argue against the right answers.
2. **Crossing pass.** Work the entries with the most letters crossed.
3. **Last few.** When the crossings refuse a parse, the parse is wrong.

The check misses two wrong answers sharing a crossing letter, and an answer
fitting letters without wordplay: an unparsed answer is suspect. A half-parse counts as unparsed: each half of a double definition
must define the answer alone. Doubt matters most on unchecked cells.

## Confidence

Your final message is one line naming each entry not CONFIDENT with its grade (e.g. `LIKELY: 20D CHEAT; GUESS: 11D TOFFEES`), or `all
CONFIDENT`:

* **CONFIDENT**: the wordplay accounts for every letter.
* **LIKELY**: definition and crossings fit; wordplay only partly parsed.
* **GUESS**: it fits the letters and nothing more.

Never invent wordplay to promote a GUESS: your annotation states it with full
authority. If you cannot pass the check honestly, annotate nothing more, name
the entries that beat you, and withdraw with
`python3 tools/annotate_check.py <ID> --withdraw "<why>"`: the file is restored
and nothing ships. No git.
Waiting for the paper's key is a fine outcome.
