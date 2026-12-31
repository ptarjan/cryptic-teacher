/* A board of hexagons whose page heads a third list, Up (docs/PUZZLE_FORMAT.md `board.third`): seven made-up hexagons.

     node tests/test_third_way.js

   A tap turns through the three ways, typing goes up the slant, and the list and the light's name are the page's. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const entry = (number, direction, x, y, length, more) => ({ number, direction, position: { x, y }, length, clue: { text: `Clue ${number}`, enumeration: `${length}` }, ...more });
const up = (number, printed, ...cells) => entry(number, "down", ...cells[0], cells.length, { label: `${printed} Up`, cells: cells.map(([x, y]) => ({ x, y })) });
const HEX = {
  id: "book-9034", dimensions: { cols: 3, rows: 3 }, board: { shape: "hex", third: "Up" }, lightPaths: "line", blank: ["o..", "...", "..o"],
  squareLabels: [["", "1", "2"], ["3", "", ""], ["4", "5", ""]],
  entries: [entry(1, "across", 1, 0, 2), entry(3, "across", 0, 1, 3), entry(4, "across", 0, 2, 2),
            entry(1, "down", 1, 0, 3), entry(2, "down", 2, 0, 2), entry(3, "down", 0, 1, 2),
            up(6, 3, [0, 1], [1, 0]), up(7, 4, [0, 2], [1, 1], [2, 0]), up(8, 5, [1, 2], [2, 1])],
  clueGroups: [{ heading: "ACROSS", lights: ["1-across", "3-across", "4-across"] }, { heading: "UP", lights: ["6-down", "7-down", "8-down"] },
               { heading: "DOWN", lights: ["1-down", "2-down", "3-down"] }],
};

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderGrid } = await app("grid"), { renderClues } = await app("clues");
  const { onKey } = await app("typing"), { gridEntry, onCellClick, selectEntry } = await app("select"), { slipNote, spokenName } = await app("entry");
  const open = (puzzle) => {
    S.P = JSON.parse(JSON.stringify(puzzle));
    S.meta = { id: S.P.id };
    S.pick = null;
    S.cur = { x: 0, y: 1, dir: "across" };
    buildModel();
    element("grid").children = [];
    renderGrid();
  };
  const key = (k) => onKey({ key: k, preventDefault() {} });
  const now = () => { const e = gridEntry(); return `${S.cur.x},${S.cur.y} ${e ? spokenName(e) : "none"}`; };

  open(HEX);
  check(/three ways/.test(slipNote(S.P)), "said under the preamble: " + slipNote(S.P));
  const turns = [1, 2, 3].map(() => { onCellClick(S.cells[1][0]); return now(); });
  check(turns.join() === "0,1 3 down,0,1 3 up,0,1 3 across", "a tap turns through the three ways: " + turns);
  selectEntry(S.byId["7-down"], true);
  check(now() === "0,2 4 up", "a clue of the third list picks its light: " + now());
  key("A"); key("B"); key("C");
  check([[2, 0], [1, 1], [0, 2]].map(([y, x]) => S.cells[y][x].letter).join("") === "ABC", "typing goes up the slant: " + now());
  renderClues();
  // A column's first heading is its title, a later one a line of its list.
  const list = ["clues-across", "clues-down"].flatMap((id) => [element(id + "-h").textContent, ...element(id).children.map((li) => li.innerHTML)])
    .map((h) => (/clue-num">([^<]*)</.exec(h) || [0, h])[1]);
  check(list.join() === "ACROSS,1,3,4,UP,3,4,5,DOWN,1,2,3", "the page's three lists, with its headings and printed numbers: " + list);

  const { board, ...rest } = HEX;
  open({ ...rest, board: { shape: "hex" } });
  check(!/three ways/.test(slipNote(S.P)), "a board of two ways says nothing of it");
});
