#!/usr/bin/env node
// Lights named by a letter printed in their first square (tools/lettered.py): the square, the clue list and the panel show the
// letter and never the number we gave the light, and an address names it.
//
//     node tests/test_lettered.js
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, direction, x, y, label, clue, solution) =>
  ({ number, direction, position: { x, y }, length: 3, label, clue, solution });
const cased = { id: "listener-7", dimensions: { rows: 3, cols: 3 }, numeric: true, bars: ["...", "...", "..."],
  squareLabels: [["A a", "b", "c"], ["B", "", ""], ["C", "", ""]],
  entries: [light(1, "across", 0, 0, "A", { text: "= B + b" }, "123"), light(4, "across", 0, 1, "B", { text: "= 2a" }, "456"),
    light(5, "across", 0, 2, "C", { text: "= c - A" }, "789"), light(1, "down", 0, 0, "a", { text: "a prime" }, "147"),
    light(2, "down", 1, 0, "b", { missing: true }, "258"), light(3, "down", 2, 0, "c", { text: "= 3b" }, "369")] };
const shared = { ...cased, squareLabels: [["a", "b", "c"], ["d", "", ""], ["e", "", ""]],
  entries: cased.entries.map((e, k) => ({ ...e, label: "adeabc"[k] })) };

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues } = await app("clues");
  const { renderGrid } = await app("grid"), { shownName, spokenName, tag, taggedAs } = await app("entry");
  const open = (puz) => {
    S.P = JSON.parse(JSON.stringify(puz));
    S.meta = { id: puz.id };
    S.pick = null;
    buildModel();
    S.gridNumbers = true;
    ["across", "down", "offgrid"].forEach((d) => { element("clues-" + d).children = []; });
    element("grid").children = [];
    renderGrid();
    renderClues();
  };
  const listed = (dir) => element("clues-" + dir).children.map((li) => (/clue-num">([^<]*)</.exec(li.innerHTML) || [])[1]).join(" ");

  open(cased);
  check(element("grid").children[0].innerHTML.includes(">A a<"), "a square prints both of its letters");
  check(listed("across") === "A B C" && listed("down") === "a b c", "the clue list has the letters");
  check(S.entries.map(shownName).join(" ") === "A B C a b c", "so has the panel, with no direction where the case tells it");
  check(spokenName(S.entries[1]) === "B across", "a sentence says the letter and the way");

  open(shared);
  check(listed("across") === "a d e" && listed("down") === "a b c", "one letter may head a clue in each list");
  check(shownName(S.entries[0]) === "a across" && shownName(S.entries[1]) === "d", "the panel says which way where a letter starts two lights");
  check(new Set(S.entries.map(tag)).size === 6, "each light has an address of its own");
  check(S.entries.every((e) => taggedAs(tag(e)) === e), "which opens it");
  check(taggedAs("1D") === S.entries[3] && taggedAs("9D") === undefined, "as does the number a static page links by");
});
