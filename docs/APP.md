# Cryptic Teacher app rules

This file covers how the app presents annotations and how the site is built and
deployed. The rules for *writing* annotations are in `STYLE.md`, which the
nightly annotator reads whole. Nothing here can be acted on by a run that holds
a single puzzle file, which is why the two files are separate.

Terms used below:

- **rung**: one step of a clue's hint ladder (indicators, definition, type,
  blocks, walkthrough).
- **family**: the coarse clue category the type rung names (for example
  *Rearrangement*). **type**: the precise annotation `type` (for example
  `charade + alternate letters`).
- **the smoke test**: `tools/smoke_test.js`, which runs the real `app.js`
  against a fake DOM (`tools/fake_dom.js`) and every puzzle file.
- **the validator**: `tools/validate_annotations.py`.

## Hint ladder

### Structure

- **Rungs are built per clue.** A rung exists only if it carries new
  information. No indicators means no indicator rung. No rung may restate an
  earlier one. See `ladderSteps()` in `app.js`. The ladder length varies by
  clue and is drawn as the step track (below).
- **A puzzle that is not a cryptic has no cryptic rungs.** The index row's
  `style: "straight"` (`tools/puzzle_style.py`: the 1930 Listeners and Times,
  a 1970 Guardian run) drops the indicator, type and blocks rungs, leaving the
  definition and the walkthrough, and `#puzzle-style` says above the clues why
  (`#puzzle-style-elsewhere` where the puzzle has `wordplayElsewhere`: its clues do hold wordplay, for other answers).
  Difficulty, the family counts and the hinting queues leave these puzzles
  out or take them last. The picker, the archive and the puzzle page say
  "not rated" and why (`puzzle_style.UNRATED`), never a blank.
- **The order has one source: the key order of `steps` in
  `tools/data/site_words.json`.** The index carries it to the app as `words`, and
  `tools/build_readme.py` numbers the README's rung list from the same file. The
  smoke test asserts every clue numbers its rungs in that order. Never write
  the order down anywhere else. The current order is indicators, definition,
  type, blocks, walkthrough:
  - the indicator rung is the cheapest (it names the mechanism and leaves the
    definition to find);
  - naming the definition hands over half the clue;
  - the family is usually already given away once you have both (`spentBy`).
- **One hint buys one unit; a note never hands over a later one.** A unit is an
  indicator, the definition, the type, one piece, one grid letter or the
  Solution. The indicator rung prints no model prose: each indicator's sentence
  is built from its operation (`for`), say "tells you to take how a word sounds,
  not how it is spelled", because the annotator's own note names the word the
  indicator acts on or what it means. That note is shown with the step-by-step,
  once the pieces are out. A piece's note may say what its piece is, never spell
  a later piece (`tools/hint_leaks.py`, enforced on a run's new clues by
  `tools/annotate_check.py`).
- **The ladder is tiered** (`RUNG_TIER` in `app.js`). Within a tier you choose
  freely; across tiers you cannot.
  - Tier 0 is what the clue asks you to spot: indicators, definition, type. Take
    them in any order. Finding the definition is most of the skill, so wanting
    the indicators must not cost you it.
  - Tier 1 is the building blocks. They unlock only once every tier-0 rung this
    clue has is up.
  - Tier 2 is the walkthrough. It unlocks after the blocks.
  - Later rungs restate earlier ones on the way to the answer, so letting
    someone skip straight to the walkthrough would not be a ladder.
- **The step track** (`#hint-track`) replaced the numbered button row, the
  locked buttons and the meter sentence. One chip per step the clue has, in
  step order, named Indicator, Definition, Clue type, Pieces, Solution: open
  (outlined; tapping selects it as a tab and scrolls to its note; the selected
  tab, or the current step before any is open, is filled in its colour with a
  3px bottom bar, and its note carries a left accent in that colour, and its
  name carries a tick whether it was worked out or paid for), available (outlined; tapping only CHOOSES the step: it
  opens its question, opens at once when that is free, or becomes the current
  step, heavier outline) or locked (dim, "– Name"). `#hint-meter` now holds
  only the blog badge. There is no Next building block button: the Pieces formula's blank chips are the question. Tests read
  the old row shape through `registry["hint-rungs"]` in `tools/fake_dom.js`
  (a chip tap that only chose a step is followed by the help button, and Reveal
  answer is appended from the help bar).
- **One clue on the phone** (hints redesign step 9). At width 700px or less
  `#hint-clue` is moved out of `#hint-panel` to sit just before `#grid-wrap` in
  `.left-col` (`placeClueRow`, boot.js, at boot and on the media query's
  change; wider screens keep it as the panel's first child) and is
  `position: sticky` at the top of the page, so the clue stays on screen while
  the grid and panel scroll under it. A `visualViewport` scroll/resize listener
  writes the visible top into `--vv-top` so the row follows the page when the
  iOS keyboard pans it. It is hidden with the panel. `visibleBand()` trims the
  row's height off the top of the band; the letter strip's tap places
  `#hint-pattern` rather than the clue; and a tap on the clue keeps the
  keyboard (`keepKbd`). The old `#clue-strip` is gone.
- **After solving** (`isEntrySolved`): every step stays on the track. The
  open ones are tabs as before; each one still shut is a free `avail` tab whose
  tap goes through `openStep` (no question, no `data-arm`, no cost text: a
  solved clue's hint count is frozen, `hintsCharged`) and becomes the selected
  tab. The help button, Reveal letter and Letters go. Nothing opens
  before a tap and what was open stays open. The "Good clue?" vote (`#hint-vote`) sits
  under the bar. The save format is unchanged.
- **One help button** (`#guess-tell`, accent colour, drawn by `tellHTML` and
  decided by `helpTarget`, help.js). It sits in `#tell-slot` inside the
  question card, right under the prompt (`guessHTML`'s `tell` argument), or,
  for a step with no question (Solution, a piece handed over, a step chosen on
  the track), in that step's card (`nextCardHTML`: the chosen step's panel
  carries `data-nonask`, else a `.help-next` card under the notes). A tap on a
  clue word rewrites only the slot (`repaintTell`). The help bar (`#hint-escape`,
  a wrapping row under the panel) holds only Reveal letter, Letters and a "More".
  While words are picked it reads Lock in “<picked words>” (truncated, escaped):
  free, no `data-arm`. A family question never has a Lock in. With nothing
  picked it reads "Just tell me · 1 hint" in a question and "Show me · 1 hint"
  in a step's card (no price when free), the only way to pay for the
  explanation: it reveals the current step (the question on the table, else the
  chosen step, else the next piece, else the first open tier) and a paid one
  takes two taps ("Tap again · 1 hint"; `data-arm` is `<rung>-tell` for a live
  question, else `<rung>` or `blocks-<n>`). fake_dom boots `CT_ONE_TAP` by
  default, so arming shows only through `data-arm` or twoTap boots. There is no
  "Check my answer" (`#guess-check` is gone) and no "Skip for now": choosing
  another step is the skip. A right Lock in (`finishGuess`) opens the step as
  worked out with the green verdict; a wrong one opens nothing and keeps the same question on the table
  (`S.guessing` is rebuilt with empty picks; the miss is charged on the ledger,
  see "Hint costs", so the step can never be earned afterwards), with a `.step-result.miss` "Not quite — …" line
  from `carriedResultHTML` (`missText`: while picks are kept it says to change
  them or take them off to tap “Just tell me”; with none picked, "try again, or
  tap “Just tell me”"; `repaintTell` rewrites it as picks change), shown only while that
  question is in front (`carriedFor`). A right one is kept in `S.lastGuess` (a
  tell clears it) and the next step's panel, a question or a no-question card
  (`nextCardHTML`), opens with "✓ <Step>: right", because a right answer moves
  straight on and its verdict goes behind its tab. The first lock-in on a step is the one that
  can earn it: on Pieces misses are per piece, and a piece right after a miss
  costs nothing more (`tools/smoke/rung_rules.js`). "More" (always in the markup, `hidden` until
  tapped) holds Reveal answer, Report a bad hint and the blog link; Reveal
  answer moves into the bar row when no step is left to show.
  All of this unsaved panel state is keyed by clue ("1-down"), not by puzzle, so `openPuzzle`
  drops it (`forgetPanel`); new state of that kind is cleared there too
  (`tools/smoke/puzzle_switch.js`).
- **Locked rungs are shown disabled, not hidden**, so the solver sees what is
  coming. Each button reads "N · <rung question>". The recommended next rung
  leads as the plain button; the rest of its tier are quiet ghost buttons. A rung keeps its ladder number
  whichever order it is taken in, so gaps in the numbering show what was
  skipped.
- **A building block that costs a hint takes two taps.** Paul: "If a building
  blocks can't be free it should make me click twice to confirm I want it."
  `rungCosts` decides: the group is unsolved, and the tap hands over one
  piece on sale (`pieceSold`), by "Show me" or "Just tell me". The first such tap relabels the help button "Tap again · 1 hint" in
  red (every paid button says the same); the same button again reveals. A click elsewhere, focus
  moving away, or 4 seconds puts it back. Free taps (a question to answer, a
  Pieces opened on its shape alone, a solved clue) stay one tap.
  `tests/test_block_confirm.js` covers it.
- **Revealed rungs are a set, not a count.** `hintsShown` maps entryKey to rung
  keys. An integer can only say "the first N", which would force every lower
  rung open with any higher one. Do not reintroduce a scalar.
- **A rung a clue does not have must never gate one it does.** Many clues have
  no indicator rung and no blocks rung. Availability is computed from this
  clue's steps, not a fixed list.
- **Rung names do not vary by clue.** A rung's label is a function of its key
  alone (`steps` in `tools/data/site_words.json`). The names of unbought rungs are on screen the
  whole time, so a name that varied by type would be a free hint. On a
  semi-&lit hidden word, a button reading "How can the whole clue be the
  definition?" gives away the whole trick. The same goes for "Where does the
  clue split?", "What is the clue really describing?", "What each half means",
  and a singular/plural indicator label, which reveals the count. A rung asks
  its question; the answer is what you pay for. The smoke test fails if any
  rung is named more than one way anywhere in the corpus.

### Hint costs

The rules, one per line:

1. You pay only for units you have not shown you know. A unit is one step
   (Indicator, Definition, Clue type, Solution, the revealed answer), one piece
   or one grid letter, and costs one hint at most, once.
2. Proving is free: a right Lock in, the right family, typing the answer.
   Pointing, the shape, letter counts and the enumeration are always free.
3. A wrong proof counts as asking. The unit is charged its one hint at the
   miss, the miss is saved with the puzzle (it survives a reload, a puzzle
   switch and a sync), and a right answer or "Just tell me" afterwards adds
   nothing.
4. The price belongs to the unit, never the route or the surface. A step
   opened free because its content is already on screen (the Clue type once
   Pieces names the mechanism; Reveal answer once the Solution is up) costs
   nothing. The spotting steps make the Clue type free too, but only imply the
   family, so its tab still asks when tapped (`typePrinted` decides the
   question, `typeOnScreen` the price): right, wrong or told, it costs nothing,
   and it is never put in front unasked.
5. One hint never completes the answer: the last piece is the Solution's.
   Reveal answer costs the Solution plus every step the solver has not paid
   for or proved, capped at what the empty squares would cost one letter at a
   time, and its button shows that price before the tap.
6. Free tools never deal what has not been shown.

**One ledger.** The charges live in the save (`hintSave`/`loadHints`,
hints.js) and are read through one set of functions in ledger.js:

- **One indicator, one step.** A clue with several indicators has one step
  per indicator (`indicators`, `indicators2`, ...; `indicatorKey`), each shown,
  worked out, missed, bought and charged under its own key like any other step.
  The question asks for the indicators not yet open and a right Lock in proves
  whichever of them the words name, each as its own unit; a wrong one charges
  the step asked for, once. On screen the units are one step: one Indicator
  chip and one panel (`indicatorGroup`, help.js). While any is shut the
  chip asks for the next (the unit asked or chosen, else the first shut one),
  and the question lists the indicators found so far above it; with some open
  and some left the chip carries a "+" (more to find, never how many). Once
  all are open the chip is a tab for the panel, which lists every indicator
  under "Spot the indicator words". Each unit's note speaks of its own
  indicator only.
- `hintsShown` (steps on screen), `hintsEarned` (worked out), `hintsMissed`
  (a wrong answer was given) and `hintsGiven` (opened free, already on screen),
  each a list of step keys per clue. `stepCharged` is the rule: missed, or
  shown and neither earned nor given. A miss outranks an earn from another
  device.
- `piecesPaid`: the pieces charged per clue, bought or missed (`chargeMiss`,
  `payPiece`).
- `lettersRevealed`: the squares a letter was revealed in, one key per square
  ("x,y", or "<entry id>#<n>" off the grid). One revealed letter is one hint
  in the total, counts against every clue through its square, and a second
  reveal of the same square is free. `revealsUsed` is read from older saves as
  letters charged to one clue and never written.
- `chargedNow` (a clue's steps and pieces), frozen into `solvedWith` at the
  solve; `clueLetters`/`lettersCharged` (its letters); `hintTotal` (the
  puzzle's figure). The score bar, the clean star (`cleanSolve`), the finish
  tally, the recap and the stats page all read these.
- `hintsBought`: the steps Reveal answer paid for without opening them.
- `revealPlan` is the one price of Reveal answer: the Solution (1), plus each
  step not on screen and not already charged (the Clue type is free when
  Pieces or both spotting steps open it), plus each piece on sale that is not
  yet paid, bar the piece held for the Solution; the squares not yet right
  and not already revealed cap it (`byLetters`: the squares are then the
  charge and the answer is free). A piece paid by a miss that ends up as the
  held last piece is the Solution's and is not counted again (`chargedNow`).
  The button label, its two taps and `fillAnswer` all read the plan.
- `rungCosts` is the price label: a unit already charged opens for nothing,
  so "Just tell me" after a miss carries no price.

`sync/merge.js` unions every list and the square set, so a charge made on one
device is never handed back by another.

### What each rung says

- **Never write a count into prose next to the list it counts.** Number words
  come from `.length`, always.
- **The indicator rung says what each indicator does, and its `note` says
  why that word means it.** Each entry of `indicators` is
  `{"text", "for", "note"}`: `text` is the clue words verbatim, `for` the
  `clue_types.json` type it signals (one of the annotation's own types), `note`
  one sentence naming the sense of the word that carries the instruction. A
  general sentence ("it tells you to shuffle the letters") is the same on every
  anagram, so it feels empty to pay for. Example note: "'stable? No' means
  unstable, and unstable will not stay in the order it is given."
  - The notes render before the answer, so the validator checks them for answer
    leaks (`EARLY_RUNG_FIELDS` in `tools/validate_annotations.py`).
  - An indicator with no `note` but a `for` is shown with the operation its
    `for` names; an indicator is credited to its own `for` and nothing else.
- **No filler around real content.** When every indicator has a note or a
  `for`, that list is the whole indicator rung. No "this clue does two
  things", no list of operations, no "which word calls for which is the step
  to work out here". The type-derived sentence is said only when some
  indicator has neither. The smoke test enforces this structurally, not by
  banned phrases: remove the notes from a fully-noted rung, and what is left
  must be empty, apart from the rule chip below.
- **The indicator and type rungs end on a rule chip.** A small "rule" chip at the
  end of the rung's last line opens, in place, one line that
  says what the device's words usually mean in any clue and lists other words
  that do the same job ("“occupying” usually means: put one piece inside
  another; also: in, about, around…"), then links to that device's section of
  /learn/. Everything else on a rung explains this one clue; this line is the
  skill to reuse. The rules are a static table in app.js, `DEVICE_RULES` keyed
  by clue type (an indicator's `for`) and `FAMILY_RULES` keyed by family (the
  type rung names only the family, so its rule covers the whole family). The
  table is fixed text, so it obeys the early-rung rules: the line goes through
  `maskAnswer`, and any example word the clue prints is dropped, since on the
  type rung it would point at the indicator. Each `learn` id is a section id in
  `tools/tutorial.html`; the smoke test fails on a missing one, or on a type or
  family with no rule.
- **The finish box recaps what you needed.** Under the tally, "What you used
  today" lists each clue type in a clue that took a hint (a revealed letter is one),
  with the hints summed, not split from letters,
  with how many such clues, each linked to its /learn/ section. It is derived
  from the saved ladder state in `ct:<id>`, so a reopened or synced puzzle shows
  the same recap and nothing new is stored.
- **Do not refer to the surface picture with a definite noun phrase you never
  introduced** (for example "the impromptu band" in a walkthrough that never
  mentioned a band). Name the picture in the clue's own words. See
  `tools/annotate_prompt.md`.
- **The walkthrough ends by saying why the answer means the definition.** This
  is `explanation.definitionFit`. It is required on every annotation and rendered just
  before the answer. Explain the relation without a label ("Synonym:" is noise,
  and annotate_check drops it): plain synonym, definition by example, a
  sense mostly found in crosswords, a technical or regional use, a whole-phrase
  idiom. Restating the definition with the answer substituted in ("an army ant
  is a crawler") is a validator error. `check_definition_fit` catches it: the
  fit has no content word that is not already in the definition or the answer.
  A definition's `note` is different: it justifies a definition that disagrees with
  the answer grammatically. Every clue has a fit; only a few need a note.
- **The type rung names the family, never the precise type.** Saying
  `charade + letter selection` hands over the whole mechanism. Families, in
  match order (first match wins, so the dominant mechanism of a compound type
  decides):
  1. **Double or cryptic definition**
  2. **&lit**
  3. **Anagram**: anagram, cycling
  4. **Homophone**: homophone, spoonerism
  5. **Charade**: the most common build; it reads nothing like a container or
     reversal, so it keeps its own family
  6. **Container, reversal or deletion**: also substitution, palindrome
  7. **Hidden or letter selection**

  The families and the 15 types live in `tools/data/clue_types.json`; each
  type names its one family there. The app reads that file through
  the progressive index (`puzzles/idx/`).

  The type rung offers a button for each of the seven families above. Rebus
  and Reverse clue name a `picker` family in the JSON and are answered by
  that button; their hint, walkthrough and explanation still name the real
  type. Which families get a button is declared by `picker`, never measured,
  so the buttons do not change as puzzles are annotated. Their order does:
  commonest first by `n`, which is not in the JSON. `fetch_puzzle.py` writes
  it into the index's `clueTypes` on every index write, summing each row's
  `famHits` (annotated clues per family, `clue_types.family_hits`).
- **Every clue shows its exact type**, styled `.mechanism`, on the
  building-blocks rung, or on the walkthrough if there is no blocks rung. The
  smoke test checks every clue. This includes double and cryptic definitions:
  the *Definitions only* blurb covers both, so without the type name the solver
  cannot tell which one this clue is. Those two get the type name but not its
  type blurb, because that sentence would restate the definition
  rung. General rule: drop a rung only because it is redundant. Never drop it
  because you assume another rung covered it; read what that rung actually
  says.
- **A double definition has no building blocks of its own.** Its halves are its
  two definitions, which the definition rung already asks for. A block that is
  one of the definitions and carries only a note renders that note on the
  definition rung, beside the split (`senseBlock` in `app.js`). Anything the
  split does not name is still a block: a third definition, a wordplay half, a
  sounded form.
- **A question with one answer is not asked.** If a piece of the blocks rung is
  made of all the words the clue has left (after the definition, indicators,
  link words and earlier pieces are lit), it has no question: "Show me" hands
  it over for its one hint. It does not apply to the definition rung: nothing is
  settled yet there, and spotting that the whole clue defines is the skill
  being tested.
- **Never offer information that is useless given what the solver already
  knows.** Once the walkthrough names the answer, the final option is "Fill in
  answer", never letter reveals.

### Quiet notes

- **The step track is a tab bar: exactly one panel shows below it.** The
  track is `role=tablist` and each step button is a `role=tab` with
  `aria-selected`; the panels are `role=tabpanel`. A step's note is its panel;
  the pending question (with its formula) or the open wheel is one more panel.
  A pending question or wheel is in front until the solver picks an open step's
  tab; the question's own step button is the selected tab then. With nothing
  pending the front panel is the picked step's note, else the current step (the
  last clue step opened, `currentStep`, not the answer rung). The same holds
  after the solve: the tabs stay and the default is the last opened step. A
  verdict lives inside the note of the rung it judged, so it shows only with
  that tab; the one-line carried result heads the next question. A pick (`tabPick`, session only, keyed by the current step) lapses
  when the next step opens or a question or the wheel appears. Picking a tab
  hides the question, so the clue's words stop being tappable until it is back
  in front: a "Back to <step>" button under the note (`#hint-back`) does that and
  keeps the picks, and so do the step's own tab and its blank Pieces chip.
  The words never go dead in silence: a step with no question (`nextCardHTML`) says
  "Nothing to tap in the clue for this step" over its button, and with every step
  open the panel says to type the answer. `paintPicked` recolours words in place, so
  it also updates `setHTML`'s remembered markup, or a question asked afresh keeps
  the old picks lit. `tests/test_clue_taps.js` covers all of it. The other panels stay in the DOM, hidden, so leak checks still
  read them. Tabs never take focus, so the keyboard stays up.

### Highlighting

- **Highlight exactly what has been revealed, and nothing that has not.** Every
  rung marks up its own words in the clue, independently of other rungs, and
  each step's label wears the colour its marks wear in the clue (by id
  CSS: `#hint-note-indicators` and friends; Pieces and Solution keep the accent),
  so there is no separate legend. `clueHTML` must not tie one rung's
  highlighting to another rung. Link words go with the definition rung, because
  they show where the definition ends; that pairing is deliberate. The smoke
  test takes the indicator rung alone and asserts the indicator is marked and
  the definition is not. Check this whenever a rung is added.
- **A bought hint never leaves the screen.** Placing a highlight is a placement,
  not a text search. `indexOf` would match the indicator "in" inside
  "Conclud(in)g". The rules:
  - Each fragment takes the best occurrence still free, preferring whole words.
    An edge that is itself punctuation may touch a letter ("’s gone out of" in
    "Pound’s gone out of").
  - No mark is ever dropped.
  - Where two marks really overlap, the *shorter* one wins the overlap, so both
    stay visible.
  - The smoke test buys every rung on every annotated clue and reads the marks
    back from the rendered HTML.

### Hints read off a blog

- **A clue we have not annotated gets the rungs a blog's write-up can state,
  in our words, and never the blog's prose.** `tools/blog_facts.py` reads the
  timesforthetimes, fifteensquared and bigdave44 caches and keeps three facts
  per clue: the definition the blogger underlined (only as an exact run of
  whole words of our clue), the clue type where the write-up names it
  unambiguously, and indicators where the blog's own key marks them (`{"text"}`,
  with `for` only when the fact names exactly one type). Anything
  hedged ("almost a DD", "cd/dd"), anything that cuts into a word, and any
  multi-span underline that is not a double definition is dropped.
- **Where it lives.** `tools/data/blog_facts/<series>.json`, a sidecar, because a
  re-fetch rewrites the puzzle file and these facts come from somewhere else.
  Each clue's facts use the annotation's own keys and shapes: `definitions`
  [{text, at}] placed by `tools/definitions.py` (a text it cannot place is left
  out), `type`, `indicators`, and `blocks` as block objects {clueFragment,
  gives} with `anagramOf` on fodder, `soundsLike` on a heard piece and
  `inferred` on a piece `tools/letter_facts.py` split off; `inferred` on the
  clue names the fields read off the letters. The shape is
  `$defs/blogFacts` in `tools/data/puzzle.schema.json`, checked in CI by
  `tools/puzzle_schema.py`.
  `shims.write_shim` merges them into the puzzle's shim for entries with
  no annotation, and drops any fact whose words are no longer in the clue. It
  adds what follows from them (`with_blog_marks`): `markAt`, where each
  indicator is lit, and a hidden word's carrier note on its block. The shim's
  `solveNote` (`provenance.solve_note`) is the line that says which answers are
  our own solve. The app still works out all three; `tests/test_browser_marks.py`
  holds the two alike. The
  index carries only the blog's name, as `blog`, on a puzzle not all ours that
  has at least one such fact (`shims.has_blog_hints`), so the picker and
  the archive can badge it without loading the puzzle.
- **Our annotation always wins.** `annOf` falls back to `blogAnn`, which shapes
  the facts as a partial annotation, so highlighting, questions and scoring
  read it like ours. A blog ladder has only the rungs it has facts for: no
  blocks, no walkthrough. Its indicator rung does not pair words with jobs,
  because the blog does not say which does what.
- **It says whose marks they are.** The title, the picker row and the archive
  row read "hints via <blog>" in place of "answers only" (or, where a puzzle's answers are not held, "no answers yet": `puzzleHas` in `badges.js` decides), the meter badges the clue, and the escape row links to the
  post ("Full explanation on <blog> →") on every clue we have not annotated.
- **The nightly refreshes it** (`tools/daily_update.sh`, unit `blog-facts`, after any blog unit) with
  `--if-changed`, which skips the ~5-minute parse when the digest in
  `tools/data/blog_facts/inputs.sha256` still matches the cached posts, the
  clues and the parser. By hand, `python3 tools/blog_facts.py --measure`
  rewrites the sidecar and prints coverage per blog and series.
- **The validator compares our definition with the blog's** when a run
  annotates (`check_definition_against_blog`), not in the corpus sweep: where
  the two share no word, the blogger's underline is the slip about three times
  in four, so it is a second opinion, not a verdict.

## Solving screen

- **The grid marks right, never wrong.** A word locks as solved once every
  letter is right; there are no letter/word/grid check buttons. `checkCells()`
  survives only for paper mode's opt-in "Show what's wrong", which writes a
  sentence into `#check-result` and marks the wrong letters.
- **Printing is a stylesheet, not a page.** The menu's Print calls
  `window.print()`; the `@media print` block at the end of `web/app.css` keeps
  only the title, grid and clue lists, and drops the cursor, ticks and hint
  marks. It names what stays, so a new panel is left off the paper by default.
- **Paper mode hides every right/wrong signal until "I'm done".** A
  per-device switch, in the puzzle menu (the "…" button at the end of the
  title row, which also holds "show the tour again", Print, Clear word and Reset
  puzzle; `#menu-btn`,
  `#puzzle-menu`, closed by a second tap, a tap elsewhere, Escape or a choice).
  The only thing left in `.toolbar` is paper mode's own "Is it right?" and
  "Show what's wrong", so off paper the row is empty and takes no space. On paper there is no tick, star or
  lock on a solved clue, no meter, ladder, reveal or vote, and one
  "I'm done" button shows; Clear word and Reset puzzle stay in the menu.
  "I'm done" is Check grid plus the end of paper mode for that puzzle.
  - **Hidden means unknown, in one place.** `isEntrySolved` answers false while
    the puzzle on screen is on paper (`lettersRight` is the raw fact), so every
    display, lock, `solvedWith` freeze and beacon that reads it waits too. The
    saves-derived views (`pickerStatus`, `clueLedger`) ask `onPaper(id)`. Do not
    gate a single display path instead: the next one added would leak.
  - **A paper solve scores clean.** The end-check is an ordinary
    `checkSolvedEntries`, so each correct clue is frozen at the rungs it had up,
    which on paper is none. The finish (`timing.solvedAt`) is stamped at the
    check, which is when the streak counts it. Stats stay derived from the saves.
  - **The switch shows whether the puzzle on screen is on paper.** Ticking it
    puts that puzzle on paper and turns the device setting on, so every puzzle
    started or reset after it is on paper too; one already under way elsewhere
    stays as it was. Unticking it turns the setting off and ends paper
    everywhere. "I'm done" ends it for that puzzle and leaves the setting on.
    The switch is hidden where there is nothing to hide (a finished grid, or
    one with no answers). There is one switch, and it is not on the picker.
  - **`ct:paper` is a setting, never a save, and is not synced** (`paper` in
    `SYNC_RESERVED`): `{ on, open }`, where `open` is the puzzles on paper now.
    Paper on one device and the ladder on another is a fair way to solve; the
    letters still sync as usual.
  - `tests/test_paper_mode.js` asserts each signal hidden on paper and, as the
    mirror, present for the same keystrokes off paper.
- **"Reveal letter"** is available while two or more squares of the light are
  wrong or empty (the last one is the Solution's) and hidden once the entry is
  solved. It never offers, charges or counts a letter already fixed by a
  complete crossing light or by a piece already out (`squareFixed`). It never advances the ladder but is one hint like any other (a grid
  letter unit, "Hint costs"): it counts once in the scorebar ("Solved 12/28 clues · 7 with no hints · 9 hints"),
  the finish tally and the by-clue-type recap, and there is no separate letters
  figure. The other paid words are "Just tell me" / "Show me" (a step's reveal) and "Reveal
  answer"; a step you got yourself is
  "worked out".
- **Live letter pattern.** The hint panel shows the selected entry's letters
  under the clue: one small box per cell (the typed letter or a blank). The
  "x of N letters in place" summary is the strip's `aria-label`, for screen
  readers only, because printed it restated the boxes.
  - Checked squares (crossed by another entry) get a solid accent-underlined
    box. Unchecked squares are dashed.
  - The strip re-renders on every `refreshAll()`, so it never goes stale while
    typing.
  - The boxes are buttons: clicking one moves the cursor to that square.
  - See `patternHTML()` in `app.js` and `.pattern`/`.pat-box` in `web/app.css`.
    The strip is outside `#grid`, so it uses page-theme variables only, and
    must stay dim in dark mode.
- **Typing skips filled squares.** The cursor advances to the next square that
  still needs a letter, skipping ones a crossing entry already filled. If
  nothing ahead is empty, it steps one square, so overwriting a full entry
  still works. See `advanceToGap()`.
- **A scroll gesture never selects a cell or clue** on touch devices. Tap
  detection uses a movement threshold.
- **A tap moves the page at most twice.** This is a budget, not a measurement:
  one placement using the best information available, one correction once the
  viewport is quiet, then the page belongs to the reader. On iOS our own smooth
  scroll fires the same viewport events as the keyboard, so measurements cannot
  tell what moved the page, and re-placing on every movement loops. Waiting
  longer is free; moving again is not. `window.scrollPans` in
  `tools/fake_dom.js` makes every scroll pan the stub viewport, so the loop can
  be reproduced in the harness.
- **A tap leaves the soft keyboard as it found it, unless the tap is going to
  type.** On iOS the keyboard appearing or disappearing reflows the page, which
  looks like the hint flashing open and shut.
  - Controls that move the cursor (the grid, the letter strip) raise the
    keyboard.
  - Controls that only reveal text (hint buttons, reveal letter) keep whatever
    state they found. "Found" is read at mousedown, before the default focus
    transfer, and is two questions: `document.activeElement === $("kbd")` **and**
    `keyboardUp()`. On an iPad the chevron hides the keys but leaves the input
    focused. Re-focusing a focused input inside a touch gesture brings the
    keyboard back, and the keyboard arriving triggers extra scrolling.
  - Losing focus costs no typing. The document-level `keydown` handler feeds
    `onKey` whatever a hardware keyboard sends, focused or not. `#kbd` only
    takes input from a soft keyboard.
  - The smoke test asserts all three states. `activeElement` looks the same
    before and after a re-focus, so `tools/fake_dom.js` counts `focus()` calls
    and the test asserts zero.
- **Clue line spacing and tap-target size are one number.** Every clue word is
  an inline-block chip in every state (see `pickableClueHTML`), and an
  inline-block's margin box sets the minimum line height. A line-height smaller
  than the chip is silently ignored. So a bigger chip adds white space to the
  most clues, which wrap on a 390px phone, in every state, including
  plain reading. `--gw-box` and `--gw-line` in `web/shared.css` are declared as one
  sum, and the smoke test checks that arithmetic against `.gw`'s own box. To
  grow the target, grow the sum, knowing you are paying in line spacing. Never
  give `.gw` its own box on some devices.
- **Grid colours.** The grid stays light cells with dark letters in both colour
  schemes. In dark mode the cells are a dimmed paper tone
  (`--cellbg: #c9c5bd`), never pure white. Grid colours live in the `--cell*`,
  `--gridline` and `--blockfill` variables on `#grid`, with a dark-scheme
  override block. Keep letter contrast around 10:1 when re-tuning.
- **Grid lines and blocked squares must never be near-identical darks.** Lines
  are a quiet mid grey (`--gridline`). Blocks are solid black (`--blockfill`)
  and bleed 1px over the gap, so a run of blocks reads as one black mass.
  Word-separator bars stay black so they stand out against the grey lines.

### A first visit

- **The main address is two pages in one document**: the home page (`#front` in
  `index.html`) and the solver (`#app`). The first script in its `<head>`
  (`#ct-front`) picks before the first paint, so neither flashes by, and
  `tests/test_home_page.js` holds it to this:
  - `/` is the home page in a browser with nothing solved in it. With a saved
    grid or a sync code it is the solver, on the last puzzle. Having only looked
    at a puzzle (`ct:last`) does not count as solving.
  - An address that names something to open (`?p=`, `?sync=`, `#picker`,
    `#stats`) is the solver, for everyone.
  - `/#home` is the home page, for everyone. The solver's title, the first-visit
    box and the header of every static page (`masthead()`) link it.
  - It is one document because `/` is what search engines hold: they ignore the
    fragment, so there is one home, and its words are there without script.
  - The home page loads no puzzle and writes no `ct:last`.
- **The tour never holds a question back.** A newcomer's clue asks its first free
  question at once, as anyone's does, and the tour lights the words to tap.
- **The walk says each sentence once** (`moment()` and `wordsFor()` in
  `web/app/newcomer.js`): tap the lit-up words, tap "Lock in", then nothing at
  the later questions, and at the end type the answer in. What was said is one
  set, `said`, for every question, step, clue and puzzle; a sentence stays up
  while the walk stands where it was said. The dark page, the light and the
  pulse all go by the sentence, so with nothing left to say the page is as
  anyone's. The pulse goes too because it would give the next answer away. A
  reload says again only the sentence it interrupted.
- **A "Skip tour" button is beside every sentence** and ends the walk for good.
  `spotlightDraw()` keeps the caption that holds it on the screen however the
  page is scrolled.
- **"show the tour again" is in the puzzle menu** (`tourAgain()`). It starts from
  the first sentence, on an unsolved clue with no step open: the current one if
  it will do. A puzzle with no such clue opens the home page's easy puzzle
  instead, and the item is hidden when that is no use either (already begun, or
  it would open in paper mode). It is not counted, and a reload ends it.
- **The home page's parts are generated with the site** (`tools/page_home.py`):
  the easy puzzle to start on (`start_puzzle`, the easiest recent ordinary
  Gentle one with full hints) and "Latest puzzles". The hint example is written
  by hand in `index.html`.
- **A puzzle on screen has one short line of footer.** The crawl links ("Latest
  puzzles", the blurb, the other pages) show on the home page only: `app.css`
  drops them under `html.ct-solve`, and a puzzle's own page takes
  `PUZZLE_FOOTER` (`tools/page_html.py`) below its previous/next line. Puzzle
  pages are reached by crawlers through the listing pages and the sitemaps.
- **Its easy puzzle opens with the walk through the hints begun** (`&walk=1`,
  `nuxFromHome()` in `web/app/newcomer.js`): the same walk the first-visit box's
  dialog starts, without the dialog. Whoever has begun or closed the walk before just gets the puzzle.
- **Which first page works better is counted** by `arrived()` in
  `web/app/count.js`: seen, easy puzzles opened, walk begun, first answer in,
  each once per browser, named for whichever a newcomer met first (`home-…` or
  `box-…` in `sync/events.js`). Only the names leave the browser.
- Every page says what the site is in its header, in the same words in the app
  and on the static pages (`masthead()` in `tools/page_html.py`).
- **In the app**, whichever puzzle a first visit opens on, `#tap-hint` sits
  above the puzzle: where they are, what to do, the short intro, easier puzzles
  (the picker with Difficulty set to gentle) and the home page. It
  never covers the grid, goes at the first typed letter, and a returning solver
  never sees it (`tests/test_first_screen.js`).
- **On an answer page**, someone from outside who has never opened the app gets
  links to the lesson and the gentle puzzles under the main button, from
  `web/landing.js`. The "find your clue" box comes after them: the page's main
  button is always first (`tests/test_clue_landing.js`).

## Picker and badges

- **The puzzle picker's default view lists only the latest `RECENT_ROWS`
  puzzles with `annotated: true`**, plus the open one and any with
  saved progress. Un-annotated puzzles can far outnumber annotated ones (the
  archive grows faster than the quota annotates), and a row that cannot teach
  anything is noise.
- **Hidden must never mean unreachable.**
  - A search query searches every puzzle, annotated or not.
  - The archive page lists every puzzle, and the picker footer links to it.
  - `?p=<id>` opens any puzzle.
  - The search box is focused when the picker opens, and Enter opens the top
    row, so typing a number and opening it needs no mouse.
  - Do not "simplify" this by filtering only the rendered rows. That would make
    un-annotated puzzles unreachable. The smoke test asserts the search path.
- **Papers, bands and features are menus, not words in the box.** Three native
  selects sit under the search. The paper menu groups series by their `group` in
  `tools/series.py` (the publisher unless set; the Sunday Times says "Times",
  Everyman "Guardian"), read from `groups` in `puzzles/index.json`. A group
  with two or more series gets an "All" option, and the single-series papers
  share one "Other papers" group. An option's value is the series keys it
  covers, so the filter matches keys and never a paper's name: "times" is
  inside "times quick" and "sunday times". Adding a series needs nothing in
  the picker. Only `tools/data/series_blurbs.json` needs its sentence.
- **Badge the exception, never the norm.** There is no "full hints" badge
  anywhere in the app, neither on picker rows nor on the puzzle title. Every
  listed puzzle is annotated, so that badge would say nothing. The
  `hints via <blog>`, `answers only` and `no answers yet` badges stay, because they appear
  exactly when a puzzle is the odd one out. The generated archive page (`tools/build_seo_pages.py`) does
  badge both states, correctly, because it lists every puzzle. In general: a
  label that every item carries is decoration, not information.
- **Each badge colour names exactly one axis, and no two axes share a colour.**
  A puzzle row has four axes:
  - which crossword it is (`series`): purple;
  - what the site has for it (`full hints` / `hints via <blog>` /
    `answers only` / `no answers yet`): blue for ours, neutral for not;
  - how hard we judged it (`gentle`…`brutal`): outlined rather than filled,
    because it is the only one we made up;
  - what is unusual about it (`pangram`, `barred grid`, `special rules`…):
    dashed and uncoloured. `tools/puzzle_tags.py` reads each tag off the file
    and owns the labels and blurbs; the index carries both (`tags` on a row
    that has any, the table as `tags` at the top), so the badges and the
    picker's feature menu need nothing in `app.js` when a tag is added.

  Badges use their own `--badge-*` variables. They never borrow the hint-rung
  palette, where green means *definition* and pink means *indicator*. A new
  badge uses an existing axis's colour or brings its own; it never reuses
  another axis's.

## How Minute Cryptic writes a hint (the reference corpus)

Minute Cryptic publishes one clue a day with a progressive hint ladder. It has
the same shape as ours and is better written, so our hints should be written
like theirs. `node tools/fetch_minutecryptic.js` keeps a local copy of their 55
fully worked examples in `tools/data/minutecryptic/course.json`, refreshed by
the nightly job.

**That directory is gitignored.** It is their copyrighted teaching material,
with no declared licence, kept only to read and learn from. Never copy a
sentence of it into a puzzle file. Write our own in the same manner.

Read the corpus before writing hints. Measured across all 55
(`tools/compare_mc.py` re-derives these numbers):

- **Every hint highlights a span of the clue: 156 of 156.** That includes the
  fodder hint, not just the definition and indicators. Our `blocks` rung names
  `clueFragment` in prose but does not mark it in the clue. A hint that talks
  about words without pointing at them makes the solver search twice.
- **Two or three hints, never more.** 46 clues have 3, 9 have 2. Our ladder is
  longer because it also carries the type and the full walkthrough, but the
  middle of ours should stay this tight.
- **Their default order is indicators, then fodder, then definition** (41 of
  55). They give you the machinery and make you find the definition yourself,
  because locating the definition is the skill. Double definitions are the
  exception: `definition 1`, then `definition 2`.
- **About 25 words per hint** (median), and about 73 for the closing
  explanation.
- **Written as an invitation, in the first person plural.** "Our anagram
  indicator is 'crazy'"; "we'll need a synonym for one, and just a single
  crucial letter from the other"; "Does it have a meaning that can correspond
  with 'bolt'?" A hint asks the solver to do the next step. It does not do the
  step for them. Our register is too often a flat statement of the finding.
- **A hint never leaks the answer.** The definition hint says "'produce' —
  that's the word we're trying to replace in our answer": it names the job of
  the word, not what it resolves to. Only the closing explanation gives the
  answer.
- **The closing explanation ends warmly** ("Nice one! Let's double down with
  another clue"). We need not copy the chirpiness, but note that it ends by
  looking forward, not by restating.

## Annotation checks and the annotator model

### Consistency is not correctness

The validator's basic checks test *consistency*: letters concatenate,
substrings appear verbatim. A model that cannot solve a clue can still be
perfectly consistent about a parse it invented. So these checks compare parts
of the annotation against each other. All are in
`tools/validate_annotations.py`:

- `check_definition_not_fodder`: a block may not take its letters from words
  the definition already claimed. It warns per clue, because setters sometimes
  reuse a word on purpose ("Nobody drunk now nobody drinks!"). It errors past
  three in one puzzle.
- `check_blocks_account_for_answer`: the blocks' letters must match the answer.
- `check_blocks_decompose`: the blocks must match `assembly.pieces`.
- `check_blocks_carry_notes`: every block that claims letters has a note.
- `check_indicator_outside_fodder`: an indicator cannot sit inside its own
  fodder. A word being shuffled cannot also be the word that says to shuffle.
  Words like `spin`, `cooked`, `broken` and `wild` look like instructions
  wherever they sit, so this is decided by structure, not by eye.
  Adjacency-based scoring cannot catch it, because an indicator inside its
  fodder has no gap to measure.
- `MAX_CRYPTIC_DEFINITIONS = 2`: at most two clues per puzzle may be typed
  `cryptic definition`. This is also a model-quality tripwire. A cryptic
  definition claims no letters, so it contradicts nothing, and a model that
  cannot solve a clue tends to file it as one. **When a run sits at the cap,
  read the capped clues.** That is where the giving up is.

When you add a model to the pipeline, the existing checks measure only what
they test. A clean validator run means no *detected* faults, not quality. Only
another annotator's work on the same clues shows whether a parse was the best
one. Note also that the published solution is in every puzzle file before
annotation starts, so annotation benchmarks test explaining a clue with a known
answer, not solving it.

### The annotator model

The nightly jobs annotate with the model pinned as `ANNOTATE_MODEL` (with
`ANNOTATE_EFFORT`) in `tools/daily_update.sh` and `tools/prereset_backfill.sh`.
That is an alias, so each run records the exact model id it resolved to in the
puzzle's `annotatedBy`, and the commit trailer is read back from
there by `python3 tools/provenance.py trailer`. On 08-08 the pin moved from
Fable to Opus on one benchmark puzzle, 30078. Each model annotated it from
scratch with the same prompt and flags, and was compared with Fable's
existing annotation:

| Model    | time  | steps | input | output | vs Fable              | cost   |
|----------|-------|-------|-------|--------|-----------------------|--------|
| Fable 5  | 990s  | 54    | 5.73M | 480k   | —                     | $35.91 |
| Opus 5   | 1038s | 45    | 7.30M | 215k   | 23/25 type, 22/25 def | $12.06 |
| Sonnet 5 | 1705s | 92    | 18.2M | 300k   | 21/25 type, 20/25 def | $7.56  |

- **Opus matches Fable in structure at a third of the cost.** It used no
  cryptic definitions and solved the two hardest clues. Its differences from
  Fable split one each way, plus cosmetic trailing-`?` spans.
- **Sonnet under-solves quietly.** It filed the two clues it could not solve
  (9A, 19D) as `cryptic definition`, landing exactly on the cap in both
  benchmark puzzles, and made one real parse error. Its output is
  validator-clean. Only a diff against a better annotator finds this.
- **Haiku fabricates.** On 30073 it returned "29/29 annotated — OK" with 17 of
  27 non-exempt clues containing no wordplay at all. The comparison checks
  above catch this.
- **Prose.** Fable writes tighter and funnier (18 words per walkthrough against
  Opus's 30). Opus teaches better. A walkthrough must carry what the blocks
  cannot show and never re-narrate fragment-to-letters. Fable broke that rule
  in 8 of 25 clues, Opus in 3. Opus also records transferable conventions
  (`EG for 'say' is a workhorse abbreviation`, `6-4 means hyphenated`). Its
  weaknesses are boilerplate (`so 'X' names it by what it does` recurs) and a
  `definitionFit` averaging 24 words against a 30-word cap. Fable's extra output
  tokens were iteration, not finished prose.
- That pin rested on a single puzzle. The 10-12 paired A/B that re-tested it
  is in [AI_SOLVING.md](AI_SOLVING.md). Whatever the pin, read the
  capped clues of any run at `MAX_CRYPTIC_DEFINITIONS`.

## Social cards and icons

- **Icons and the social card are generated, never hand-edited.** The 5x5
  crossword motif is in `tools/make_icons.py`. It writes `favicon.ico`,
  `favicon-16.png`, `favicon-32.png`, `icon-192.png`, `icon-512.png`,
  `apple-touch-icon.png` and `favicon.svg`. The site-wide 1200x630 card
  (`og.png`) is `tools/og_card.html` rendered by `tools/make_og.sh` in headless
  Chrome, because real type needs a browser.
- **Every grid we draw must be a grid that could exist.** No grid is drawn by
  eye and trusted. The rules are in `tools/grid_rules.py`: its `check()`
  requires 180-degree symmetry, no run of exactly two white squares (no
  British cryptic has a two-letter entry), and every white square connected.
  The icon motif must pass `check()` before it is written. `mask()`
  demonstrates the rules against a real published grid. A run of one is fine:
  it is an unchecked square inside the crossing light.
- **The site card shows one clue coming apart, not a grid.** The definition and
  indicator are marked in the app's colours, the answer's letters are
  underlined where they hide, three rungs of the real ladder are shown, and the
  answer is withheld as empty boxes so the reader gets the aha. It uses a hidden
  word on purpose: that is the one family whose mechanism is fully visible in a
  still image. It is generated by `tools/make_og_card.py` from a published
  puzzle, and the underline is *computed* from the clue's letters.
- **Each puzzle page gets its own card.** A shared card would make every
  puzzle's link preview as somebody else's crossword. (`CARD_DAYS` in
  `tools/make_og_card.py` can limit cards to the last N days; it is `None`
  because limiting them to a year did not stop the deploy stalls it was meant to.)
  The card shows the best
  clue in that puzzle, and "best" means the best *picture*: whether the
  mechanism survives four seconds in a thumbnail. `score()` in
  `tools/make_og_card.py` ranks by visible mechanism (answer underlined where it
  hides, then anagram fodder laid out, then an indicator to point at), by
  length, and by whether the definition sits at one end. A puzzle with no
  qualifying clue keeps the site card; a weak card is worse than the generic
  one.
- **Card checks that fail the build** (all in `tools/make_og_card.py`):
  - No card may print its answer. The rungs are built from annotation prose,
    which can give it away.
  - Card family labels come from `tools/data/clue_types.json`, the file the
    app reads, so a card cannot describe a clue differently from the app.
  - `check_prose_stays_in_family`: card wording may not borrow another device's
    signal words. For example, "out loud" means a homophone, so it must not
    appear on a hidden-word card. It scans only the words the card adds, never
    the marks or fodder quoted from the clue. The word list is short on
    purpose: only wording that can mean nothing but its own mechanism, so
    "says to shuffle" passes and "out loud" does not. It raises `RuntimeError`,
    not `SystemExit`, because `pick()` reads `SystemExit` as "this clue can't be
    drawn" and would ship the bug on a different clue. The same rule applies to
    walkthroughs: "sounds like" about a charade is the same error.
- **A mark the prose never explains is a claim the reader must take on trust.**
  On an anagram card, rung 3 reads "<ind> says to shuffle <fodder>", not
  "Shuffle <fodder>".
- **Quote the explanation that already exists.** A walkthrough usually opens by
  glossing the indicator ("'Some' tells you to take only part of what
  follows"). `indicator_gloss` lifts that opening clause for the card when it
  leads with the indicator, fits a thumbnail line and does not give the answer
  away. Otherwise the card uses its generic line. A card is never blocked by
  prose. Writing a second explanation beside one that already exists is how
  the two drift apart.

## URLs, ids and search engines

- **The canonical URL is `https://cryptic.paultarjan.com/`.** It appears in
  `<link rel=canonical>`, `og:url`, `og:image`, the JSON-LD, `sitemap.xml`,
  `robots.txt`, `CNAME`, `sync/wrangler.toml` and several tools (grep for the
  host). If it ever moves, they all change together. In
  `tools/page_html.py` it is `BASE`.
- **A puzzle's id is its series and its number**: `cryptic-30089`,
  `everyman-4165`. Every paper numbers from its own 1, so a number alone would
  eventually collide across papers.
  - Spelled in one place: `series.puzzle_id` (`tools/series.py`).
  - Found in one place: `puzzle_paths.puzzle_files` (`tools/puzzle_paths.py`).
  - Resolved in one place: `puzzle_paths.resolve_puzzle`. It also accepts a
    bare number, and refuses rather than guesses when the number is ambiguous.
- **Numbers stay numbers wherever a person reads one**: titles, picker rows,
  card art, prose. "No 30,089" is what the paper calls it. The id is a key, not
  a name.
- **Old ids keep working.** Saved progress renames itself once on boot,
  `?p=30080` still opens the puzzle it named, incoming sync envelopes are
  mapped on the way in, and every retired `/puzzles/<n>/` URL keeps a page
  that says where its puzzle went.
- **Decide from a field, never from how an id is spelled.** `is_authored` in the
  validator reads the puzzle's `series` field.
- **A series key is one lowercase word** (`indysunday`, not
  `independent-sunday`). The last hyphen splits key from number, and ids must
  match `^[a-z]+-\d+$`. That shape is asserted on filenames and on progress
  keys, and `series.puzzle_id` refuses a hyphenated key. A key is storage, not
  English: anything a solver reads comes from `series.badge`.
- **The address bar always names the puzzle on screen**, because links are
  copied from it. When the reader opens a puzzle, the app rewrites the URL with
  `replaceState` (never push; switching puzzles is not navigation, and Back
  should leave the site, not walk the picker). See `pointUrlAtPuzzle` and
  `shareUrl` in `app.js`.
  - A puzzle with a static page (`hasSolutions`) gets `/puzzles/<id>/`, which
    carries its own card. Otherwise it gets `?p=<id>`.
  - The canonical link moves with it: to `/puzzles/<id>/` when that page exists,
    otherwise the homepage.
  - A reload of `/puzzles/<id>/` in a tab that was solving goes back into the
    app. The app sets a `sessionStorage` flag, and the page's `<head>`
    (`app_return` in `tools/page_puzzle.py`) redirects a flagged load to
    `?p=<id>&c=<ref>`. Crawlers and fresh visitors have no flag and get the
    static page.
  - A `?p=` link by number or old id navigates to `/puzzles/<id>/`, so a crawler
    lands on the write-up. A second flag, good for one load, sends the reader
    on into the app.
  - **Only when the reader chose.** Booting on the remembered puzzle is not a
    choice, and a site root that rewrote itself would declare a puzzle as the
    homepage's canonical. That is why `openPuzzle(id, chosen)` takes the flag
    rather than inferring it.
  - **A reload comes back where it was left**, whatever the bar says (the app
    opened from the Home Screen keeps the site root). `pageLeaving` keeps the
    view (puzzle, cursor cell, scroll offset) in `sessionStorage`
    (`keepView`), and the first puzzle the next page opens takes it back if it
    is the same puzzle and no link names another clue. The browser's own
    scroll restoration is off (`index.html`): it would restore the offset onto
    the boot placeholder and clamp it to the page's bottom.
  - Every URL the app builds is resolved against the canonical homepage
    (`at()` in `app.js`), never against the address bar, because the address
    bar may be `/puzzles/<id>/`.
- **Generated links have one joiner.** In the page builder
  (`tools/build_seo_pages.py` runs it, the pages are in `tools/page_*.py`),
  `site_url()` is the only function that joins a path to `BASE`, and both
  `breadcrumb_ld()` and `masthead()` go through it. `assert_no_root_relative()`
  fails the build on any `href="/…"` or `src="/…"`. Links are absolute
  (`BASE` + path) or relative to the page, which keeps generated pages openable
  from disk and makes a host move a one-line change to `BASE`.
- **Copy about the whole site names every paper in it, or none.** Naming one
  paper on a puzzle page is right. Doing it in a site title, meta description
  or heading is a claim about the whole collection. The archive page's title and
  description are derived from the publishers present (`papers()` in
  `tools/page_rows.py`). `assert_names_all_papers()` checks the
  hand-written homepage `<head>` against the same list and fails the build.
  Where a stable phrase is wanted, prefer "broadsheet".
- **The Guardian publishes six cryptics a week, Monday to Saturday.** There is
  no Sunday cryptic. Saturday's is the *Prize* crossword: same number sequence,
  but at `/crosswords/prize/<n>`, not `/crosswords/cryptic/<n>`. The `cryptic`
  entry of `GUARDIAN_SERIES` and the `PUZZLE_URLS` list in
  `tools/fetch_puzzle.py` must always include both paths, or one puzzle in six
  goes missing. A fresh Prize puzzle lands with `hasSolutions` false and cannot
  be annotated yet. `--refresh-unsolved` re-fetches those each day, and the
  daily job runs it before annotating.

## The app's files

- **Source:** `web/app/`, ES modules that no browser loads: they ship joined
  into one classic script. `tools/app_src.js` lists them in the order they are
  joined, drops each `import` and the word `export`, and wraps the rest in one
  function; `tools/app_src.py` asks it. Tests, tools and the page builder read
  that joined source. A new file goes in that list and nowhere else.
- **Module rules** (`tools/app_rules.js`; the build stops on a breach): named
  exports only, on the declaration, and imported under the same name; no two
  top-level names alike in the whole app; every name used is imported and every
  import used; an import is never assigned. Modules may import each other in a
  circle, but what a module reads while the app loads must come from one listed
  before it that does not import its way back.
- **Modules a test can import:** `marks`, `formula`, `walkthrough`, `pieces` and
  `clock`, and all they import, touch neither `window` nor the index when loaded.
- **Shared state:** a variable that more than one file assigns is a property of
  `S` (`state.js`); one that a single file assigns is that file's own `let`.
- **What ships:** `tools/web_build.js` writes it all at the root from `web/`,
  git-ignored, without comments (the stamper runs it):
  - `app.js`, the modules joined. Only the space between tokens changes, and
    line breaks stay. The parser is acorn, one file in `tools/vendor/`, never
    published.
  - `app.css` and `site.css`, the app's and the content pages'. Each is
    `web/shared.css` followed by `web/app.css` or `web/site.css`
    (`tools/css_src.js`). A rule only one of them can match goes in its own
    file.
  - `site.js`, which every page loads: `web/reader.js`, `web/analytics.js` and
    `web/appnav.js` in that order.
  - `landing.js`, `piles.js`, `qr.js`, `inflate.js`.
- **The deploy** also removes the comments from `index.html`
  (`tools/stamp_assets.py --publish`).
- **Retired names:** the builder also writes what a cached page still asks for:
  `style.css` (both sheets' rules), `reader.js`, `analytics.js`, `appnav.js`, and
  `app-core.js` and the six other `app-*.js` files, which a page from before
  `app.js` loads in order: `app-boot.js` holds the whole app and the rest are
  empty.

## Deploying

### Cache busting

GitHub Pages sends `max-age=14400`, so without a changing URL a phone shows
four-hour-old CSS after a reload. Chat apps (Discord, Slack, iMessage) cache
link previews against the image URL and cannot be told to refresh. **So
changing a file's bytes means changing its URL.**

- Every static file a page references carries `?v=<content hash>`: CSS, JS,
  `og.png` and the icons.
  - `asset()` in `tools/page_html.py` stamps generated pages.
  - `tools/stamp_assets.py` stamps the hand-written homepage.
  - Puzzle files use the `v` field in `puzzles/index.json`.
  - `python3 tools/stamp_assets.py --check` sweeps every page and exits 1 on a
    bare or stale reference.
- **Stamping is a build step, not a stored value.** The committed `index.html`
  has bare references. `.github/workflows/pages.yml` runs
  `python3 tools/stamp_assets.py --publish` on its own checkout, so what ships is stamped
  and what is stored is not. A hash in a tracked file would change on every
  asset commit, which is churn and a source of nightly rebase conflicts.
- **Do not commit a stamped `index.html`.** If you ran the stamper, run
  `python3 tools/stamp_assets.py --unstamp` to put the tree back. Nothing
  else stamps it.
- The smoke test checks that each reference exists, never the stamp itself.
- Stamping does not fix caches still holding the old URL. Re-share a link to
  force a refetch, and expect a day's lag.

### Nothing goes up that cannot open a puzzle

Before a build is published, `tools/site_opens.js` opens a few puzzles of
different shapes in it, in a real Chrome, beside the upload. An uncaught error,
no grid or no clues fails the run, and the site stays as it was. The tests do
not hold a deploy; this does. A new way of drawing a grid gets a puzzle in its list.

### The deploy stays fast

The site is static, but the build reads every puzzle file, and the corpus
grows every night. A step that redoes every puzzle on every push gets slower
by itself, a little each day, and nobody sees it until a deploy takes three
times as long. So:

- **Work that scales with the corpus is cached or incremental.** A step
  that runs a tool reading every puzzle is carried between runs by an
  actions/cache step, or limits itself to what changed. A slow step does
  not fail a run: read the step times in the run's log when a deploy
  drags.
- **A cache under `.git/` or `~/.cache` is empty in CI** unless the
  workflow restores it. `tools/row_cache.py` keeps its store in the git
  dir; pages.yml restores it with actions/cache. So does everything a
  cached row checks on disk: the reindex's rows hash the shim they wrote
  (`index_row_deps`), so pages.yml carries `puzzles/*.js` too (without it
  every index row missed on every run), and removes any restored shim the
  new index does not name. The shim cache also carries
  `tools/shim_record.py`'s record of each shim's hash at its size and
  whole-second mtime, so the check reads only the shims whose stat moved. The authored puzzle's copy check reads
  `tools/clue_index.py`'s store under `~/.cache`, carried the same way: a process
  only appends the puzzles it lacks, and `clue_index.py --fold`, run before the
  save here and by `tools/burn_review.sh` each night on the server, puts them in
  their places.
- **A row is keyed on what it reads, not on the code that makes that.**
  The index, difficulty and integrity rows carry the digest of their
  puzzle's view (`row_cache.VIEWED`), so an edit to the hint evaluator
  makes again only the rows whose view it changed. A table that gains
  puzzles daily (`solver_picks.json`) is in each row's deps, not in the
  key; nor is the code that lists and reads the repair queue
  (`row_cache.VERDICTS`). The digests themselves are all made again by
  such an edit, and the index's rows by one to their own code: in
  tests.yml each job makes a part and takes the others' through a cache
  named by the run (`tools/row_share.py`). The integrity audit's cross-puzzle rows
  (`tools/integrity_audit.py`, one sqlite file a key under `~/.cache`) are
  read in by one run at a time, under a file lock: the others wait, ten
  minutes at most, and read only what is still missing. An index row's making writes
  the puzzle's shim: a share carries the shims that changed, and a shim
  that did not is not written again (`index_build.index_row`).
  The burn's re-plan is one process (`prereset_plan.replan`) that writes
  an order of the queue first, off the rows on record, and works the rest
  out after: stopped at any moment, by its limit or by a reload, it has
  left an order with every id, and the rows it read are kept for the next.
  It has minutes and shares them, so its rows
  (`tools/plan_rows.py`: the showcase's facts and the indicator cover's
  phrases, one read a file) are off the raw file and keyed on no view and
  no data file: a lexicon is looked up after the rows are read.
- **The puzzle pages are reused, not re-rendered.** pages.yml restores
  last build's `puzzles/<id>/index.html` files and `tools/page_cache.py`'s
  store. A page is rendered again only when its own inputs moved (its
  puzzle file, blog facts, index row, pager neighbours, whether its card is
  drawn), a stamped asset it links moved, the file on disk is not the one
  the store says was written, or the code a puzzle page runs did (the
  fingerprint). That code is computed, like the annotation check's scope
  below: the definitions `code_reach` says build_seo_pages' puzzle-page
  path reaches, plus the tracked files whose names are string constants
  in that code (web/*.css, indicators.json). So an edit to a fetcher, a
  test, the hub page's code or a doc keeps every page; an edit to the
  page's code or a table it reads moves them all. A cold cache is
  correct, just slow.
- **A code change reaches the old pages over several deploys.** Rendering
  every page took 13 minutes of a deploy, so a deploy renders 4,000 of the
  pages the code moved (half the newest, half those rendered longest ago)
  and leaves the rest up (`--live --render-limit`, `page_reuse.carry_live`).
  A page is left only when nothing of its own moved (a second key, without
  the code: `page_reuse.own_key`), and its asset stamps are rewritten to
  today's. The daily run renders all that are left. A change that must reach
  every page at once bumps `page_cache.VERSION` in the same commit;
  `gh workflow run pages.yml -f render_all=true` does it without a commit,
  but a newer push can take that run's place in the queue.
- **The site upload is not compression-bound.** The artifact is about a
  gigabyte, mostly PNG cards; pages.yml tars `_site` itself and uploads
  at deflate level 1 rather than upload-pages-artifact's 6. deploy-pages
  reads only the `github-pages` artifact's `artifact.tar`.
- **Two jobs, no chain, one queue.** Each job after the first waits for a
  runner and sets itself up again, so the deploy and the IndexNow ping are
  steps of the build job. The build waits (bounded) for the annotation check
  before Deploy to Pages and deploys only if it passed, so a failing check
  still ships nothing; the cache saves upload meanwhile. The concurrency group
  is the whole run's: a run that starts reaches its deploy, and the newest
  push is next.
- **The annotation check is incremental on a push.** It checks only the
  puzzle files changed since the last successfully deployed commit. The
  full check runs for a manual run, the nightly schedule, or a change to
  what a puzzle's check reads: `tools/validate_scope.py` computes that from
  the definitions `code_reach` says `validate_annotations.main` reaches
  and the data files those modules name, so an edit to a fetcher, a test
  or a doc stays incremental. No list to keep. The full check is spread
  across the runner's cores (`validate_annotations.check_all`;
  `VALIDATE_JOBS=1` forces serial) and prints what a serial run prints.

### Pushing is not deploying

GitHub Pages takes a minute or two to build after a push. **Nobody is told to
reload until `python3 tools/wait_for_deploy.py` exits 0.** It polls the live
homepage for the local `?v=` stamps, which proves the new code is being served,
not just that a commit arrived. Whoever pushed runs it after the push; the
nightly does not, because `.github/workflows/` deploys its push.

## Scheduled jobs: quota, gates and alerts

The two jobs are `tools/daily_update.sh` and `tools/prereset_backfill.sh` (see
`docs/NIGHTLY.md`).

- **A scheduled job never guesses a fact it can look up.**
  - `prereset_backfill.sh` runs with *no* usage gate, so it spends only
    quota that would otherwise expire unspent. It keeps a pool of runs going
    from the moment it starts until five minutes before the weekly reset, and
    stops early when the weekly meter is exhausted. The reset time is a
    timestamp from `GET /api/oauth/usage`, read through
    `weekly_usage.py --resets-in`. A fire that finds a run going is a no-op.
  - `daily_update.sh` re-reads the weekly window at every tick and
    as each puzzle's unit starts, not once a day (at 04:45 it always read near
    zero). A budget is re-read between the things that spend it.
- **The spend gate fails closed.** `gate()` in `tools/weekly_usage.py` returns
  `spend`, `skip` or `unknown`, never a bare number that an empty string could
  turn into "go". `unknown` skips. A stale reading is still used as a floor:
  usage only rises within a window, so any reading from the current window is a
  lower bound, and a floor above the limit is a decision. `--self-test` runs the
  gate's four cases offline before any verdict is trusted, because a broken gate
  says "spend" just as confidently as a working one.
- **A job that borrows a credential must survive it going stale.**
  `weekly_usage.py` reads the CLI's OAuth access token, but nothing here
  refreshes it; only running `claude` does. The token lasts about eight hours.
  So cache the last good reading and say on stderr when you use it:
  - `resets_at` is an absolute timestamp and stays true indefinitely;
  - a usage percentage expires as a number after six hours, but never as a
    floor (see the rule above).
- **A gate that fails must alert.** Anything that decides whether to spend
  money or quota routes its own failure through `tools/alert.sh`, not a log
  line nobody reads.
- **Alert on the outcome, not the exit code.** A run that annotates two puzzles
  and then hits a rate limit did its job.
- **The same alert twice is noise.** `tools/alert.sh` sends an identical message
  at most once per `ALERT_REPEAT_HOURS` (default 12). The log still records every
  one.
- **`ANNOTATE_MAX`** (default 3) caps the backlog puzzles annotated per run;
  new arrivals are always annotated. The
  daily job stops early the first time a `claude -p` run fails, because that is
  nearly always a session limit and the remaining attempts would fail too. A run
  killed for overrunning `ANNOTATE_MAX_MINUTES` loses only that puzzle; the loop
  moves on.
- The same "look it up" rule applies to data: `tools/series.py` is the only
  source of truth for what a series is.

- **Pieces is the formula.** One blank chip in the formula is current; tapping a different blank chip makes it current and never spends. The solver taps clue words and uses the one help button (Lock in “<picks>” free while words are picked, "Just tell me" two-tap when none), which fills that one chip. A wrong Lock in charges that piece its one hint (`chargeMiss`) and keeps the question up, nothing red. There is no matching form and no paying by tapping a chip. One hint is one piece (`rungCosts` is `pieceSold` and not yet charged; `payPiece` records it in `piecesPaid`; see "Hint costs"). A piece with nothing to ask (`pieceFree`: no words or no letters to point at, or letters printed as they are) is out free as part of the shape. The piece that would complete the answer (`lastPiece`) is never asked, sold or filled: its chip is a plain `span.formula-chip.last` and the step lists "Last piece: that's the Solution." Once nothing is on sale (`piecesToSell`) the help button goes on to the Solution. `tests/test_pieces_economy.js` walks THAI and CHILDISH.
- **One letter wheel per clue, behind the Letters tab.** The step track carries a "Letters" tab (after Clue type, before Pieces) once the clue is known to be an anagram, whole or in part: its type includes the anagram family and the Clue type or Pieces step is open (`lettersTab`). It is free, never a hint, and gone once the clue is solved. Tapping it (`lettersTap`) makes the wheel the front panel, putting away any question or chosen step. The wheel is one `ring` state per clue, kept in memory (`rings`; `S.wheelOn` names the open clue; `wheelDealt` is memory only). It opens empty from the tab, or dealt with the fodder (`wheelFodder`: whole-answer anagram of 4+ letters, never a part-anagram) after a right Anagram pick in Clue type or when Pieces shows a full anagram. While it is in front the clue's own words are its picker (`<button class="gw" data-aw>`). Crossing off every tile of a dealt wheel finishes Pieces.
