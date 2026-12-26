import { S } from "./state.js";
import { $ } from "./dom.js";
import { solvedWith } from "./hints.js";
import { entryId, entryKey } from "./entry.js";
import { paperable, paperAsked, paperHides } from "./paper.js";
import { groupSolved } from "./check.js";
import { chargedNow, clueLetters, hintTotal, legsOf } from "./ledger.js";
import { drawScoreExtras } from "./stats.js";

  // ---------- score ----------
  // What this clue costs. Frozen at the moment it was solved: rungs opened after
  // that are a solver studying a clue they already got, and charging for the
  // lesson would make the unlock in rungAvailable a trap. The group's cost is the
  // count when its LAST leg went in, and rungs only ever accumulate, so that is
  // the largest of the legs' snapshots.
  export function hintsCharged(e) {
    // Rungs that were earned by naming the words don't count. They are on the
    // screen because the solver asked to see whether they were right, not
    // because they needed telling.
    if (!groupSolved(e)) return chargedNow(e);
    return frozenCharge(solvedWith, legsOf(e).map(entryId));
  }
  // Paper keeps Clear and Reset and swaps the three checks for "I'm done",
  // which is Check grid and the end of paper mode in one press. The switch
  // says whether this puzzle is on paper, and is gone where there is nothing
  // to hide.
  // Once every clue is solved there is nothing left to clear or start over:
  // the two menu items go (Paul 11-27). Not in paper mode, where nothing is
  // known to be solved until the verdict.
  function puzzleSolved() {
    return !paperHides() && S.entries.length > 0 && S.entries.every((e) => groupSolved(e));
  }
  function drawPaperTools() {
    const on = paperHides();
    const done = puzzleSolved();
    $("clear-entry").classList.toggle("hidden", done);
    $("reset-puzzle").classList.toggle("hidden", done);
    $("paper-done").classList.toggle("hidden", !on);
    // After a verdict, a second button is the way to see where (and end paper).
    $("paper-reveal").classList.toggle("hidden", !(on && paperAsked()));
    $("paper-toggle").checked = on;
    $("paper-switch").classList.toggle("hidden", !on && !paperable());
    // A "…" that opens an empty box reads as broken (Paul 12-03): with all three
    // items gone, drop the button too, and make sure the box is shut.
    const empty = ["paper-switch", "clear-entry", "reset-puzzle"].every((id) => $(id).classList.contains("hidden"));
    $("menu-wrap").classList.toggle("hidden", empty);
    if (empty) {
      $("puzzle-menu").classList.add("hidden");
      $("menu-btn").setAttribute("aria-expanded", "false");
    }
  }
  // A solved clue's price given a save's solvedWith and the ids of its legs:
  // the largest leg's snapshot. Takes the map rather than reading the live one
  // so the stats page prices a clue in any save exactly as the scorebar prices
  // the one on screen.
  export const frozenCharge = (sw, legIds) => legIds.reduce((n, id) => Math.max(n, sw[id] || 0), 0);
  // What "no hints" means, everywhere it is asked: no rung charged and no
  // letter revealed. The scorebar, the gold tint, the clue list's star and the
  // stats page all call this one, so none of them can drift from the others.
  export const cleanSolve = (charged, reveals) => !charged && !(reveals > 0);

  export function renderScore() {
    drawPaperTools();
    if (paperHides()) {
      $("scorebar").innerHTML = "Paper mode: no auto-check, nothing marked as you type. When you are done, press <strong>Is it right?</strong> to verify the whole grid.";
      drawScoreExtras();
      return;
    }
    const total = S.entries.filter((e) => !S.leaderOf[entryId(e)]).length;
    let solved = 0, noHints = 0;
    const counted = {};
    S.entries.forEach((e) => {
      const key = entryKey(e);
      if (counted[key]) return;
      counted[key] = true;
      if (groupSolved(e)) {
        solved++;
        if (cleanSolve(hintsCharged(e), clueLetters(e))) noHints++;
      }
    });
    // A revealed letter is a hint like any other: one figure, not two.
    const levelsUsed = hintTotal();
    $("scorebar").innerHTML =
      `Solved <strong>${solved}/${total}</strong> clues · <strong>${noHints}</strong> with no hints · <strong>${levelsUsed}</strong> hint${levelsUsed === 1 ? "" : "s"}`;
    drawScoreExtras();
  }
