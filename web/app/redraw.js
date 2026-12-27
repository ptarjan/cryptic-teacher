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
  // refreshAll() rebuilds the panel on every keystroke, and assigning innerHTML makes the browser reparse and lay
  // out the block again, which shows as a shiver under the typing, worst on iOS. So never write DOM that would
  // come out the same: each region is built into a value first (a string, or a list for the button row) and
  // written only when that differs from the last one written. Compared with what we wrote, not with el.innerHTML:
  // a browser hands back its own re-serialisation, which would never match.
  // Skipping the write skips the handler wiring too, which is sound because the old nodes keep their handlers. In
  // return, NO HANDLER IN THIS PANEL MAY CLOSE OVER STATE THAT THE COMPARED VALUE DOES NOT CONTAIN. Each one
  // re-reads the current entry and guess when it fires.
  // Returns whether it wrote.
  export function setHTML(el, html) {
    if (el._shown === html) return false;
    el._shown = html;
    el.innerHTML = html;
    return true;
  }

  // The same for the step track, compared as the list it is built from. Real elements, not markup, because the
  // buttons carry handlers.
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
      // The step's full question, for a screen reader: the chip itself is one short noun.
      if (b.label) btn.setAttribute("aria-label", b.label);
      // The Letters tab. Like a note tab it must not take focus, so the keyboard stays up.
      if (b.wheel) {
        btn.onmousedown = (ev) => ev.preventDefault();
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-selected", b.sel ? "true" : "false");
        btn.onclick = lettersTap;
        el.appendChild(btn);
        return;
      }
      // A step that is already open: tapping it shows its note, free.
      if (b.note) {
        // A tab must not take focus, or the keyboard drops.
        btn.onmousedown = (ev) => ev.preventDefault();
        if (b.tab) {
          btn.setAttribute("role", "tab");
          btn.setAttribute("aria-selected", b.sel ? "true" : "false");
        }
        btn.onclick = () => {
          const cur = currentEntry();
          if (cur && b.tab && !b.sel) {
            tabPick.set(tabKeyOf(cur), { note: b.note, sig: pendingSig() });
            // Choosing an open tab lets go of a closed one chosen earlier, so the help button goes back to its
            // default step.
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
        // A step button never spends. It asks where the clue can pose the question; else opens the step at once
        // where that costs nothing; else makes it the current step, for the help button to reveal on its two taps.
        // A solved clue is not asked about: its steps are no longer hints.
        // The previous step's verdict is not cleared: that would take a block out of the middle of the panel and
        // make the rest slide under the solver's eyes.
        const on = currentEntry();
        if (!on) return;
        // Which piece this button is for. Only the blocks step has more than one.
        const at = b.step == null && b.rung === "blocks" ? Math.max(0, leadPiece(on)) : (b.step || 0);
        // Going to a shut step drops the open tab the solver had picked. The pick is keyed on what is pending,
        // which a re-asked question or a chosen step does not change, so it would keep its note in front and the
        // tap would seem to do nothing.
        tabPick.delete(tabKeyOf(on));
        const asked = GUESSABLE[rungBase(b.rung)] && !groupSolved(on) && guessAsk(on, b.rung, at);
        if (asked) {
          S.helpOn = null;
          S.guessing = { key: entryKey(on), rung: b.rung, step: at, picked: [] };
          focusHint("guess");
        } else if (b.rung && rungCosts(on, b.rung, false, at)) {
          // The solver wants this step instead, and "Show me" would answer a question left on the table.
          S.guessing = null;
          S.helpOn = { key: entryKey(on), rung: b.rung, step: at };
          // The chosen step's card is drawn at the foot of the panel like a question: bring it into view the same
          // way.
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
