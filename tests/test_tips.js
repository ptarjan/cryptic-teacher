/* A tap on a badge (web/tips.js): one with a title shows that sentence, a second tap, a scroll or Escape puts it away,
   and a rating badge inside a puzzle's row opens the page that explains it.

     node tests/test_tips.js

   The script runs here on a bare document that hands it clicks. */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { plain: check, fails } = require("./_check.js");
const SRC = fs.readFileSync(path.join(__dirname, "..", "web/tips.js"), "utf8");

function page() {
  const on = {}, shown = [];
  const body = { appendChild(el) { shown.push(el); el.parentNode = body; }, removeChild(el) { shown.splice(shown.indexOf(el), 1); } };
  const location = { href: "here" };
  const listen = (kind, fn) => { on[kind] = fn; };
  const document = {
    body, documentElement: { clientWidth: 390 }, currentScript: { src: "https://example.org/site.js" },
    createElement: () => ({ style: {}, attrs: {}, offsetWidth: 100, offsetHeight: 30, setAttribute(k, v) { this.attrs[k] = v; } }),
    addEventListener: listen,
  };
  vm.runInNewContext(SRC, { document, location, URL, window: { innerHeight: 800, addEventListener: listen } });
  // Taps a badge of these classes; `inside` names what it stands in: "a" (a row) or "#picker-list". Whether the
  // script took the tap.
  const tap = ({ cls, word = "", title = "", tag = "SPAN", inside = [] }) => {
    const names = cls.split(" ");
    let taken = false;
    const badge = {
      tagName: tag, title, textContent: word, className: cls, classList: { contains: (c) => names.includes(c) },
      closest: (sel) => (sel === ".badge" ? badge : inside.includes(sel) ? {} : null),
      getBoundingClientRect: () => ({ left: 380, top: 100, bottom: 120 }),
    };
    on.click({ target: badge, preventDefault() { taken = true; }, stopPropagation() {} });
    return taken;
  };
  return { on, shown, location, tap };
}

const hints = { cls: "badge yes", word: "full hints", title: "Every clue is explained.", inside: ["a"] };
let p = page();
check(p.tap(hints) && p.shown.length === 1 && p.shown[0].textContent === hints.title, "a tap shows what the badge means");
check(p.shown[0].style.left === "278px", "the sentence stays on a phone's screen: " + p.shown[0].style.left);
p.tap(hints);
check(p.shown.length === 0, "a second tap puts it away");
p.tap(hints);
p.on.keydown({ key: "Escape" });
check(p.shown.length === 0, "Escape puts it away");
p.tap(hints);
p.on.scroll();
check(p.shown.length === 0, "a scroll puts it away");
check(p.location.href === "here", "showing it goes nowhere");

for (const [cls, word, want] of [
  ["badge diff diff-tough", "Tough", "/difficulty/tough/"],
  ["badge joy joy-loved", "loved", "/enjoyment/loved/"],
  ["badge unrated", "not rated", "/difficulty/#unrated"],
]) {
  p = page();
  check(p.tap({ cls, word, title: "x", inside: ["a"] }) && p.location.href === want, `${word} in a row opens ${want}: ${p.location.href}`);
}
for (const [what, badge] of [
  ["a badge that is a link", { cls: "badge diff", tag: "A", title: "x" }],
  ["a paper's badge", { cls: "badge series", title: "x" }],
  ["a badge with nothing to say", { cls: "badge yes" }],
  ["a rating in the app's picker, which has its own link", { cls: "badge diff", title: "x", inside: ["a", "#picker-list"] }],
]) {
  p = page();
  check(!p.tap(badge) && !p.shown.length && p.location.href === "here", what + " is left alone");
}
process.exit(fails.length ? 1 : 0);
