// Which hints each clue has had, as they are saved.

  // entryKey -> array of rung keys revealed ("definition", "blocks", …), in the
  // order the solver asked for them. A SET, not a high-water mark: the ladder
  // has a recommended order but no required one, so wanting the indicators
  // without being told the definition first is a legitimate way to solve and
  // the model has to be able to represent it. A high-water integer could only
  // say "the first N", so every rung would drag in the ones below it.
  export let hintsShown = {};
  // entryKey -> the rungs that were EARNED: the solver was asked to point at the
  // words first and got them right, so the rung opened without costing a hint.
  // Kept apart from hintsShown rather than folded into the score at the moment
  // it happens, because the score is recomputed from state on every render and
  // a discount that lives only in a running total cannot survive a reload.
  export let hintsEarned = {};
  export let hintLevels = {};   // legacy: entryKey -> highest level, migrated on read
  // entryKey -> how many pieces of the building-blocks rung are on screen.
  //
  // A scalar, and allowed to be one where hintsShown is not, because these come
  // out in a fixed order and only ever forwards: piece 3 cannot arrive before
  // piece 2, so "how many" says everything "which ones" would. The rungs are the
  // opposite — the solver picks among them — which is why that one is a set.
  //
  // Why it exists at all: a rung that hands over every piece at once is not a
  // hint for a clue built from more than one piece, it is the answer. A charade's assembly is "read them in order", so the letters
  // ARE the solve; an anagram's is not, which is why the same rung felt like
  // work on one clue and like cheating on the next.
  export let blocksAt = {};
  // Pieces taken out of turn, from the formula under the type rung (formulaHTML):
  // entryKey -> a bitmask over the blocks rung's pieces. blocksAt is a prefix
  // count and cannot say "piece 3 but not 1 and 2", so those pieces live here.
  // A mask, not a list, so a sync merge can OR two devices' picks together.
  export let piecesPicked = {};
  // entryKey -> the indices of the blocks rung's pieces bought outright ("Show
  // me" or "Just tell me"), the one record of what Pieces charged. A list, not
  // a mask, so no piece number is too big to record; a sync merge unions them.
  export let piecesPaid = {};
  // entryKey -> the steps a wrong answer was given on ("definition", "type", …).
  // A wrong proof counts as asking: the step is charged once, from the miss on,
  // and a right answer or "Just tell me" afterwards adds nothing. Saved, so a
  // reload or a sync cannot turn the miss back into a free retry. A missed
  // piece is recorded in piecesPaid instead, the one record of Pieces' charges.
  export let hintsMissed = {};
  // entryKey -> the steps opened free because another step had already put
  // their content on the screen (the Clue type once Pieces names the
  // mechanism). Shown but neither asked for nor worked out, so they cost nothing.
  export let hintsGiven = {};
  // entryKey -> the steps Reveal answer paid for without opening them: the ones
  // the solver had neither worked out nor been shown. Charged like any step the
  // solver is on, from the reveal on.
  export let hintsBought = {};
  // The squares a letter was revealed in, as keys set to 1: "x,y" for a grid
  // square, "<entry id>#<n>" for a box off the grid. One key per square, so a
  // revealed letter is one hint in the total (an unclued light's too), it
  // counts against every clue through its square, and revealing it again
  // after typing over it charges nothing more.
  export let lettersRevealed = {};
  // entryKey -> letters revealed on it, from saves made before lettersRevealed
  // recorded the square. Read as letters charged to that clue; never written.
  export let revealsUsed = {};
  export let solvedWith = {};   // entryKey -> how many rungs were up when first solved
  // The hint ledger as it is saved: one place that names its fields, so a
  // field cannot be written without being read back or emptied by a reset.
  // hintLevels is read for old saves (shownRungs migrates it) and never written.
  export const hintSave = () => ({ hintsShown, hintsEarned, hintsMissed, hintsGiven, hintsBought, lettersRevealed, revealsUsed,
                            blocksAt, piecesPicked, piecesPaid, solvedWith });
  export function loadHints(s) {
    s = s || {};
    hintsShown = s.hintsShown || {};
    hintsEarned = s.hintsEarned || {};
    hintsMissed = s.hintsMissed || {};
    hintsGiven = s.hintsGiven || {};
    hintsBought = s.hintsBought || {};
    lettersRevealed = s.lettersRevealed || {};
    hintLevels = s.hintLevels || {};
    revealsUsed = s.revealsUsed || {};
    blocksAt = s.blocksAt || {};
    piecesPicked = s.piecesPicked || {};
    piecesPaid = s.piecesPaid || {};
    solvedWith = s.solvedWith || {};
  }
