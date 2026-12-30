#!/usr/bin/env node
// A light that goes round its number from a square the solver has to find (`startHidden`): the cursor and the letter
// strip go clockwise from the top left whatever the answer's own order, and typing turns the way the solver last moved.
//
//     node tests/test_start_hidden.js
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const ring = (x, y) => [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]]
  .map(([dx, dy]) => ({ x: x + dx, y: y + dy }));
// Its answer starts at the foot and goes anticlockwise.
const back = ring(1, 1).reverse(), cells = [...back.slice(2), ...back.slice(0, 2)];
const light = (number, squares, solution) => ({ number, direction: "across", position: squares[0], length: 8,
  cells: squares, clue: { text: "A clue" }, solution });

main(async () => {
  const { S } = await app("state");
  const { buildModel } = await app("model");
  const select = await app("select");
  S.P = { id: "azed-1", dimensions: { rows: 3, cols: 5 }, lightPaths: "line", startHidden: true,
    squareLabels: [["", "", "", "", ""], ["", "1", "", "2", ""], ["", "", "", "", ""]],
    entries: [light(1, cells, "ABCDEFGH"), light(2, ring(3, 1), null)] };
  buildModel();
  const shown = () => `${S.cur.x},${S.cur.y}`;
  const walk = (n, step) => Array.from({ length: n }, () => { step(); return shown(); }).join(" ");

  check(select.walkCells(S.entries[0]).map((c) => `${c.x},${c.y}`).join(" ") === "0,0 1,0 2,0 2,1 2,2 1,2 0,2 0,1",
        "the strip goes clockwise from the top left, not from the answer's start");
  S.cur = { x: 0, y: 0, dir: "across" };
  check(walk(8, () => select.moveInEntry(1)) === "1,0 2,0 2,1 2,2 1,2 0,2 0,1 0,0", "typing goes round and comes back");
  select.moveSpatial(0, 1);
  check(shown() === "0,1", "down one square, which is anticlockwise");
  check(walk(3, () => select.moveInEntry(1)) === "0,2 1,2 2,2", "typing goes on anticlockwise");
  check(walk(1, () => select.moveInEntry(-1)) === "1,2", "and backspace goes back");
  select.moveSpatial(-1, 0);
  check(walk(1, () => select.moveInEntry(1)) === "0,1", "a clockwise step turns it back");

  S.cells[0][0].letter = "X";
  select.advanceToGap(false);
  check(shown() === "1,0", "typing passes a filled square, over the end of the ring");

  // Four squares about a number, and nine with the number's own.
  const cross = [[1, 0], [2, 1], [1, 2], [0, 1]].map(([x, y]) => ({ x, y }));
  for (const [rule, squares, says] of [
    [{ squares: "compass", way: "clockwise" }, [...cross.slice(2), ...cross.slice(0, 2)], "1,0 2,1 1,2 0,1"],
    [{ centre: "any" }, [{ x: 1, y: 1 }, ...ring(1, 1).reverse()], "0,0 1,0 2,0 2,1 2,2 1,2 0,2 0,1 1,1"]]) {
    S.P = { id: "listener-1", dimensions: { rows: 3, cols: 3 }, lightPaths: "line", startHidden: rule,
      squareLabels: [["", "", ""], ["", "1", ""], ["", "", ""]],
      entries: [{ ...light(1, squares, null), length: squares.length }] };
    buildModel();
    check(select.walkCells(S.entries[0]).map((c) => `${c.x},${c.y}`).join(" ") === says, "a ring's strip goes clockwise, the middle last");
  }
  // Six triangles round a number whose own square takes a letter: round, then that one.
  const six = [[1, 1], [1, 0], [2, 0], [2, 1], [1, 2], [0, 2], [0, 1]].map(([x, y]) => ({ x, y }));
  S.P = { id: "listener-1", dimensions: { rows: 3, cols: 3 }, lightPaths: "line", startHidden: { centre: "any" },
    board: { shape: "triangle" }, squareLabels: [["", "", ""], ["", "1", ""], ["", "", ""]],
    entries: [{ ...light(1, [...six.slice(3), ...six.slice(1, 3), six[0]], "ABCDEFG"), length: 7 }] };
  buildModel();
  check(select.walkCells(S.entries[0]).map((c) => `${c.x},${c.y}`).join(" ") === "1,0 2,0 2,1 1,2 0,2 0,1 1,1",
        "the six round the number, then its own square");
  S.cur = { x: 1, y: 1, dir: "across" };
  check(walk(7, () => select.moveInEntry(1)) === "1,0 2,0 2,1 1,2 0,2 0,1 1,1", "typing takes all seven");
});
