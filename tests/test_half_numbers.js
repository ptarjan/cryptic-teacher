#!/usr/bin/env node
// Lights the page numbers with a half, "3½" (tools/lettered.py): the square, the clue list, the panel and the address show the printed
// number, the list has it between 3 and 4, and its row leads a linked answer.
//
//     node tests/test_half_numbers.js
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, direction, x, y, clue, more = {}) => ({ number, direction, position: { x, y }, length: 3, clue: { text: clue }, solution: "AAA", ...more });
const PUZZLE = { id: "listener-9001", dimensions: { rows: 3, cols: 3 }, bars: ["...", "...", "..."],
  squareLabels: [["1", "1½", "2"], ["2½", "", ""], ["3", "", ""]],
  entries: [light(1, "across", 0, 0, "One"), light(3, "across", 0, 2, "See 2½"), light(5, "across", 0, 1, "Half", { label: "2½", group: ["5-across", "3-across"] }),
    light(1, "down", 0, 0, "Down one"), light(2, "down", 2, 0, "Down two"), light(4, "down", 1, 0, "Down half", { label: "1½" })] };

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues } = await app("clues"), { renderGrid } = await app("grid");
  const { entryKey, placeOf, shownName, spokenName, tag, taggedAs } = await app("entry");
  S.P = JSON.parse(JSON.stringify(PUZZLE));
  S.meta = { id: S.P.id };
  S.pick = null;
  buildModel();
  S.gridNumbers = true;
  renderGrid();
  renderClues();
  const listed = (dir) => element("clues-" + dir).children.map((li) => (/clue-num">([^<]*)</.exec(li.innerHTML) || [])[1]).join(" ");
  check(element("grid").children[1].innerHTML.includes('class="num">1½<'), "a square prints its number with the half");
  check(listed("across") === "1 2½ 3" && listed("down") === "1 1½ 2", `each list has it in its place: ${listed("across")}; ${listed("down")}`);
  check(S.entries.map(shownName).join(" ") === "1A 2½A 3A 1D 1½D 2D", "the panel names it with its way: " + S.entries.map(shownName).join(" "));
  check(spokenName(S.byId["5-across"]) === "2½ across", "so does a sentence");
  check(S.entries.every((e) => taggedAs(tag(e)) === e) && taggedAs("5A") === S.byId["5-across"], "each has an address, and the static page's link opens it");
  check(entryKey(S.byId["3-across"]) === "5-across", "the light that says See 2½ is part of its answer");
  check(placeOf({ offGrid: true, number: 9, label: "3½" }) === 9, "a clue line keeps the page's order");
});
