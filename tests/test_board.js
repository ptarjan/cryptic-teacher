#!/usr/bin/env node
// A grid that is no rectangle of squares (`board`): the arrow keys follow its shape, its squares lie where the page
// has them, and typing walks a radius into a ring of fewer squares.
//
//     node tests/test_board.js
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const at = (x, y) => ({ x, y });
const light = (number, direction, position, length, cells) => ({ number, direction, position, length,
  ...(cells ? { cells } : {}), clue: { text: "A clue" }, solution: null });

main(async () => {
  const { S } = await app("state");
  const { buildModel } = await app("model");
  const { beside, boardOf, boardLines, placeSquare } = await app("board");
  const select = await app("select");
  const walk = (x, y, ...steps) => steps.map(([dx, dy]) => {
    const next = beside(x, y, dx, dy);
    if (next) [x, y] = next;
    return next ? next.join() : "edge";
  }).join(" ");
  const RIGHT = [1, 0], LEFT = [-1, 0], IN = [0, 1], OUT = [0, -1];

  S.P = { id: "round-1", dimensions: { rows: 3, cols: 4 }, lightPaths: "line",
    board: { shape: "round", rings: [4, 4, 2], sectors: ["Bull", "Ram & Co"] },
    squareLabels: [["1", "2", "3", "4"], ["", "", "", ""], ["", "", "", ""]],
    entries: [0, 1, 2, 3].map((x) => light(x + 1, "down", at(x, 0), 3, x % 2 ? [at(x, 0), at(x, 1), at(x - 1, 2)] : null)) };
  buildModel();
  check(walk(3, 0, RIGHT, LEFT) === "0,0 3,0", "left and right go round a ring, over its end");
  check(walk(3, 0, IN, IN, IN) === "3,1 2,2 edge", "down goes in, to the wider square of a ring of fewer");
  check(walk(2, 2, RIGHT, RIGHT, OUT, OUT, OUT) === "0,2 2,2 2,1 2,0 edge", "a wide square is one step, and up goes out");

  S.cur = { x: 3, y: 0, dir: "down" };
  const typed = [0, 1, 2].map(() => { const was = `${S.cur.x},${S.cur.y}`; select.moveInEntry(1); return was; });
  check(typed.join(" ") === "3,0 3,1 2,2", "typing walks the radius in");

  const round = boardOf(S.P), mid = round.width / 2;
  const [first, last] = [round.square(0, 0).at, round.square(3, 0).at];
  check(first[0] > mid && first[1] < mid && last[0] < mid && last[1] < mid,
        "the first square is clockwise from the top, the last beside it");
  check(round.square(0, 2).at[1] > round.square(0, 0).at[1], "row 0 is the outer ring");
  const lines = boardLines(round, S.P, (x, y) => !!S.cells[y][x]);
  check(lines.includes(">Bull<") && lines.includes("Ram &amp; Co"), "the sectors' names stand round the rim");
  check((lines.match(/M/g) || []).length === 10, "each square is outlined once, none for the columns a wide square covers");

  S.P = { id: "diamond-1", dimensions: { rows: 3, cols: 3 }, lightPaths: "line", board: { shape: "diamond" },
    bars: ["r..", "...", "..."], squareLabels: [["1", "", ""], ["", "", ""], ["", "", ""]],
    entries: [0, 1, 2].map((y) => light(y + 1, "across", at(0, y), 3)) };
  buildModel();
  const diamond = boardOf(S.P);
  const [top, right, left] = [[0, 0], [1, 0], [0, 1]].map(([x, y]) => diamond.square(x, y).at);
  check(right[0] > top[0] && right[1] > top[1] && left[0] < top[0] && left[1] > top[1],
        "across runs down to the right, down runs down to the left");
  check(walk(0, 0, RIGHT, IN, LEFT, LEFT) === "1,0 1,1 0,1 edge", "the arrow keys follow the lights");
  check(/class="thick" d="M/.test(boardLines(diamond, S.P, () => true)), "a bar is drawn thick");
  const style = { setProperty(k, v) { this[k] = v; } };
  placeSquare(diamond, { style }, 0, 0);
  check(/^polygon\(/.test(style.clipPath) && parseFloat(style.left) > 0, "a square is placed and cut to its outline");

  S.P = { id: "plain-1", dimensions: { rows: 2, cols: 2 }, entries: [light(1, "across", at(0, 0), 2)] };
  check(boardOf(S.P) === null && walk(0, 0, LEFT, RIGHT, RIGHT) === "edge 1,0 edge", "an ordinary grid ends at its edges");
});
