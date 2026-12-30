/* A light that holds the answers of two clues (alsoClued), and a clue line whose whole words lead to two (alsoAnswers).

     node tests/test_second_hints.js

   Each clue of the light, and each answer of the line, is an entry with a row and a hint ladder of its own. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const { shared, line } = require("./fixtures/second-hints.json");

const ann = (answer) => ({ type: ["charade"], answer, definitions: [{ text: "x", at: 0 }], blocks: [], indicators: [] });

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues, refreshClues } = await app("clues");
  const { annOf, entryId, entryKey, offGridEntries, sharesLight } = await app("entry");
  const { checkSolvedEntries, isEntrySolved, gridDone } = await app("check"), select = await app("select");
  const { enteredHTML } = await app("walkthrough"), { showHint, isShown } = await app("steps");
  const open = (puz) => {
    S.P = JSON.parse(JSON.stringify(puz));
    S.meta = { id: puz.id };
    Object.assign(S, { pick: null, leadPick: null, cur: { x: 0, y: 0, dir: "across" } });
    buildModel();
    ["across", "down", "offgrid"].forEach((d) => { element("clues-" + d).children = []; });
    renderClues();
  };
  const row = (id) => ["across", "down", "offgrid"].flatMap((d) => element("clues-" + d).children).find((li) => li.id === "clue-" + id);
  // refreshClues finds a row by its id, which this bare page does not know.
  const real = document.getElementById;
  document.getElementById = (id) => (/^clue-\d/.test(id) ? row(id.slice(5)) : real(id));
  const words = (id) => row(id).querySelector(".clue-text").innerHTML;
  // Picking a row redraws the whole page, which this bare one has not got; the cursor and the pick are set before that.
  const pick = (id) => { try { select.selectEntry(S.byId[id], true); } catch (err) { console.log("redraw skipped: " + err.message); } };

  const both = JSON.parse(JSON.stringify(shared));
  both.entries[0].annotation = ann("CAT");
  both.entries[0].alsoClued[0].annotation = ann("COAT");
  open(both);
  refreshClues();
  const ids = S.entries.map(entryId).join();
  check(ids === "1-across,1-across~2", "each printed clue is an entry: " + ids);
  check(/Animal in vehicle/.test(words("1-across")) && !/Farm/.test(words("1-across")) && /Farm animal/.test(words("1-across~2")),
    "with a row of its own");
  const [one, two] = S.entries;
  check(annOf(one).answer === "CAT" && annOf(two).answer === "COAT", "each has its own hint");
  check(sharesLight(one) && sharesLight(two) && entryKey(two) === "1-across~2", "neither continues the other");
  check(/TOACCAT/.test(enteredHTML(annOf(two))), "the last step shows what the light holds");
  pick("1-across~2");
  check(select.gridEntry() === two, "the second is worked on when picked off the list");
  showHint(two, "definition");
  check(isShown(two, "definition") && !isShown(one, "definition"), "a hint on one is not on the other");
  [..."TOACCAT"].forEach((ch, x) => { S.cells[0][x].letter = ch; });
  check(isEntrySolved(one) && isEntrySolved(two) && gridDone(), "the light's letters solve both");

  const twice = JSON.parse(JSON.stringify(line));
  twice.offGrid[0].annotation = ann("COAT");
  twice.offGrid[0].alsoAnswers[0].annotation = ann("COAX");
  open(twice);
  refreshClues();
  const [first, second] = offGridEntries(twice);
  check(first.solution === "COAT" && second.solution === "COAX" && entryId(second) === "1~2-offgrid", "a line's answers are an entry each");
  check(first.lights.join() === "1-across" && second.lights.join() === "2-across", "each tied to its own light");
  const list = element("clues-offgrid").children.map((li) => li.id).join();
  check(list === "clue-1-offgrid,clue-1~2-offgrid", "one row under the other: " + list);
  check(annOf(S.byId["1~2-offgrid"]).answer === "COAX", "with its own hint");
  [..."COAX"].forEach((ch, x) => { S.cells[2][x].letter = ch; });
  checkSolvedEntries();
  check(isEntrySolved(S.byId["1~2-offgrid"]) && !isEntrySolved(S.byId["1-offgrid"]), "a light solves its own answer alone");

  const bare = JSON.parse(JSON.stringify(line));
  delete bare.offGrid[0].solution;
  check(offGridEntries(bare).map((e) => e.length).join() === "4,4", "unsolved, each has the printed count");
  const azed = { ...line, offGrid: [{ clue: { text: "Two clues", enumeration: "4,4" }, answers: 2, solution: "COATCOAX" }] };
  check(offGridEntries(azed).length === 1 && offGridEntries(azed)[0].length === 8, "a line that is two clues run together is one entry");
});
