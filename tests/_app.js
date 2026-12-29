/* The app's own modules (web/app/*.js), for a test that calls them:

     const { app, openClue } = require("./_app.js");
     const { main, plain: check } = require("./_check.js");
     main(async () => {
       const { ladderSteps } = await app("ladder");
       check(ladderSteps(ann, clue).length === 5, "five steps");
     });

   A module that draws needs a page to stand on. The first app() lays a bare one: elements that take
   whatever is written to them, no puzzle, no index rows. A test of what a real puzzle shows boots
   tools/fake_dom.js instead, which needs the corpus; one of saves, counting or loading, where nothing is drawn, takes
   _page.js. One page and one app a process. */
"use strict";
const path = require("path");
const { pathToFileURL } = require("url");
const ROOT = path.join(__dirname, "..");

// The buttons a "tag.class" or "tag.class[attribute]" selector finds in `html`.
function inMarkup(html, sel) {
  const [, tag, cls, attr] = /^(\w+)\.([\w-]+)(?:\[([\w-]+)\])?$/.exec(sel) || [];
  if (!tag) return [];
  return [...String(html).matchAll(new RegExp(`<${tag}\\b([^>]*)>`, "g"))].map((m) => {
    const attrs = Object.fromEntries([...m[1].matchAll(/([\w-]+)="([^"]*)"/g)].map((a) => [a[1], a[2]]));
    return { ...element(), className: attrs.class || "", getAttribute: (k) => (k in attrs ? attrs[k] : null) };
  }).filter((el) => el.className.split(/\s+/).includes(cls) && (!attr || el.getAttribute(attr) !== null));
}

const els = {};
const byId = (id) => els[id] || (els[id] = element());
function element() {
  const on = new Set();
  // What was found in the markup last written, so a handler the app put on a button is there for the test to call.
  let found = {}, of = null;
  const parts = {};   // what stands inside it (a clue row's words), one element a selector
  return {
    innerHTML: "", textContent: "", value: "", hidden: false, style: { setProperty() {} }, dataset: {}, children: [], listeners: {},
    classList: { add: (...c) => c.forEach((x) => on.add(x)), remove: (...c) => c.forEach((x) => on.delete(x)),
                 toggle: (c, want = !on.has(c)) => (want ? on.add(c) : on.delete(c)), contains: (c) => on.has(c) },
    addEventListener() {}, removeEventListener() {}, setAttribute() {}, removeAttribute() {}, getAttribute: () => null,
    appendChild(c) { this.children.push(c); return c; },
    insertAdjacentHTML(_, html) { this.innerHTML += html; },
    insertBefore(c, at) { this.children.splice(at ? this.children.indexOf(at) : this.children.length, 0, c); return c; }, append() {}, remove() {}, focus() {}, blur() {}, scrollIntoView() {},
    querySelector(sel) { return parts[sel] || (parts[sel] = element()); }, closest: () => null, contains: () => false,
    querySelectorAll(sel) {
      // The hint panel's own markup is index.html's; what the app draws in it is its body.
      const html = this === els["hint-panel"] ? byId("hint-body").innerHTML : this.innerHTML;
      if (of !== html) { found = {}; of = html; }
      return found[sel] || (found[sel] = inMarkup(of, sel));
    },
    getBoundingClientRect: () => ({ left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 }),
  };
}

function page() {
  if (global.window) return;
  const none = () => {};
  Object.assign(global, {
    window: global, addEventListener: none, removeEventListener: none, CTQuotes: require("../quotes.js"),
    matchMedia: () => ({ matches: false, addEventListener: none }), requestAnimationFrame: none,
    CRYPTIC_INDEX: { puzzles: [], clueTypes: require("../tools/data/clue_types.json"),
                     words: require("../tools/data/site_words.json") },
    localStorage: { getItem: () => null, setItem: none, removeItem: none, key: () => null, length: 0 },
    location: { search: "", hash: "", pathname: "/", origin: "https://x.test", href: "https://x.test/", hostname: "x.test" },
    document: { getElementById: byId, createElement: element, addEventListener: none,
                querySelector: () => null, querySelectorAll: () => [], body: element(), head: element(), documentElement: element() },
  });
}

/* The exports of web/app/<name>.js. */
function app(name) {
  page();
  return import(pathToFileURL(path.join(ROOT, "web", "app", `${name}.js`)).href);
}

/* Puts one unsolved clue in front, with no hint taken: { text, answer, annotation }. It is a clue off the grid, so no
   squares are needed; type its answer into `typed` to solve it. A clue whose answer we do not hold has no `answer`.
   `hints` is a save's hint record (hints.js loadHints). */
async function openClue({ text, answer, annotation, ...more }, hints) {
  const { S } = await app("state"), { loadHints } = await app("hints"), { forgetPanel } = await app("help");
  const e = { number: 1, direction: "offgrid", offGrid: true, typed: "", clue: { text }, solution: answer, length: answer ? answer.length : 0,
              annotation: annotation && { answer, ...annotation }, ...more };
  const key = `${e.number}-${e.direction}`;
  Object.assign(S, { P: { id: "test-1", entries: [e], dimensions: { rows: 0, cols: 0 } }, entries: [e], byId: { [key]: e }, leaderOf: {}, holders: new Map(),
                     legs: { [key]: [e] }, pick: e });
  loadHints(Object.fromEntries(Object.entries(hints || {}).map(([field, v]) => [field, { [key]: v }])));
  forgetPanel();
  return e;
}

module.exports = { ROOT, app, element: byId, openClue };
