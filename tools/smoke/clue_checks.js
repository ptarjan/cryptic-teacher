// What links.js asserts of one clue on screen, kept apart from the corpus sweep so a
// focused test can hold the same rule to one puzzle.
"use strict";

// The word the clue itself solves to: `alteration.from` where the grid holds it altered,
// unless the wordplay builds the entry (builtLetters in formula.js).
const clueWord = (e) => (e.alteration && e.alteration.builds === "beforeReversal") ? e.alteration.steps.at(-2).gives : (e.alteration && e.alteration.builds !== "entered" && e.alteration.from)
  || e.annotation.answer;

const squares = (s) => String(s || "").replace(/&[#\w]+;/g, "").replace(/[^A-Za-z0-9]/g, "").toUpperCase();

// The walkthrough names the clue's word, in its fit line or its "Answer:" line, and, for an
// altered entry, what goes in the grid on its "Entered as" line.
function walkthroughNames(html, e) {
  const said = (html.match(/<p class="def-fit">[\s\S]*?<\/p>|<p>Answer: <span class="gives">[^<]*<\/span>/g) || [])
    .flatMap((p) => [...p.matchAll(/<span class="gives">([^<]*)<\/span>/g)].map((m) => squares(m[1])));
  if (!said.includes(squares(clueWord(e)))) return false;
  if (!e.alteration) return true;
  const entered = html.match(/<p>Entered as <span class="gives">([^<]*)<\/span>/);
  return !!entered && squares(entered[1]) === squares(e.solution);
}

// An indicator is lit at its filed place (`at`, a string index into the clue), which may be
// part of a word the wordplay splits ("in" of "indeed") though the clue has the word whole
// elsewhere. With no place filed it is lit on a whole word, unless the clue never has it as
// one (a run-together hashtag clue). `lit` is the set of indexes wearing the indicator's colour.
function indicatorMarked(clue, frag, at, lit) {
  const on = (i) => [...Array(frag.length).keys()].every((k) => lit.has(i + k));
  if (at !== undefined) return clue.slice(at, at + frag.length) === frag && on(at);
  const isLetter = (c) => !!c && /[A-Za-z]/.test(c);
  const whole = (i) => !(isLetter(clue[i]) && isLetter(clue[i - 1])) &&
    !(isLetter(clue[i + frag.length - 1]) && isLetter(clue[i + frag.length]));
  const hits = [];
  for (let i = clue.indexOf(frag); i >= 0; i = clue.indexOf(frag, i + 1)) hits.push(i);
  return (hits.some(whole) ? hits.filter(whole) : hits).some(on);
}

module.exports = { clueWord, walkthroughNames, indicatorMarked };
