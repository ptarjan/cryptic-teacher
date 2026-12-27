// Which hints each clue has had, as they are saved.

  // entryKey -> the rung keys revealed ("definition", "blocks", …), in the order asked for. A set, not a high-water
  // mark: the solver may take rungs out of ladder order.
  export let hintsShown = {};
  // entryKey -> the rungs that were earned: the solver answered the rung's question right, so it opened free.
  // Kept apart from hintsShown because the score is recomputed from state on every render and after a reload.
  export let hintsEarned = {};
  export let hintLevels = {};   // legacy: entryKey -> highest level, migrated on read
  // entryKey -> how many pieces of the building-blocks rung are on screen, counted from the first.
  // One at a time, because every piece at once would be the answer.
  export let blocksAt = {};
  // Pieces taken out of turn from the formula in the Pieces step (formulaHTML): entryKey -> a bitmask over the
  // blocks rung's pieces, since blocksAt is a prefix count and cannot say "piece 3 but not 1 and 2".
  // A mask, not a list, so a sync merge can OR two devices' picks together.
  export let piecesPicked = {};
  // entryKey -> the indices of the pieces charged for ("Show me", "Just tell me" or a wrong answer), the one record
  // of what Pieces charged. A list, not a mask, so no piece number is too big; a sync merge unions them.
  export let piecesPaid = {};
  // entryKey -> the steps a wrong answer was given on ("definition", "type", …). Charged once, from the miss on; a
  // right answer or "Just tell me" afterwards adds nothing. Saved, so a reload or a sync cannot turn the miss back
  // into a free retry. A missed piece goes in piecesPaid instead.
  export let hintsMissed = {};
  // entryKey -> the steps opened free because another step had already put their content on the screen (the Clue
  // type once Pieces names the mechanism).
  export let hintsGiven = {};
  // entryKey -> the steps Reveal answer paid for without opening them. Charged like any other step.
  export let hintsBought = {};
  // The squares a letter was revealed in, as keys set to 1: "x,y" for a grid square, "<entry id>#<n>" for a box off
  // the grid. One key per square, so it is one hint in the total, it counts against every clue through its square,
  // and revealing it again after typing over it is free.
  export let lettersRevealed = {};
  // entryKey -> letters revealed on it, from saves older than lettersRevealed. Charged to that clue;
  // never added to.
  export let revealsUsed = {};
  export let solvedWith = {};   // entryKey -> how many rungs were up when first solved
  // The one place that names the saved fields, so a field cannot be written without being read back or reset.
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
