/* A grid that is several diagrams (docs/PUZZLE_FORMAT.md `numberedParts`).

     node tests/test_grid_parts.js

   Two made-up 2x2 diagrams with paper between and a heading over each, and a third with its bars left out: the print beside
   them is drawn, a clue line lights and names the lights it may be for, and a light says which lines may be its own. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, direction, x, y, label) => ({ number, direction, position: { x, y }, length: 2, label, clue: { lines: [] } });
const both = (x, part, n) => [light(n, "across", x, 1, `A ${part}`), light(n + 2, "across", x, 2, `B ${part}`),
                              light(n, "down", x, 1, `a ${part}`), light(n + 1, "down", x + 1, 1, `b ${part}`)];
const part = (name, x, keys) => ({ name, x, y: 1, cols: 2, rows: 2, ...keys });
const PUZZLE = {
  id: "listener-9999", dimensions: { cols: 8, rows: 3 }, looseClues: true, blank: ["oooooooo", "..o..o..", "..o..o.."],
  numberedParts: [part("one", 0, { prints: "names" }), part("two", 3, { prints: "names" }), part("three", 6, { prints: "nothing", openBars: true })],
  squareLabels: [["First", "", "", "Q", "", "", "", ""], ["A a", "b", "", "A a", "b", "", "", ""], ["B", "", "", "B", "", "", "", ""]],
  entries: [...both(0, "one", 1), ...both(3, "two", 5), light(20, "across", 6, 1, "three: row 1"), light(20, "down", 6, 1, "three: column 1")],
  offGrid: [{ heading: "Across", label: "A", clue: { text: "Square" } }, { label: "A", clue: { text: "Prime" } },
            { heading: "Down", label: "b", answers: 2, clue: { text: "Cube" } }, { label: "z", clue: { text: "Odd" } }],
};

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderGrid } = await app("grid");
  const { lineGoes, linesOf, partSquares } = await app("parts"), { namedSquares } = await app("select");
  const open = (puzzle) => {
    S.P = JSON.parse(JSON.stringify(puzzle));
    S.meta = { id: S.P.id };
    S.pick = null;
    S.cur = { x: 0, y: 1, dir: "across" };
    buildModel();
    const cells = element("grid").children = [];
    renderGrid();
    return cells;
  };
  const cells = open(PUZZLE);
  check(/class="beside heading">First</.test(cells[0].innerHTML) && /class="beside">Q</.test(cells[3].innerHTML) && !cells[1].innerHTML,
    "the print over a diagram stands on its paper: " + cells[0].innerHTML);
  check(/class="num">A a</.test(cells[8].innerHTML) && !cells[14].innerHTML.includes("num"), "a square prints its letters, a bare diagram none");

  const line = (k) => S.byId[k + "-offgrid"], at = (list) => list.map((c) => c.x + "," + c.y).join(" ");
  check(at(partSquares(line(1))) === "0,1 1,1 3,1 4,1" && at(namedSquares(line(1))) === at(partSquares(line(1))),
    "a line lights the lights of its name: " + at(partSquares(line(1))));
  check(lineGoes(line(2)) === "for A one, A two or a light of three, whose bars are left out", lineGoes(line(2)));
  check(/^an answer for each of b one, b two/.test(lineGoes(line(3))), lineGoes(line(3)));
  check(lineGoes(line(4)) === "" && !partSquares(line(4)).length, "a line named as no light is says nothing");
  const said = (id) => linesOf(S.byId[id]).map((o) => o.clue.text).join();
  check(said("1-across") === "Square,Prime" && said("5-across") === "Square,Prime" && said("2-down") === "Cube" && said("20-across") === "",
    "a light knows the lines of its name: " + said("1-across"));

  const plain = { ...PUZZLE };
  delete plain.numberedParts;
  const without = open(plain);
  check(!/beside/.test(without[0].innerHTML) && !namedSquares(line(1)).length && !linesOf(S.byId["1-across"]).length,
    "a grid of one diagram has none of it");
});
