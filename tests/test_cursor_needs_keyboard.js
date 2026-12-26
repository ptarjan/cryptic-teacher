/* Paul 10-30: "Why do we show a cursor selection when there isnt a keyboard
   up". On a touch screen the cursor square is drawn only while the soft
   keyboard is up; with no touch (desktop, physical keyboard) it always is.

     node tests/test_cursor_needs_keyboard.js */
"use strict";
const { boot } = require("../tools/fake_dom.js");
const { plain: check, fails } = require("./_check.js");

const reg = boot({ query: "?p=cryptic-30066", storage: { "ct:nux": "9" } }).registry;
const screen = global.window.visualViewport;
const count = (cls) => reg["grid"].children.filter((el) => el.classList.contains(cls)).length;
// "<cursor squares>+<the entry's other squares>"; 9 across has seven.
const drawn = () => count("sel") + "+" + count("hl");

reg["clue-9-across"].listeners.click[0]();
check(drawn() === "0+7", "touch screen, keyboard down: no cursor, its square lit as the entry's others are: " + drawn());
screen.raiseKeyboard(400);
check(drawn() === "1+6", "the keyboard coming up draws the cursor: " + drawn());
screen.raiseKeyboard(0);
check(drawn() === "0+7", "and its going away takes the cursor back: " + drawn());
global.navigator.maxTouchPoints = 0;
screen.raiseKeyboard(0);
check(drawn() === "1+6", "desktop (no touch): the cursor shows with no keyboard on the screen: " + drawn());
delete global.navigator.maxTouchPoints;
reg["clue-9-across"].listeners.click[0]();
check(drawn() === "1+6", "no touch signal at all: the cursor stays: " + drawn());
process.exit(fails.length ? 1 : 0);
