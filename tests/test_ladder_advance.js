/* Paul 10-30: "When you finish a hint ring it should go to the next." Finishing
   a rung with a right answer (or crossing off the whole anagram wheel) asks the
   ladder's next question; it never opens a rung that would cost a hint.

     node tests/test_ladder_advance.js */
"use strict";
const { app, element, openClue } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

// Every rung, and three pieces to point at.
const CLUE = { text: "Sailor finds broken chair before noon here", answer: "ABCHAIRN", annotation: {
  type: ["charade", "anagram"], definitions: [{ text: "here", at: 38 }], indicators: [{ text: "broken", for: "anagram" }],
  blocks: [{ clueFragment: "Sailor", gives: "AB" }, { clueFragment: "chair", gives: "CHIAR" }, { clueFragment: "noon", gives: "N" }] } };
const but = (more) => ({ ...CLUE, annotation: { ...CLUE.annotation, ...more } });
// An indicator that is nowhere in the clue: its step is there and has nothing to point at.
const NO_INDICATOR_QUESTION = but({ indicators: [{ text: "elsewhere", for: "anagram" }] });

main(async () => {
  const { S } = await app("state"), hints = await app("hints");
  const { advanceLadder, finishGuess } = await app("guess"), { gradeGuess } = await app("ask"), { currentAsk } = await app("help");
  const { renderHintPanel } = await app("panel"), wheel = await app("wheel");
  const KEY = "1-offgrid", of = (field) => hints[field][KEY] || [];

  // The question the ladder goes on to from `hintsShown`, or null when it asks nothing.
  async function next(clue, hintsShown, more) {
    const e = await openClue(clue, { hintsShown, ...more });
    const asked = advanceLadder(e);
    check(asked === !!S.guessing && of("hintsShown").join() === hintsShown.join(), `from [${hintsShown}]: a question at most, and no step opened`);
    return S.guessing;
  }
  const rung = async (...args) => (await next(...args) || {}).rung;
  check(await rung(CLUE, ["definition"]) === "indicators", "after the definition, the indicators question is next");
  check(await rung(CLUE, ["definition", "indicators", "type"]) === "blocks", "after the type, the blocks question");
  check(await rung(CLUE, ["definition", "indicators"]) === "blocks",
    "a Clue type the spotting steps made free is not put in front: its tab asks it");
  const ALL = ["definition", "indicators", "type", "blocks"];
  check((await next(CLUE, ALL, { blocksAt: 1 }) || {}).step === 1, "blocks with pieces left asks the next piece");
  check(await rung(but({ redo: true }), ["blocks"]) === "indicators",
    "a clue flagged after its Pieces were opened has no blocks step, so no piece is asked");
  check(await next(CLUE, ALL, { blocksAt: 3 }) === null, "walkthrough has no question, so nothing is bought for you");
  check(await next(but({ redo: true }), ["definition", "indicators"]) === null, "nothing further askable: no question, nothing opened");
  check(await rung(NO_INDICATOR_QUESTION, ["definition"]) === "type", "a step with nothing to ask is stepped over, not stopped at");
  check(await next(NO_INDICATOR_QUESTION, ["definition", "type"]) === null, "and a rung it keeps locked is not asked");

  let e = await openClue(CLUE);
  e.typed = CLUE.answer;
  check(!advanceLadder(e) && !S.guessing, "a solved clue is not quizzed");
  e = await openClue(CLUE);
  advanceLadder(e);
  const up = S.guessing;
  check(!advanceLadder(e) && S.guessing === up, "no new question over one already on the table");

  // Answers `picked` to the question on the table; null is "Just tell me".
  const answer = (picked) => {
    const ask = currentAsk();
    if (picked) S.guessing.picked = picked.slice();
    finishGuess(picked && gradeGuess(ask), ask);
  };
  const said = () => element("hint-body").innerHTML;
  const asked = () => (S.guessing || {}).rung;

  // Paul 11-27: after a wrong answer the tab in front, its content and every button
  // must belong to one step. A wrong answer opens nothing and keeps the question.
  answer([0]);
  check(asked() === "indicators" && S.guessing.picked.join() === "0", "a wrong answer keeps the same question on the table with the picks kept");
  check(!of("hintsShown").length, "a wrong answer opens no step");
  // Hint rule 3: a wrong proof counts as asking.
  check(of("hintsMissed").join() === "indicators", "a wrong answer charges its unit on the ledger at once");
  check(/Not quite/.test(said()), "and the panel says so over the question");
  S.guessing.picked = [];
  renderHintPanel();
  check(/Not quite[^<]*try again/.test(said()), "with the picks taken off, the line tells the solver to try again");
  answer(currentAsk().target);
  check(of("hintsShown").join() === "indicators" && asked() === "definition", "a right answer opens its step and asks the next question");
  check(!of("hintsEarned").length, "a step that was missed can never be marked worked out");
  answer(currentAsk().target);
  check(of("hintsEarned").join() === "definition" && asked() === "blocks", "one right first time is worked out, and the next question is up");
  advanceLadder(await openClue(CLUE));
  answer(null);
  check(of("hintsShown").join() === "indicators" && !of("hintsEarned").length && asked() === "definition",
    "a step told is not worked out, and the next question is put up all the same");

  // Every letter of the Pieces step's wheel crossed off is the wheel finished.
  e = await openClue({ text: "Londoners sailing for an admiral", answer: "ORDNELSON", annotation: { type: ["anagram"],
    definitions: [{ text: "admiral", at: 25 }], indicators: [{ text: "sailing", for: "anagram" }],
    assembly: { anagrams: [{ fodder: "LONDONERS", gives: "ORDNELSON" }] } } });
  S.arrivedAt = KEY;   // the question asked on arriving is behind us
  wheel.dealWheel(e, e.annotation);
  [..."LONDONERS"].forEach(wheel.addRingLetter);
  const strike = (i) => { wheel.tapRingTile(i); wheel.tapRingTile(i); };
  for (let i = 0; i < 8; i++) strike(i);
  check(S.wheelOn === KEY && !S.guessing, "a wheel with a letter left stays in front");
  strike(8);
  check(S.wheelOn === null && asked() === "indicators", "a fully crossed-off wheel advances too");
});
