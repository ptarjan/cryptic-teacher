# What the site does

The hint ladder's rungs are listed, generated from `app.js`, in the
[README](../README.md). This page says how the ladder behaves and what else
the site offers.

## How the ladder behaves

- **A rung asks before it tells.** Every rung except the walkthrough asks its
  question first. The indicator, definition and building-blocks rungs ask
  "which words?", and you answer by tapping words in the clue. The type rung
  offers the seven clue families to pick from. Picks never confirm
  themselves. One button, inside the question right under its prompt, does
  both jobs: with words picked it reads Lock in “<the picked words>” and is
  free; with nothing picked it reads "Just tell me · 1 hint" and takes two taps
  (a family question has only "Just tell me", since a chip is its own answer;
  there is no "Check my answer" and
  no "Skip for now", picking another step is the skip). A right Lock in opens
  the step as worked out, with the green verdict, and moves on to the next
  question, which opens with a "✓ Definition: right" line so the result is never
  lost behind the tab. A wrong Lock in opens nothing: the same
  question stays up with the picks kept and a plain "Not quite" line that names
  only what the button offers (change the picks, or take them off to tap “Just tell me”), so the tab in front, its content and its
  button all belong to the one step; "Just tell me" is the paid way to see it.
  No miss marks, no red, no "Not X" line for a wrong clue family. A step that
  was missed once is never marked worked out, however it is answered after. A piece answered right
  after a wrong try costs its hint. A rung you worked out is scored separately from
  one you bought.
- **Pieces: one hint, one piece.** The shape is free: each piece's role and
  letter count ("definition (4) = sounds like [sound 4]"). Pointing at a
  piece's words is free, and a right pointing earns that piece. Each "Show me"
  or "Just tell me" on Pieces shows exactly one piece (its clue words, its
  letters and its note) for one hint, however the pieces before it came out.
  A piece with nothing to ask (no words to point at, or letters the clue
  prints as they are) is shown free as part of the shape. The piece that would
  complete the answer is never sold on Pieces: its chip stays blank and a line
  says "Last piece: that's the Solution", so a one-piece clue such as a
  homophone shows only its shape. A piece answered right after a wrong try
  costs its hint.
- **The ladder is tiers, not a chain.** The three spotting rungs (indicators,
  definition, type) can be taken in any order. The building blocks and the
  walkthrough stay locked until the spotting rungs are up. The hint buttons are a step track of chips (Indicator, Definition, Clue type, Pieces, Solution): open (ticked, worked out or paid for), available or dim; several indicators share the one Indicator chip.
  Tapping a chip only chooses the step; the same button, reading "Show me · 1 hint" in that step's own card when it has no question (Solution, a piece with nothing to point at), is what reveals it. In Pieces, the formula line is the question: tap a blank chip to make it current, tap clue words and Lock in, or Just tell me fills just that chip.
- **One clue on the phone.** On a phone the selected clue is pinned to the top of the screen above the grid, so it stays in view and tappable (its words are the picker) while you scroll the grid and hints, and with the keyboard up. Tapping it never raises or drops the keyboard. Wider screens keep the clue in the hint panel.
- **One letter wheel per clue.** A "Letters" toggle beside the answer boxes opens one wheel on any unsolved clue, whatever its type, and is never a hint. It opens empty from the toggle, or dealt with the fodder on its own when Pieces shows a whole-answer anagram (a part-anagram deals nothing), and it replaces the question at the end of the hint body. While it is open the clue's own words are its picker. Crossing off every tile of a dealt wheel finishes Pieces.
- **Solving the clue unlocks every rung for free.** Every step stays on the tab bar;
  the ones not yet open are free tabs (no red, no cost text) that open with one tap.
  The help button goes. Whatever was open stays open, nothing opens by
  itself, and the "Good clue?" vote sits under it.
- **The indicator and type rungs end on a rule chip.** Tapping the small "rule"
  chip at the end of the rung opens a line that says
  what that device's words usually mean in any clue, with other words that do
  the same job, and links to the device's section of the /learn/ lesson. The
  rest of the ladder explains this clue; the rule is what carries over to the
  next one.
- **Finishing a grid recaps what you used.** "What you used today" lists the
  clue types you needed hints for, with how many clues each, linked to /learn/.

## Other features

- **Reveal letter** is available at any time. It does not advance the
  ladder, but it costs one hint, like every paid button ("Tap again · 1 hint").
- **One help bar** under the panel holds Reveal letter, Letters and
  a "…" with Reveal answer, Report a bad hint and the blog link. The help
  button ("Lock in" / "Just tell me" / "Show me") is in the question or step it acts on.
- **Report a bad hint** is on every clue: two taps and a sentence, with the
  puzzle and clue filled in for you.
- A **menu** ("…" on the puzzle's title row) holds the rarely used controls,
  off the solving path: paper mode, print, clear word and reset puzzle. Paper mode's
  own "Is it right?" shows under the grid only while it is on. The grid itself
  marks right, never wrong.
- **"+ add letter"**, under the grid of a puzzle some of whose squares take several letters
  (`fullSquares`, [PUZZLE_FORMAT.md](PUZZLE_FORMAT.md)): the next letter typed joins the one in its
  square. Nothing says which squares those are. Where the paper's own answers disagree in a square,
  a line under the preamble names the two lights, and either letter is right.
- **Print** gives the title, grid and clues on their own, in black on white, with
  any letters already filled in. The browser's own Print command does the same.
- A gentle score: clues solved with no hints, steps shown, steps worked out, and a single hint count (a revealed letter is a hint).
- A collapsible "How cryptic clues work" tutorial.
- A **glossary of standard abbreviations**. The building-blocks rung links into
  it word by word. Below the hand-built table, /abbreviations/ also lists the
  rarer conventions counted in solved clues.
- A list of **indicators** at /indicators/, by clue type and by how many clues
  use each one, from `tools/data/lexicons/indicators.json`.
- A puzzle picker.
- Progress is saved in localStorage, per puzzle.
