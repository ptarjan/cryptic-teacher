/* The hints of a clue the grid holds altered, or prints under another number.

     node tests/test_altered_walkthrough.js

   Pinned here:
   - the walkthrough's steps build the word (DETRITAL), never the entered form
     (500ETR1TA50), which only the closing "Entered as" line shows;
   - a numeral alteration is said in plain words, not as "numeral";
   - a cryptic definition whose answer is entered in code still tells the learner
     that answer (SCOUNDRELS) beside the entry, and the nightly's rule
     (tools/smoke/clue_checks.js) asks for both;
   - where the clue is printed at another number, the walkthrough says so before
     it quotes any of that clue's words, with the Pieces step open or not;
   - the newcomer tour names the word the pieces make, then the entered form. */
"use strict";
const { boot } = require("../tools/fake_dom.js");
const { stripTags } = require("../tools/strip_html.js");
const { walkthroughNames } = require("../tools/smoke/clue_checks.js");

const { plain: check, fails } = require("./_check.js");

const expose = ["S", "annOf", "ladderFor", "showHint", "refreshAll", "formulaOf", "buildingBlocks", "typeItLine", "alterationWords", "enteredHTML"];

function open(id) {
  const d = boot({ query: "?p=" + id, storage: { "ct:nux": "9" }, expose });
  const L = d.app;
  // These walk the ladder's wording, not the redo queue.
  const entry = (key) => { const e = L.S.byId[key]; if (e.annotation) e.annotation.redo = undefined; return e; };
  const select = (key) => d.registry["clue-" + key].listeners.click[0]();
  return { d, L, entry, select };
}
const text = (html) => stripTags(html).replace(/\s+/g, " ");

{
  const t = open("listener-1313");
  [["1-across", "SMILING"], ["10-across", "DIVA"], ["11-across", "DETRITAL"], ["13-across", "IXION"]].forEach(([key, word]) => {
    const e = t.entry(key);
    const step = t.L.ladderFor(e).find((s) => s.key === "walkthrough");
    [step.html, step.afterBlocks].filter(Boolean).forEach((html) => {
      const said = text(html);
      const at = said.indexOf("Entered as ");
      check(at > 0 && said.slice(0, at).includes(word) && !said.slice(0, at).includes(e.solution),
        `${key}: the walkthrough builds ${word} and leaves ${e.solution} to the Entered line: ${said}`);
      check(said.slice(at).includes(`${word} → Roman numerals written as figures → ${e.solution}`),
        `${key}: the Entered line says the step in plain words: ${said.slice(at)}`);
    });
  });
  const ann = t.L.annOf(t.entry("11-across"));
  const after = t.L.formulaOf(ann, t.L.buildingBlocks(ann)).after;
  const line = t.L.typeItLine(t.entry("11-across"));
  check(line.includes("they make DETRITAL, entered as 500ETR1TA50. Type it"), "11-across: the tour names the word, then the entry: " + line);
  check(after === "then Roman numerals written as figures → grid entry (11)", "11-across: the formula's tail reads: " + after);
}

{
  const t = open("listener-1220");
  const e = t.entry("1-across");
  const html = t.L.ladderFor(e).find((s) => s.key === "walkthrough").html;
  check(text(html).includes("\u2192 SCOUNDRELS:") && text(html).includes(`Entered as ${e.solution}`),
    `1-across: the walkthrough names the clue's answer and the coded entry: ${text(html)}`);
  // The page's annotation holds the entry as its answer; the clue's word is the alteration's.
  const clue = { ...e, annotation: t.L.annOf(e) };
  check(clue.annotation.answer === e.solution && walkthroughNames(html, clue), "1-across: the nightly's rule passes it");
  check(!walkthroughNames(html.replace(/SCOUNDRELS/g, e.solution), clue), "1-across: the entry alone is not the answer");
  check(!walkthroughNames(html.replace("Entered as", "Written as"), clue), "1-across: nor is the answer without the entry");
}

{
  const t = open("listener-1470");
  const NOTE = "The clue for this answer is printed at";
  [["5-across", "22D"], ["1-down", "9D"]].forEach(([key, at]) => {
    const e = t.entry(key);
    t.select(key);
    ["type", "blocks", "walkthrough"].forEach((rung) => t.L.showHint(e, rung));
    t.L.refreshAll();
    const body = t.d.registry["hint-body"].innerHTML;
    // The Pieces step's note, then the walkthrough's.
    const notes = body.split('<p class="wp-source">').slice(1).map(text);
    check(notes.length === 2 && notes.every((n) => n.startsWith(`${NOTE} ${at}`)),
      `${key}: the Pieces step and the walkthrough both say where the clue is, with the Clue type open: ${text(body)}`);
    const pieces = body.indexOf('<div class="wt-pieces">');
    check(pieces > 0 && body.lastIndexOf('<p class="wp-source">') < pieces,
      `${key}: the walkthrough says where the clue is before quoting it: ${text(body)}`);
    check(text(body).includes("(one of the clues the preamble says are wrongly numbered)"), `${key}: the reason is worded for this preamble`);
  });
}

{
  // Each letter entered as its number: the hint names the numbering the preamble gives (`lettersAsNumbers`).
  const { L } = open("listener-1313");
  [[undefined, "each letter written as its digit"],
    [{ in: "roman" }, "each letter written as its number in the alphabet, in Roman numerals"],
    [{ in: 3 }, "each letter written as its number in the alphabet, in base 3"],
    [{ in: "place" }, "each letter's place in the alphabet and its place in the answer added, then the digits of the sum added until one is left"],
    [{ in: "oneToSix" }, "each letter written as a number from one to six whose name has that letter in it"]].forEach(([numbers, said]) => {
    L.S.P.lettersAsNumbers = numbers;
    check(L.alterationWords("letterValue") === said, `${JSON.stringify(numbers)} is worded: ${L.alterationWords("letterValue")}`);
  });
}

{
  // Each answer is entered, rearranged, at another clue's light (listener-3864): the hints say where, name the word that
  // goes there, and tell whose answer stands here by its number alone.
  const { L } = open("listener-3864");
  const e = L.S.byId["1-across"];
  const ann = { answer: "SHAM", definitions: [{ text: "hoax", at: 0 }], wordplay: { op: "charade", parts: [] },
    blocks: [], alteration: e.alteration, entered: e.solution };
  const said = text(L.enteredHTML(ann));
  check(said.includes("SHAM is MASH, and that goes in at 10D") && said.includes("Here goes CORNUTOS, the answer to 42A rearranged"),
    `1-across: the answer's new place and what stands here: ${said}`);
  check(!said.includes("OUTSCORN"), "1-across: 42 across's own answer is not given away");
  check(L.formulaOf(ann, []).after.endsWith("entered at 10D"), `1-across: the formula ends where the answer goes: ${L.formulaOf(ann, []).after}`);
}

{
  // "This" stands for the answer (`answerIsThis`, tools/this_clue.py): the definition rung says so, on such a clue alone.
  const { L, entry } = open("listener-1313");
  const e = entry("1-across");
  const rung = () => text(L.ladderFor(e).find((s) => s.key === "definition").html);
  check(!rung().includes("stands for the answer"), `1-across: an ordinary clue says nothing of "this": ${rung()}`);
  e.annotation = { ...e.annotation, answerIsThis: true };
  check(rung().includes("“This” stands for the answer here") && rung().includes("what the answer turns into"),
    `1-across: what "this" stands for: ${rung()}`);
}

process.exit(fails.length ? 1 : 0);
