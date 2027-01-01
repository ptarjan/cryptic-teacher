/* A grid that is a cube (docs/PUZZLE_FORMAT.md `solid`), its layers or its six faces laid out flat.

     node tests/test_cube.js

   Made-up 3x3 layers: a tap, Enter and the Page keys turn to the light through them, and typing goes along it. A made-up net:
   what is typed at an edge goes into the square that meets it. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const rows = [0, 1, 2], EMPTY = Array(11).fill("");
const entry = (number, direction, x, y, more) => ({ number, direction, position: { x, y }, length: 3, clue: { text: `Clue ${number}`, enumeration: "3" }, ...more });
const LAYERS = {
  id: "listener-9001", dimensions: { cols: 11, rows: 3 }, solid: "layers", lightPaths: "line", blank: rows.map(() => "...o...o..."),
  numberedParts: ["Top", "Middle", "Bottom"].map((name, z) => ({ name, x: 4 * z, y: 0, cols: 3, rows: 3 })),
  throughBars: ["..t........", "...........", "..........."],
  squareLabels: [["1", "2", "3", "", "4", "", "", "", "", "", ""], EMPTY, EMPTY],
  entries: [entry(1, "across", 0, 0), entry(4, "across", 4, 0), entry(1, "down", 0, 0),
            ...[0, 1].map((x) => entry(5 + x, "down", x, 0, { label: `${x + 1} Through`, cells: [0, 4, 8].map((z) => ({ x: x + z, y: 0 })) }))],
  clueGroups: [{ heading: "Across", lights: ["1-across", "4-across"] }, { heading: "Down", lights: ["1-down"] },
               { heading: "Through", lights: ["5-down", "6-down"] }],
};
const faces = [[0, 1], [1, 1], [2, 1], [3, 1], [0, 0], [0, 2]].map(([x, y], k) => ({ name: "ABCDEF"[k], x: 4 * x, y: 4 * y, cols: 3, rows: 3 }));
const NET = {
  id: "listener-9002", dimensions: { cols: 15, rows: 11 }, solid: "net", edgesMatch: true, numberedParts: faces, looseClues: true, offGrid: [],
  squareLabels: Array.from({ length: 11 }, () => Array(15).fill("")),
  entries: faces.flatMap((f, k) => rows.map((j) => entry(3 * k + j + 1, "across", f.x, f.y + j, { clue: { lines: [] } }))),
};

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderGrid } = await app("grid"), { renderClues } = await app("clues");
  const { onKey } = await app("typing"), { gridEntry, onCellClick, selectEntry } = await app("select"), { slipNote } = await app("entry");
  const { copyOver, twinsOf } = await app("cube");
  const open = (puzzle) => {
    S.P = JSON.parse(JSON.stringify(puzzle));
    S.meta = { id: S.P.id };
    S.pick = null;
    S.cur = { x: 0, y: 0, dir: "across" };
    buildModel();
    const cells = element("grid").children = [];
    renderGrid();
    return cells;
  };
  const key = (k) => onKey({ key: k, preventDefault() {} });
  const now = () => { const e = gridEntry(); return `${S.cur.x},${S.cur.y} ${e ? e.label || e.number + e.direction : "none"}`; };

  const cells = open(LAYERS);
  check(/through-bar/.test(cells[2].innerHTML) && !/through-bar/.test(cells[1].innerHTML), "a thick side is drawn on its square alone");
  check(/Page Down/.test(slipNote(S.P)) && /thick stroke/.test(slipNote(S.P)), "and said under the preamble: " + slipNote(S.P));
  check(now() === "0,0 1across", now());
  const turns = [1, 2, 3].map(() => { onCellClick(S.cells[0][0]); return now(); });
  check(turns.join() === "0,0 1down,0,0 1 Through,0,0 1across", "a tap turns through the three ways: " + turns);
  key("Enter"); key("Enter");
  check(now() === "0,0 1 Through", "so does Enter: " + now());
  key("A"); key("B");
  check(now() === "8,0 1 Through" && S.cells[0][0].letter + S.cells[0][4].letter === "AB", "typing goes from layer to layer: " + now());
  key("PageUp");
  check(now() === "4,0 1 Through", "Page Up goes a layer back: " + now());
  key("ArrowRight");
  check(now() === "5,0 4across", "an arrow goes along the layer: " + now());
  key("PageDown"); key("PageDown");
  check(now() === "9,0 2 Through", "Page Down faces through, and stops at the last layer: " + now());
  selectEntry(S.byId["1-down"], true); selectEntry(S.byId["6-down"], true);
  check(now() === "1,0 2 Through", "a clue of the Through list picks its light: " + now());
  renderClues();
  const list = element("clues-down").children.map((li) => li.innerHTML);
  check(list.some((h) => h === "Through") && list.some((h) => /clue-num">2</.test(h)) && !list.some((h) => /clue-num">6</.test(h)),
    "the list is headed Through and has the printed numbers: " + list.join("|"));

  open(NET);
  const meet = (x, y) => twinsOf(S.cells[y][x]).map((c) => `${c.x},${c.y}`).sort().join(" ");
  check(meet(1, 4) === "1,2" && meet(0, 4) === "0,2 14,4", "squares over a fold, and three at a corner: " + meet(1, 4) + "; " + meet(0, 4));
  check(meet(1, 0) === "9,4" && meet(1, 5) === "", "a lid meets the face it turns over on to, the middle of a face none: " + meet(1, 0));
  S.cur = { x: 0, y: 4, dir: "across" };
  key("Q");
  check(S.cells[2][0].letter === "Q" && S.cells[4][14].letter === "Q", "a letter goes over the edge");
  S.cur = { x: 0, y: 4, dir: "across" };
  key("Backspace");
  check(!S.cells[2][0].letter && !S.cells[4][14].letter, "and so does its removal");
  S.cells[4][1].letter = "Z"; S.cells[2][1].letter = "K";
  copyOver(S.cells[4][1], () => true);
  check(S.cells[2][1].letter === "K", "a square of a finished answer keeps its own");
  S.P.bars = Array.from({ length: 11 }, (_, y) => (y === 5 ? "b..r" : "r..").padEnd(15, "."));
  S.P.edgesMatch = "bars";
  open(S.P);
  check(meet(1, 5) === "" && meet(0, 5) === "0,6 0,8 1,6 1,8 14,5 14,6" && /over the bar/.test(slipNote(S.P)), "over a bar inside a face too, but not one between two faces: " + meet(0, 5));
  S.P.edgesMatch = [[[0, 4], [1, 5]]];
  open(S.P);
  check(meet(1, 5) === "0,4" && meet(1, 4) === "" && /folded solid/.test(slipNote(S.P)), "a page that lists the cells that meet has those alone: " + meet(1, 5));
  delete S.P.edgesMatch;
  check(!twinsOf(S.cells[4][0]).length && !slipNote(S.P), "nothing goes over on a page that does not say so");
});
