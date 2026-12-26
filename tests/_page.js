/* As much of a browser as the modules of web/app/ need to load in Node, for a test that imports one and calls it:

     const { page } = require("./_page.js");
     const p = page({ puzzles: [...], at: "https://cryptic.test/puzzles/a-1/" });   // before the import
     const { loadPuzzle } = await import("../web/app/index.js");

   A test of what the page shows boots tools/fake_dom.js instead; this one has no index to build and draws nothing.
   A script that uses this ends with process.exit: one that stops waiting for something fails (exitCode, below).
   The app reads the index once, so a script calls page() once; clear() gives it an empty browser again. A module
   imported as "...sync.js?2" is a second copy with its own variables, on the same page and the same shared state. */
"use strict";

class El {
  constructor(tag) {
    Object.assign(this, { tagName: String(tag).toUpperCase(), children: [], style: {}, listeners: {}, said: [], innerHTML: "", value: "", text: "" });
    const on = new Set();
    this.classList = {
      add: (c) => on.add(c), remove: (c) => on.delete(c), contains: (c) => on.has(c),
      toggle: (c, want = !on.has(c)) => { if (want) on.add(c); else on.delete(c); return want; },
    };
  }
  // `said`: every text the element was given, in order.
  set textContent(v) { this.text = String(v); this.said.push(this.text); }
  get textContent() { return this.text; }
  setAttribute() {}
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  appendChild(el) { this.children.push(el); return el; }
  insertBefore(el) { return el; }
  remove() {}
}

function page({ puzzles = [], at = "https://cryptic.test/" } = {}) {
  process.exitCode = 1;
  const p = { data: {}, els: {}, winListeners: {}, made: [] };
  // What is saved, as values: p.data["ct:x"] is what the app's store reads.
  global.localStorage = {
    getItem: (k) => (k in p.data ? JSON.stringify(p.data[k]) : null),
    setItem: (k, v) => { p.data[k] = JSON.parse(v); },
    removeItem: (k) => { delete p.data[k]; },
    get length() { return Object.keys(p.data).length; },
    key: (i) => Object.keys(p.data)[i],
  };
  global.sessionStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  const listen = (to) => (type, fn) => { (to[type] = to[type] || []).push(fn); };
  global.document = {
    head: new El("head"), body: new El("body"), documentElement: new El("html"), readyState: "loading",
    addEventListener() {}, querySelector: () => null, querySelectorAll: () => [],
    createElement: (tag) => { const el = new El(tag); p.made.push(el); return el; },
    getElementById: (id) => (p.els[id] = p.els[id] || new El("div")),
  };
  global.location = new URL(at);
  global.window = {
    CRYPTIC_INDEX: { clueTypes: require("../tools/data/clue_types.json"), puzzles }, CRYPTIC_PUZZLES: {},
    addEventListener: listen(p.winListeners), AbortController,
  };
  // Node's own navigator can only be replaced this way.
  Object.defineProperty(global, "navigator", { value: { onLine: true }, writable: true, configurable: true });
  global.CTMerge = require("../sync/merge.js");
  p.clear = async (data) => {
    p.data = JSON.parse(JSON.stringify(data || {}));
    p.els = {};
    p.winListeners = {};
    p.made = [];
    window.addEventListener = listen(p.winListeners);
    (await import("../web/app/state.js")).S.savedCache = null;
  };
  return p;
}

module.exports = { page, El };
