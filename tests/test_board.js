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

  const lock = boardOf({ ...S.P, dimensions: { rows: 2, cols: 4 }, board: { shape: "round", arrow: true } });
  const under = lock.square(0, 0).at;
  check(Math.abs(under[0] - lock.width / 2) < 1e-9 && under[1] < lock.width / 2 && lock.names.length === 1
    && lock.names[0].y < under[1], "an arrow stands over the first segment, in the middle at the top");

  // Rings whose lines do not meet, and one more outside them for the numbers of the clues.
  const turned = { shape: "round", rings: [8, 4, 2], turned: [0, 1, 1], numberRing: true };
  S.P = { id: "round-2", dimensions: { rows: 3, cols: 8 }, lightPaths: "line", looseClues: true, board: turned,
    squareLabels: Array.from({ length: 3 }, () => Array(8).fill("")), marked: [{ x: 1, y: 1, circle: true }],
    offGrid: [{ label: "1", clue: { text: "A" } }],
    entries: [{ ...light(1, "down", at(0, 0), 3, [at(0, 0), at(7, 1), at(5, 2)]), clue: { lines: [1] }, solution: "TAC", alteration: { from: "CAT" } },
      light(2, "down", at(1, 0), 3, [at(1, 0), at(1, 1), at(1, 2)])] };
  buildModel();
  check(walk(0, 0, IN, IN, RIGHT) === "7,1 5,2 1,2", "a turned ring's square is held at its first column, over the top");
  const ring = boardOf(S.P), centre = ring.width / 2, over = ring.square(7, 1).at;
  check(Math.abs(over[0] - centre) < 1e-9 && over[1] < centre, "and stands across the top");
  const drawn = boardLines(ring, S.P, (x, y) => !!S.cells[y][x]);
  check((drawn.match(/M/g) || []).length === 8 + 6, "the ring for the numbers is outlined with the squares");
  check((drawn.match(/<ellipse/g) || []).length === 1, "a circle is drawn whole, in the board's own drawing");
  check(Math.abs(ring.place(0, 0)[1] - ring.place(0, -1)[1] - 1) < 1e-9, "a dot's place is counted from row 0, the numbers' ring outside it");
  const { figureKeys } = await app("figures");
  check(figureKeys().join() === Array.from({ length: 8 }, (_, x) => `ring.${x}-offgrid`).join(), "what is written in that ring is saved");
  const { linesOffered, offGridEntries } = await app("entry");
  const pair = { ...S.P, offGrid: [{ label: "1", clue: { text: "A" }, among: ["1-down", "2-down"] }] };
  check(linesOffered(S.P.entries[1], pair).length === 1 && !linesOffered(S.P.entries[1], S.P).length
    && offGridEntries(pair)[0].among.length === 2, "a light is told the clues it may answer");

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

  // Seven hexagons, one round the others, the corners of their rectangle not on the page.
  const flower = (board) => ({ id: "hex-1", dimensions: { rows: 3, cols: 3 }, lightPaths: "line", board, startHidden: true,
    blank: ["o..", "...", "..o"], squareLabels: [["", "", ""], ["", "1", ""], ["", "", ""]],
    entries: [light(1, "across", at(1, 0), 6, [at(1, 0), at(2, 0), at(2, 1), at(1, 2), at(0, 2), at(0, 1)])] });
  S.P = flower({ shape: "hex", bars: [[1, 1, 2, 1]] });
  buildModel();
  const hex = boardOf(S.P), near = (a, b) => Math.abs(Math.hypot(a[0] - b[0], a[1] - b[1]) - 1) < 1e-9;
  const hub = hex.square(1, 1).at;
  check(S.P.entries[0].cells.every((c) => near(hex.square(c.x, c.y).at, hub)), "six hexagons stand round one, as near as each other");
  check(new Set(hex.square(1, 1).sides.t.map((q) => q.map((n) => n.toFixed(6)).join())).size === 6, "a hexagon has six corners");
  check(hex.width > 3 && hex.width < 3.5 && hex.height < hex.width, "the drawing is as wide as the squares on the page");
  check(walk(0, 1, RIGHT, RIGHT, RIGHT) === "1,1 2,1 edge", "a row runs right");
  check(walk(1, 0, IN, IN) === "1,1 0,2", "down goes half a square to the right, then back");
  const hexLines = boardLines(hex, S.P, hex.has);
  check((hexLines.match(/M/g) || []).length === 8, "seven outlines and one bar are drawn");
  S.P = flower({ shape: "hex", columns: true });
  buildModel();
  check(walk(1, 0, IN, IN) === "1,1 1,2", "in columns, down goes straight down");
  check(boardOf(S.P).square(1, 2).at[0] === boardOf(S.P).square(1, 1).at[0], "and so do the squares");

  S.P = { ...flower({ shape: "triangle", columns: true }) };
  buildModel();
  const net = boardOf(S.P), corners = net.square(1, 0).sides.t.map((q) => q.map((n) => n.toFixed(6)).join());
  check(new Set(corners).size === 3 && net.square(1, 1).round, "the squares round a corner are triangles");
  check(net.square(1, 0).sides.t.some((q) => Math.hypot(q[0] - net.square(1, 1).at[0], q[1] - net.square(1, 1).at[1]) < 1e-9),
        "and they meet in it");

  // Octagons and small squares by turns: the octagons touch aslant, the small squares only at their sides.
  const tiles = (board) => { S.P = { id: "octagon-1", dimensions: { rows: 3, cols: 3 }, lightPaths: "line", board,
    squareLabels: [["1", "2", ""], ["", "", ""], ["", "", ""]], entries: [0, 1, 2].map((y) => light(y + 1, "across", at(0, y), 3)) };
    buildModel(); return boardOf(S.P); };
  const eight = tiles({ shape: "octagon" });
  const spots = (x, y) => new Set(Object.values(eight.square(x, y).sides).flat().map((q) => q.map((n) => n.toFixed(6)).join()));
  const shared = (a, b) => [...spots(...a)].filter((q) => spots(...b).has(q)).length;
  check(spots(0, 0).size === 8 && spots(1, 0).size === 4, "an octagon has eight corners and a small square four");
  check(shared([1, 1], [1, 0]) === 2 && shared([1, 1], [2, 2]) === 2 && shared([1, 0], [2, 1]) === 0,
        "an octagon shares a side with the squares beside it and the octagons aslant, two small squares share none");
  check(walk(0, 0, RIGHT, RIGHT, IN, LEFT) === "1,0 2,0 2,1 1,1", "the arrow keys go along the rows and columns");
  const outline = eight.square(1, 1).sides, all = [...outline.t, ...outline.r, ...outline.b, ...outline.l];
  check(all[0].join() === all[all.length - 1].join(), "its outline is closed");
  check(eight.square(1, 0).small && !tiles({ shape: "octagon", squareFirst: true }).square(1, 0).small, "the page says which comes first");

  S.P = { id: "plain-1", dimensions: { rows: 2, cols: 2 }, entries: [light(1, "across", at(0, 0), 2)] };
  check(boardOf(S.P) === null && walk(0, 0, LEFT, RIGHT, RIGHT) === "edge 1,0 edge", "an ordinary grid ends at its edges");
});
