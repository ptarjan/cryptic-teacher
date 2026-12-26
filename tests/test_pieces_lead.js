/* Paul 11-27 (genius-273 13A THEOREM): the Pieces question leads with the first
   piece not out that can be asked about, so a wordless first piece (the O the
   grid supplies) never leaves the step with no question; and a told step puts
   the next free question up.

     node tests/test_pieces_lead.js */
"use strict";
const { app, element, openClue } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const THERE = { clueFragment: "Present", gives: "THERE" }, O = { gives: "O" }, M = { clueFragment: "male", gives: "M" },
  SMALL = { clueFragment: "small", gives: "S" };
// Words the clue does not have: a piece on sale that has no question.
const LOST = { clueFragment: "missing", gives: "THE" };
const SPOTTED = ["definition", "type"];
const theorem = (blocks, text = "Present male with small ideas") => ({ text, answer: "THEOREMS",
  annotation: { type: ["charade"], definitions: [{ text: "ideas", at: text.indexOf("ideas") }], blocks } });

main(async () => {
  const { S } = await app("state"), hints = await app("hints"), { nextPiece } = await app("pieces");
  const { advanceLadder } = await app("guess"), { leadPiece } = await app("ask"), { renderHintPanel } = await app("panel");
  const { helpTarget, showMeTap } = await app("help");
  const lead = async (blocks, blocksAt, text) => leadPiece(await openClue(theorem(blocks, text), { hintsShown: [...SPOTTED, "blocks"], blocksAt }));

  check(await lead([THERE, O, M, SMALL], 0) === 0, "THEOREM: the first piece (THERE) leads");
  check(await lead([THERE, O, M, SMALL], 1) === 2, "THEOREM: with THERE out, the wordless O is passed over and M leads");
  check(await lead([O, THERE, M], 0) === 1, "wordless piece first: the next askable piece leads");
  check(await lead([LOST, THERE, M, SMALL], 0) === 1 && nextPiece(S.pick) === 0, "a piece on sale with no question does not lead one that has");
  // The two pieces share the only words left, so neither is a question.
  const both = "Present male";
  check(await lead([{ ...THERE, clueFragment: both }, { ...M, clueFragment: both }], 0, "Present male ideas") === 0,
    "nothing askable: falls back to the first piece on sale");
  check(await lead([THERE, O, M, SMALL], 4) === -1, "all out: -1, as nextPiece");

  // What asks the next question and what the help button is for both go by the lead.
  let e = await openClue(theorem([LOST, THERE, M, SMALL]), { hintsShown: [...SPOTTED, "blocks"], blocksAt: 0 });
  check((helpTarget(e) || {}).step === 1, "the help button is for the leading piece");
  check(advanceLadder(e) && S.guessing.rung === "blocks" && S.guessing.step === 1, "the next question is the leading piece's");

  // "Just tell me", then "Show me" on a step not open: each needs a second tap, and each puts the next question up:
  // the pieces, as a definition with no indicator to find leaves the clue type nothing to say.
  const asked = () => (S.guessing || {}).rung, open = () => (hints.hintsShown["1-offgrid"] || []).join();
  e = await openClue(theorem([THERE, O, M, SMALL]));
  advanceLadder(e);
  showMeTap();
  check(asked() === "definition" && !open(), "the first tap on Just tell me opens nothing");
  showMeTap();
  check(open() === "definition" && asked() === "blocks", "a told step (Just tell me) puts the next question up");
  // A definition that is nowhere in the clue is a step with no question, chosen here on the track.
  const lost = theorem([THERE, O, M, SMALL]);
  lost.annotation.definitions = [{ text: "elsewhere" }];
  await openClue(lost);
  Object.assign(S, { arrivedAt: "1-offgrid", helpOn: { key: "1-offgrid", rung: "definition", step: 0 } });
  showMeTap();
  check(!asked() && !open(), "the first tap on Show me opens nothing");
  showMeTap();
  check(open() === "definition" && asked() === "blocks", "Show me on an unopened step puts the next question up");

  // Paul 11-27 "Why can't I guess the pieces": the panel never draws the step in
  // front as a paid card while it has a free question.
  await openClue(theorem([THERE, O, M, SMALL]), { hintsShown: SPOTTED });
  S.arrivedAt = "1-offgrid";   // not the question asked on arriving at the clue
  renderHintPanel();
  const body = element("hint-body").innerHTML;
  check(asked() === "blocks" && /Which words give the 5-letter piece/.test(body), "drawing the panel asks the piece in front");
  check(!/data-nonask/.test(body), "and draws no Show me card in its place");
});
