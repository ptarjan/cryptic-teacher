/* What a paper prints on its grid that is no light, letter or bar (docs/PUZZLE_FORMAT.md `marked`, `dotted`).

     node tests/test_marked_grid.js

   cryptic-30066 with a text in a black square and a dotted line under a white one: each is drawn there and nowhere
   else, and without the keys the grid has neither. */
"use strict";
const { boot } = require("../tools/fake_dom.js");
const { plain: check, fails } = require("./_check.js");

const { registry, app } = boot({ query: "?p=cryptic-30066", storage: { "ct:nux": "9" },
                                 expose: ["S", "buildModel", "renderGrid"] });
const { S } = app;
const { cols, rows } = S.P.dimensions;
const squares = Array.from({ length: cols * rows }, (_, i) => ({ x: i % cols, y: Math.floor(i / cols) }));
const black = squares.find(({ x, y }) => !S.cells[y][x]);
const white = squares.find(({ x, y }) => y + 1 < rows && S.cells[y][x] && S.cells[y + 1][x]);
const at = ({ x, y }) => y * cols + x;

function draw(keys) {
  Object.assign(S.P, keys);
  app.buildModel();
  app.renderGrid();
  const cells = registry.grid.children;
  const where = (test) => cells.map((el, i) => (test(el) ? i : -1)).filter((i) => i >= 0).join();
  return { text: cells[at(black)].innerHTML, marks: where((el) => /class="mark"/.test(el.innerHTML)),
           dots: where((el) => el.classList.contains("dot-b")), bars: where((el) => el.classList.contains("bar-b")) };
}

const bare = draw({});
check(bare.marks === "" && bare.dots === "", "a grid with neither key draws neither");
const row = ".".repeat(cols);
const drawn = draw({
  marked: [{ ...black, text: "↘", black: true }],
  dotted: Array.from({ length: rows }, (_, y) => (y === white.y ? row.slice(0, white.x) + "b" + row.slice(white.x + 1) : row)),
});
check(drawn.marks === String(at(black)) && drawn.text.includes("↘\uFE0E"),
  "a black square's text is drawn in it alone, as plain type: " + drawn.text);
check(drawn.dots === String(at(white)) && drawn.bars === "", "the dotted line is drawn under its square, and is no bar");

process.exit(fails.length ? 1 : 0);
