/* Taking a rung that has no question to ask brings what the tap produced into
   view, exactly as a rung that opens or a question does.

   A step button has three outcomes (setButtons): it asks a question, it opens
   the step at once, or - where the step costs a hint and has no question to ask -
   it makes the step the current one and draws its card at the foot of the panel
   for "Show me" to take. The first two named the block for the scroll
   (focusHint, #hint-focus); the third did not, so on a panel taller than the
   screen the solver tapped and saw nothing move.

   toughie-678 1-across is a linked light, "See 26": the indicator is in 26's
   clue, not in this one, so the Indicators step has no words to point at here and
   is a card, not a question. It is the clue the smoke run caught (reset_scroll).

     node tests/test_chosen_step_focus.js */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const ID = "toughie-678";
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; return !!ok; };

const d = boot({ query: "?p=" + ID, storage: { "ct:nux": "9" } });
const reg = d.registry;
const puz = global.window.CRYPTIC_PUZZLES[ID];
const e = puz.entries.find((x) => x.number === 1 && x.direction === "across");
if (check(e, "toughie-678 has 1-across")) {
  reg["clue-1-across"].listeners.click[0]();
  global.flushTimers(10000);
  const rung = reg["hint-rungs"].children.find((b) => !b.disabled && b.onclick);
  if (check(rung, "the ladder offers a rung to take")) {
    rung.onclick();
    const html = reg["hint-body"].innerHTML;
    check(html.includes("data-nonask"), "the tap drew a step's card, not a question: " + html.slice(0, 160));
    check(/<div id="hint-focus"><div class="hint-step guess" data-nonask>/.test(html),
      "the card is the anchored block, so the page is taken to it: " + html.slice(0, 160));
  }
}
process.exit(failures ? 1 : 0);
