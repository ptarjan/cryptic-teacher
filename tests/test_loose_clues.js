/* A puzzle whose clue lines are tied to no one light (looseClues).

     node tests/test_loose_clues.js

   The lines stand in a list of their own, under their headings, and one with no answer has no box. A light with no clue
   of its own is listed by name, and nothing on the page says which line it answers until it is right; then it shows the
   line, whose box fills itself. A puzzle without the flag is listed as before. */
"use strict";
const fs = require("fs");
const path = require("path");
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const FIXTURE = require("./fixtures/loose-clues.json");

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues, refreshClues } = await app("clues");
  const { checkSolvedEntries, gridDone, isEntrySolved, noHintsSolve } = await app("check");
  const { offGridEntries } = await app("entry"), { renderScore } = await app("score"), { panelView } = await app("panelview");
  const { squareChars } = await app("text");
  const row = (id) => ["across", "down", "offgrid"].flatMap((d) => element("clues-" + d).children).find((li) => li.id === "clue-" + id);
  // refreshClues finds a row by its id, which this bare page does not know.
  const real = document.getElementById;
  document.getElementById = (id) => (/^clue-\d/.test(id) ? row(id.slice(5)) : real(id));
  const open = (puz) => {
    S.P = JSON.parse(JSON.stringify(puz));
    S.meta = { id: puz.id };
    S.pick = null;
    buildModel();
    ["across", "down", "offgrid"].forEach((d) => { element("clues-" + d).children = []; });
    renderClues();
  };
  const rows = () => element("clues-offgrid").children;
  const boxes = (li) => li.children.filter((c) => c.className === "offgrid-answer");
  const words = (id) => row(id).querySelector(".clue-text").innerHTML;
  const type = (id) => {
    const e = S.byId[id], across = e.direction === "across";
    [...e.solution].forEach((ch, i) => {
      S.cells[e.position.y + (across ? 0 : i)][e.position.x + (across ? i : 0)].letter = ch;
    });
    checkSolvedEntries();
    refreshClues();
  };

  open(FIXTURE);
  check(element("clues-offgrid-h").textContent === "Clues", "the lines are headed Clues");
  const order = rows().map((li) => li.className || li.id).join();
  check(order === "line-heading,clue-1-offgrid,clue-2-offgrid,clue-3-offgrid,line-heading,clue-4-offgrid,line-only",
    "headings and the line with no answer stand where they are printed: " + order);
  check(/Fives/.test(rows()[0].innerHTML) && />a</.test(rows()[1].innerHTML), "a heading and a line's name show");
  check(rows().filter((li) => boxes(li).length).length === 4 && !boxes(rows()[6]).length, "a noAnswer line has no box");
  check(boxes(rows()[1])[0].maxLength === 5 && boxes(rows()[3])[0].maxLength > 5,
    "a line printed with no count does not tell its length");
  check(offGridEntries(FIXTURE).length === 4, "a noAnswer line is no clue to solve");

  check(row("4-across").classList.contains("bare") && words("4-across") === "", "a light with no clue is listed by name only");
  check(panelView(S.byId["4-across"], [], null).silence === "loose", "its panel says the page ties no clue to it");
  type("4-across");
  check(/Works set to music/.test(words("4-across")) && !row("4-across").classList.contains("bare"),
    "once right it shows its line: " + words("4-across"));
  check(isEntrySolved(S.byId["1-offgrid"]) && S.byId["1-offgrid"].typed === "OPERA", "and the line is answered, its box filled");
  check(noHintsSolve(S.byId["1-offgrid"]), "a clean solve of the light is one of the line");
  check(!["1-down", "2-down", "3-down", "5-across"].some(words), "no other light says anything");
  renderScore();
  check(/<strong>1\/5<\/strong>/.test(element("scorebar").innerHTML), "a light and its line are one clue: " + element("scorebar").innerHTML);
  type("3-down");
  check(!isEntrySolved(S.byId["4-offgrid"]), "a line over two lights waits for both");
  type("5-across");
  check(isEntrySolved(S.byId["4-offgrid"]) && S.byId["4-offgrid"].typed === "TRADETITLE", "and is answered with the second");
  ["1-across", "1-down", "2-down"].forEach(type);
  check(gridDone(), "the grid right is the puzzle done, no box typed in");

  // An unsolved puzzle's line with no count: nothing says what a box would take.
  const unsolved = JSON.parse(JSON.stringify(FIXTURE));
  unsolved.offGrid.forEach((o) => { delete o.solution; });
  open(unsolved);
  check(!boxes(row("3-offgrid")).length && boxes(row("1-offgrid")).length === 1, "a line with neither answer nor count has no box");

  // A numerical's sums, tied to no light. open.js sets the phone's digit keypad off the same flag (`numeric`).
  open({ ...FIXTURE, numeric: true, entries: FIXTURE.entries.map((e) => ({ ...e, solution: "12345", clue: { lines: [] } })),
         offGrid: [{ label: "1", noAnswer: true, clue: { text: "(D, M, q')" } }] });
  check(rows().length === 1 && /D, M, q/.test(rows()[0].querySelector(".clue-text").innerHTML || rows()[0].innerHTML), "a sum shows");
  check(!boxes(rows()[0]).length && !element("offgrid-section").classList.contains("hidden"), "with no box, though none is a clue to solve");
  check(squareChars("a1b2") === "12", "and the squares take digits only");
  check(/"inputmode", S\.P\.numeric \? "numeric"/.test(fs.readFileSync(path.join(__dirname, "../web/app/open.js"), "utf8")),
    "and the phone's digit keypad comes up");

  // Without the flag: Genius 280's kind of off-grid clue.
  const plain = { ...FIXTURE, entries: FIXTURE.entries.map((e) => ({ ...e, clue: { text: "Words", enumeration: "5" } })),
                  offGrid: [{ clue: { text: "Below the grid", enumeration: "3" }, solution: "CAT" }] };
  delete plain.looseClues;
  open(plain);
  check(element("clues-offgrid-h").textContent === "Off the grid" && rows().length === 1 && boxes(rows()[0])[0].maxLength === 3
    && !/clue-num/.test(rows()[0].innerHTML), "an off-grid clue is listed as before");
});
