/* Where a definition sits in its clue, and which of its end words are optional.

     node tests/test_definition_ends.js

   1. A definition that ends the clue is at the end even with a "?" after it: the definition rung called
      "disconnect" in "Can everyone initially disconnect?" mid-clue, with "?" quoted as the wordplay after it.
   2. An optional end word is optional with punctuation stuck to it: a token is split on spaces, so the
      definition quoted in azed-2344 25d ends on "in'", and the closing quote made "in" a word that carries
      meaning. Every mark a definition can sit inside or after is checked here.
   3. The definition rung names the clue's link words. */
"use strict";
const { app, openClue } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

main(async () => {
  const { S } = await app("state"), { ladderSteps } = await app("ladder"), { gradeGuess, guessAsk } = await app("ask");

  const place = (clue, text) => ladderSteps({ answer: "X", type: [], definitions: [{ text, at: clue.indexOf(text) }] }, clue)
    .find((s) => s.key === "definition").html;
  check(/right at the end/.test(place("Can everyone initially disconnect?", "disconnect")), "a definition before a closing ? ends the clue");
  check(/mid-clue/.test(place("Can everyone disconnect initially?", "disconnect")), "one with a word after it is mid-clue");
  check(/opens with it/.test(place("Disconnect everyone?", "Disconnect")), "and one at the start opens it");

  const linked = (linkWords) => ladderSteps({ answer: "X", type: [], linkWords, definitions: [{ text: "Cheese", at: 0 }] }, "Cheese for the man")
    .find((s) => s.key === "definition").html;
  check(/>for<\/mark> is a link word:/.test(linked(["for"])) && /are link words:/.test(linked(["for", "the"])) && !/link word/.test(linked([])),
    "the definition rung names the link words, where there are any");

  // The question a clue asks of its definition, and the words of it that may be left out.
  async function edges(clue, def) {
    const e = await openClue({ text: clue, answer: "X", annotation: { type: [], definitions: [{ text: def, at: clue.indexOf(def) }] } });
    const ask = guessAsk(e, "definition", 0);
    const words = [...new Set(ask.edge)].map((n) => ask.tokens[n].text).sort().join("|");
    // Left out, the definition is still right; and with any other word of it left out, it is not.
    const right = (picked) => { S.guessing = { rung: "definition", step: 0, picked }; return gradeGuess(ask).right; };
    const core = ask.target.filter((n) => !ask.edge.includes(n));
    check(right(core) && core.every((n) => !right(ask.target.filter((x) => x !== n))), `“${def}” in ${clue}: right without its optional ends, and only those`);
    return words;
  }
  const cases = [
    ["A label stuck in middle of cheese: 'It's right to tuck in'", "It's right to tuck in", "in'"],
    ["A label stuck in middle of cheese: ‘It’s right to tuck in’", "It’s right to tuck in", "in’"],
    ["Cheese: \"right to tuck in\"!", "right to tuck in", "in\"!"],
    ["Cheese (right to tuck in)", "right to tuck in", "in)"],
    ["'The right to tuck' cheese", "The right to tuck", "'The"],
    ["Cheese, (the right to tuck in.)", "the right to tuck in", "(the|in.)"],
  ];
  for (const [clue, def, want] of cases) {
    const got = await edges(clue, def);
    check(got === want, `the optional ends of "${def}" in ${clue} are ${want}: ${got}`);
  }
  // A word's own apostrophe still counts: "it's" is not the edge word "its".
  const own = await edges("Cheese right it's", "right it's");
  check(own === "", "an apostrophe inside a word keeps it a word that carries meaning: " + own);
});
