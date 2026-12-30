// What a typed page prints in its clues and preamble (tools/typed_forms.py), as a real Chromium lays it out on a phone and on paper,
// in the app's own page (index.html) and styles.
//
//     node tests/test_typed_page.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { assert, shown } = require("./_shown_page.js");

const light = (number, direction, x, y, length, clue, more) => ({ number, direction, position: { x, y }, length, solution: null, clue, ...more });
const PUZZLES = {
  // A lettered page of sums, one with curly brackets.
  sums: { id: "test-1", dimensions: { rows: 3, cols: 3 }, numeric: true, bars: ["...", "...", "..."], squareLabels: [["A a", "b", "c"], ["B", "", ""], ["C", "", ""]],
    entries: [light(1, "across", 0, 0, 3, { text: "= {(b + 1)/2}\u00b2 - c", asPrinted: ["{(b", "1)/2}\u00b2"] }, { label: "A" }),
      light(4, "across", 0, 1, 3, { text: "= 2a" }, { label: "B" }), light(5, "across", 0, 2, 3, { text: "= c - A" }, { label: "C" }),
      light(1, "down", 0, 0, 3, { text: "a prime" }, { label: "a" }), light(2, "down", 1, 0, 3, { missing: true }, { label: "b" }),
      light(3, "down", 2, 0, 3, { text: "= 3b" }, { label: "c" })] },
  // The last across clue is numbered 5, and the diagram prints 1 to 4.
  past: { id: "test-2", dimensions: { rows: 3, cols: 3 }, bars: ["...", "...", "..."], squareLabels: [["1", "2", "3"], ["4", "", ""], ["", "", ""]],
    entries: [light(1, "across", 0, 0, 3, { text: "One" }), light(4, "across", 0, 1, 3, { text: "Four" }), light(5, "across", 0, 2, 3, { text: "Five", enumeration: "3" }, { unnumbered: true }),
      light(1, "down", 0, 0, 3, { text: "Down" }), light(2, "down", 1, 0, 3, { text: "Two" }), light(3, "down", 2, 0, 3, { text: "Three" })] },
};

// What each puzzle has to show: (ev, says, width) on a page that is open on it.
const LOOKS = {
  async sums(ev, says, width) {
    const got = await ev(`(() => { const el = clue("1-across").querySelector(".clue-text"); return { said: el.innerText, box: box(el) }; })()`);
    assert(got.said.includes("= {(b + 1)/2}\u00b2 - c"), says("a formula keeps its curly brackets: " + got.said));
    assert(got.box[3] > got.box[1] && got.box[0] >= 0 && got.box[2] <= width, says("and stands on the page: " + got.box));
  },
  async past(ev, says) {
    const got = await ev(`({ name: clue("5-across").querySelector(".clue-num").innerText, squares: [at(0, 1), at(0, 2)].map((el) => (el.querySelector(".num") || {}).textContent || "") })`);
    assert(got.name === "5" && got.squares.join() === "4,", says("a light is called by its clue's number, and its square prints none: " + JSON.stringify(got)));
  },
};

shown(withPhone, PUZZLES, LOOKS);
