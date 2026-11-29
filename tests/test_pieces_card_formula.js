/* Paul 11-29 (genius-273 4D "Endlessly regretting downfall", RUIN, "There
   isn't any pieces to pick"): once the indicator and the definition are named,
   the lone piece ("regretting" gives RUING) is all the clue has left, so it has
   no question to ask and the Pieces step is drawn as its "Show me" card. That
   card still carries the formula. The lone piece is the one that would complete
   the answer, so it is never sold on Pieces: its chip is held blank, not a
   button, and the card's "Show me" opens the shape for free.

     node tests/test_pieces_card_formula.js */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const ID = "genius-273";

let failures = 0;
const check = (ok, msg) => {
  console.log((ok ? "ok   " : "FAIL ") + msg);
  if (!ok) failures++;
};

const d = boot({ query: "?p=" + ID, storage: { "ct:nux": "9" } });
const reg = d.registry;
const puz = global.window.CRYPTIC_PUZZLES[ID];
const entry = puz.entries.find((e) => e.number === 4 && e.direction === "down");
check(!!entry && entry.solution === "RUIN", "4D (RUIN) is in genius-273");
const words = entry.clue.text.split(/\s+/);
const at = (w) => words.findIndex((x) => x.replace(/[^A-Za-z]/g, "").toLowerCase() === w);

const body = () => reg["hint-body"].innerHTML;
const asking = () => body().includes('class="hint-step guess"') && !body().includes("data-nonask");
const prompt = () => {
  const m = /class="hint-step guess"[\s\S]*?<p>([\s\S]*?)<\/p>/.exec(body());
  return m ? m[1] : "";
};
const lock = () => reg["guess-tell"].onclick();
const tap = (i) => reg["gw-" + i].onclick();

reg["clue-4-down"].listeners.click[0]();

for (let guard = 0; guard < 6 && asking(); guard++) {
  const p = prompt();
  if (/Which kind of clue/.test(p)) {
    const m = /id="gc-(\d+)" class="gc[^"]*">[^<]*deletion[^<]*</i.exec(body());
    check(!!m, "the Clue type question offers the deletion family");
    if (!m) break;
    reg["gc-" + m[1]].onclick();
  } else if (/Which words define/.test(p)) {
    tap(at("downfall"));
    lock();
  } else if (/tell you what to do/.test(p)) {
    tap(at("endlessly"));
    lock();
  } else {
    check(false, "unexpected question: " + p);
    break;
  }
}

check(!asking(), "with the indicator and definition named, the lone piece has no question");
check(/Show me/.test(body()), "the Pieces step is offered as its Show me card");
check(/<span class="formula-chip last"[^>]*>/.test(body()) && !/data-piece="0"/.test(body()),
  "the Pieces card carries the formula with the lone piece held blank for the Solution");
check(!/aria-label="Show me: Pieces"[^>]*>[^<]*1 hint/.test(body()) && !/>Show me \u00b7 1 hint</.test(body()),
  "and its Show me is free: it opens the shape alone");

process.exit(failures ? 1 : 0);
