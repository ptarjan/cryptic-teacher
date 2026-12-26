/* Paul 11-08: "I want to be able to select words right off the bat without a
   click and then the definition without a click etc."

     node tests/test_clue_taps.js

   1. arrives: picking a clue asks its first free question at once, so the
      clue's words are tappable with no button tapped, and nothing is charged.
   2. once: coming back to the clue asks again; "Show me" is not undone by
      the next render.
   3. typing: the answer can still be typed while the question is up, and a clue
      solved that way keeps its "no hints" star; a solved clue is not quizzed.
   4. tour: nothing is asked while the newcomer's lines are up.
   5. wheel: letters and Backspace typed at the letter wheel are the wheel's. */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const { plain: check, fails } = require("./_check.js");
const entryId = (e) => e.number + "-" + e.direction;
const ID = "quiptic-1396";

function open(nux = "9") {
  const d = boot({ query: "?p=" + ID, storage: { "ct:nux": nux }, expose: ["S", "annOf", "dealWheel", "renderHintPanel", "showHint"] });
  const reg = d.registry;
  const kd = d.docListeners["keydown"][0];
  return {
    reg, app: d.app,
    puz: global.window.CRYPTIC_PUZZLES[ID],
    pick: (e) => reg["clue-" + entryId(e)].listeners.click[0](),
    key: (k) => kd({ key: k, preventDefault() {}, shiftKey: false, target: reg["kbd"] }),
    asking: () => reg["hint-body"].innerHTML.includes('class="hint-step guess"'),
    tappable: () => reg["hint-clue"].classList.contains("picking") && /id="gw-\d+"/.test(reg["hint-clue"].innerHTML),
    hints: () => Number((/<strong>(\d+)<\/strong> hints?\b/.exec(reg["scorebar"].innerHTML) || [])[1]),
  };
}

// --- 1: arriving asks ---
const t = open();
const cands = t.puz.entries.filter((e) => e.annotation && e.solution && !e.offGrid && !e.linkedTo);
let e = null;
for (const c of cands) {
  t.pick(c);
  if (t.asking() && t.tappable()) { e = c; break; }
}
check(!!e, "some clue asks its question, words tappable, the moment it is picked");
const other = cands.find((c) => c !== e);
if (e && other) {
  check(t.tappable(), `arrives (${entryId(e)}): the clue's words are tappable with no extra tap`);
  check(t.hints() === 0, `arrives (${entryId(e)}): asking charged nothing (${t.hints()} hints used)`);
  check(t.reg["hint-track"].children.every((b) => !/\bopen\b/.test(b.className || "")), `arrives (${entryId(e)}): the track shows no step open`);

  // --- 2: once per arrival ---
  t.pick(other);
  t.pick(e);
  check(t.asking(), "once: coming back to the clue asks again");
  t.reg["guess-tell"].onclick();
  check(t.hints() === 1, `once: Show me opens the rung (1 hint): ${t.hints()}`);
  const up = t.asking();
  t.key(e.solution[0]);
  check(t.asking() === up, "once: a later render on the same clue keeps what is on the table");

  // --- 3: typing alongside ---
  const u = open();
  u.pick(e);
  check(u.asking(), "typing: the question is up");
  for (const ch of e.solution) u.key(ch);
  check(/clue-done clean/.test(u.reg["hint-clue"].innerHTML),
    `typing: the answer typed with the question up solves the clue with no hints (star): ${u.hints()} hints`);
  check(!u.asking(), "typing: a solved clue is not quizzed");
  u.pick(other);
  u.pick(e);
  check(!u.asking(), "typing: nor when you come back to it");
}

// --- 4: while the tour teaches the row of hint buttons ("ct:nux" 0 and 1), nothing is asked over it ---
for (const line of ["0", "1"]) {
  const tour = open(line);
  tour.pick(e);
  check(!tour.asking(), `tour: line ${line} holds the question back`);
}

// --- 5: Backspace typed at the wheel is the wheel's (tests/test_letter_wheel.js has what it does) ---
{
  const w = open();
  const { S, annOf, dealWheel, renderHintPanel, showHint } = w.app;
  const whole = cands.find((c) => { w.pick(c); return dealWheel(S.byId[entryId(c)], annOf(c)); });
  if (check(whole, "wheel: some clue is a whole-answer anagram with a wheel")) {
    // The Letters tab is there once the clue type is known, and in front with no question on the table.
    showHint(S.byId[entryId(whole)], "type");
    S.guessing = null;
    const type = (key) => w.reg["ana-kbd"].listeners.keydown[0]({ key, preventDefault() {} });
    const tiles = () => { renderHintPanel(); return (w.reg["hint-body"].innerHTML.match(/class="ana-tile/g) || []).length; };
    ["a", "b", "c"].forEach(type);
    check(tiles() === 3, `wheel: letters typed at it are tiles: ${tiles()}`);
    type("Backspace");
    check(tiles() === 2, `wheel: and Backspace takes the last one off: ${tiles()}`);
  }
}

console.log(fails.length ? `${fails.length} FAILURE(S)` : "all passed");
process.exit(fails.length ? 1 : 0);
