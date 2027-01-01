/* Squares that take more than one letter (a puzzle's fullSquares, docs/PUZZLE_FORMAT.md).

     node tests/test_full_squares.js

   cryptic-30066 with one answer changed so that 9 across THEOREM and 2 down cross on R and X. Where the setter meant it
   the square is right with both letters and with nothing less; where the paper slipped, with either. Two letters are
   typed with the "add letter" key, saved, and loaded again; a save from before loads as it did. */
"use strict";
const CTMerge = require("../sync/merge.js");
const { boot } = require("../tools/fake_dom.js");
const { plain: check, fails } = require("./_check.js");

const ID = "cryptic-30066", KEY = "ct:" + ID, AT = "4,2";
const d = boot({ query: "?p=" + ID, storage: { "ct:nux": "9" },
                 expose: ["S", "buildModel", "renderGrid", "restoreState", "refreshAll", "isEntrySolved", "pickerStatus", "slipNote", "leftBare", "hasSolutions", "gridDone"] });
const { registry: reg, app, storage } = d;
const { S } = app;
global.window.visualViewport.raiseKeyboard(400);
const key = (k) => d.docListeners.keydown[0]({ key: k, preventDefault() {}, shiftKey: false, target: reg.kbd });
const select = (id) => reg["clue-" + id].listeners.click[0]();
const square = () => S.cells[2][4];
const click = () => square().el.listeners.mousedown[0]({ preventDefault() {} });
const shown = () => square().el.querySelector(".letter").textContent;
const solved = (id) => app.isEntrySolved(S.byId[id]);
const flush = () => { d.winListeners.blur.forEach((f) => f()); return JSON.parse(storage[KEY]); };
const plain = JSON.parse(JSON.stringify(S.P));
const down = (puz) => puz.entries.find((e) => e.number === 2 && e.direction === "down");
check(plain.entries.some((e) => e.solution === "THEOREM") && down(plain).solution === "RERUN",
  "the puzzle still has 9 across THEOREM over 2 down RERUN");

// The puzzle with `fullSquares` and 2 down's answer as given, opened on the save `letters`.
function open(fullSquares, answer, letters) {
  S.P = JSON.parse(JSON.stringify(plain));
  if (fullSquares) S.P.fullSquares = fullSquares;
  down(S.P).solution = answer;
  global.window.CRYPTIC_PUZZLES[ID] = S.P;
  storage[KEY] = JSON.stringify({ letters: letters || {}, letterAt: {}, updated: 1 });
  S.savedCache = null;
  app.buildModel();
  app.renderGrid();
  app.restoreState();
  app.refreshAll();
}
const type = (id, word) => { select(id); [...word].forEach(key); };
const MEANT = [{ x: 4, y: 2, holds: "RX" }];
const SLIP = [{ ...MEANT[0], slip: { words: "2 down and 9 across disagree", url: "https://example.com/p" } }];

// --- the setter meant it
open(MEANT, "REXUN");
type("9-across", "THEOREM");
check(shown() === "R" && !solved("9-across"), "one letter of two leaves the light unsolved: " + shown());
click();
reg["add-letter"].onclick();
check(S.adding, "the key waits for a letter");
key("X");
check(shown() === "RX" && !S.adding, "the letter joins the one there, once: " + shown());
check(solved("9-across"), "and the light is solved");
const saved = flush();
check(JSON.stringify(saved.letters[AT]) === '{"l":"RX","r":false}', "saved as letters and revealed: " + JSON.stringify(saved.letters[AT]));
check(saved.letters["0,2"] === "T", "a square of one letter is saved as it was");
type("2-down", "R");
check(flush().letterAt[AT] === saved.letterAt[AT], "a later save does not stamp the square as changed");
open(MEANT, "REXUN", saved.letters);
check(shown() === "RX" && !square().revealed && solved("9-across"), "loaded again whole: " + shown());
open(MEANT, "REXUN", { [AT]: "R!" });
check(shown() === "R" && square().revealed, "an old save's revealed letter is one letter, revealed");

// Typing moves the cursor on, and the key takes it back; Backspace takes one letter.
open(MEANT, "REXUN");
type("9-across", "THEOR");
reg["add-letter"].onclick();
key("X");
check(shown() === "RX", "pressed straight after a letter, the key means its square: " + shown());
click();
key("Backspace");
check(shown() === "R", "Backspace takes the last of two letters: " + shown());
key("Q");
check(shown() === "Q", "typing without the key replaces: " + shown());

// The picker reads the same save.
const full = {};
plain.entries.forEach((e) => { for (let i = 0; i < e.length; i++)
  full[(e.position.x + (e.direction === "across" ? i : 0)) + "," + (e.position.y + (e.direction === "down" ? i : 0))] = e.solution[i]; });
open(MEANT, "REXUN", { ...full, [AT]: { l: "XR", r: false } });
check(app.pickerStatus({ id: ID }).done, "the picker calls the grid solved, whatever the letters' order");
open(MEANT, "REXUN", { ...full, [AT]: "R" });
check(!app.pickerStatus({ id: ID }).done, "and not with one letter of the two");

// --- a square the setter leaves empty, which both lights jump
const EMPTY = [{ x: 4, y: 2, empty: true }];
const jump = (puz) => { for (const [n, way] of [[9, "across"], [2, "down"]]) {
  const e = puz.entries.find((q) => q.number === n && q.direction === way);
  const parts = [...e.solution]; parts[way === "across" ? 4 - e.position.x : 2 - e.position.y] = "";
  e.split = parts.join("/"); e.solution = parts.join("");
} };
const whole = JSON.stringify(plain);
jump(plain);
const kept = down(plain).solution;
open(EMPTY, kept, { ...full, [AT]: "" });
check(solved("9-across") && solved("2-down"), "an empty square left empty solves both lights");
check(app.pickerStatus({ id: ID }).done, "and the picker calls the grid solved");
open(EMPTY, kept, { ...full, [AT]: "R" });
check(!solved("9-across") && !solved("2-down"), "a letter in it does not");
Object.assign(plain, JSON.parse(whole));

// --- a light every square of which is left empty (Listener 3674's blanks in its copyright sign): no answer is missing
{
  const e = S.byId["2-down"], kin = S.entries, was = S.P.fullSquares, held = e.solution;
  const column = Array.from({ length: e.length }, (_, i) => ({ x: e.position.x, y: e.position.y + i, empty: true }));
  const letters = column.map(({ x, y }) => S.cells[y][x].letter);
  delete e.solution;
  S.P.fullSquares = column;
  check(app.leftBare(e) && app.hasSolutions(), "a light left empty throughout has no answer missing");
  S.P.fullSquares = column.slice(1);
  check(!app.leftBare(e) && !app.hasSolutions(), "one with a square to fill has");
  S.P.fullSquares = column;
  S.entries = [e];
  check(!app.gridDone(), "it is not right with letters in it");
  column.forEach(({ x, y }) => { S.cells[y][x].letter = ""; });
  check(app.gridDone(), "and is with none");
  column.forEach(({ x, y }, i) => { S.cells[y][x].letter = letters[i]; });
  S.entries = kin; S.P.fullSquares = was; e.solution = held;
}

// --- the paper slipped
for (const [letter, right] of [["R", true], ["X", true], ["Q", false]]) {
  open(SLIP, "REXUN", { ...full, [AT]: letter });
  check(solved("9-across") === right && solved("2-down") === right, `a slip ${right ? "takes" : "refuses"} ${letter} for both lights`);
}

// --- the page prints the square with both letters in it (Independent 6,809)
plain.printed = [{ x: 4, y: 2, letter: "RX" }];
open(MEANT, "REXUN");
check(shown() === "RX" && square().printed, "both printed letters are shown at the start: " + shown());
check(!solved("9-across"), "which alone solve nothing");
click();
reg["add-letter"].onclick();
key("Q");
check(shown() === "RX", "a letter typed there changes nothing: " + shown());
click();
key("Backspace");
check(shown() === "RX", "nor does Backspace: " + shown());
open(MEANT, "REXUN");
type("9-across", "THEOEM");
check(shown() === "RX" && solved("9-across"), "typing passes over it, and the light is solved: " + shown());
check(!(AT in flush().letters), "and it is not saved as the player's");
open(MEANT, "REXUN", Object.fromEntries(Object.entries(full).filter(([k]) => k !== AT)));
check(app.pickerStatus({ id: ID }).done, "the picker calls the grid solved with the square never typed");
delete plain.printed;

// --- a puzzle without the key
open(null, "RERUN", { ...full, [AT]: "R" });
check(solved("9-across") && solved("2-down"), "any other puzzle is checked as before");

// --- two devices
const side = (v, at) => ({ letters: { [AT]: v }, letterAt: { [AT]: at }, updated: at });
const merged = (a, b) => JSON.stringify(CTMerge.mergePuzzle(a, b).letters[AT]);
const pair = { l: "RX", r: false }, given = { l: "RX", r: true }, other = { l: "RY", r: false };
check(merged(side(pair, 5), side("R", 4)) === JSON.stringify(pair), "the later of two devices' squares wins");
for (const [a, b, want] of [[pair, "R", pair], [pair, given, given], ["R!", pair, "R!"], [pair, other, other]]) {
  check(merged(side(a, 5), side(b, 5)) === JSON.stringify(want) && merged(side(b, 5), side(a, 5)) === JSON.stringify(want),
    `at the same moment ${JSON.stringify(a)} and ${JSON.stringify(b)} merge alike both ways`);
}
// --- a grid where 1 is also I and 0 is also O
for (const [marks, right] of [[{ digits: true }, false], [{ digits: true, figuresAsLetters: true }, true]]) {
  Object.assign(plain, marks);
  open(null, "RERUN");
  type("9-across", "THE0REM");
  check(solved("9-across") === right, `0 for O is ${right ? "right" : "wrong"} with ${JSON.stringify(marks)}`);
  check(/1 is also the letter I/.test(app.slipNote(S.P)) === right, "and the page says so only there: " + app.slipNote(S.P));
}
process.exit(fails.length ? 1 : 0);
