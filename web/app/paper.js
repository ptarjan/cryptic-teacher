import { S } from "./state.js";
import { store } from "./store.js";
import { solvedWith } from "./hints.js";
import { entryId, hasSolutions } from "./entry.js";
import { savedProgress, saveState } from "./progress.js";
import { forEachCell, uncluedSolved } from "./model.js";
import { announceVerdict, checkCells, checkSolvedEntries, isEntrySolved, lettersRight } from "./check.js";
import { noteMilestone } from "./stats.js";
import { refreshAll } from "./open.js";

  /* ---------- paper mode ----------
     Solving the way the paper is solved: no tick when a clue goes in, no
     ladder, no letter or word checks, no reveal, until the solver says they are
     done. "I'm done" checks the grid, ends paper mode for that puzzle and
     hands everything back.

     A solve on paper is a solve with nothing bought, so it scores clean. Hidden
     means unknown: while a puzzle is on paper, isEntrySolved answers false, and
     every mark, lock, freeze and beacon that hangs off it waits with it. The
     saves-derived views (the picker's "solved ✓", the stats ledger) ask
     onPaper of the id for the same reason, so nothing anywhere says solved
     before the solver asked. The end-check is then an ordinary
     checkSolvedEntries: each correct clue is frozen at the rungs it had up,
     which on paper is none.

     The setting and the set of puzzles on paper are this DEVICE's, held under
     a reserved name and never synced: paper on the phone and the ladder on the
     laptop is a reasonable way to solve, and the letters still move between
     them as usual. The switch sits in the puzzle's toolbar and shows whether
     the puzzle on screen is on paper. Ticking it puts that puzzle on paper
     and turns the setting on, so every puzzle started (or reset) after it
     starts on paper too; one already under way elsewhere stays as it was.
     Unticking it turns the setting off and takes every puzzle off paper. */
  const PAPER_KEY = "ct:paper";
  export let paper = store.get(PAPER_KEY, null) || {};
  export const onPaper = (id) => !!(paper.open && paper.open[id]);
  export const paperHides = () => !!S.P && onPaper(S.P.id);
  function writePaper(on, open) {
    // A puzzle opened on paper and left without a letter is not being solved;
    // dropping it here keeps the set to the grids actually under way.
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
  // Anything to hide: a grid with no answers cannot be checked at the end, and
  // a finished one has nothing left to hide.
  export const paperable = () => hasSolutions() && !S.entries.every(lettersRight);
  // The reader pressed "I'm done". A grid that is all right ends paper mode
  // and is checked exactly as Check grid checks it, every correct clue
  // credited first so the finish is scored. A grid that is not gets a verdict
  // only, the way a paper's answers next day say "not quite" without a red
  // pen: nothing is marked, and the puzzle stays on paper. Pressing again
  // (the button now says so) is the ordinary end: paper off, wrong squares
  // marked. paperVerdict holds the id the verdict was given for, so it is
  // never carried to another puzzle.
  let paperVerdict = null;
  export const paperAsked = () => !!S.P && paperVerdict === S.P.id;
  // Is it right? Verify only: solved finishes as below, anything else is
  // a verdict that marks nothing and counts no wrong letters. endPaper is the
  // other button, "Show what's wrong", which ends paper mode regardless.
  export function verifyPaper() {
    if (S.entries.every(lettersRight) && uncluedSolved()) { endPaper(); return; }
    let blank = 0;
    forEachCell((c) => { if (!c.letter) blank++; });
    paperVerdict = S.P.id;
    announceVerdict(blank);
    refreshAll();
  }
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
      // Off means feedback back on everywhere, not only here: a puzzle left on
      // paper with the setting off would hide its ticks with no switch on
      // screen to say why. Whatever was right is credited as it is seen.
      const was = paperHides();
      writePaper(false, {});
      if (was) { checkSolvedEntries(); saveState(); }
    }
    if (S.P) refreshAll();
  }
