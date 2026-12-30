import { S } from "./state.js";
import { $ } from "./dom.js";
import { solvedWith } from "./hints.js";
import { countedByLine, entryId, entryKey } from "./entry.js";
import { canTour } from "./newcomer.js";
import { paperable, paperAsked, paperHides } from "./paper.js";
import { groupSolved, noHintsSolve } from "./check.js";
import { chargedNow, hintTotal, legsOf } from "./ledger.js";
import { drawScoreExtras } from "./stats.js";

  // ---------- score ----------
  // What this clue costs, frozen when it was solved: rungs opened after that are a solver studying a clue they
  // already got, and are free. Rungs only accumulate, so a group's cost, the count when its LAST leg went in, is
  // the largest of its legs' snapshots.
  export function hintsCharged(e) {
    // Rungs earned by naming the words don't count.
    if (!groupSolved(e)) return chargedNow(e);
    return frozenCharge(solvedWith, legsOf(e).map(entryId));
  }
  // Once every clue is solved there is nothing left to print, clear or reset. Never so in paper mode, where nothing is
  // known to be solved until the verdict.
  function puzzleSolved() {
    return !paperHides() && S.entries.length > 0 && S.entries.every((e) => groupSolved(e));
  }
  // Paper mode's buttons and switch, and the "…" menu's items. The switch is gone where there is nothing to hide.
  function drawPaperTools() {
    const on = paperHides();
    const done = puzzleSolved();
    $("print-puzzle").classList.toggle("hidden", done);
    $("clear-entry").classList.toggle("hidden", done);
    $("reset-puzzle").classList.toggle("hidden", done);
    $("paper-done").classList.toggle("hidden", !on);
    // After a verdict, a second button is the way to see where (and end paper).
    $("paper-reveal").classList.toggle("hidden", !(on && paperAsked()));
    $("paper-toggle").checked = on;
    $("paper-switch").classList.toggle("hidden", !on && !paperable());
    const tour = canTour();
    if ($("show-tour")) $("show-tour").classList.toggle("hidden", !tour);  // a page cached from before it has none
    // With every item gone, drop the "…" button too, and shut the box it opens.
    const empty = !tour && ["paper-switch", "print-puzzle", "clear-entry", "reset-puzzle"].every((id) => $(id).classList.contains("hidden"));
    $("menu-wrap").classList.toggle("hidden", empty);
    if (empty) {
      $("puzzle-menu").classList.add("hidden");
      $("menu-btn").setAttribute("aria-expanded", "false");
    }
  }
  // A solved clue's price, given a save's solvedWith and the ids of its legs: the largest leg's snapshot. Takes
  // the map, not the live one, so the stats page can price a clue in any save.
  export const frozenCharge = (sw, legIds) => legIds.reduce((n, id) => Math.max(n, sw[id] || 0), 0);
  // What "no hints" means everywhere it is asked (scorebar, gold tint, clue list's star, stats page): no rung
  // charged and no letter revealed.
  export const cleanSolve = (charged, reveals) => !charged && !(reveals > 0);

  export function renderScore() {
    drawPaperTools();
    if (paperHides()) {
      $("scorebar").innerHTML = "Paper mode: no auto-check, nothing marked as you type. When you are done, press <strong>Is it right?</strong> to verify the whole grid.";
      drawScoreExtras();
      return;
    }
    const total = S.entries.filter((e) => !S.leaderOf[entryId(e)] && !countedByLine(e, S.P)).length;
    let solved = 0, noHints = 0;
    const counted = {};
    S.entries.forEach((e) => {
      const key = entryKey(e);
      if (counted[key] || countedByLine(e, S.P)) return;
      counted[key] = true;
      if (groupSolved(e)) {
        solved++;
        if (noHintsSolve(e)) noHints++;
      }
    });
    // A revealed letter is a hint like any other: one figure, not two.
    const levelsUsed = hintTotal();
    $("scorebar").innerHTML =
      `Solved <strong>${solved}/${total}</strong> clues · <strong>${noHints}</strong> with no hints · <strong>${levelsUsed}</strong> hint${levelsUsed === 1 ? "" : "s"}`;
    drawScoreExtras();
  }
