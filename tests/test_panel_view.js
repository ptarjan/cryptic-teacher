/* What the hint panel shows is worked out as plain data, before any of it is drawn (web/app/panelview.js): which
   question is on the table, the open steps' notes and how much of each is out, the track, the card, Reveal answer.
   Every element lookup throws while it is worked out, so a view that reaches for the page fails here.

     node tests/test_panel_view.js */
"use strict";
const { app, openClue } = require("./_app.js");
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
});
