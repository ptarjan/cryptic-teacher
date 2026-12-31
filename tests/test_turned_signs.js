// The signs of `turnedAlphabet` (web/app/turned.js) as a real Chromium draws them: a letter's sign fills its square, and a sign turned over is
// the same strokes as that of the letter it turns into.
//
//     node tests/test_turned_signs.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { assert, shown } = require("./_shown_page.js");

const LETTERS = "ABCDEFGHIKLMNOPQRSTUXY", ALL = LETTERS + "VW";
const PAGE = { id: "test-1", dimensions: { cols: 12, rows: 2 }, preamble: "I know only these letters: The rest are lost. Lights are entered upside-down.",
  turnedAlphabet: { words: "Lights are entered upside-down", signs: "utopian", letters: LETTERS, turns: ["AV", "DE", "GH", "IK", "MW", "NP", "OQ", "UX"],
    shown: "BCDFGKLMNQRSXY", unnamed: "TA", after: "these letters:" },
  entries: [0, 1].map((y) => ({ number: y + 1, direction: "across", position: { x: 0, y }, length: 12, clue: { text: "A" }, solution: ALL.slice(12 * y, 12 * y + 12) })) };

shown(withPhone, { signs: PAGE }, { signs: async (ev, says) => {
  const got = await ev(`Promise.all(["grid", "figures", "text", "entry"].map((m) => import("/web/app/" + m + ".js"))).then(([{ refreshGrid }, { preambleFigures }, { preambleHTML }, { slipNote }]) => {
    [..."${ALL}"].forEach((l, n) => { S.cells[Math.floor(n / 12)][n % 12].letter = l; });
    refreshGrid();
    const said = document.getElementById("puzzle-preamble");
    said.innerHTML = preambleHTML(S.P, preambleFigures());
    const signs = S.cells.flat().map((c) => c.el.querySelector(".letter .sign"));
    return { drawn: signs.filter(Boolean).length, out: S.cells.flat().filter((c, n) => { const a = box(c.el), b = box(signs[n]); return b[0] < a[0] || b[1] < a[1] || b[2] > a[2] || b[3] > a[3]; }).length,
      ways: new Set(signs.map((s) => s.innerHTML)).size, named: signs.slice(22).map((s) => s.getAttribute("aria-label")).join(), key: said.querySelector(".sign-row").textContent,
      least: Math.min(...signs.map((s) => box(s)[2] - box(s)[0])), note: slipNote(S.P) };
  })`);
  assert(got.drawn === 24 && got.ways === 24, says("each letter has a sign of its own: " + JSON.stringify(got)));
  assert(got.out === 0 && got.least >= 10, says("each stands in its square, of a size to be read: " + JSON.stringify(got)));
  assert(got.named === "A upside-down,M upside-down", says("a turned A and M are named so: " + got.named));
  assert(got.key === "BCDFGKLMNQRSXY??", says("the preamble's signs stand over their letters: " + got.key));
  assert(/V for an A upside-down, W for an M upside-down/.test(got.note), says("the page says how to type them: " + got.note));
} });
