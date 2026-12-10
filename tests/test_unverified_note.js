/* A puzzle whose answers a model solved says, on the page itself, what is unverified.

     node tests/test_unverified_note.js

   The index's solutionsUnofficial is true (an older puzzle whose printed solution we
   have not found), "prize" (a recent prize puzzle awaiting its key) or "few" (one or
   two answers ours). The badge carries the explanation as a hover title; the note
   under the title says the same in plain text, which a phone can read. Only a prize
   puzzle talks of a key to come; the rest say we haven't found the printed solution. */
"use strict";
const { boot } = require("../tools/fake_dom.js");

let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };

const ID = "cryptic-30066";

function open(kind) {
  const d = boot({
    query: "?p=" + ID,
    index: (idx) => { for (const r of idx.puzzles) if (r.id === ID) r.solutionsUnofficial = kind; },
  });
  const note = d.registry["puzzle-unverified"];
  return { note, text: note.textContent, hidden: note.classList.contains("hidden"),
    title: d.registry["puzzle-title"].innerHTML };
}

{
  const r = open(true);
  check(!r.hidden && /haven't found this paper's printed solution/.test(r.text) && !/prize|switches/.test(r.text),
    "an older puzzle's note says the printed solution is not found, with no prize talk: " + r.text);
  check(/>unverified answers</.test(r.title), "...and its badge reads unverified answers");
}
{
  const r = open("prize");
  check(!r.hidden && /recent prize puzzle/.test(r.text) && /switches to them/.test(r.text),
    "a prize puzzle's note says the paper's key is to come: " + r.text);
}
{
  const r = open("few");
  check(!r.hidden && />a few unverified answers</.test(r.title),
    "a puzzle with one or two answers ours is badged 'a few unverified answers'");
}
{
  // Where some answers are printed, the note counts them: the shim's printedAnswers.
  const fs = require("fs");
  const path = require("path");
  const dir = path.join(__dirname, "..", "puzzles", "cryptic");
  const file = fs.readdirSync(dir).map((y) => path.join(dir, y, ID + ".json")).find(fs.existsSync);
  const puz = JSON.parse(fs.readFileSync(file, "utf8"));
  const total = puz.entries.filter((e) => e.solution).length;
  puz.printedAnswers = total - 4;
  const d = boot({
    query: "?p=" + ID,
    index: (idx) => {
      for (const r of idx.puzzles) if (r.id === ID) r.solutionsUnofficial = true;
      global.window.CRYPTIC_PUZZLES = { [ID]: puz };
    },
  });
  const text = d.registry["puzzle-unverified"].textContent;
  check(text.startsWith(`The paper's own answers confirm ${total - 4} of ${total}; the other 4 are our own solve.`),
    "where answers are printed the note counts them: " + text);
}
{
  const r = open(false);
  check(r.hidden && r.text === "" && !/unverified/.test(r.title),
    "(mirror) a puzzle with every answer confirmed has no note and no badge");
}

console.log(failures ? `${failures} FAILED` : "unverified note: all checks passed");
process.exit(failures ? 1 : 0);
