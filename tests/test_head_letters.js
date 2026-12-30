/* A page whose first row and column head the others with a letter each (docs/PUZZLE_FORMAT.md `headLetters`).

     node tests/test_head_letters.js

   Nothing says which row or column a lettered clue is for until the solver has its letter at the head of one. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, direction, x, y, clue) => ({ number, direction, position: { x, y }, length: 2, clue: clue ? { text: clue } : { lines: [] },
  ...(clue ? {} : { unnumbered: true }) });
const PUZZLE = {
  id: "listener-9999", dimensions: { cols: 3, rows: 3 }, looseClues: true, headLetters: { x: 0, y: 0 },
  squareLabels: [["", "1", ""], ["2", "", ""], ["", "", ""]],
  entries: [light(1, "across", 1, 0, "Top"), light(3, "across", 1, 1), light(4, "across", 1, 2), light(2, "down", 0, 1, "Side"),
            light(5, "down", 1, 1), light(6, "down", 2, 1)],
  offGrid: ["a", "b", "c", "d"].map((label) => ({ label, answers: 1, clue: { text: "Clue of " + label } })),
};

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues } = await app("clues");
  const { namedSquares } = await app("select"), { renderHintPanel } = await app("panel");
  S.P = PUZZLE;
  S.meta = { id: PUZZLE.id };
  S.pick = null;
  S.cur = { x: 1, y: 0, dir: "across" };
  buildModel();
  renderClues();
  const rows = (dir) => element("clues-" + dir).children.map((li) => li.id).join();
  check(rows("across") === "clue-1-across" && rows("down") === "clue-2-down", "only the head lights are listed: " + rows("across") + " " + rows("down"));
  const lit = () => namedSquares(S.byId["2-offgrid"]).map((c) => c.x + "," + c.y).join(" ");
  const said = (x, y, dir) => {
    Object.assign(S.cur, { x, y, dir });
    renderHintPanel();
    return element("hint-body").innerHTML;
  };
  check(lit() === "" && /lettered as the square at the head of its column/.test(said(1, 1, "down")), "nothing says where b goes: " + lit());
  S.cells[0][1].letter = "B";
  check(lit() === "1,1 1,2", "with B at the head of a column, that column: " + lit());
  check(/<b>b<\/b> Clue of b/.test(said(1, 1, "down")) && !/Clue of/.test(said(1, 1, "across")), "and its light has that clue: " + said(1, 1, "down"));
  S.cells[0][1].letter = "Q";
  check(lit() === "" && /no clue has that letter/.test(said(1, 1, "down")), "a letter of no clue is said to be so");
});
