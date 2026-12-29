#!/usr/bin/env node
// A light with its own list of squares (`cells`, a lightPaths puzzle) is walked, typed and marked along that list,
// and a light without one along its plain run.
//
//     node tests/test_paths.js
"use strict";
const { app } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, label, cells, solution) => ({ number, label, direction: "across", length: solution.length,
  position: cells[0], cells, clue: { text: "A clue" }, solution });
const at = (x, y) => ({ x, y });

main(async () => {
  const { S } = await app("state");
  const { tag, squareOf } = await app("entry");
  const { buildModel } = await app("model");
  const select = await app("select");
  const { isEntrySolved } = await app("check");
  // Two paths of a 4x4 that share their first square; the first ends by coming back to its second.
  S.P = { id: "listed-1", dimensions: { rows: 4, cols: 4 }, lightPaths: "listed", entries: [
    light(1, "a", [at(0, 0), at(2, 1), at(1, 3), at(2, 1), at(3, 2)], "POSOT"),
    light(2, "b", [at(0, 0), at(1, 1), at(2, 2), at(3, 3)], "PLUM")] };
  buildModel();
  const [a, b] = S.entries;
  check(tag(a) === "a" && tag(b) === "b", "a light goes by its label");
  check(squareOf(a, 2) === "1,3", "a letter's save square is the listed one");
  check(select.cellInEntry(1, 3, a) && !select.cellInEntry(1, 0, a), "a light holds only its listed squares");
  check(select.crossed(select.cellAt(a, 0)) && !select.crossed(select.cellAt(a, 2)), "a square two paths share is crossed");

  S.cur = { x: 0, y: 0, dir: "across" };
  const walk = [];
  for (let i = 0; i < a.length; i++) {
    const e = select.gridEntry();
    walk.push(`${S.cur.x},${S.cur.y}`);
    select.cellAt(e, i).letter = a.solution[i];
    select.moveInEntry(1);
  }
  check(walk.join(" ") === "0,0 2,1 1,3 2,1 3,2", "the cursor follows the list, through a square it comes to twice");
  check(isEntrySolved(a) && !isEntrySolved(b), "the typed path is solved");

  // A second tap on the shared square takes the other light. The redraw after it wants the whole page.
  S.cur = { x: 0, y: 0, dir: "across" };
  check(select.gridEntry() === a, "the shared square keeps the light in hand");
  try { select.onCellClick(select.cellAt(a, 0)); } catch (err) { console.log("redraw skipped: " + err.message); }
  check(select.gridEntry() === b, "a second tap changes light");

  S.P = { id: "plain-1", dimensions: { rows: 4, cols: 4 }, entries: [
    { number: 1, direction: "down", length: 3, position: at(1, 0), clue: { text: "A clue" }, solution: "CAT" }] };
  buildModel();
  const d = S.entries[0];
  check(tag(d) === "1D" && [0, 1, 2].map((i) => squareOf(d, i)).join(" ") === "1,0 1,1 1,2",
        "a light without cells is the plain run");
  check(select.cellInEntry(1, 2, d) && !select.crossed(select.cellAt(d, 0)), "and is drawn as it was");
});
