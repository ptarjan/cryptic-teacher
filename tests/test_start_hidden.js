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
  // A drawn path that crosses itself: along it from the topmost square, whatever square its answer starts in, and one way only.
  const loop = [[2, 1], [1, 2], [0, 3], [0, 0], [1, 1], [2, 2], [3, 3], [3, 0]].map(([x, y]) => ({ x, y })), blank = ["", "", "", ""];
  S.P = { id: "listener-1", dimensions: { rows: 4, cols: 4 }, lightPaths: "line", startHidden: { squares: "light", way: "path" },
    squareLabels: [blank, blank, blank, blank], entries: [light(1, loop, "LISTENER")] };
  buildModel();
  check(select.walkCells(S.entries[0]).map((c) => `${c.x},${c.y}`).join(" ") === "0,0 1,1 2,2 3,3 3,0 2,1 1,2 0,3", "a path's strip goes along the path");
  S.cur = { x: 1, y: 1, dir: "across" };
  select.moveSpatial(-1, 0);
  select.moveSpatial(1, 0);
  S.cur = { x: 2, y: 2, dir: "across" };
  check(walk(3, () => select.moveInEntry(1)) === "3,3 3,0 2,1", "typing goes along the path");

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

  // Where only some lights, the page does not say which, take their number's square, a letter can be typed in every one.
  S.P = { id: "listener-1", dimensions: { rows: 3, cols: 3 }, lightPaths: "line", startHidden: { centre: "first", centreIn: 1 },
    board: { shape: "hex" }, squareLabels: [["", "", ""], ["", "1", ""], ["", "", ""]],
    entries: [{ ...light(1, six.slice(1), null), length: 6 }] };
  const { gridPrint } = await app("entry"), print = gridPrint(S.P);
  buildModel();
  check(S.cells[1][1] && S.cells[1][1].spare && !S.cells[1][1].across, "the numbered square is there, and in no light");
  check(select.walkCells(S.entries[0]).length === 6, "and the light is the six round it");
  S.P = { ...S.P, entries: [{ ...light(1, six, "ABCDEFG"), length: 7 }] };
  buildModel();
  check(S.cells[1][1].spare && S.cells[1][1].sol === "A" && gridPrint(S.P) === print, "solved, a save of the unsolved grid still fits it");

  // Lights that go round cells of their own (`squares` "light"): four corners and a middle, four alone, and one in a row, whose start is told.
  const at = (list) => list.map(([x, y]) => ({ x, y })), own = (number, list) => ({ ...light(number, at(list), null), length: list.length });
  S.P = { id: "listener-1", dimensions: { rows: 3, cols: 6 }, lightPaths: "line", startHidden: { squares: "light", centre: "any" },
    board: { shape: "tiles", net: "diamonds" }, squareLabels: [0, 1, 2].map(() => Array(6).fill("")),
    entries: [own(1, [[2, 2], [0, 2], [0, 0], [2, 0], [1, 1]]), own(2, [[3, 2], [2, 2], [2, 0], [3, 0]]), own(3, [[5, 0], [3, 0], [2, 0]])] };
  buildModel();
  const strip = (i) => select.walkCells(S.entries[i]).map((c) => `${c.x},${c.y}`).join(" ");
  check(strip(0) === "0,0 2,0 2,2 0,2 1,1" && strip(1) === "2,0 3,0 3,2 2,2", "each goes clockwise from its own top left, a middle cell last");
  check(strip(2) === "5,0 3,0 2,0", "one in a row is shown from its start");
  select.selectEntry(S.entries[2], false);
  select.standOn(S.entries[2], 2);
  select.moveInEntry(1);
  check(shown() === "2,0", "and typing stops at its end");

  // Round hexagons (Listener 3050): a light whose start and way the page draws, and one with a thick side across its round.
  S.P = { id: "listener-1", dimensions: { rows: 3, cols: 7 }, lightPaths: "line", startHidden: { squares: "light", told: ["1-across"], open: ["2-across"] },
    board: { shape: "hex" }, squareLabels: [0, 1, 2].map(() => Array(7).fill("")),
    entries: [own(1, [[1, 2], [2, 1], [2, 0], [1, 0], [0, 1], [0, 2]]), own(2, [[2, 1], [2, 2], [3, 2], [4, 1], [4, 0]]),
      own(3, [[5, 0], [6, 0], [6, 1], [5, 2], [4, 2], [4, 1]])] };
  buildModel();
  check(strip(0) === "1,2 2,1 2,0 1,0 0,1 0,2", "a light whose start is drawn is shown from there, the way its arrow goes");
  check(strip(1) === "4,0 4,1 3,2 2,2 2,1", "one that does not close goes clockwise from end to end, whichever way its answer is read");
  check(strip(2) === "5,0 6,0 6,1 5,2 4,2 4,1", "and the others go all the way round");
  select.selectEntry(S.entries[1], false);
  select.standOn(S.entries[1], 4);
  select.moveInEntry(1);
  check(shown() === "2,1", "typing stops at the end of one that does not close");
});
