#!/usr/bin/env node
// A second, empty grid beside the numbered one (`annex`, tools/annex.py): white squares with no number, a row each in the list, which
// the panel names, and a grid too wide for a phone scrolls.
//
//     node tests/test_annex.js
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, direction, x, y) => ({ number, direction, position: { x, y }, length: 2, clue: { text: "Clue" }, solution: "AA" });
const puzzle = (wide) => ({ id: "listener-9001", dimensions: { rows: 2, cols: 3 + wide }, blank: ["..o", "..o"].map((row) => row + ".".repeat(wide)),
  bars: Array(2).fill(".".repeat(3 + wide)), annex: { name: "Annex", x: 3, y: 0, cols: wide, rows: 2 },
  unclued: [0, 1].map((y) => ({ note: `Annex, row ${y + 1}`, cells: Array.from({ length: wide }, (_, i) => ({ x: 3 + i, y })) })),
  entries: [light(1, "across", 0, 0), light(3, "across", 0, 1), light(1, "down", 0, 0), light(2, "down", 1, 0)] });

main(async () => {
  const { S } = await app("state"), { buildModel, currentLight, selectLight } = await app("model"), { renderClues } = await app("clues"), { renderGrid } = await app("grid");
  const { renderHintPanel } = await app("panel");
  const open = (puz) => {
    S.P = puz;
    S.meta = { id: puz.id };
    S.pick = null;
    S.gridNumbers = true;
    buildModel();
    element("grid").children = [];
    element("clues-unclued").children = [];
    renderGrid();
    renderClues();
  };
  open(puzzle(4));
  const cells = element("grid").children;
  check(cells[2].className.includes("blank") && cells[3].className === "cell" && !cells[3].innerHTML.includes("num"), "its squares are white, with no number: " + cells[3].className);
  check(element("clues-unclued").children.map((li) => li.innerHTML).join().includes("Annex, row 2"), "each row is in the list");
  check(!element("grid-wrap").classList.contains("parts-wide"), "a grid that fits is not scrolled");
  selectLight(S.unclued[1]);
  check(currentLight() === S.unclued[1] && S.cur.x === 3 && S.cur.y === 1, "a tap on it goes to its first square");
  renderHintPanel();
  check(element("hint-clue").innerHTML.includes("Annex, row 2"), "the panel names the row: " + element("hint-clue").innerHTML);
  open(puzzle(16));
  check(element("grid-wrap").classList.contains("parts-wide"), "one too wide for a phone is");
});
