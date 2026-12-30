/* "The wheel for removing letters" (Paul 11-08): a tap selects a tile, a second tap
   or Backspace crosses it off, and a crossed-off tile comes back on one tap. What a
   finished wheel leads to is test_ladder_advance.js's.

     node tests/test_letter_wheel.js */
"use strict";
const fs = require("fs");
const path = require("path");
const { app, element, openClue, ROOT } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

main(async () => {
  const wheel = await app("wheel"), { renderHintPanel } = await app("panel");
  const e = await openClue({ text: "Post sailing for an admiral", answer: "STOP", annotation: { type: ["anagram"],
    assembly: { anagrams: [{ fodder: "POST", gives: "STOP" }] } } }, { hintsShown: ["type"] });
  wheel.dealWheel(e, e.annotation);
  [..."POST"].forEach(wheel.addRingLetter);
  // The tiles as the panel draws them; a tap is the panel's own handler for one.
  const tiles = () => { renderHintPanel(); return element("hint-panel").querySelectorAll("button.ana-tile"); };
  const drawn = () => {
    const of = (cls) => tiles().filter((b) => b.className.split(/\s+/).includes(cls)).map((b) => b.getAttribute("data-ana")).join();
    return `${tiles().length} tiles, selected ${of("sel") || "-"}, struck ${of("struck") || "-"}`;
  };
  const tap = (i) => { tiles().find((b) => b.getAttribute("data-ana") === String(i)).onclick(); return drawn(); };
  check(drawn() === "4 tiles, selected -, struck -", "the wheel starts with nothing selected: " + drawn());
  const steps = [[0, "0", "-", "one tap selects the tile and crosses nothing off"], [1, "1", "-", "tapping another tile moves the selection"],
    [1, "-", "1", "a second tap on the selected tile crosses it off"], [1, "-", "-", "a crossed-off tile comes back on one tap"], [2, "2", "-", "and the next is selected"]];
  for (const [i, sel, struck, why] of steps) {
    const got = tap(i);
    check(got === `4 tiles, selected ${sel}, struck ${struck}`, `${why}: ${got}`);
  }
  wheel.ringBackspace();
  check(drawn() === "4 tiles, selected -, struck 2", "Backspace crosses off the selected tile: " + drawn());
  wheel.ringBackspace();
  check(drawn() === "3 tiles, selected -, struck 2", "Backspace with nothing selected deletes the last letter: " + drawn());

  wheel.addRingLetter("<b>&");
  check(wheel.wheelHTML(e, e.annotation).includes(">&lt;b&gt;&amp;</button>"), "a tile's letter is drawn as text, never as markup");

  const css = require("../tools/css_src").read(ROOT);
  const sel = (/\.ana-tile\.sel \{([^}]*)\}/.exec(css) || [])[1] || "";
  check(/background: var\(--cell-sel, var\(--sel\)\)/.test(sel), "the selected tile is filled like the cursor, with a colour defined outside #grid");
  check(!/transform/.test(sel), "and sets no transform, which would move the tile off its place in the ring");
});
