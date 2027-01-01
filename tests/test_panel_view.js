/* What the hint panel shows is worked out as plain data, before any of it is drawn (web/app/panelview.js): which
   question is on the table, the open steps' notes and how much of each is out, the track, the card, Reveal answer.
   Every element lookup throws while it is worked out, so a view that reaches for the page fails here.

     node tests/test_panel_view.js */
"use strict";
const { app, element, openClue } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

// Every rung, and three pieces.
const CLUE = { text: "Sailor finds broken chair before noon here", answer: "ABCHAIRN", annotation: {
  type: ["charade", "anagram"], definitions: [{ text: "here", at: 38 }], indicators: [{ text: "broken", for: "anagram" }],
  blocks: [{ clueFragment: "Sailor", gives: "AB" }, { clueFragment: "chair", gives: "CHIAR" }, { clueFragment: "noon", gives: "N" }] } };
const SPOTTED = ["indicators", "definition", "type"];
const KEY = "1-offgrid";   // openClue's clue

main(async () => {
  const { S } = await app("state"), { annOf } = await app("entry"), { ladderFor } = await app("ladder");
  const { settleAsk, panelView } = await app("panelview");

  // The view of a clue with `hints` taken; `before` changes what the app remembers first.
  async function view(clue, hints, before) {
    const e = await openClue(clue, hints), lookup = document.getElementById;
    if (before) before(e);
    document.getElementById = (id) => { throw new Error("the view looked up #" + id); };
    try {
      const steps = ladderFor(e);
      return panelView(e, steps, settleAsk(e, annOf(e)));
    } finally { document.getElementById = lookup; }
  }
  const track = (v) => v.track.map((b) => b.text).join(" "), front = (v) => v.track.filter((b) => b.sel).map((b) => b.text).join();
  // The notes in order, the one in front starred.
  const notes = (v) => v.notes.map((n) => n.step.key + (n.hidden ? "" : "*")).join(" ");
  const note = (v, key) => v.notes.find((n) => n.step.key === key);
  const handlers = (x) => typeof x === "function" || (!!x && typeof x === "object" && Object.values(x).some(handlers));

  let v = await view(CLUE);
  check(!handlers(v), "the view holds data and no function");
  check(v.question.rung === "indicators" && v.question.number === 1 && v.tapping && v.pendingFront, "arriving asks the first step, over the clue's own words");
  check(track(v) === "Indicator Definition Clue type – Pieces – Solution" && front(v) === "Indicator", "the track has every step, the asked one in front: " + track(v));
  check(!v.card && !v.notes.length && !v.offerFill, "and there is no card, no note and no Reveal answer");

  v = await view(CLUE, { hintsShown: ["definition"] });
  check(notes(v) === "definition" && note(v, "definition").number === 2, "an open step keeps its ladder number, behind the question: " + notes(v));
  v = await view(CLUE, { hintsShown: ["definition"], hintsEarned: ["definition"] });
  check(note(v, "definition").won && /worked/.test(v.track[1].cls), "a step worked out says so on its note and its tab");

  v = await view(CLUE, { hintsShown: [...SPOTTED, "blocks"], blocksAt: 1 });
  check(v.question.step === 1 && note(v, "blocks").pace.out.length === 1, "Pieces lists the pieces that are out, and asks the next");
  check(track(v) === "✓ Indicator ✓ Definition ✓ Clue type Letters ✓ Pieces Solution", "the Letters tab stands ahead of Pieces: " + track(v));
  check(note(v, "blocks").pace.mechanism === false && note(v, "type").pace.picture === false, "with the type open, Pieces does not name it again");

  v = await view(CLUE, { hintsShown: [...SPOTTED, "blocks"], blocksAt: 3 });
  check(!v.question && !v.card.front && v.card.target.rung === "walkthrough", "nothing left to ask: the next step's card, under the notes");
  check(notes(v) === "indicators definition type blocks*" && v.offerFill, "the last step opened is in front, and Reveal answer is on offer: " + notes(v));

  v = await view(CLUE, { hintsShown: [...SPOTTED, "blocks", "walkthrough"], blocksAt: 1 });
  check(note(v, "walkthrough").pace.rest.length === 2, "the Solution lists the pieces Pieces has not shown");

  v = await view(CLUE, { hintsShown: ["blocks"], blocksAt: 1 }, (e) => { e.typed = CLUE.answer; });
  check(v.finished && !v.question && !v.card && !v.offerFill, "a solved clue asks nothing and sells nothing");
  check(note(v, "blocks").pace.out.length === 3 && v.track.every((b) => b.tab && !b.disabled), "its pieces are all out and every step is a tab");

  // A question whose step has opened, or that was about another clue, is dropped.
  const asking = (key, rung, picked) => () => Object.assign(S, { arrivedAt: KEY, guessing: { key, rung, step: 0, picked } });
  v = await view(CLUE, { hintsShown: ["definition"] }, asking(KEY, "definition", [0]));
  check(v.question.rung === "indicators" && !S.guessing.picked.length, "a question whose step is open gives way to the next one, with no picks");
  v = await view(CLUE, {}, asking("9-down", "type", []));
  check(S.guessing.key === KEY && v.question.rung === "indicators", "and so does one about another clue");
  // A definition that is nowhere in the clue: its step is chosen on the track and has nothing to ask.
  const lost = { ...CLUE, annotation: { ...CLUE.annotation, definitions: [{ text: "elsewhere" }] } };
  v = await view(lost, {}, () => { Object.assign(S, { arrivedAt: KEY, helpOn: { key: KEY, rung: "definition", step: 0 } }); });
  check(!v.question && v.card.front && v.card.target.rung === "definition" && front(v) === "Definition", "a chosen step with no question is the card in front");

  const silence = async (more) => (await view({ text: "x y", answer: "XY", ...more })).silence;
  check(await silence({}) === "unexplained", "a clue with no hints of ours says so");
  check(await silence({ clue: { text: "", missing: true } }) === "missing", "one the paper printed blank says that instead");
  check(await silence({ clue: { text: "", missing: true, redacted: true } }) === "redacted", "and so does one redacted by the puzzle");
  const unheld = await view({ text: "", answer: "", clue: { text: "", missing: true, unsourced: true } });
  check(unheld.silence === "unsourced" && !unheld.offerFill, "a printed clue we do not hold says so and offers no answer");

  // A puzzle whose answers are not held offers no check, in the panel or on its badge.
  const { hintsBadge, puzzleHas, rowCheckable, tagBadges } = await app("badges"), { renderHintPanel } = await app("panel");
  const said = async (answer) => {
    await openClue({ text: "Planted", answer });
    renderHintPanel();
    return element("hint-body").innerHTML;
  };
  const held = await said("CAT"), blank = await said();
  check(/check your letters and reveal the answer/.test(held), "with answers it can be checked: " + held);
  check(/We do not have this puzzle’s answers yet, so your letters cannot be checked/.test(blank) && !/You can check|reveal the answer/.test(blank), "without, nothing is offered: " + blank);
  const badge = (row) => hintsBadge(puzzleHas(row.annotated, row.blog, rowCheckable(row)), row.blog);
  check(/>answers only</.test(badge({ hasSolutions: true })) && />answers only</.test(badge({ hasSolutions: false, unsourced: 1 })),
    "a row that can be checked says answers only, one short of clues we lack too");
  check(/>no answers yet</.test(badge({ hasSolutions: false })) && !/you can check/.test(badge({ hasSolutions: false })), "one with no answers says so");
  check(/>hints via B</.test(badge({ blog: "B" })) && badge({ annotated: true }) === "", "hints are named first, and ours need no badge");

  // Badges in a row have a gap between them for a phone's line to break at.
  const { INDEX } = await app("ids");
  INDEX.tags = { a: { label: "A", blurb: "" }, b: { label: "B", blurb: "" } };
  check(/<\/span> <span/.test(tagBadges({ tags: ["a", "b"] })), "two feature badges can part: " + tagBadges({ tags: ["a", "b"] }));

  // A 3x3 ring whose bottom light is unheld: the other three check and reveal, its middle square says nothing.
  const { canCheck, checkCells, fillAnswer, gridDone, revealLetter } = await app("check"), { letterOffered } = await app("ledger");
  const light = (number, direction, x, y, solution, clue) => ({ number, direction, position: { x, y }, length: 3, solution, clue: clue || { text: "Planted" } });
  const lights = [light(1, "across", 0, 0, "CAT"), light(1, "down", 0, 0, "COD"), light(2, "down", 2, 0, "TEN"),
                  light(3, "across", 0, 2, undefined, { text: "", missing: true, unsourced: true })];
  const { buildModel } = await app("model");
  Object.assign(S, { P: { id: "test-2", entries: lights, dimensions: { rows: 3, cols: 3 } }, pick: null });
  buildModel();
  const at = (x, y) => S.cells[y][x], type = (x, y, letter) => { at(x, y).letter = letter; };
  const go = (x, y, dir) => Object.assign(S.cur, { x, y, dir });
  check(canCheck(), "one unheld clue leaves the rest of the grid checkable");
  type(0, 0, "C"); type(1, 0, "X"); type(1, 2, "Q");
  go(1, 0, "across");
  checkCells([at(0, 0), at(1, 0), at(1, 2)], "grid");
  check(at(1, 0).wrong && !at(0, 0).wrong && !at(1, 2).wrong, "a wrong letter is marked, and the unheld light's own square is not");
  go(1, 2, "across");
  revealLetter(); fillAnswer();
  check(!letterOffered(S.byId["3-across"]) && at(1, 2).letter === "Q", "the unheld light reveals nothing");
  go(1, 0, "across");
  fillAnswer();
  check(at(1, 0).letter === "A", "another clue still reveals its answer");
  check(!gridDone(), "the grid is not done with squares blank");
  [[0, 1, "O"], [0, 2, "D"], [2, 1, "E"], [2, 2, "N"]].forEach((c) => type(...c));
  check(gridDone(), "and is once every held clue is right and the unheld light is filled");
});
