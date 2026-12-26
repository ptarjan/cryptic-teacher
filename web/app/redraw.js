import { S } from "./state.js";
import { $ } from "./dom.js";
import { entryKey } from "./entry.js";
import { currentEntry } from "./select.js";
import { movePage } from "./typing.js";
import { groupSolved } from "./check.js";
import { pendingSig, rungBase, tabKeyOf, tabPick } from "./steps.js";
import { rungCosts } from "./ledger.js";
import { focusHint, GUESSABLE, guessAsk, leadPiece } from "./ask.js";
import { lettersTap, openStep } from "./help.js";
import { renderHintPanel } from "./panel.js";
import { refreshAll } from "./open.js";

  // ---------- writing only what changed ----------
  //
  // The panel is rebuilt by refreshAll(), and refreshAll() runs on every
  // keystroke. Assigning innerHTML makes the browser throw the subtree away,
  // reparse it and lay the block out again, so a letter typed into the grid
  // would repaint a hint panel in which nothing had changed — the block shivers
  // under the typing, worst on iOS.
  //
  // The rule for everything in this panel: never write DOM that would come out
  // the same. Each region is built into a value first — a string, or for the
  // button row a list the row is a pure function of — and written only when
  // that value differs from the one it was last built from. Compared against
  // what we wrote rather than against el.innerHTML, because a browser hands
  // back its own re-serialisation and the two would never match.
  //
  // Skipping the write means skipping the handler wiring that goes with it, and
  // that is only sound because the nodes are still there with their handlers
  // live. The other half of the bargain: NO HANDLER IN THIS PANEL MAY CLOSE
  // OVER STATE THAT THE COMPARED VALUE DOES NOT CONTAIN. Each one re-reads the
  // current entry and the current guess when it fires, so a handler that
  // outlives several renders still answers for now.
  export function setHTML(el, html) {
    if (el._shown === html) return false;
    el._shown = html;
    el.innerHTML = html;
    return true;
  }

  // The rung row is data first and DOM second, for the same reason the rest of
  // the panel is a string first: a row that is a pure function of this list can
  // be compared as a list and left alone. It stays real elements rather than
  // markup because these buttons carry handlers and a label that must not be
  // re-escaped by hand.
  export function setButtons(el, spec) {
    const key = JSON.stringify(spec);
    if (el._shown === key) return false;
    el._shown = key;
    el.innerHTML = "";
    spec.forEach((b) => {
      const btn = document.createElement("button");
      if (b.cls) btn.className = b.cls;
      btn.textContent = b.text;
      if (b.title) btn.title = b.title;
      // The step's full question, for a screen reader: the chip itself is
      // one short noun.
      if (b.label) btn.setAttribute("aria-label", b.label);
      // The Letters tab: brings the wheel to the front (lettersTap). Like a
      // note tab it must not take focus, so the keyboard stays up.
      if (b.wheel) {
        btn.onmousedown = (ev) => ev.preventDefault();
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-selected", b.sel ? "true" : "false");
        btn.onclick = lettersTap;
        el.appendChild(btn);
        return;
      }
      // A step that is already open: tapping it goes to its note, and costs
      // nothing because there is nothing left to take.
      if (b.note) {
        // A tab must not take focus, or the keyboard drops (as the wheel's
        // tiles); the note changes in place and the view stays put.
        btn.onmousedown = (ev) => ev.preventDefault();
        if (b.tab) {
          btn.setAttribute("role", "tab");
          btn.setAttribute("aria-selected", b.sel ? "true" : "false");
        }
        btn.onclick = () => {
          // Before the solve this is a tab: it picks the note shown, in place.
          const cur = currentEntry();
          if (cur && b.tab && !b.sel) {
            tabPick.set(tabKeyOf(cur), { note: b.note, sig: pendingSig() });
            // Choosing an open tab lets go of a closed one chosen earlier, so
            // the help button goes back to its default step.
            S.helpOn = null;
            renderHintPanel();
          }
          const n = $("hint-note-" + b.note);
          if (n) movePage(n, { block: "nearest" });
        };
        el.appendChild(btn);
        return;
      }
      if (b.tab) {
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-selected", b.sel ? "true" : "false");
      }
      if (b.arm) btn.setAttribute("data-arm", b.arm);
      if (b.disabled) { btn.disabled = true; el.appendChild(btn); return; }
      btn.onclick = () => {
        // A step button never spends. Ask before telling, where the clue can
        // pose the question; open the step at once where that costs nothing
        // (a solved clue, a piece whose letters are printed in the clue);
        // otherwise make it the current step, for the help button to
        // reveal on its two taps. One paid button, always in the same place.
        // Not asked once the clue is solved: the steps have stopped being hints
        // by then and quizzing someone on an answer they already have is a chore.
        // The previous step's verdict stays where it is: clearing it would delete
        // a block from the middle of the panel at the exact moment a new one
        // appeared at the bottom, so the whole thing would slide under the
        // solver's eyes. Nothing the panel has said is ever taken back.
        const on = currentEntry();
        if (!on) return;
        // Which piece this button is for. Only the blocks rung has more than
        // one; everything else asks its single question at step 0.
        const at = b.step == null && b.rung === "blocks" ? Math.max(0, leadPiece(on)) : (b.step || 0);
        // Going to a step that is not open yet leaves the open tab the solver
        // had picked: otherwise the pick (keyed on what is pending, which a
        // re-asked question or a chosen step does not change) keeps its note in
        // front and the tap seems to do nothing.
        tabPick.delete(tabKeyOf(on));
        const asked = GUESSABLE[rungBase(b.rung)] && !groupSolved(on) && guessAsk(on, b.rung, at);
        if (asked) {
          S.helpOn = null;
          S.guessing = { key: entryKey(on), rung: b.rung, step: at, picked: [] };
          focusHint("guess");
        } else if (b.rung && rungCosts(on, b.rung, false, at)) {
          // Whatever was being asked is off the table: this button is the
          // solver saying they want this step instead, and a question left
          // hanging would be the one "Show me" answered.
          S.guessing = null;
          S.helpOn = { key: entryKey(on), rung: b.rung, step: at };
          // The chosen step's card is the block this tap produced, drawn at the
          // foot of the panel like a question: bring it into view the same way.
          focusHint("guess");
        } else {
          openStep(on, b.rung, at);
        }
        refreshAll();
      };
      el.appendChild(btn);
    });
    return true;
  }
