import { S } from "./state.js";
import { store } from "./store.js";
import { solvedWith } from "./hints.js";
import { entryId, hasSolutions } from "./entry.js";
import { savedProgress, saveState } from "./progress.js";
import { forEachCell, uncluedSolved } from "./model.js";
import { announceVerdict, checkCells, checkSolvedEntries, gridDone, isEntrySolved, lettersRight } from "./check.js";
import { noteMilestone } from "./stats.js";
import { refreshAll } from "./open.js";

  /* ---------- paper mode ----------
     Solving as on paper: no tick when a clue goes in, no ladder, no checks, no reveal, until the solver asks.

     While a puzzle is on paper, isEntrySolved answers false, and every mark, lock, freeze and beacon that hangs
     off it waits with it. The views computed from saves (the picker's "solved ✓", the stats ledger) ask onPaper of
     the id for the same reason. The end-check is then an ordinary checkSolvedEntries: each correct clue is frozen
     at the rungs it had up, which on paper is none, so it scores clean.

     The setting and the set of puzzles on paper are this DEVICE's, held under a reserved name and never synced;
     the letters still sync. Ticking the switch puts the puzzle on screen on paper and turns the setting on, so
     every puzzle started (or reset) after it starts on paper; one already under way stays as it was. Unticking it
     turns the setting off and takes every puzzle off paper. */
  const PAPER_KEY = "ct:paper";
  export let paper = store.get(PAPER_KEY, null) || {};
  export const onPaper = (id) => !!(paper.open && paper.open[id]);
  export const paperHides = () => !!S.P && onPaper(S.P.id);
  function writePaper(on, open) {
    // A puzzle opened on paper and left without a letter is dropped, so the set holds only the grids under way.
    const saves = savedProgress();
    const kept = {};
    Object.keys(open).forEach((id) => { if (saves[id] || (S.P && id === S.P.id)) kept[id] = 1; });
    paper = { on: !!on, open: kept };
    store.set(PAPER_KEY, paper);
  }
  export const setOnPaper = (id, yes) => {
    const open = Object.assign({}, paper.open);
    if (yes) open[id] = 1; else delete open[id];
    writePaper(paper.on, open);
  };
  // Whether there is anything to hide: a grid with answers to check against, and not already finished.
  export const paperable = () => hasSolutions() && !gridDone(lettersRight);
  // The id of the puzzle whose grid was verified and found not right, so the verdict is never carried to another
  // puzzle. While it is set, score.js shows the second button, "Show what's wrong" (endPaper).
  let paperVerdict = null;
  export const paperAsked = () => !!S.P && paperVerdict === S.P.id;
  // "Is it right?": a grid that is all right ends paper mode. Anything else gets a verdict that marks nothing and
  // counts no wrong letters, and the puzzle stays on paper.
  export function verifyPaper() {
    if (gridDone(lettersRight) && uncluedSolved()) { endPaper(); return; }
    let blank = 0;
    forEachCell((c) => { if (!c.letter && !c.spare) blank++; });
    paperVerdict = S.P.id;
    announceVerdict(blank);
    refreshAll();
  }
  // Ends paper mode and checks the grid, whether or not it is right. Correct clues are credited before the check,
  // so the finish is scored.
  export function endPaper() {
    paperVerdict = null;
    setOnPaper(S.P.id, false);
    const credited = S.entries.filter((e) => isEntrySolved(e) && solvedWith[entryId(e)] === undefined).length;
    checkSolvedEntries();
    if (credited) noteMilestone(true);
    const all = [];
    forEachCell((c) => all.push(c));
    checkCells(all, "grid");
  }
  export function togglePaper(on) {
    if (on) {
      writePaper(true, Object.assign({}, paper.open, S.P && paperable() ? { [S.P.id]: 1 } : {}));
    } else {
      // Off everywhere, not only here: a puzzle left on paper with the setting off would hide its ticks with
      // nothing on screen to say why. Whatever was right is credited now.
      const was = paperHides();
      writePaper(false, {});
      if (was) { checkSolvedEntries(); saveState(); }
    }
    if (S.P) refreshAll();
  }
