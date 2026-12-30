# Working through the bad-hint queue

Each report below came from a solver who was reading that clue. It is their
account of why the hint did not help.

## Check the report before acting on it

Treat a report as evidence, not an instruction. The reporter may be wrong. They
may have misread the wordplay, taken the definition for an indicator, or be
objecting to a convention the setter is allowed to use. Work the clue out from
its answer and annotation, then decide whether the site is wrong.

- **The site is wrong:** fix it (see below).
- **The site is right but the page led them astray:** that is still a defect.
  Make the misleading rung clearer. Do not change the annotation to match their
  reading.
- **The site and page are both fine:** change nothing.

For every report, state which of these you concluded and why.

A puzzle's file is `puzzles/<paper>/<year>/<id>.json` (`python3 tools/puzzle_paths.py <id>`
prints it). Do not search the tree for an id.

## A clue that reads wrong may be the scan's, and the scan can be read

A clue that is cut short, garbled, mixed with a neighbour's words ("Motorists' club?
policy. Green soldiers." is three clues of a newspaper column read across) or missing
words is usually the OCR's, and the printed page still holds it whole. Before you
conclude it cannot be recovered, look at the page: `python3 tools/scan_crop.py <puzzle-id>`
prints the path of an image (for a Gale page, the window round the grid, clues under it);
Read that path. If the clues are cut off, `python3 tools/scan_crop.py <puzzle-id> x0 y0 x1 y1`
(fractions of the page) prints a zoom to Read. Only a "no crop" answer means no page image exists.
A correction read off the scan goes in with
`python3 tools/fix_clue_text.py <puzzle-id> <clue-id> "<clue as printed>" "Scan reads: <what the page shows>"`
(the evidence must open "Scan reads: "). Check every clue of that puzzle against the image,
not only the reported one: a column that ran into one clue ran into others.

## Fix the fault everywhere it occurs

The reported clue is a sample. Other clues with the same fault go unreported,
because their readers just leave. For each report you accept, search `puzzles/`
for the same fault before fixing it. Then fix it at the right level:

- the one annotation, if the fault is only in that clue;
- the renderer in `app.js`, if the annotation is right and the page shows it
  wrongly;
- a rule in `tools/validate_annotations.py` and a line in
  `tools/annotate_prompt.md`, if the fault can be matched across the corpus
  without false positives. This is what stops it coming back.

If the fault is real but too fuzzy to match automatically, say so and fix the
clues your search found.

## Finishing

1. Leave `python3 tools/validate_annotations.py <puzzle-id>` passing for every
   puzzle you touched, and `node tools/smoke_test.js` passing if you changed
   `app.js` or `tools/data/`. CI checks the rest of the corpus.
2. For each report you settled, run `python3 tools/reports.py --done <key>`
   with the `r:` key printed under it. A report you checked and rejected counts
   as settled. Leave only the ones you could not decide.
3. Do not commit. The calling script does that.
