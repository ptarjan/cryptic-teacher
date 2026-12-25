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
  // Where a source stands behind some answers, the note counts each apart: the shim's
  // printedAnswers (the paper's) and writeupAnswers / writeupFrom (a write-up's).
  const fs = require("fs");
  const path = require("path");
  const dir = path.join(__dirname, "..", "puzzles", "cryptic");
  const file = fs.readdirSync(dir).map((y) => path.join(dir, y, ID + ".json")).find(fs.existsSync);
  const noteWith = (facts) => {
    const puz = JSON.parse(fs.readFileSync(file, "utf8"));
    Object.assign(puz, facts(puz.entries.filter((e) => e.solution).length));
    const d = boot({
      query: "?p=" + ID,
      index: (idx) => {
        for (const r of idx.puzzles) if (r.id === ID) r.solutionsUnofficial = true;
        global.window.CRYPTIC_PUZZLES = { [ID]: puz };
      },
    });
    const total = puz.entries.filter((e) => e.solution).length;
    return { total, text: d.registry["puzzle-unverified"].textContent };
  };
  const rest = "; the other 4 are our own solve.";
  let r = noteWith((n) => ({ printedAnswers: n - 4 }));
  check(r.text.startsWith(`The paper's own answers confirm ${r.total - 4} of ${r.total}${rest}`),
    "the paper's answers are counted: " + r.text);
  r = noteWith((n) => ({ writeupAnswers: n - 4, writeupFrom: ["fifteensquared"] }));
  check(r.text.startsWith(`Fifteensquared's write-up gives ${r.total - 4} of ${r.total}${rest}`) && !/paper's own/.test(r.text),
    "a write-up's answers are never called the paper's: " + r.text);
  r = noteWith((n) => ({ printedAnswers: n - 7, writeupAnswers: 3, writeupFrom: ["fifteensquared"] }));
  check(r.text.startsWith(`The paper's own answers confirm ${r.total - 7} of ${r.total} and fifteensquared's write-up gives 3 more${rest}`),
    "a mixed puzzle counts each source apart: " + r.text);
}
{
  const r = open(false);
  check(r.hidden && r.text === "" && !/unverified/.test(r.title),
    "(mirror) a puzzle with every answer confirmed has no note and no badge");
}

console.log(failures ? `${failures} FAILED` : "unverified note: all checks passed");
process.exit(failures ? 1 : 0);
