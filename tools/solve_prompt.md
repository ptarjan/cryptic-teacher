# Solving a puzzle that has no published answers

Solve cold, then annotate this turn.

## Input

    python3 tools/solve_packet.py <number>

Run only if your task lacks its output. Its crossing map is your only
proof of a wrong answer. With no grid yet, follow its
fill shape instead of entry ids.

A grid search runs only as `python3 tools/reconstruct_grid.py --lights … [--words …]`, or a tool the packet names;
no search script of your own or multiprocessing.

## Output

With the Write tool (no heredoc, no `python3 -c`), write to your task's path one line per
entry, its answer and definition verbatim from the clue:

    1-across|POPULAR FRONT|Left-wing alliance

(JSON, `{"1-across": {"answer": ..., "definition": ...}}`, works.)

In a misplaced-definition special the definition is the clue word defining its
entry.

Where the preamble alters an answer before entry, `answer` is as entered, the grid's
length, and `from` as clued:
`{"answer": "FORCES", "from": "FORCEPS"}`. Altered twice: also `"via": ["<word between>"]`.

A printed answer misread off a scan, or the blog's mistyped: give the right one, plus
`"answerTypo": ["DOPE", "<evidence, 40+ characters>"]`. A crossed misread too big to prove
passes, left blank: don't withdraw.

Write it after each pass; a run ending
without it is discarded. Every entry gets an answer;
one that beats you gets your best crossing fit, `"guess": true`.
Check:

    python3 tools/apply_solution.py <number> --fill <path> --view

Fix and rerun. A pass files it and prints the copy to annotate.

A blog puzzle takes no model fill ("not written" is no error): give its answers in your `_ann` file.

Annotate each `(MODEL)` answer from its wordplay. Once `annotate_check.py` says `clean`,
end with the confidence line, no summary.

## Method

1. **Cold pass.** Only clues you are sure of.
2. **Crossing pass.** Most-crossed entries first.
3. **Last few.** If crossings refuse a parse, it is wrong.

The check misses two wrong answers sharing a crossing letter, and any
unparsed answer: suspect it and, if no word, its crossings. A half-parse is unparsed: each half of a double
definition must define the answer alone; a homophone needs a second, differently spelled word;
a clue with restored letters must make sense throughout.
Before settling for a half-parse, cryptic or double definition, or unclued light off the shared theme, try other fitting words and spellings for letter wordplay.
Choose between words for an unclued light by everything its fellows share, e.g. lacking the theme's letters.
With no wordplay, use the cited text's or the standard spelling unless the clue signals a variant.

## Confidence

End with one line grading each non-CONFIDENT entry (`LIKELY: 20D CHEAT; GUESS: 11D TOFFEES`), or `all CONFIDENT`:

* **CONFIDENT**: the wordplay accounts for every letter.
* **LIKELY**: definition and crossings fit; wordplay partly parsed.
* **GUESS**: it fits the letters only.

Never invent wordplay to promote a GUESS. If you cannot pass honestly, annotate nothing more, name
the entries that beat you, and withdraw:
`python3 tools/annotate_check.py <ID> --withdraw "<why>" [--grant <kind>]`: nothing ships.
No git.
Waiting for the key is fine.
